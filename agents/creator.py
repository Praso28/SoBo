"""
CreatorAgent - Dynamic Content Generation with LLM Integration

This agent generates platform-optimized content using:
- LLM-based script generation (OpenAI/Gemini/local)
- Content templates and variation testing
- Platform-specific formatting

Architecture Position: Layer 2 (Agent) - thinking, not executing
"""

from core.agent import Agent
from logger import logger
import os
from typing import Optional


# Optional LLM client imports (gracefully handle missing dependencies)
try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False


class CreatorAgent(Agent):
    """
    Content creator agent with LLM integration
    
    Supports multiple content generation modes:
    1. Template-based (default, no API key needed)
    2. OpenAI GPT (requires OPENAI_API_KEY)
    3. Anthropic Claude (requires ANTHROPIC_API_KEY)
    4. Google Gemini (future)
    """
    
    def __init__(self, llm_provider: Optional[str] = None):
        """
        Initialize CreatorAgent
        
        Args:
            llm_provider: Optional LLM provider ('openai', 'anthropic', 'template')
                         If None, auto-detects from environment
        """
        super().__init__("CreatorAgent")
        
        # Determine LLM provider
        if llm_provider is None:
            llm_provider = self._auto_detect_provider()
        
        self.llm_provider = llm_provider
        
        # Initialize LLM clients
        if self.llm_provider == 'openai' and OPENAI_AVAILABLE:
            openai.api_key = os.getenv('OPENAI_API_KEY')
            if not openai.api_key:
                logger.warning("OPENAI_API_KEY not found, falling back to template mode")
                self.llm_provider = 'template'
        
        elif self.llm_provider == 'anthropic' and ANTHROPIC_AVAILABLE:
            self.anthropic_client = anthropic.Anthropic(
                api_key=os.getenv('ANTHROPIC_API_KEY')
            )
            if not os.getenv('ANTHROPIC_API_KEY'):
                logger.warning("ANTHROPIC_API_KEY not found, falling back to template mode")
                self.llm_provider = 'template'
        
        logger.info(f"CreatorAgent initialized with {self.llm_provider} provider")
    
    def _auto_detect_provider(self) -> str:
        """Auto-detect available LLM provider from environment"""
        if os.getenv('OPENAI_API_KEY') and OPENAI_AVAILABLE:
            return 'openai'
        elif os.getenv('ANTHROPIC_API_KEY') and ANTHROPIC_AVAILABLE:
            return 'anthropic'
        else:
            return 'template'
    
    def act(self, context):
        """
        Generate content based on plan and context
        
        Args:
            context: RunContext with plan, quote, style, platform
        
        Returns:
            dict: Content with title, text/script, format, metadata
        """
        style = context.data.get("style", "minimal")
        quote = context.data.get("quote")
        plan = context.data.get("plan", {})
        platform = context.data.get("platform", "youtube")
        
        logger.info(f"CreatorAgent generating content", extra={
            'run_id': context.run_id,
            'provider': self.llm_provider,
            'platform': platform
        })
        
        # Generate script/content
        if self.llm_provider == 'openai':
            script = self._generate_with_openai(quote, style, platform, context)
        elif self.llm_provider == 'anthropic':
            script = self._generate_with_anthropic(quote, style, platform, context)
        else:
            script = self._generate_with_template(quote, style, platform, context)
        
        # Build content object
        content = {
            "title": self._generate_title(quote, script),
            "text": script,
            "script": script,
            "visual_style": style,
            "format": plan.get("content_type", "short_video"),
            "platform": platform,
            "quote": quote,
            "generated_by": self.llm_provider  # STRATEGIC: Tracks content origin for A/B testing
        }
        
        logger.info("Content generated", extra={
            'run_id': context.run_id,
            'title': content['title'],
            'generator': self.llm_provider
        })
        
        return content
    
    def _generate_with_openai(self, quote: dict, style: str, 
                             platform: str, context) -> str:
        """Generate content using OpenAI GPT"""
        try:
            prompt = self._build_prompt(quote, style, platform)
            
            response = openai.ChatCompletion.create(
                model="gpt-4",  # or gpt-3.5-turbo for cost savings
                messages=[
                    {"role": "system", "content": "You are a creative content writer for social media."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
                temperature=0.7
            )
            
            script = response.choices[0].message.content.strip()
            logger.info("OpenAI generation successful", extra={'run_id': context.run_id})
            return script
            
        except Exception as e:
            logger.error(f"OpenAI generation failed: {e}", extra={'run_id': context.run_id})
            return self._generate_with_template(quote, style, platform, context)
    
    def _generate_with_anthropic(self, quote: dict, style: str,
                                 platform: str, context) -> str:
        """Generate content using Anthropic Claude"""
        try:
            prompt = self._build_prompt(quote, style, platform)
            
            response = self.anthropic_client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=500,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            script = response.content[0].text.strip()
            logger.info("Anthropic generation successful", extra={'run_id': context.run_id})
            return script
            
        except Exception as e:
            logger.error(f"Anthropic generation failed: {e}", extra={'run_id': context.run_id})
            return self._generate_with_template(quote, style, platform, context)
    
    def _generate_with_template(self, quote: dict, style: str,
                               platform: str, context) -> str:
        """
        Generate content using deterministic templates
        
        This is NOT a placeholder - it's a baseline generator.
        Templates are:
        - Reliable (no API failures)
        - Fast (no network calls)
        - Testable (deterministic output)
        - Cost-free (no API charges)
        
        LLMs are augmentations, not requirements.
        """
        if not quote:
            return "Inspirational content coming soon..."
        
        # Simple template-based generation
        text = quote.get("text", "")
        author = quote.get("author", "Unknown")
        
        # Platform-specific formatting
        if platform == "youtube":
            script = f'"{text}"\n\n- {author}\n\n#shorts #motivation #wisdom'
        elif platform == "instagram":
            script = f'{text}\n\n— {author}\n\n#motivation #quotes #inspiration'
        elif platform == "linkedin":
            script = f'{text}\n\nReflection by {author}\n\n#leadership #growth #wisdom'
        else:
            script = f'"{text}" - {author}'
        
        logger.debug("Template generation used", extra={
            'run_id': context.run_id,
            'platform': platform
        })
        
        return script
    
    def _build_prompt(self, quote: dict, style: str, platform: str) -> str:
        """Build LLM prompt for content generation"""
        if not quote:
            return f"Create an inspirational {style} message for {platform}"
        
        text = quote.get("text", "")
        author = quote.get("author", "Unknown")
        
        prompt = f"""
Create engaging social media content for {platform} based on this quote:

Quote: "{text}"
Author: {author}
Visual Style: {style}

Requirements:
- Keep it concise and impactful
- Add relevant hashtags for {platform}
- Match the {style} visual style in tone
- Optimize for short-form video format
- Make it shareable and memorable

Generate the content script:
        """.strip()
        
        return prompt
    
    def _generate_title(self, quote: dict, script: str) -> str:
        """Generate title from quote and script"""
        if quote:
            author = quote.get("author", "Unknown")
            # Extract first few words of quote
            text = quote.get("text", "")
            snippet = ' '.join(text.split()[:5])
            return f"{author}: {snippet}..."
        else:
            # Extract from script
            snippet = ' '.join(script.split()[:6])
            return snippet

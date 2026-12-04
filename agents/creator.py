"""
CreatorAgent - Dynamic Content Generation with LLM Integration

This agent generates platform-optimized content using:
- LLM-based script generation (OpenAI or Anthropic, optional)
- Content templates and variation testing
- Platform-specific formatting

Architecture Position: Layer 2 (Agent) - thinking, not executing
"""

from core.agent import Agent
from core.schemas import Content, Plan, ContentType, PlatformType, VisualStyle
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


# Default models; override with OPENAI_MODEL / ANTHROPIC_MODEL
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"


class CreatorAgent(Agent):
    """
    Content creator agent with LLM integration
    
    Supports multiple content generation modes:
    1. Template-based (default, no API key needed)
    2. OpenAI GPT (requires OPENAI_API_KEY)
    3. Anthropic Claude (requires ANTHROPIC_API_KEY)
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
        
        # Initialize LLM clients (fall back to templates when unavailable)
        self.openai_client = None
        self.anthropic_client = None
        if self.llm_provider == 'openai':
            if OPENAI_AVAILABLE and os.getenv('OPENAI_API_KEY'):
                self.openai_client = openai.OpenAI()
            else:
                logger.warning("OpenAI SDK or OPENAI_API_KEY missing, falling back to template mode")
                self.llm_provider = 'template'

        elif self.llm_provider == 'anthropic':
            if ANTHROPIC_AVAILABLE and os.getenv('ANTHROPIC_API_KEY'):
                self.anthropic_client = anthropic.Anthropic()
            else:
                logger.warning("Anthropic SDK or ANTHROPIC_API_KEY missing, falling back to template mode")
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
    
    def act(self, context) -> Content:
        """
        Generate content based on plan and context
        
        Args:
            context: RunContext with plan, quote, style, platform
        
        Returns:
            Content: Typed content object ready for rendering
        """
        style = context.data.get("style", "minimal")
        quote = context.data.get("quote")
        plan: Optional[Plan] = context.data.get("plan")
        platform_str = context.data.get("platform", "youtube")
        
        # Convert to enum
        try:
            platform = PlatformType(platform_str)
        except ValueError:
            logger.warning(f"Unknown platform {platform_str}, defaulting to youtube")
            platform = PlatformType.YOUTUBE
        
        try:
            visual_style = VisualStyle(style)
        except ValueError:
            logger.warning(f"Unknown style {style}, defaulting to minimal")
            visual_style = VisualStyle.MINIMAL
        
        logger.info("CreatorAgent generating content", extra={
            'run_id': context.run_id,
            'provider': self.llm_provider,
            'platform': platform.value
        })
        
        # Generate script/content
        if self.llm_provider == 'openai':
            script = self._generate_with_openai(quote, style, platform.value, context)
        elif self.llm_provider == 'anthropic':
            script = self._generate_with_anthropic(quote, style, platform.value, context)
        else:
            script = self._generate_with_template(quote, style, platform.value, context)
        
        # Extract author and quote text
        author = None
        quote_text = None
        if quote:
            author = quote.get("author")
            quote_text = quote.get("text")
        
        # Build typed content object
        content = Content(
            title=self._generate_title(quote, script),
            text=script,
            platform=platform,
            content_type=plan.content_type if plan else ContentType.QUOTE_VIDEO,
            quote=quote_text,
            author=author,
            visual_style=visual_style,
            tags=self._generate_tags(platform, style),
            metadata={
                "generated_by": self.llm_provider,
                "script": script  # Keep for backward compatibility
            }
        )
        
        logger.info("Content generated", extra={
            'run_id': context.run_id,
            'title': content.title,
            'generator': self.llm_provider
        })
        
        return content
    
    def _generate_tags(self, platform: PlatformType, style: str) -> list[str]:
        """Generate platform-appropriate tags"""
        base_tags = ["motivation", "wisdom", "quotes"]
        
        if platform == PlatformType.YOUTUBE:
            return base_tags + ["shorts"]
        elif platform == PlatformType.INSTAGRAM:
            return base_tags + ["inspiration", "reels"]
        elif platform == PlatformType.LINKEDIN:
            return ["leadership", "growth", "wisdom"]
        else:
            return base_tags
    
    def _generate_with_openai(self, quote: dict, style: str, 
                             platform: str, context) -> str:
        """Generate content using OpenAI GPT"""
        try:
            prompt = self._build_prompt(quote, style, platform)
            
            response = self.openai_client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL),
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
                model=os.getenv("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL),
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

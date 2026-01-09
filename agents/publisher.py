"""
PublisherAgent - Prepares content for platform-specific execution

This agent belongs to Layer 2 (Agent) but coordinates with Layer 4 (Executor).
It DOES NOT perform side effects directly - it calls executors via factory.

Architecture: This agent decides WHAT to publish, executors handle HOW.
"""

from core.agent import Agent
from executors.factory import ExecutorFactory
from logger import logger


class PublisherAgent(Agent):
    def __init__(self):
        super().__init__("PublisherAgent")
        self.executor_factory = ExecutorFactory()
    
    def act(self, context):
        """
        Prepare content for publishing and delegate to executor
        
        This agent:
        1. Extracts content and platform from context
        2. Validates required fields
        3. Checks identity capability (credentials available)
        4. Prepares platform-specific payload
        5. Delegates to appropriate executor via factory
        
        Args:
            context: RunContext with content and platform info
        
        Returns:
            dict: Execution result from executor
        """
        content = context.data.get("content")
        platform = context.data.get("platform", "youtube")
        dry_run = context.data.get("dry_run", False)
        
        if not content:
            raise ValueError("No content to publish")
        
        logger.info(f"PublisherAgent preparing {platform} publication", extra={
            'run_id': context.run_id,
            'platform': platform,
            'content_title': content.get('title', 'N/A'),
            'dry_run': dry_run
        })
        
        # Dry-run mode: simulate without creating executor
        if dry_run:
            logger.info("DRY-RUN: Simulating publish without executor", extra={
                'run_id': context.run_id,
                'platform': platform
            })
            return {
                "status": "simulated",
                "platform": platform,
                "message": "Dry-run: executor not created",
                "content_title": content.get('title', 'N/A'),
                "run_id": context.run_id
            }
        
        # Check identity capability before creating executor
        try:
            has_identity = self.executor_factory.check_identity(platform)
        except Exception as e:
            logger.warning(f"Identity check failed for {platform}: {e}", extra={'run_id': context.run_id})
            has_identity = False
        
        if not has_identity:
            logger.error(f"No identity configured for {platform}", extra={'run_id': context.run_id})
            return {
                "status": "no_identity",
                "platform": platform,
                "error": f"No credentials configured for {platform}. Run authentication first.",
                "run_id": context.run_id
            }
        
        # Get platform-specific executor from factory
        try:
            executor = self.executor_factory.create(platform)
        except ValueError as e:
            logger.error(f"Unsupported platform: {e}", extra={'run_id': context.run_id})
            return {
                "status": "failed",
                "platform": platform,
                "error": str(e),
                "run_id": context.run_id
            }
        except Exception as e:
            logger.error(f"Failed to create executor: {e}", extra={'run_id': context.run_id})
            return {
                "status": "failed",
                "platform": platform,
                "error": f"Executor creation failed: {str(e)}",
                "run_id": context.run_id
            }
        
        # Platform-specific publishing logic
        if platform == "youtube":
            return self._publish_youtube(executor, content, context)
        elif platform == "instagram":
            return self._publish_instagram(executor, content, context)
        elif platform == "linkedin":
            return self._publish_linkedin(executor, content, context)
        else:
            # Fallback for new platforms
            return self._publish_generic(executor, content, context, platform)
    
    def _publish_youtube(self, executor, content, context):
        """Execute YouTube upload via YouTubeExecutor"""
        try:
            # Prepare payload
            payload = {
                "video_path": content.get("video_path"),
                "title": content.get("title", "Untitled"),
                "description": content.get("description", content.get("text", "")),
                "job_id": context.run_id
            }
            
            # Validate required fields
            if not payload["video_path"]:
                raise ValueError("video_path is required for YouTube publishing")
            
            logger.info("Executing YouTube upload", extra={
                'run_id': context.run_id,
                'video_path': payload["video_path"]
            })
            
            # Execute (Layer 4 - this is where side effects happen)
            result = executor.execute(payload)
            
            return {
                "status": "published",
                "platform": "youtube",
                "video_id": result.get("video_id"),
                "content_title": payload["title"],
                "run_id": context.run_id
            }
            
        except Exception as e:
            logger.error(f"YouTube publishing failed: {e}", extra={'run_id': context.run_id})
            return {
                "status": "failed",
                "platform": "youtube",
                "error": str(e),
                "run_id": context.run_id
            }
    
    def _publish_instagram(self, executor, content, context):
        """Execute Instagram post via InstagramExecutor"""
        try:
            payload = {
                "media_path": content.get("media_path") or content.get("video_path"),
                "caption": content.get("caption", content.get("text", "")),
                "media_type": content.get("media_type", "REEL"),  # POST, STORY, REEL
                "job_id": context.run_id
            }
            
            if not payload["media_path"]:
                raise ValueError("media_path is required for Instagram publishing")
            
            logger.info("Executing Instagram upload", extra={
                'run_id': context.run_id,
                'media_type': payload["media_type"]
            })
            
            result = executor.execute(payload)
            
            return {
                "status": "published",
                "platform": "instagram",
                "post_id": result.get("post_id"),
                "run_id": context.run_id
            }
            
        except AttributeError:
            # Executor not implemented yet
            logger.warning("Instagram executor not implemented yet", extra={'run_id': context.run_id})
            return {
                "status": "not_implemented",
                "platform": "instagram",
                "message": "Instagram executor coming soon",
                "run_id": context.run_id
            }
        except Exception as e:
            logger.error(f"Instagram publishing failed: {e}", extra={'run_id': context.run_id})
            return {
                "status": "failed",
                "platform": "instagram",
                "error": str(e),
                "run_id": context.run_id
            }
    
    def _publish_linkedin(self, executor, content, context):
        """Execute LinkedIn post via LinkedInExecutor"""
        try:
            payload = {
                "text": content.get("text", ""),
                "media_path": content.get("video_path"),
                "title": content.get("title"),
                "visibility": content.get("visibility", "PUBLIC"),
                "job_id": context.run_id
            }
            
            logger.info("Executing LinkedIn post", extra={'run_id': context.run_id})
            
            result = executor.execute(payload)
            
            return {
                "status": "published",
                "platform": "linkedin",
                "post_id": result.get("post_id"),
                "run_id": context.run_id
            }
            
        except AttributeError:
            # Executor not implemented yet
            logger.warning("LinkedIn executor not implemented yet", extra={'run_id': context.run_id})
            return {
                "status": "not_implemented",
                "platform": "linkedin",
                "message": "LinkedIn executor coming soon",
                "run_id": context.run_id
            }
        except Exception as e:
            logger.error(f"LinkedIn publishing failed: {e}", extra={'run_id': context.run_id})
            return {
                "status": "failed",
                "platform": "linkedin",
                "error": str(e),
                "run_id": context.run_id
            }
    
    def _publish_generic(self, executor, content, context, platform):
        """Generic publishing for new platforms"""
        try:
            payload = {
                "content": content,
                "job_id": context.run_id
            }
            
            result = executor.execute(payload)
            
            return {
                "status": "published",
                "platform": platform,
                "result": result,
                "run_id": context.run_id
            }
            
        except Exception as e:
            logger.error(f"{platform} publishing failed: {e}", extra={'run_id': context.run_id})
            return {
                "status": "failed",
                "platform": platform,
                "error": str(e),
                "run_id": context.run_id
            }

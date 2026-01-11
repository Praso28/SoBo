"""
PublisherAgent - Prepares content for platform-specific execution

This agent belongs to Layer 2 (Agent) but coordinates with Layer 4 (Executor).
It DOES NOT perform side effects directly - it calls executors via factory.

Architecture: This agent decides WHAT to publish, executors handle HOW.
"""

from core.agent import Agent
from core.schemas import Content, PublishResult, ExecutionStatus, PlatformType
from executors.factory import ExecutorFactory
from logger import logger
import time


class PublisherAgent(Agent):
    def __init__(self):
        super().__init__("PublisherAgent")
        self.executor_factory = ExecutorFactory()
    
    def act(self, context) -> PublishResult:
        """
        Prepare content for publishing and delegate to executor
        
        This agent:
        1. Extracts content and platform from context
        2. Validates required fields
        3. Checks identity capability (credentials available)
        4. Prepares platform-specific payload
        5. Delegates to appropriate executor via factory
        
        Args:
            context: RunContext with Content object and platform info
        
        Returns:
            PublishResult: Typed execution result
        """
        content: Content = context.data.get("content")
        platform_str = context.data.get("platform", "youtube")
        dry_run = context.data.get("dry_run", False)
        
        if not content:
            raise ValueError("No content to publish")
        
        if not isinstance(content, Content):
            raise TypeError(f"Expected Content object, got {type(content)}")
        
        # Use platform from content object (more reliable)
        platform = content.platform
        
        logger.info(f"PublisherAgent preparing {platform.value} publication", extra={
            'run_id': context.run_id,
            'platform': platform.value,
            'content_title': content.title,
            'dry_run': dry_run
        })
        
        start_time = time.time()
        
        # Dry-run mode: simulate without creating executor
        if dry_run:
            logger.info("DRY-RUN: Simulating publish without executor", extra={
                'run_id': context.run_id,
                'platform': platform.value
            })
            return PublishResult(
                status=ExecutionStatus.SIMULATED,
                platform=platform,
                run_id=context.run_id,
                metadata={
                    "message": "Dry-run: executor not created",
                    "content_title": content.title
                }
            )
        
        # Check identity capability before creating executor
        try:
            has_identity = self.executor_factory.check_identity(platform.value)
        except Exception as e:
            logger.warning(f"Identity check failed for {platform.value}: {e}", extra={'run_id': context.run_id})
            has_identity = False
        
        if not has_identity:
            logger.error(f"No identity configured for {platform.value}", extra={'run_id': context.run_id})
            return PublishResult(
                status=ExecutionStatus.NO_IDENTITY,
                platform=platform,
                run_id=context.run_id,
                error=f"No credentials configured for {platform.value}. Run authentication first.",
                error_type="missing_credentials"
            )
        
        # Get platform-specific executor from factory
        try:
            executor = self.executor_factory.create(platform.value)
        except ValueError as e:
            logger.error(f"Unsupported platform: {e}", extra={'run_id': context.run_id})
            return PublishResult(
                status=ExecutionStatus.FAILED,
                platform=platform,
                run_id=context.run_id,
                error=str(e),
                error_type="unsupported_platform"
            )
        except Exception as e:
            logger.error(f"Failed to create executor: {e}", extra={'run_id': context.run_id})
            return PublishResult(
                status=ExecutionStatus.FAILED,
                platform=platform,
                run_id=context.run_id,
                error=f"Executor creation failed: {str(e)}",
                error_type="executor_creation_failed"
            )
        
        # Platform-specific publishing logic
        if platform == PlatformType.YOUTUBE:
            result = self._publish_youtube(executor, content, context)
        elif platform == PlatformType.INSTAGRAM:
            result = self._publish_instagram(executor, content, context)
        elif platform == PlatformType.LINKEDIN:
            result = self._publish_linkedin(executor, content, context)
        else:
            # Fallback for new platforms
            result = self._publish_generic(executor, content, context, platform)
        
        # Add execution time
        result.metadata["execution_time_seconds"] = time.time() - start_time
        
        return result
    
    def _publish_youtube(self, executor, content: Content, context) -> PublishResult:
        """Execute YouTube upload via YouTubeExecutor"""
        try:
            # Prepare payload
            payload = {
                "video_path": content.video_path,
                "title": content.title,
                "description": content.text,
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
            
            video_id = result.get("video_id")
            post_url = f"https://youtube.com/shorts/{video_id}" if video_id else None
            
            return PublishResult(
                status=ExecutionStatus.SUCCESS,
                platform=PlatformType.YOUTUBE,
                run_id=context.run_id,
                post_id=video_id,
                post_url=post_url,
                metadata={
                    "content_title": content.title,
                    "executor_result": result
                }
            )
            
        except Exception as e:
            logger.error(f"YouTube publishing failed: {e}", extra={'run_id': context.run_id})
            return PublishResult(
                status=ExecutionStatus.FAILED,
                platform=PlatformType.YOUTUBE,
                run_id=context.run_id,
                error=str(e),
                error_type=type(e).__name__
            )
    
    def _publish_instagram(self, executor, content: Content, context) -> PublishResult:
        """Execute Instagram post via InstagramExecutor"""
        try:
            payload = {
                "media_path": content.video_path or content.image_path,
                "caption": content.text,
                "media_type": "REEL",  # POST, STORY, REEL
                "job_id": context.run_id
            }
            
            if not payload["media_path"]:
                raise ValueError("media_path is required for Instagram publishing")
            
            logger.info("Executing Instagram upload", extra={
                'run_id': context.run_id,
                'media_type': payload["media_type"]
            })
            
            result = executor.execute(payload)
            
            return PublishResult(
                status=ExecutionStatus.SUCCESS,
                platform=PlatformType.INSTAGRAM,
                run_id=context.run_id,
                post_id=result.get("post_id"),
                metadata={"executor_result": result}
            )
            
        except AttributeError:
            # Executor not implemented yet
            logger.warning("Instagram executor not implemented yet", extra={'run_id': context.run_id})
            return PublishResult(
                status=ExecutionStatus.FAILED,
                platform=PlatformType.INSTAGRAM,
                run_id=context.run_id,
                error="Instagram executor not implemented yet",
                error_type="not_implemented"
            )
        except Exception as e:
            logger.error(f"Instagram publishing failed: {e}", extra={'run_id': context.run_id})
            return PublishResult(
                status=ExecutionStatus.FAILED,
                platform=PlatformType.INSTAGRAM,
                run_id=context.run_id,
                error=str(e),
                error_type=type(e).__name__
            )
    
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

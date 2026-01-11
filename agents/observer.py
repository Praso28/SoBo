from core.agent import Agent
from core.schemas import Observation, PublishResult, ExecutionStatus, PlatformType
from logger import logger
from datetime import datetime


class ObserverAgent(Agent):
    """
    Observer Agent - Collects execution feedback and metrics
    
    STRATEGIC HOOK: This is a forward-compatible extension point.
    Currently provides basic success tracking, designed for future:
    - Performance analytics
    - A/B test result collection
    - Engagement metrics
    - Learning feedback loops
    
    This is NOT a placeholder - it's a minimal viable observer.
    """
    def __init__(self):
        super().__init__("ObserverAgent")

    def act(self, context) -> Observation:
        """
        Observe and record execution outcome
        
        Args:
            context: RunContext with PublishResult
        
        Returns:
            Observation: Typed observation object
        """
        publish_result: PublishResult = context.data.get("publish_result")
        platform_str = context.data.get("platform", "youtube")
        
        try:
            platform = PlatformType(platform_str)
        except ValueError:
            platform = PlatformType.YOUTUBE
        
        # Extract status and metrics
        if publish_result:
            status = publish_result.status
            execution_time = publish_result.metadata.get("execution_time_seconds", 0.0)
        else:
            status = ExecutionStatus.FAILED
            execution_time = 0.0
        
        observation = Observation(
            run_id=context.run_id,
            platform=platform,
            timestamp=datetime.now(),
            publish_status=status,
            total_time_seconds=execution_time,
            metadata={
                "success": publish_result.is_success() if publish_result else False,
                # FUTURE HOOKS (strategic, not placeholders):
                # "engagement": {...}  # Will track likes, views, shares
                # "performance": {...}  # Will track processing time, costs
                # "learnings": {...}    # Will feed back to planner
            }
        )
        
        logger.info(f"ObserverAgent recorded execution", extra={
            'run_id': context.run_id,
            'success': observation.metadata["success"],
            'platform': platform.value
        })
        
        return observation


from core.agent import Agent
from logger import logger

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

    def act(self, context):
        """
        Observe and record execution outcome
        
        Args:
            context: RunContext with publish_result
        
        Returns:
            dict: Observation with success status and metadata
        """
        result = context.data.get("publish_result")
        platform = context.data.get("platform", "unknown")
        
        # Basic observation - success status
        success = result is not None and result.get("status") in ["published", "simulated"]
        
        observation = {
            "success": success,
            "platform": platform,
            "status": result.get("status") if result else "unknown",
            "run_id": context.run_id,
            # FUTURE HOOKS (strategic, not placeholders):
            # "engagement": {...}  # Will track likes, views, shares
            # "performance": {...}  # Will track processing time, costs
            # "learnings": {...}    # Will feed back to planner
        }
        
        logger.info(f"ObserverAgent recorded execution", extra={
            'run_id': context.run_id,
            'success': success,
            'platform': platform
        })

        return observation

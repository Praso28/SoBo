from core.agent import Agent
from core.schemas import Plan, ContentType, PlatformType


class PlannerAgent(Agent):
    def __init__(self):
        super().__init__("PlannerAgent")

    def act(self, context) -> Plan:
        """
        Decide whether to post and what type of content
        
        Returns:
            Plan: Typed decision object
        """
        history = context.data.get("posting_history", [])
        daily_limit = context.data.get("daily_limit", 2)
        platform = context.data.get("platform", "youtube")
        
        should_post = len(history) < daily_limit
        reason = "Daily limit reached" if not should_post else None
        
        return Plan(
            should_post=should_post,
            content_type=ContentType.QUOTE_VIDEO,
            platform=PlatformType(platform),
            reason=reason,
            constraints={
                "daily_limit": daily_limit,
                "posted_today": len(history)
            }
        )

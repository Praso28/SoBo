from core.agent import Agent

class PlannerAgent(Agent):
    def __init__(self):
        super().__init__("PlannerAgent")

    def act(self, context):
        history = context.data.get("posting_history", [])
        daily_limit = context.data.get("daily_limit", 2)

        decision = {
            "should_post": len(history) < daily_limit,
            "content_type": "quote_video",
            "reason": None
        }

        if not decision["should_post"]:
            decision["reason"] = "Daily limit reached"

        return decision

# agents/pipeline.py
"""
Legacy pipeline implementation using class-based agents

DEPRECATED: This file is maintained for backward compatibility.
New code should use core.orchestrator.Orchestrator instead.
"""

from agents.planner import PlannerAgent
from agents.creator import CreatorAgent
from agents.publisher import PublisherAgent
from agents.observer import ObserverAgent
from core.approval import require_approval
from core.context import RunContext


def run_agent(command):
    """
    Entry point for the agentic system
    
    Architecture: Command → Agent → Approval → Executor
    
    Args:
        command: Command object with intent, constraints, and context
    
    Returns:
        dict: Pipeline result with plan, content, publish status, and observation
    """
    # Create run context
    context = RunContext(
        run_id=command.run_id if hasattr(command, 'run_id') else RunContext.generate_run_id(),
        data={}
    )
    
    # Initialize agents
    planner = PlannerAgent()
    creator = CreatorAgent()
    publisher = PublisherAgent()
    observer = ObserverAgent()
    
    # 1. PLAN - Determine if/what to post
    context.data.update({
        "posting_history": command.context.get("posting_history", []),
        "daily_limit": command.constraints.get("daily_limit", 2)
    })
    
    plan = planner.act(context)
    
    if not plan["should_post"]:
        return {
            "status": "aborted",
            "reason": plan.get("reason", "Planner decided not to post"),
            "run_id": context.run_id
        }
    
    # 2. CREATE - Generate content
    context.data.update({
        "style": command.context.get("style", "minimal"),
        "quote": command.context.get("quote"),
        "plan": plan
    })
    
    content = creator.act(context)
    
    # 3. APPROVAL - Human-in-the-loop governance (Layer 3)
    if command.constraints.get("approval_required", True):
        approved = require_approval(
            content=content,
            content_type='content',
            run_id=context.run_id,
            mode='interactive'
        )
        
        if not approved:
            return {
                "status": "rejected",
                "content_preview": content,
                "run_id": context.run_id
            }
    
    # 4. PUBLISH - Prepare for execution (agent layer, not executor)
    context.data.update({
        "content": content,
        "platform": command.context.get("platform", "youtube")
    })
    
    publish_result = publisher.act(context)
    
    # Second approval gate for publish metadata
    if command.constraints.get("approval_required", True):
        approved = require_approval(
            content=publish_result,
            content_type='publish',
            run_id=context.run_id,
            mode='interactive'
        )
        
        if not approved:
            return {
                "status": "rejected",
                "content": content,
                "publish_preview": publish_result,
                "run_id": context.run_id
            }
    
    # 5. OBSERVE - Collect feedback for learning
    observation = observer.act(context)
    
    return {
        "status": "approved",
        "plan": plan,
        "content": content,
        "publish": publish_result,
        "observation": observation,
        "run_id": context.run_id
    }

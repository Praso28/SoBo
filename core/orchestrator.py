"""
Orchestrator - Coordinates multi-agent workflow with approval gates

This is the modern replacement for agents/pipeline.py
Uses class-based agents and integrates approval layer properly.

Architecture: Command → Agent (Plan/Create) → Approval → Agent (Publish) → Executor
"""

from core.context import RunContext
from core.approval import require_approval
from agents.planner import PlannerAgent
from agents.creator import CreatorAgent
from agents.renderer import RendererAgent
from agents.publisher import PublisherAgent
from agents.observer import ObserverAgent
from logger import logger


class Orchestrator:
    """
    Orchestrates the full agent pipeline with human-in-the-loop approval
    
    Workflow:
    1. PlannerAgent - Decides if/what to post
    2. CreatorAgent - Generates content
    3. Approval Gate - Human review (if enabled)
    4. RendererAgent - Renders video from script (if needed)
    5. PublisherAgent - Executes via platform executor
    6. ObserverAgent - Collects feedback
    """
    
    def __init__(self):
        self.planner = PlannerAgent()
        self.creator = CreatorAgent()
        self.renderer = RendererAgent()
        self.publisher = PublisherAgent()
        self.observer = ObserverAgent()
    
    def run(self, initial_data: dict, approval_required: bool = True, dry_run: bool = False) -> dict:
        """
        Execute full agent pipeline
        
        Args:
            initial_data: Initial context data (quote, platform, etc.)
            approval_required: Whether to gate execution on approval
            dry_run: If True, simulate without side effects (stops before executor)
        
        Returns:
            dict: Pipeline result with plan, content, publish, observation
        """
        # Create run context
        ctx = RunContext()
        ctx.data.update(initial_data)
        ctx.data['dry_run'] = dry_run
        
        logger.info("Orchestrator starting", extra={'run_id': ctx.run_id})
        
        # 1. PLAN STAGE
        logger.info("Stage 1: Planning", extra={'run_id': ctx.run_id})
        plan = self.planner.act(ctx)
        
        if not plan["should_post"]:
            logger.info("Planner decided not to post", extra={
                'run_id': ctx.run_id,
                'reason': plan.get('reason')
            })
            return {
                "status": "aborted",
                "reason": plan["reason"],
                "run_id": ctx.run_id
            }
        
        # Approval gate for plan (if enabled)
        if approval_required:
            approved = require_approval(
                content=plan,
                content_type='plan',
                run_id=ctx.run_id,
                mode='interactive'
            )
            
            if not approved:
                return {
                    "status": "rejected",
                    "stage": "plan",
                    "plan": plan,
                    "run_id": ctx.run_id
                }
        
        # 2. CREATE STAGE
        logger.info("Stage 2: Creating content", extra={'run_id': ctx.run_id})
        ctx.data["plan"] = plan
        content = self.creator.act(ctx)
        ctx.data["content"] = content
        
        # Approval gate for content (if enabled)
        if approval_required:
            approved = require_approval(
                content=content,
                content_type='content',
                run_id=ctx.run_id,
                mode='interactive'
            )
            
            if not approved:
                return {
                    "status": "rejected",
                    "stage": "content",
                    "plan": plan,
                    "content": content,
                    "run_id": ctx.run_id
                }
        
        # 3. RENDER STAGE (only if video rendering needed)
        platform = ctx.data.get('platform', 'youtube')
        requires_video = platform in ['youtube', 'instagram']  # LinkedIn supports text-only
        
        if requires_video and not dry_run:
            logger.info("Stage 3: Rendering video", extra={'run_id': ctx.run_id})
            try:
                render_result = self.renderer.act(ctx)
                # Inject video_path into content for publisher
                content["video_path"] = render_result["video_path"]
                content["duration"] = render_result.get("duration", 15)
                ctx.data["content"] = content
                ctx.data["render_result"] = render_result
                
                logger.info("Video rendering complete", extra={
                    'run_id': ctx.run_id,
                    'video_path': render_result["video_path"]
                })
            except Exception as e:
                logger.error(f"Video rendering failed: {e}", extra={'run_id': ctx.run_id})
                return {
                    "status": "failed",
                    "stage": "render",
                    "error": f"Video rendering failed: {str(e)}",
                    "plan": plan,
                    "content": content,
                    "run_id": ctx.run_id
                }
        elif dry_run:
            logger.info("Stage 3: Skipping video rendering (dry-run)", extra={'run_id': ctx.run_id})
            content["video_path"] = None  # Explicit None for dry-run
        else:
            logger.info("Stage 3: Skipping video rendering (text-only platform)", extra={'run_id': ctx.run_id})
        
        # 4. PUBLISH STAGE (Agent coordinates with Executor)
        logger.info("Stage 4: Publishing", extra={'run_id': ctx.run_id})
        
        # In dry-run mode, simulate publish without side effects
        if dry_run:
            logger.info("DRY-RUN: Skipping actual publish execution", extra={'run_id': ctx.run_id})
            publish_result = {
                "status": "simulated",
                "platform": ctx.data.get('platform', 'unknown'),
                "message": "Dry-run mode: no actual publish performed",
                "content_title": content.get('title', 'N/A'),
                "run_id": ctx.run_id
            }
        else:
            publish_result = self.publisher.act(ctx)
        
        ctx.data["publish_result"] = publish_result
        
        # 5. OBSERVE STAGE
        logger.info("Stage 5: Observing", extra={'run_id': ctx.run_id})
        observation = self.observer.act(ctx)
        
        logger.info("Orchestrator completed", extra={
            'run_id': ctx.run_id,
            'status': publish_result.get('status')
        })
        
        # Build result with optional render stage
        result = {
            "status": "completed",
            "plan": plan,
            "content": content,
            "publish": publish_result,
            "observation": observation,
            "run_id": ctx.run_id
        }
        
        # Include render result if video was generated
        if "render_result" in ctx.data:
            result["render"] = ctx.data["render_result"]
        
        return result

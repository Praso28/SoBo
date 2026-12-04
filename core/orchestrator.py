"""
Orchestrator - Coordinates multi-agent workflow with approval gates

Uses class-based agents and integrates the approval layer.

Architecture: Command → Agent (Plan/Create) → Approval → Agent (Publish) → Executor
"""

from core.context import RunContext
from core.approval import require_approval
from core.schemas import Plan, Content, RenderResult, PublishResult, PipelineResult, ExecutionStatus, AutonomyLevel
from agents.planner import PlannerAgent
from agents.creator import CreatorAgent
from agents.renderer import RendererAgent
from agents.publisher import PublisherAgent
from agents.observer import ObserverAgent
from logger import logger
from typing import Optional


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
    
    def run(self, initial_data: dict, approval_required: bool = True, dry_run: bool = False,
            run_id: Optional[str] = None) -> PipelineResult:
        """
        Execute full agent pipeline
        
        Args:
            initial_data: Initial context data (quote, platform, etc.)
            approval_required: Whether to gate execution on approval
            dry_run: If True, simulate without side effects (stops before executor)
            run_id: Optional caller-supplied run ID (auto-generated if omitted)
        
        Returns:
            PipelineResult: Typed pipeline result with full audit trail
        """
        # Create run context
        ctx = RunContext(run_id=run_id) if run_id else RunContext()
        ctx.data.update(initial_data)
        ctx.data['dry_run'] = dry_run
        
        autonomy_level = AutonomyLevel.DRY_RUN if dry_run else AutonomyLevel.MANUAL_ALL
        
        logger.info("Orchestrator starting", extra={'run_id': ctx.run_id})
        
        # Initialize result object
        result = PipelineResult(
            run_id=ctx.run_id,
            status=ExecutionStatus.ABORTED,
            dry_run=dry_run,
            autonomy_level=autonomy_level
        )
        
        # 1. PLAN STAGE
        logger.info("Stage 1: Planning", extra={'run_id': ctx.run_id})
        try:
            plan: Plan = self.planner.act(ctx)
            result.plan = plan
        except Exception as e:
            logger.error(f"Planning stage failed: {e}", extra={'run_id': ctx.run_id})
            result.status = ExecutionStatus.FAILED
            result.failed_stage = "plan"
            result.error = str(e)
            return result
        
        if not plan.should_post:
            logger.info("Planner decided not to post", extra={
                'run_id': ctx.run_id,
                'reason': plan.reason
            })
            result.status = ExecutionStatus.ABORTED
            return result
        
        # Approval gate for plan (if enabled)
        if approval_required:
            # Convert to dict for approval UI (temporary until we update approval module)
            plan_dict = {
                "should_post": plan.should_post,
                "content_type": plan.content_type.value,
                "platform": plan.platform.value,
                "reason": plan.reason
            }
            
            approved = require_approval(
                content=plan_dict,
                content_type='plan',
                run_id=ctx.run_id,
                mode='interactive'
            )
            
            if not approved:
                result.status = ExecutionStatus.REJECTED
                result.failed_stage = "plan"
                return result
        
        # 2. CREATE STAGE
        logger.info("Stage 2: Creating content", extra={'run_id': ctx.run_id})
        ctx.data["plan"] = plan
        
        try:
            content: Content = self.creator.act(ctx)
            result.content = content
            ctx.data["content"] = content
        except Exception as e:
            logger.error(f"Creation stage failed: {e}", extra={'run_id': ctx.run_id})
            result.status = ExecutionStatus.FAILED
            result.failed_stage = "create"
            result.error = str(e)
            return result
        
        # Approval gate for content (if enabled)
        if approval_required:
            # Convert to dict for approval UI
            content_dict = {
                "title": content.title,
                "text": content.text,
                "platform": content.platform.value,
                "visual_style": content.visual_style.value
            }
            
            approved = require_approval(
                content=content_dict,
                content_type='content',
                run_id=ctx.run_id,
                mode='interactive'
            )
            
            if not approved:
                result.status = ExecutionStatus.REJECTED
                result.failed_stage = "content"
                return result
        
        # 3. RENDER STAGE (only if video rendering needed)
        requires_video = content.requires_video()
        
        if requires_video and not dry_run:
            logger.info("Stage 3: Rendering video", extra={'run_id': ctx.run_id})
            try:
                render_result: RenderResult = self.renderer.act(ctx)
                result.render_result = render_result
                
                # Inject video_path into content for publisher
                content.video_path = render_result.video_path
                content.duration = render_result.duration
                ctx.data["content"] = content
                ctx.data["render_result"] = render_result
                
                logger.info("Video rendering complete", extra={
                    'run_id': ctx.run_id,
                    'video_path': render_result.video_path
                })
            except Exception as e:
                logger.error(f"Video rendering failed: {e}", extra={'run_id': ctx.run_id})
                result.status = ExecutionStatus.FAILED
                result.failed_stage = "render"
                result.error = f"Video rendering failed: {str(e)}"
                return result
        elif dry_run:
            logger.info("Stage 3: Skipping video rendering (dry-run)", extra={'run_id': ctx.run_id})
            content.video_path = None  # Explicit None for dry-run
        else:
            logger.info("Stage 3: Skipping video rendering (text-only platform)", extra={'run_id': ctx.run_id})
        
        # 4. PUBLISH STAGE (Agent coordinates with Executor)
        logger.info("Stage 4: Publishing", extra={'run_id': ctx.run_id})
        
        try:
            publish_result: PublishResult = self.publisher.act(ctx)
            result.publish_result = publish_result
            ctx.data["publish_result"] = publish_result
            
            # Set overall status based on publish result
            result.status = publish_result.status
            
        except Exception as e:
            logger.error(f"Publishing stage failed: {e}", extra={'run_id': ctx.run_id})
            result.status = ExecutionStatus.FAILED
            result.failed_stage = "publish"
            result.error = str(e)
            return result
        
        # 5. OBSERVE STAGE
        logger.info("Stage 5: Observing", extra={'run_id': ctx.run_id})
        try:
            observation = self.observer.act(ctx)
            result.observation = observation
        except Exception as e:
            logger.warning(f"Observation stage failed (non-critical): {e}", extra={'run_id': ctx.run_id})
            # Observation failure is not critical, continue
        
        logger.info("Orchestrator completed", extra={
            'run_id': ctx.run_id,
            'status': result.status.value
        })
        
        return result

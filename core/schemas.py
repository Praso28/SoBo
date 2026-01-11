"""
Core Data Contracts - Type-safe schemas for agent communication

This module defines strict contracts between agents to prevent runtime errors
and enforce architectural boundaries.

Architecture Layer: 0 (Foundation)
Used by: All agents, orchestrator, executors

Design Principles:
- Immutable where possible (frozen dataclasses)
- Explicit nullability (Optional types)
- No silent failures (required fields raise errors)
- Platform-agnostic base classes with platform-specific subclasses
"""

from dataclasses import dataclass, field
from typing import Optional, Literal, Dict, List, Any
from datetime import datetime
from enum import Enum


# ============================================================================
# ENUMS - Constrained value types
# ============================================================================

class PlatformType(str, Enum):
    """Supported publishing platforms"""
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    LINKEDIN = "linkedin"
    TWITTER = "twitter"


class ContentType(str, Enum):
    """Types of content that can be created"""
    QUOTE_VIDEO = "quote_video"
    ARTICLE = "article"
    IMAGE_POST = "image_post"
    TEXT_POST = "text_post"


class ExecutionStatus(str, Enum):
    """Possible execution outcomes"""
    SUCCESS = "success"
    FAILED = "failed"
    NO_IDENTITY = "no_identity"
    SIMULATED = "simulated"
    REJECTED = "rejected"
    ABORTED = "aborted"


class VisualStyle(str, Enum):
    """Visual rendering styles"""
    MINIMAL = "minimal"
    BOLD = "bold"
    ELEGANT = "elegant"
    DYNAMIC = "dynamic"


class AutonomyLevel(int, Enum):
    """
    Autonomy levels for approval gates
    
    0: Dry-run only (no execution)
    1: Manual approve every step
    2: Auto-approve low-risk content
    3: Scheduled posting
    4: Self-triggered (based on time/trends)
    """
    DRY_RUN = 0
    MANUAL_ALL = 1
    AUTO_LOW_RISK = 2
    SCHEDULED = 3
    AUTONOMOUS = 4


# ============================================================================
# PLANNING SCHEMAS
# ============================================================================

@dataclass(frozen=True)
class Plan:
    """
    Output from PlannerAgent - decision about whether/what to post
    
    This is the first agent output in the pipeline.
    Immutable to prevent accidental modification downstream.
    """
    should_post: bool
    content_type: ContentType
    platform: PlatformType
    reason: Optional[str] = None
    constraints: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validation logic"""
        if not self.should_post and not self.reason:
            raise ValueError("Plan with should_post=False must provide reason")


# ============================================================================
# CONTENT CREATION SCHEMAS
# ============================================================================

@dataclass
class Content:
    """
    Output from CreatorAgent - generated content ready for rendering
    
    Mutable because rendering may inject video_path, duration, etc.
    Platform-agnostic - executors handle platform-specific formatting.
    """
    title: str
    text: str  # Main content (quote, article body, caption)
    platform: PlatformType
    content_type: ContentType
    
    # Optional fields populated by downstream agents
    video_path: Optional[str] = None
    image_path: Optional[str] = None
    duration: Optional[float] = None  # seconds
    
    # Metadata
    quote: Optional[str] = None  # Original quote if applicable
    author: Optional[str] = None
    visual_style: VisualStyle = VisualStyle.MINIMAL
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validation"""
        if not self.title:
            raise ValueError("Content must have title")
        if not self.text:
            raise ValueError("Content must have text")
    
    def requires_video(self) -> bool:
        """Check if this content requires video rendering"""
        return self.platform in [PlatformType.YOUTUBE, PlatformType.INSTAGRAM]
    
    def requires_image(self) -> bool:
        """Check if this content requires image rendering"""
        return self.content_type in [ContentType.IMAGE_POST, ContentType.QUOTE_VIDEO]


# ============================================================================
# RENDERING SCHEMAS
# ============================================================================

@dataclass
class RenderSpec:
    """
    Input specification for RendererAgent
    
    Decouples content from rendering parameters.
    Allows same content to be rendered multiple ways.
    """
    content: Content
    output_dir: str = "output_videos"
    
    # Visual parameters
    resolution: tuple[int, int] = (1080, 1920)  # width x height (vertical video)
    target_duration: float = 15.0  # seconds
    background_video: Optional[str] = None  # Auto-select if None
    
    # Asset paths
    font_path: str = "font.ttf"
    audio_path: Optional[str] = "audio.mp3"
    
    # Style overrides
    text_color: str = "white"
    text_position: Literal["center", "top", "bottom"] = "center"
    
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RenderResult:
    """
    Output from RendererAgent - completed video artifact
    
    Immutable because rendered files should not change.
    """
    video_path: str
    duration: float  # actual duration in seconds
    resolution: tuple[int, int]
    file_size_mb: float
    
    # Quality metrics
    has_audio: bool = True
    average_brightness: Optional[float] = None
    
    # Metadata
    render_time_seconds: float = 0.0
    background_video_used: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validation"""
        if not self.video_path:
            raise ValueError("RenderResult must have video_path")
        if self.duration <= 0:
            raise ValueError("RenderResult duration must be positive")


# ============================================================================
# PUBLISHING SCHEMAS
# ============================================================================

@dataclass
class PublishPayload:
    """
    Platform-agnostic publish request
    
    Base class - executors may extend with platform-specific fields.
    """
    content: Content
    platform: PlatformType
    run_id: str
    
    # Identity
    use_identity: bool = True  # False for testing without credentials
    
    # Metadata
    scheduled_time: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PublishResult:
    """
    Output from PublisherAgent + Executor - execution outcome
    
    Immutable to prevent tampering with published state.
    """
    status: ExecutionStatus
    platform: PlatformType
    run_id: str
    
    # Success fields (populated if status=SUCCESS)
    post_id: Optional[str] = None  # Platform-specific ID (video_id, post_id, etc.)
    post_url: Optional[str] = None
    
    # Error fields (populated if status=FAILED)
    error: Optional[str] = None
    error_type: Optional[str] = None
    
    # Metadata
    execution_time_seconds: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def is_success(self) -> bool:
        """Check if publish succeeded"""
        return self.status == ExecutionStatus.SUCCESS
    
    def is_failure(self) -> bool:
        """Check if publish failed (not simulated or rejected)"""
        return self.status == ExecutionStatus.FAILED


# ============================================================================
# APPROVAL SCHEMAS
# ============================================================================

@dataclass(frozen=True)
class ApprovalDecision:
    """
    Human-in-the-loop approval decision
    
    Returned from approval gates to indicate human review outcome.
    Immutable to prevent tampering with approval state.
    """
    approved: bool
    reviewer: str  # 'CLI_USER', 'API_USER', 'AUTO', etc.
    timestamp: datetime
    notes: Optional[str] = None
    approval_id: Optional[int] = None  # Database record ID if persisted


# ============================================================================
# OBSERVATION SCHEMAS
# ============================================================================

@dataclass(frozen=True)
class Observation:
    """
    Output from ObserverAgent - feedback and metrics
    
    Collected after publish to inform future planning.
    """
    run_id: str
    platform: PlatformType
    timestamp: datetime
    
    # Execution metrics
    publish_status: ExecutionStatus
    total_time_seconds: float
    
    # Content metrics (future: fetch from platform APIs)
    views: Optional[int] = None
    likes: Optional[int] = None
    comments: Optional[int] = None
    shares: Optional[int] = None
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# PIPELINE SCHEMAS
# ============================================================================

@dataclass
class PipelineResult:
    """
    Complete pipeline execution result
    
    Returned by Orchestrator to provide full audit trail.
    """
    run_id: str
    status: ExecutionStatus
    timestamp: datetime = field(default_factory=datetime.now)
    
    # Stage results (None if stage not reached)
    plan: Optional[Plan] = None
    content: Optional[Content] = None
    render_result: Optional[RenderResult] = None
    publish_result: Optional[PublishResult] = None
    observation: Optional[Observation] = None
    
    # Error tracking
    failed_stage: Optional[str] = None
    error: Optional[str] = None
    
    # Metadata
    dry_run: bool = False
    autonomy_level: AutonomyLevel = AutonomyLevel.MANUAL_ALL
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        """Convert to dict for JSON serialization"""
        return {
            "run_id": self.run_id,
            "status": self.status.value,
            "timestamp": self.timestamp.isoformat(),
            "plan": self.plan.__dict__ if self.plan else None,
            "content": self.content.__dict__ if self.content else None,
            "render_result": self.render_result.__dict__ if self.render_result else None,
            "publish_result": self.publish_result.__dict__ if self.publish_result else None,
            "observation": self.observation.__dict__ if self.observation else None,
            "failed_stage": self.failed_stage,
            "error": self.error,
            "dry_run": self.dry_run,
            "autonomy_level": self.autonomy_level.value,
            "metadata": self.metadata
        }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def validate_schema(obj: Any, expected_type: type) -> None:
    """
    Runtime type validation for schema objects
    
    Raises TypeError if obj is not instance of expected_type
    """
    if not isinstance(obj, expected_type):
        raise TypeError(f"Expected {expected_type.__name__}, got {type(obj).__name__}")

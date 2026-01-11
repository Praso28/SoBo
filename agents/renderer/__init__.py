"""
RendererAgent - Modular Video Rendering Pipeline

Phase 2 Refactor: Split monolithic renderer into testable components.

Architecture:
- BackgroundSelector: Chooses background video
- VideoCompositor: Creates overlays and composites layers
- VideoEncoder: Abstracts encoding backend
- VideoValidator: Quality checks before publish

Interface: Unchanged - still returns RenderResult
Internal: Clean, testable, swappable components
"""

from core.agent import Agent
from core.schemas import Content, RenderResult
from logger import logger
from pathlib import Path
import time

# Import renderer modules
from agents.renderer.selector import BackgroundSelector
from agents.renderer.compositor import VideoCompositor
from agents.renderer.encoder import VideoEncoder
from agents.renderer.validator import VideoValidator


class RendererAgent(Agent):
    """
    Video renderer agent - orchestrates modular rendering pipeline
    
    Pipeline:
    1. Select background video (BackgroundSelector)
    2. Calculate brightness (VideoCompositor)
    3. Create quote overlay (VideoCompositor)
    4. Composite layers (VideoCompositor)
    5. Validate quality (VideoValidator)
    6. Return RenderResult
    
    Inputs (from context):
    - content: Content object with quote, platform, style
    - run_id: unique identifier
    
    Outputs:
    - RenderResult: Typed result with video_path, metrics
    """
    
    def __init__(self, 
                 bg_videos_dir: str = "bg_videos",
                 output_dir: str = "output_videos",
                 audio_path: str = "audio.mp3",
                 font_path: str = "font.ttf"):
        """
        Initialize renderer with modular components
        
        Args:
            bg_videos_dir: Directory with background video files
            output_dir: Directory for rendered video outputs
            audio_path: Path to background audio file
            font_path: Path to TrueType font file
        """
        super().__init__("RendererAgent")
        
        # Asset paths
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize modular components
        self.selector = BackgroundSelector(Path(bg_videos_dir))
        self.compositor = VideoCompositor(
            font_path=Path(font_path),
            audio_path=Path(audio_path)
        )
        self.encoder = VideoEncoder(backend="moviepy")
        self.validator = VideoValidator()
        
        logger.info("RendererAgent initialized with modular architecture", extra={
            'bg_videos_dir': bg_videos_dir,
            'output_dir': output_dir,
            'encoding_backend': self.encoder.backend
        })
    
    def act(self, context) -> RenderResult:
        """
        Render video from content using modular pipeline
        
        Args:
            context: RunContext with Content object
        
        Returns:
            RenderResult: Typed render result with video_path and metrics
        
        Raises:
            TypeError: If content is not a Content object
            ValueError: If content is missing required fields
            RuntimeError: If rendering or validation fails
        """
        content: Content = context.data.get("content")
        run_id = context.run_id
        
        if not content:
            raise ValueError("No content to render")
        
        if not isinstance(content, Content):
            raise TypeError(f"Expected Content object, got {type(content)}")
        
        quote = content.quote or content.text
        author = content.author or "Unknown"
        
        logger.info("RendererAgent starting modular video generation", extra={
            'run_id': run_id,
            'platform': content.platform.value,
            'style': content.visual_style.value
        })
        
        start_time = time.time()
        
        try:
            # Step 1: Select background video
            bg_video_path = self.selector.select(
                style=content.visual_style.value,
                run_id=run_id
            )
            
            # Step 2: Calculate brightness for text contrast
            brightness = self.compositor.calculate_brightness(bg_video_path)
            
            # Step 3: Create quote overlay
            overlay_path = self.output_dir / f"quote_{run_id}.png"
            self.compositor.create_quote_overlay(
                quote=quote,
                author=author,
                brightness=brightness,
                output_path=overlay_path,
                resolution=(1080, 1920)
            )
            
            # Step 4: Composite final video
            output_video_path = self.output_dir / f"{run_id}.mp4"
            self.compositor.compose(
                bg_video_path=bg_video_path,
                overlay_path=overlay_path,
                output_path=output_video_path,
                brightness=brightness,
                duration=15.0,
                resolution=(1080, 1920)
            )
            
            # Step 5: Validate quality
            validation = self.validator.validate(
                video_path=output_video_path,
                expected_duration=15.0,
                expected_resolution=(1080, 1920)
            )
            
            if not validation.passed:
                error_msg = f"Video validation failed: {validation.errors}"
                logger.error(error_msg, extra={'run_id': run_id})
                raise RuntimeError(error_msg)
            
            if validation.warnings:
                logger.warning(f"Video validation warnings: {validation.warnings}", 
                             extra={'run_id': run_id})
            
            # Get file size
            file_size_mb = output_video_path.stat().st_size / (1024 * 1024)
            render_time = time.time() - start_time
            
            logger.info("Modular video rendering complete", extra={
                'run_id': run_id,
                'output_path': str(output_video_path),
                'render_time': f"{render_time:.2f}s",
                'file_size_mb': f"{file_size_mb:.2f}MB"
            })
            
            # Return typed result (interface unchanged)
            return RenderResult(
                video_path=str(output_video_path),
                duration=validation.metrics.get('duration', 15.0),
                resolution=validation.metrics.get('resolution', (1080, 1920)),
                file_size_mb=file_size_mb,
                has_audio=validation.metrics.get('has_audio', True),
                average_brightness=brightness,
                render_time_seconds=render_time,
                background_video_used=str(bg_video_path),
                metadata={
                    "rendering_engine": "modular_pipeline",
                    "encoding_backend": self.encoder.backend,
                    "validation": validation.metrics,
                    "run_id": run_id
                }
            )
            
        except Exception as e:
            logger.error(f"Modular video rendering failed: {e}", 
                        extra={'run_id': run_id}, 
                        exc_info=True)
            raise

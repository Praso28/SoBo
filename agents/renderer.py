"""
RendererAgent - Video Rendering from Script to MP4

This agent bridges the gap between content generation and publishing.
Takes text/script from CreatorAgent and produces video_path for PublisherAgent.

Architecture Position: Layer 2 (Agent) - between Creator and Publisher
Core Function: Text → Video rendering using MoviePy pipeline

Extracted from: legacy/script.py
"""

from core.agent import Agent
from core.schemas import Content, RenderResult, RenderSpec
from logger import logger
from moviepy import VideoFileClip, ImageClip, CompositeVideoClip, AudioFileClip
from PIL import Image, ImageDraw, ImageFont, ImageStat
from textwrap import wrap
import os
import warnings
from pathlib import Path
from typing import Optional
import time


class RendererAgent(Agent):
    """
    Video renderer agent - transforms script into short-form video
    
    Pipeline:
    1. Select background video
    2. Calculate brightness for text contrast
    3. Generate quote image overlay
    4. Composite video + overlay + audio
    5. Export to MP4
    
    Inputs (from context):
    - content: {quote, script, platform, style}
    - run_id: unique identifier
    
    Outputs:
    - {video_path, duration, resolution, metadata}
    """
    
    def __init__(self, 
                 bg_videos_dir: str = "bg_videos",
                 output_dir: str = "output_videos",
                 audio_path: str = "audio.mp3",
                 font_path: str = "font.ttf"):
        """
        Initialize renderer with asset paths
        
        Args:
            bg_videos_dir: Directory with background video files
            output_dir: Directory for rendered video outputs
            audio_path: Path to constant audio file
            font_path: Path to TrueType font file
        """
        super().__init__("RendererAgent")
        
        # Asset paths
        self.bg_videos_dir = Path(bg_videos_dir)
        self.output_dir = Path(output_dir)
        self.audio_path = Path(audio_path)
        self.font_path = Path(font_path)
        
        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Validate critical assets
        if not self.font_path.exists():
            logger.warning(f"Font file not found: {self.font_path}")
        if not self.audio_path.exists():
            logger.warning(f"Audio file not found: {self.audio_path}")
    
    def act(self, context) -> RenderResult:
        """
        Render video from content
        
        Args:
            context: RunContext with Content object
        
        Returns:
            RenderResult: Typed render result with video_path
        """
        content: Content = context.data.get("content")
        run_id = context.run_id
        
        if not content:
            raise ValueError("No content to render")
        
        if not isinstance(content, Content):
            raise TypeError(f"Expected Content object, got {type(content)}")
        
        quote_dict = {
            "text": content.quote or content.text,
            "author": content.author or "Unknown"
        }
        
        logger.info("RendererAgent starting video generation", extra={
            'run_id': run_id,
            'platform': content.platform.value,
            'style': content.visual_style.value
        })
        
        start_time = time.time()
        
        try:
            # Select background video
            bg_video_path = self._select_background_video(content.visual_style.value, run_id)
            
            # Calculate brightness for text contrast
            brightness = self._calculate_brightness(bg_video_path, run_id)
            
            # Generate quote image overlay
            quote_image_path = self._create_quote_image(
                quote_dict, 
                brightness, 
                run_id
            )
            
            # Composite final video
            output_video_path = self._composite_video(
                bg_video_path,
                quote_image_path,
                brightness,
                run_id
            )
            
            # Get file size
            file_size_mb = os.path.getsize(output_video_path) / (1024 * 1024)
            
            render_time = time.time() - start_time
            
            logger.info("Video rendering complete", extra={
                'run_id': run_id,
                'output_path': str(output_video_path),
                'render_time': f"{render_time:.2f}s"
            })
            
            return RenderResult(
                video_path=str(output_video_path),
                duration=15.0,  # Fixed duration for shorts
                resolution=(1080, 1920),  # width x height (vertical)
                file_size_mb=file_size_mb,
                has_audio=self.audio_path.exists(),
                average_brightness=brightness,
                render_time_seconds=render_time,
                background_video_used=str(bg_video_path),
                metadata={
                    "rendering_engine": "moviepy",
                    "run_id": run_id
                }
            )
            
        except Exception as e:
            logger.error(f"Video rendering failed: {e}", extra={'run_id': run_id}, exc_info=True)
            raise
    
    def _select_background_video(self, style: str, run_id: str) -> Path:
        """
        Select background video based on style
        
        Currently: Simple round-robin selection
        Future: Mood-based selection, style matching
        
        Args:
            style: Visual style ('minimal', 'vibrant', 'elegant')
            run_id: Run identifier for logging
        
        Returns:
            Path: Selected background video path
        """
        # Get all available background videos
        bg_videos = sorted(self.bg_videos_dir.glob("*.mp4"))
        
        if not bg_videos:
            raise FileNotFoundError(f"No background videos found in {self.bg_videos_dir}")
        
        # Simple selection: Use run_id hash for deterministic selection
        index = hash(run_id) % len(bg_videos)
        selected = bg_videos[index]
        
        logger.info(f"Selected background video: {selected.name}", extra={'run_id': run_id})
        return selected
    
    def _calculate_brightness(self, video_path: Path, run_id: str) -> float:
        """
        Calculate average brightness of video for text contrast
        
        Samples 3 frames: start, middle, end
        Returns average brightness (0-255)
        
        Args:
            video_path: Path to video file
            run_id: Run identifier for logging
        
        Returns:
            float: Average brightness value
        """
        try:
            with VideoFileClip(str(video_path)) as video:
                # Sample 3 frames
                frames = [
                    video.get_frame(0),
                    video.get_frame(video.duration / 2),
                    video.get_frame(max(video.duration - 0.1, 0))
                ]
                
                # Calculate average brightness
                avg_brightness = sum(
                    ImageStat.Stat(Image.fromarray(frame)).mean[0] 
                    for frame in frames
                ) / len(frames)
                
                logger.info(f"Background brightness: {avg_brightness:.2f}", extra={'run_id': run_id})
                return avg_brightness
                
        except Exception as e:
            logger.error(f"Brightness calculation failed: {e}", extra={'run_id': run_id})
            # Fallback to medium brightness
            return 128.0
    
    def _create_quote_image(self, quote: dict, brightness: float, run_id: str) -> Path:
        """
        Create quote text overlay image with transparency
        
        Args:
            quote: {text, author} dictionary
            brightness: Background brightness for contrast
            run_id: Run identifier
        
        Returns:
            Path: Generated PNG image path
        """
        if not quote:
            raise ValueError("Quote is required for rendering")
        
        text = quote.get("text", "")
        author = quote.get("author", "Unknown")
        
        # Create transparent RGBA image
        img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Load font
        try:
            font = ImageFont.truetype(str(self.font_path), 70)
        except Exception as e:
            logger.warning(f"Failed to load font, using default: {e}", extra={'run_id': run_id})
            font = ImageFont.load_default()
        
        # Choose text color based on background brightness
        text_color = (255, 255, 255, 255) if brightness < 128 else (0, 0, 0, 255)
        
        # Wrap text for readability
        wrapped_text = "\n".join(wrap(f'"{text}"\n\n— {author}', width=25))
        
        # Draw centered text
        draw.multiline_text(
            (540, 960),  # Center of 1080x1920
            wrapped_text,
            font=font,
            fill=text_color,
            anchor="mm",
            align="center"
        )
        
        # Save to output directory
        output_path = self.output_dir / f"quote_{run_id}.png"
        img.save(output_path, format="PNG")
        
        logger.debug(f"Quote image created: {output_path}", extra={'run_id': run_id})
        return output_path
    
    def _composite_video(self, 
                         bg_video_path: Path, 
                         quote_image_path: Path,
                         brightness: float,
                         run_id: str) -> Path:
        """
        Composite background video + quote overlay + audio
        
        Args:
            bg_video_path: Background video file
            quote_image_path: Quote overlay PNG
            brightness: Background brightness for positioning
            run_id: Run identifier
        
        Returns:
            Path: Final rendered video path
        """
        output_path = self.output_dir / f"{run_id}.mp4"
        
        try:
            # Suppress MoviePy warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                
                # Load and trim background video
                with VideoFileClip(str(bg_video_path)).subclipped(0, 15) as video:
                    # Resize to vertical format (1080x1920)
                    video = video.resized((1080, 1920))
                    
                    # Create quote overlay with same duration
                    quote_overlay = ImageClip(str(quote_image_path)).with_duration(video.duration)
                    
                    # Position based on brightness
                    position = self._choose_text_position(brightness)
                    
                    # Composite video and overlay
                    final_video = CompositeVideoClip([
                        video, 
                        quote_overlay.with_position(position)
                    ])
                    
                    # Add audio if available
                    if self.audio_path.exists():
                        audio = AudioFileClip(str(self.audio_path)).subclipped(0, video.duration)
                        final_video = final_video.with_audio(audio)
                    else:
                        logger.warning("Audio file not found, rendering without audio", extra={'run_id': run_id})
                    
                    # Write final video
                    logger.info("Writing video file (this may take 30-60 seconds)...", extra={'run_id': run_id})
                    final_video.write_videofile(
                        str(output_path),
                        codec="libx264",
                        fps=24,
                        audio_codec="aac",
                        logger=None,  # Suppress MoviePy progress
                        threads=4
                    )
            
            logger.info(f"Video composite complete: {output_path}", extra={'run_id': run_id})
            return output_path
            
        except Exception as e:
            logger.error(f"Video composition failed: {e}", extra={'run_id': run_id}, exc_info=True)
            raise
    
    def _choose_text_position(self, brightness: float) -> tuple:
        """
        Choose text position based on background brightness
        
        Dark backgrounds → text at top
        Medium brightness → text centered
        Bright backgrounds → text at bottom
        
        Args:
            brightness: Background brightness (0-255)
        
        Returns:
            tuple: (horizontal, vertical) position
        """
        if brightness < 90:
            return ("center", "top")
        elif brightness < 160:
            return ("center", "center")
        else:
            return ("center", "bottom")

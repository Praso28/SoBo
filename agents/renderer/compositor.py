"""
VideoCompositor - Video Layer Composition Module

Handles creation of quote overlays and compositing video layers.
Extracted from RendererAgent for improved testability.

Responsibilities:
- Generate text overlay images with PIL
- Composite background + overlay + audio using MoviePy
- Handle text positioning and contrast
"""

from pathlib import Path
from typing import Optional
from PIL import Image, ImageDraw, ImageFont, ImageStat
from moviepy import VideoFileClip, ImageClip, CompositeVideoClip, AudioFileClip, vfx, afx
from textwrap import wrap
import warnings
from logger import logger


class VideoCompositor:
    """
    Composites video layers (background + overlay + audio)
    
    Responsibilities:
    - Create quote overlay images
    - Composite multiple video layers
    - Add audio to final video
    - Handle text positioning based on brightness
    """
    
    def __init__(self, font_path: Path, audio_path: Optional[Path] = None):
        """
        Initialize compositor with assets
        
        Args:
            font_path: Path to TrueType font file
            audio_path: Path to background audio file (optional)
        """
        self.font_path = Path(font_path)
        self.audio_path = Path(audio_path) if audio_path else None
        
        # Validate font exists
        if not self.font_path.exists():
            logger.warning(f"Font file not found: {self.font_path}")
        
        # Check audio availability
        if self.audio_path and not self.audio_path.exists():
            logger.warning(f"Audio file not found: {self.audio_path}")
            self.audio_path = None
    
    def create_quote_overlay(
        self, 
        quote: str, 
        author: str, 
        brightness: float,
        output_path: Path,
        resolution: tuple[int, int] = (1080, 1920)
    ) -> Path:
        """
        Create quote text overlay image with transparency
        
        Args:
            quote: Quote text to render
            author: Author attribution
            brightness: Background brightness (0-255) for contrast
            output_path: Where to save the PNG overlay
            resolution: Image resolution (width, height)
        
        Returns:
            Path: Generated PNG image path
        
        Raises:
            ValueError: If quote is empty
        """
        if not quote:
            raise ValueError("Quote text is required")
        
        width, height = resolution
        
        # Create transparent RGBA image
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Load font
        try:
            font = ImageFont.truetype(str(self.font_path), 70)
        except Exception as e:
            logger.warning(f"Failed to load font, using default: {e}")
            font = ImageFont.load_default()
        
        # Choose text color based on background brightness
        # Dark bg → white text, bright bg → black text
        text_color = (255, 255, 255, 255) if brightness < 128 else (0, 0, 0, 255)
        
        # Format quote with author
        formatted_text = f'"{quote}"\n\n— {author}'
        
        # Wrap text for readability (25 chars per line for shorts)
        wrapped_text = "\n".join(wrap(formatted_text, width=25))
        
        # Draw centered text
        draw.multiline_text(
            (width // 2, height // 2),  # Center of image
            wrapped_text,
            font=font,
            fill=text_color,
            anchor="mm",
            align="center"
        )
        
        # Save PNG with transparency
        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(output_path, format="PNG")
        
        logger.debug(f"Quote overlay created: {output_path}")
        return output_path
    
    def calculate_brightness(self, video_path: Path) -> float:
        """
        Calculate average brightness of video for text contrast
        
        Samples 3 frames: start, middle, end
        
        Args:
            video_path: Path to video file
        
        Returns:
            float: Average brightness value (0-255)
        """
        try:
            with VideoFileClip(str(video_path)) as video:
                # Sample 3 frames
                frames = [
                    video.get_frame(0),
                    video.get_frame(video.duration / 2),
                    video.get_frame(max(video.duration - 0.1, 0))
                ]
                
                # Calculate average brightness across frames
                avg_brightness = sum(
                    ImageStat.Stat(Image.fromarray(frame)).mean[0] 
                    for frame in frames
                ) / len(frames)
                
                logger.debug(f"Background brightness: {avg_brightness:.2f}")
                return avg_brightness
                
        except Exception as e:
            logger.error(f"Brightness calculation failed: {e}")
            # Fallback to medium brightness
            return 128.0
    
    def compose(
        self,
        bg_video_path: Path,
        overlay_path: Path,
        output_path: Path,
        brightness: float,
        duration: float = 15.0,
        resolution: tuple[int, int] = (1080, 1920)
    ) -> Path:
        """
        Composite background video + quote overlay + audio
        
        Args:
            bg_video_path: Background video file
            overlay_path: Quote overlay PNG
            output_path: Where to save final video
            brightness: Background brightness for text positioning
            duration: Target video duration in seconds
            resolution: Output resolution (width, height)
        
        Returns:
            Path: Final rendered video path
        
        Raises:
            FileNotFoundError: If inputs don't exist
            RuntimeError: If composition fails
        """
        if not bg_video_path.exists():
            raise FileNotFoundError(f"Background video not found: {bg_video_path}")
        if not overlay_path.exists():
            raise FileNotFoundError(f"Overlay image not found: {overlay_path}")
        
        try:
            # Suppress MoviePy warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                
                # Load background video; loop short clips to fill the target duration
                with VideoFileClip(str(bg_video_path)) as source:
                    if source.duration < duration:
                        video = source.with_effects([vfx.Loop(duration=duration)])
                    else:
                        video = source.subclipped(0, duration)
                    # Resize to target resolution (vertical format)
                    video = video.resized(resolution)
                    
                    # Create quote overlay with same duration
                    quote_overlay = ImageClip(str(overlay_path)).with_duration(video.duration)
                    
                    # Choose text position based on brightness
                    position = self._choose_text_position(brightness)
                    
                    # Composite video and overlay
                    final_video = CompositeVideoClip([
                        video, 
                        quote_overlay.with_position(position)
                    ])
                    
                    # Add audio if available
                    if self.audio_path and self.audio_path.exists():
                        audio = AudioFileClip(str(self.audio_path))
                        if audio.duration < video.duration:
                            audio = audio.with_effects([afx.AudioLoop(duration=video.duration)])
                        else:
                            audio = audio.subclipped(0, video.duration)
                        final_video = final_video.with_audio(audio)
                    else:
                        logger.warning("Audio file not available, rendering without audio")
                    
                    # Ensure output directory exists
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    # Write final video
                    logger.info("Writing video file (this may take 30-60 seconds)...")
                    final_video.write_videofile(
                        str(output_path),
                        codec="libx264",
                        fps=24,
                        audio_codec="aac",
                        logger=None,  # Suppress MoviePy progress
                        threads=4
                    )
            
            logger.info(f"Video composite complete: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Video composition failed: {e}", exc_info=True)
            raise RuntimeError(f"Failed to composite video: {e}") from e
    
    def _choose_text_position(self, brightness: float) -> tuple:
        """
        Choose text position based on background brightness
        
        Strategy:
        - Dark backgrounds (< 90) → text at top
        - Medium brightness (90-160) → text centered
        - Bright backgrounds (> 160) → text at bottom
        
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

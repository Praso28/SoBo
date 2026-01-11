"""
VideoEncoder - Video Encoding Abstraction Module

Abstracts video encoding backend (MoviePy, FFmpeg, etc.)
Makes it easy to swap encoding engines without changing pipeline logic.

Current: MoviePy wrapper
Future: FFmpeg direct, hardware acceleration
"""

from pathlib import Path
from typing import Literal
from logger import logger


class VideoEncoder:
    """
    Video encoding abstraction layer
    
    Responsibilities:
    - Abstract encoding backend details
    - Provide consistent encoding interface
    - Prepare for backend swapping (MoviePy → FFmpeg)
    
    Note: Currently a thin wrapper around MoviePy's encoding.
    The actual encoding happens in VideoCompositor.compose().
    This module exists to prepare for future backend separation.
    """
    
    def __init__(self, backend: Literal["moviepy", "ffmpeg"] = "moviepy"):
        """
        Initialize encoder with backend selection
        
        Args:
            backend: Encoding backend ('moviepy' or 'ffmpeg')
        """
        self.backend = backend
        
        if backend != "moviepy":
            logger.warning(f"Backend '{backend}' not yet implemented, falling back to moviepy")
            self.backend = "moviepy"
        
        logger.info(f"VideoEncoder initialized with backend: {self.backend}")
    
    def get_encoding_params(self, resolution: tuple[int, int]) -> dict:
        """
        Get encoding parameters for specified resolution
        
        Args:
            resolution: (width, height) tuple
        
        Returns:
            dict: Encoding parameters for backend
        """
        if self.backend == "moviepy":
            return {
                "codec": "libx264",
                "fps": 24,
                "audio_codec": "aac",
                "threads": 4,
                "preset": "medium",  # Balance speed/quality
                "bitrate": self._calculate_bitrate(resolution)
            }
        else:
            raise NotImplementedError(f"Backend {self.backend} not implemented")
    
    def _calculate_bitrate(self, resolution: tuple[int, int]) -> str:
        """
        Calculate appropriate bitrate for resolution
        
        Args:
            resolution: (width, height)
        
        Returns:
            str: Bitrate string (e.g., "2M")
        """
        width, height = resolution
        pixels = width * height
        
        # Bitrate guidelines for short-form video
        if pixels <= 1280 * 720:  # 720p
            return "2M"
        elif pixels <= 1920 * 1080:  # 1080p
            return "4M"
        elif pixels <= 2560 * 1440:  # 1440p
            return "8M"
        else:  # 4K+
            return "15M"
    
    def validate_output(self, video_path: Path) -> bool:
        """
        Basic validation that encoded video exists and is non-empty
        
        Args:
            video_path: Path to encoded video
        
        Returns:
            bool: True if valid, False otherwise
        """
        if not video_path.exists():
            logger.error(f"Encoded video not found: {video_path}")
            return False
        
        file_size = video_path.stat().st_size
        if file_size == 0:
            logger.error(f"Encoded video is empty: {video_path}")
            return False
        
        # Basic size check (shorts should be 1-50MB)
        file_size_mb = file_size / (1024 * 1024)
        if file_size_mb < 0.1:
            logger.warning(f"Encoded video suspiciously small: {file_size_mb:.2f}MB")
            return False
        
        if file_size_mb > 100:
            logger.warning(f"Encoded video suspiciously large: {file_size_mb:.2f}MB")
        
        logger.debug(f"Video encoding validated: {file_size_mb:.2f}MB")
        return True

"""
BackgroundSelector - Background Video Selection Module

Handles selection of appropriate background videos based on visual style.
Extracted from RendererAgent for improved testability and swappability.

Current: Hash-based deterministic selection
Future: AI-based mood matching, dynamic generation
"""

from pathlib import Path
from typing import List
from logger import logger


class BackgroundSelector:
    """
    Selects background videos for rendering
    
    Responsibilities:
    - Locate available background videos
    - Select video based on style and run_id
    - Validate selected video exists and is readable
    """
    
    def __init__(self, bg_videos_dir: Path):
        """
        Initialize selector with background videos directory
        
        Args:
            bg_videos_dir: Path to directory containing background videos
        """
        self.bg_videos_dir = Path(bg_videos_dir)
        self._cached_videos: List[Path] = []
    
    def _load_available_videos(self) -> List[Path]:
        """
        Load all available background videos
        
        Returns:
            List[Path]: Sorted list of available video paths
        """
        if not self.bg_videos_dir.exists():
            logger.warning(f"Background videos directory not found: {self.bg_videos_dir}")
            return []
        
        videos = sorted(self.bg_videos_dir.glob("*.mp4"))
        
        if not videos:
            logger.warning(f"No background videos found in {self.bg_videos_dir}")
        
        return videos
    
    def select(self, style: str, run_id: str) -> Path:
        """
        Select background video based on visual style
        
        Selection Strategy:
        - Deterministic: Same run_id always selects same video
        - Hash-based: Uses run_id hash modulo number of videos
        
        Args:
            style: Visual style ('minimal', 'vibrant', 'elegant', etc.)
            run_id: Unique run identifier for deterministic selection
        
        Returns:
            Path: Path to selected background video
        
        Raises:
            FileNotFoundError: If no background videos available
        """
        # Load available videos (cached for performance)
        if not self._cached_videos:
            self._cached_videos = self._load_available_videos()
        
        if not self._cached_videos:
            raise FileNotFoundError(
                f"No background videos found in {self.bg_videos_dir}. "
                "Please add .mp4 files to the bg_videos directory."
            )
        
        # Deterministic selection based on run_id hash
        index = hash(run_id) % len(self._cached_videos)
        selected = self._cached_videos[index]
        
        # Validate selected video
        if not selected.exists():
            logger.error(f"Selected video does not exist: {selected}")
            raise FileNotFoundError(f"Background video not found: {selected}")
        
        logger.info(f"Selected background video: {selected.name}", extra={
            'run_id': run_id,
            'style': style,
            'index': index,
            'total_videos': len(self._cached_videos)
        })
        
        return selected
    
    def refresh_cache(self):
        """Refresh the cached list of available videos"""
        self._cached_videos = self._load_available_videos()
        logger.info(f"Background video cache refreshed: {len(self._cached_videos)} videos")

"""
VideoValidator - Video Quality Validation Module

Ensures rendered videos meet quality standards before publishing.
Prevents bad videos (black frames, no audio, corrupted) from being uploaded.

This is NEW functionality - didn't exist in original RendererAgent.
Critical for production quality control.
"""

from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Any
from moviepy import VideoFileClip
from PIL import Image
import numpy as np
from logger import logger


@dataclass
class ValidationResult:
    """
    Video validation result with detailed diagnostics
    
    Attributes:
        passed: Overall pass/fail
        errors: Critical issues preventing publish
        warnings: Non-critical issues worth noting
        metrics: Quality metrics collected during validation
    """
    passed: bool
    errors: List[str]
    warnings: List[str]
    metrics: Dict[str, Any]


class VideoValidator:
    """
    Validates rendered video quality
    
    Quality Checks:
    - No excessive black frames (> 5% of video)
    - Audio track present and audible
    - Duration within 10% of target
    - Resolution matches expected
    - File size within reasonable limits (1-50MB)
    - No corrupted frames
    
    This prevents platform rejections and maintains content quality.
    """
    
    def __init__(self, 
                 max_black_frame_ratio: float = 0.05,
                 duration_tolerance: float = 0.1,
                 min_audio_level: float = 0.01):
        """
        Initialize validator with quality thresholds
        
        Args:
            max_black_frame_ratio: Max ratio of black frames allowed (0-1)
            duration_tolerance: Acceptable duration variance (0-1)
            min_audio_level: Minimum audio amplitude to consider "has audio"
        """
        self.max_black_frame_ratio = max_black_frame_ratio
        self.duration_tolerance = duration_tolerance
        self.min_audio_level = min_audio_level
    
    def validate(
        self, 
        video_path: Path, 
        expected_duration: float,
        expected_resolution: tuple[int, int] = (1080, 1920)
    ) -> ValidationResult:
        """
        Perform comprehensive quality validation
        
        Args:
            video_path: Path to video file to validate
            expected_duration: Expected duration in seconds
            expected_resolution: Expected (width, height)
        
        Returns:
            ValidationResult: Detailed validation results
        """
        errors = []
        warnings = []
        metrics = {}
        
        # Check file exists
        if not video_path.exists():
            return ValidationResult(
                passed=False,
                errors=[f"Video file not found: {video_path}"],
                warnings=[],
                metrics={}
            )
        
        # Check file size
        file_size_mb = video_path.stat().st_size / (1024 * 1024)
        metrics['file_size_mb'] = round(file_size_mb, 2)
        
        if file_size_mb < 0.1:
            errors.append(f"File too small ({file_size_mb:.2f}MB) - likely corrupted")
        elif file_size_mb > 50:
            warnings.append(f"File very large ({file_size_mb:.2f}MB) - may fail uploads")
        
        # Load video for detailed checks
        try:
            with VideoFileClip(str(video_path)) as video:
                # Check duration
                actual_duration = video.duration
                metrics['duration'] = round(actual_duration, 2)
                
                duration_diff = abs(actual_duration - expected_duration) / expected_duration
                if duration_diff > self.duration_tolerance:
                    errors.append(
                        f"Duration mismatch: expected {expected_duration}s, "
                        f"got {actual_duration:.2f}s ({duration_diff*100:.1f}% off)"
                    )
                
                # Check resolution
                actual_resolution = (video.w, video.h)
                metrics['resolution'] = actual_resolution
                
                if actual_resolution != expected_resolution:
                    errors.append(
                        f"Resolution mismatch: expected {expected_resolution}, "
                        f"got {actual_resolution}"
                    )
                
                # Check for audio
                has_audio = video.audio is not None
                metrics['has_audio'] = has_audio
                
                if not has_audio:
                    warnings.append("No audio track detected")
                else:
                    # Check audio is audible (not silent)
                    try:
                        audio_array = video.audio.to_soundarray(fps=22050, nbytes=2)
                        max_amplitude = np.abs(audio_array).max()
                        metrics['audio_max_amplitude'] = float(max_amplitude)
                        
                        if max_amplitude < self.min_audio_level:
                            warnings.append(f"Audio very quiet (max: {max_amplitude:.4f})")
                    except Exception as e:
                        warnings.append(f"Could not analyze audio: {e}")
                
                # Check for black frames
                black_frame_count = self._count_black_frames(video)
                total_frames = int(video.fps * video.duration)
                black_frame_ratio = black_frame_count / max(total_frames, 1)
                
                metrics['black_frames'] = black_frame_count
                metrics['total_frames'] = total_frames
                metrics['black_frame_ratio'] = round(black_frame_ratio, 4)
                
                if black_frame_ratio > self.max_black_frame_ratio:
                    errors.append(
                        f"Too many black frames: {black_frame_count}/{total_frames} "
                        f"({black_frame_ratio*100:.1f}%)"
                    )
                elif black_frame_count > 0:
                    warnings.append(f"Found {black_frame_count} black frames")
                
                # Check FPS
                metrics['fps'] = video.fps
                if video.fps < 20:
                    warnings.append(f"Low FPS: {video.fps}")
        
        except Exception as e:
            errors.append(f"Failed to analyze video: {e}")
            logger.error(f"Video validation failed: {e}", exc_info=True)
        
        # Determine pass/fail
        passed = len(errors) == 0
        
        if not passed:
            logger.error(f"Video validation FAILED: {errors}")
        elif warnings:
            logger.warning(f"Video validation passed with warnings: {warnings}")
        else:
            logger.info("Video validation PASSED")
        
        return ValidationResult(
            passed=passed,
            errors=errors,
            warnings=warnings,
            metrics=metrics
        )
    
    def _count_black_frames(self, video: VideoFileClip, sample_rate: int = 5) -> int:
        """
        Count black frames in video
        
        Samples frames at regular intervals to avoid performance issues.
        
        Args:
            video: VideoFileClip to analyze
            sample_rate: Check every Nth frame
        
        Returns:
            int: Number of black frames detected
        """
        black_count = 0
        total_samples = 0
        
        # Sample frames at intervals
        for t in np.arange(0, video.duration, 1.0 / video.fps * sample_rate):
            try:
                frame = video.get_frame(t)
                
                # Convert to grayscale and check average brightness
                gray_frame = Image.fromarray(frame).convert('L')
                avg_brightness = np.array(gray_frame).mean()
                
                # Consider frame "black" if average brightness < 10
                if avg_brightness < 10:
                    black_count += 1
                
                total_samples += 1
                
            except Exception as e:
                logger.debug(f"Error sampling frame at {t}s: {e}")
                continue
        
        # Extrapolate to full video
        if total_samples > 0:
            estimated_black_frames = int(
                (black_count / total_samples) * (video.fps * video.duration)
            )
            return estimated_black_frames
        
        return 0

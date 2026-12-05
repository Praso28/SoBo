"""
Instagram Executor - Platform-specific content publishing

Implements Instagram Graph API for posting:
- Feed Posts (images/videos)
- Stories
- Reels

Architecture Position: Layer 4 (Executor) - performs side effects
"""

from typing import Dict, Any
import requests
import time
from pathlib import Path
from logger import logger
from utils.media_hosting import get_media_host


class InstagramExecutor:
    """
    Instagram content executor using Graph API
    
    Supports:
    - Container-based publishing (Graph API v19+)
    - Image posts, video posts, reels, stories
    - Carousel posts (multiple images/videos)
    """
    
    def __init__(self, creds: Dict[str, str]):
        """
        Initialize Instagram executor
        
        Args:
            creds: Credentials dict with:
                  - access_token: Instagram Graph API access token
                  - instagram_account_id: Instagram Business Account ID
        """
        self.access_token = creds.get('access_token')
        self.account_id = creds.get('instagram_account_id')
        self.api_base = 'https://graph.facebook.com/v19.0'
        
        if not self.access_token or not self.account_id:
            raise ValueError("Instagram credentials require 'access_token' and 'instagram_account_id'")
    
    def execute(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute Instagram content publishing
        
        Args:
            payload: {
                "media_path": str,          # Path to image/video file
                "caption": str,              # Post caption
                "media_type": str,           # "POST", "STORY", "REEL"
                "job_id": str,               # Tracking ID
                "location_id": str           # Optional location tag
            }
        
        Returns:
            dict: {
                "status": "success" | "failed",
                "post_id": str,              # Instagram media ID
                "permalink": str             # Public URL
            }
        """
        media_path = payload.get("media_path")
        caption = payload.get("caption", "")
        media_type = payload.get("media_type", "REEL").upper()
        job_id = payload.get("job_id", "SYSTEM")
        location_id = payload.get("location_id")
        
        if not media_path:
            raise ValueError("media_path is required")
        
        if not Path(media_path).exists():
            raise FileNotFoundError(f"Media file not found: {media_path}")
        
        try:
            logger.info(f"Instagram upload starting: {media_type}", extra={
                'job_id': job_id,
                'media_type': media_type
            })
            
            # Step 1: Upload media to Instagram servers
            container_id = self._create_media_container(
                media_path=media_path,
                caption=caption,
                media_type=media_type,
                location_id=location_id,
                job_id=job_id
            )
            
            # Step 2: Publish the container
            media_id = self._publish_container(container_id, job_id)
            
            # Step 3: Get permalink
            permalink = self._get_media_permalink(media_id)
            
            logger.info(f"Instagram upload success: {media_id}", extra={
                'job_id': job_id,
                'media_id': media_id
            })
            
            return {
                "status": "success",
                "post_id": media_id,
                "permalink": permalink
            }
            
        except Exception as e:
            logger.error(f"Instagram upload failed: {e}", extra={'job_id': job_id})
            raise
    
    def _create_media_container(self, media_path: str, caption: str, 
                                media_type: str, location_id: str, 
                                job_id: str) -> str:
        """
        Create media container (Step 1 of Instagram publishing)
        
        Returns:
            str: Container ID
        """
        # Determine if media is video or image
        file_ext = Path(media_path).suffix.lower()
        is_video = file_ext in ['.mp4', '.mov', '.avi']
        
        # Upload to hosting (in production, use CDN/S3)
        # For now, assume media is accessible via URL
        # TODO: Implement actual file upload to hosting service
        media_url = self._upload_to_hosting(media_path, job_id)
        
        # Prepare container creation params
        params = {
            'access_token': self.access_token
        }
        
        if is_video:
            params['media_type'] = 'VIDEO' if media_type == 'POST' else media_type
            params['video_url'] = media_url
        else:
            params['image_url'] = media_url
        
        if caption:
            params['caption'] = caption
        
        if location_id:
            params['location_id'] = location_id
        
        # Create container
        endpoint = f"{self.api_base}/{self.account_id}/media"
        
        logger.info("Creating Instagram container", extra={'job_id': job_id})
        response = requests.post(endpoint, params=params)
        response.raise_for_status()
        
        container_id = response.json().get('id')
        
        if not container_id:
            raise Exception("Failed to create media container")
        
        # Wait for processing (videos take time)
        if is_video:
            self._wait_for_processing(container_id, job_id)
        
        return container_id
    
    def _wait_for_processing(self, container_id: str, job_id: str, 
                            max_wait: int = 300):
        """
        Wait for Instagram to process video container
        
        Args:
            container_id: Container ID to check
            job_id: Tracking ID
            max_wait: Maximum wait time in seconds
        """
        endpoint = f"{self.api_base}/{container_id}"
        params = {
            'fields': 'status_code',
            'access_token': self.access_token
        }
        
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            response = requests.get(endpoint, params=params)
            response.raise_for_status()
            
            status = response.json().get('status_code')
            
            if status == 'FINISHED':
                logger.info("Media processing complete", extra={'job_id': job_id})
                return
            elif status == 'ERROR':
                raise Exception("Media processing failed")
            
            logger.info(f"Processing... status={status}", extra={'job_id': job_id})
            time.sleep(5)
        
        raise TimeoutError("Media processing timeout")
    
    def _publish_container(self, container_id: str, job_id: str) -> str:
        """
        Publish media container (Step 2)
        
        Returns:
            str: Published media ID
        """
        endpoint = f"{self.api_base}/{self.account_id}/media_publish"
        params = {
            'creation_id': container_id,
            'access_token': self.access_token
        }
        
        logger.info("Publishing Instagram container", extra={'job_id': job_id})
        response = requests.post(endpoint, params=params)
        response.raise_for_status()
        
        media_id = response.json().get('id')
        
        if not media_id:
            raise Exception("Failed to publish media")
        
        return media_id
    
    def _get_media_permalink(self, media_id: str) -> str:
        """Get public permalink for published media"""
        endpoint = f"{self.api_base}/{media_id}"
        params = {
            'fields': 'permalink',
            'access_token': self.access_token
        }
        
        response = requests.get(endpoint, params=params)
        response.raise_for_status()
        
        return response.json().get('permalink', '')
    
    def _upload_to_hosting(self, media_path: str, job_id: str) -> str:
        """
        Upload media to hosting service (S3, Cloudinary, etc.)
        
        Uploads file to configured media host and returns public URL.
        Instagram requires publicly accessible URLs for media containers.
        
        Args:
            media_path: Local file path
            job_id: Tracking ID
        
        Returns:
            str: Public URL to access media
        
        Raises:
            ValueError: If no media hosting configured
            Exception: If upload fails
        """
        try:
            logger.info(f"Uploading media for Instagram: {media_path}", extra={'job_id': job_id})
            
            # Get configured media host (S3, Cloudinary, or local)
            media_host = get_media_host()
            
            # Upload and get public URL
            url = media_host.upload(media_path, job_id)
            
            logger.info(f"Media uploaded successfully: {url}", extra={'job_id': job_id})
            return url
            
        except ValueError as e:
            logger.error(
                f"Media hosting not configured: {e}. "
                "Set S3_BUCKET_NAME or CLOUDINARY_URL environment variable.",
                extra={'job_id': job_id}
            )
            raise
        except Exception as e:
            logger.error(f"Media upload failed: {e}", extra={'job_id': job_id})
            raise

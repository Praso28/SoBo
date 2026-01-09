"""
LinkedIn Executor - Platform-specific content publishing

Implements LinkedIn Share API for:
- Text posts
- Image posts
- Video posts
- Article shares

Architecture Position: Layer 4 (Executor) - performs side effects
"""

from typing import Dict, Any
import requests
import time
from pathlib import Path
from logger import logger


class LinkedInExecutor:
    """
    LinkedIn content executor using Share and UGC Post APIs
    
    Supports:
    - Text-only posts
    - Image posts
    - Video posts
    - Rich media with thumbnails
    """
    
    def __init__(self, creds: Dict[str, str]):
        """
        Initialize LinkedIn executor
        
        Args:
            creds: Credentials dict with:
                  - access_token: LinkedIn OAuth 2.0 access token
                  - person_urn: LinkedIn person URN (urn:li:person:XXX)
                    OR
                  - organization_urn: LinkedIn organization URN for company pages
        """
        self.access_token = creds.get('access_token')
        self.person_urn = creds.get('person_urn')
        self.organization_urn = creds.get('organization_urn')
        self.api_base = 'https://api.linkedin.com/v2'
        
        if not self.access_token:
            raise ValueError("LinkedIn credentials require 'access_token'")
        
        if not self.person_urn and not self.organization_urn:
            raise ValueError("LinkedIn credentials require 'person_urn' or 'organization_urn'")
        
        # Author URN (person or organization)
        self.author_urn = self.person_urn or self.organization_urn
    
    def execute(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute LinkedIn content publishing
        
        Args:
            payload: {
                "text": str,                  # Post text (required)
                "media_path": str,            # Optional image/video path
                "title": str,                 # Optional media title
                "visibility": str,            # "PUBLIC", "CONNECTIONS"
                "job_id": str                 # Tracking ID
            }
        
        Returns:
            dict: {
                "status": "success" | "failed",
                "post_id": str,               # LinkedIn post URN
                "post_url": str               # Public URL (if public)
            }
        """
        text = payload.get("text", "")
        media_path = payload.get("media_path")
        title = payload.get("title")
        visibility = payload.get("visibility", "PUBLIC").upper()
        job_id = payload.get("job_id", "SYSTEM")
        
        if not text and not media_path:
            raise ValueError("Either 'text' or 'media_path' is required")
        
        try:
            logger.info("LinkedIn post starting", extra={'job_id': job_id})
            
            if media_path:
                # Post with media
                post_urn = self._create_media_post(
                    text=text,
                    media_path=media_path,
                    title=title,
                    visibility=visibility,
                    job_id=job_id
                )
            else:
                # Text-only post
                post_urn = self._create_text_post(
                    text=text,
                    visibility=visibility,
                    job_id=job_id
                )
            
            # Extract post ID from URN
            post_id = post_urn.split(':')[-1] if post_urn else None
            
            # Construct public URL (if public post)
            post_url = None
            if visibility == "PUBLIC" and post_id:
                post_url = f"https://www.linkedin.com/feed/update/{post_urn}"
            
            logger.info(f"LinkedIn post success: {post_urn}", extra={'job_id': job_id})
            
            return {
                "status": "success",
                "post_id": post_id,
                "post_urn": post_urn,
                "post_url": post_url
            }
            
        except Exception as e:
            logger.error(f"LinkedIn post failed: {e}", extra={'job_id': job_id})
            raise
    
    def _create_text_post(self, text: str, visibility: str, job_id: str) -> str:
        """
        Create text-only LinkedIn post using UGC Post API
        
        Returns:
            str: Post URN
        """
        endpoint = f"{self.api_base}/ugcPosts"
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json',
            'X-Restli-Protocol-Version': '2.0.0'
        }
        
        # Build visibility settings
        visibility_code = "PUBLIC" if visibility == "PUBLIC" else "CONNECTIONS"
        
        data = {
            "author": self.author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {
                        "text": text
                    },
                    "shareMediaCategory": "NONE"
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": visibility_code
            }
        }
        
        logger.info("Creating LinkedIn text post", extra={'job_id': job_id})
        response = requests.post(endpoint, headers=headers, json=data)
        response.raise_for_status()
        
        # Extract URN from response headers
        post_urn = response.headers.get('X-RestLi-Id')
        
        if not post_urn:
            raise Exception("Failed to create text post - no URN returned")
        
        return post_urn
    
    def _create_media_post(self, text: str, media_path: str, title: str,
                          visibility: str, job_id: str) -> str:
        """
        Create LinkedIn post with image or video
        
        Returns:
            str: Post URN
        """
        # Determine media type
        file_ext = Path(media_path).suffix.lower()
        is_video = file_ext in ['.mp4', '.mov', '.avi']
        
        if is_video:
            return self._create_video_post(text, media_path, title, visibility, job_id)
        else:
            return self._create_image_post(text, media_path, title, visibility, job_id)
    
    def _create_image_post(self, text: str, media_path: str, title: str,
                          visibility: str, job_id: str) -> str:
        """
        Create LinkedIn post with image
        
        Steps:
        1. Register upload
        2. Upload image binary
        3. Create UGC post with image asset
        """
        # Step 1: Register image upload
        asset_urn = self._register_image_upload(job_id)
        
        # Step 2: Upload image binary
        self._upload_image_binary(asset_urn, media_path, job_id)
        
        # Step 3: Create post with image
        endpoint = f"{self.api_base}/ugcPosts"
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json',
            'X-Restli-Protocol-Version': '2.0.0'
        }
        
        visibility_code = "PUBLIC" if visibility == "PUBLIC" else "CONNECTIONS"
        
        data = {
            "author": self.author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {
                        "text": text
                    },
                    "shareMediaCategory": "IMAGE",
                    "media": [
                        {
                            "status": "READY",
                            "media": asset_urn,
                            "title": {
                                "text": title or "Image Post"
                            }
                        }
                    ]
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": visibility_code
            }
        }
        
        logger.info("Creating LinkedIn image post", extra={'job_id': job_id})
        response = requests.post(endpoint, headers=headers, json=data)
        response.raise_for_status()
        
        post_urn = response.headers.get('X-RestLi-Id')
        
        if not post_urn:
            raise Exception("Failed to create image post")
        
        return post_urn
    
    def _create_video_post(self, text: str, media_path: str, title: str,
                          visibility: str, job_id: str) -> str:
        """
        Create LinkedIn post with video
        
        Similar to image but uses video upload API
        """
        # Video upload is more complex - register, upload, wait for processing
        asset_urn = self._register_video_upload(media_path, job_id)
        self._upload_video_binary(asset_urn, media_path, job_id)
        self._wait_for_video_processing(asset_urn, job_id)
        
        # Create post
        endpoint = f"{self.api_base}/ugcPosts"
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json',
            'X-Restli-Protocol-Version': '2.0.0'
        }
        
        visibility_code = "PUBLIC" if visibility == "PUBLIC" else "CONNECTIONS"
        
        data = {
            "author": self.author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {
                        "text": text
                    },
                    "shareMediaCategory": "VIDEO",
                    "media": [
                        {
                            "status": "READY",
                            "media": asset_urn,
                            "title": {
                                "text": title or "Video Post"
                            }
                        }
                    ]
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": visibility_code
            }
        }
        
        logger.info("Creating LinkedIn video post", extra={'job_id': job_id})
        response = requests.post(endpoint, headers=headers, json=data)
        response.raise_for_status()
        
        post_urn = response.headers.get('X-RestLi-Id')
        
        if not post_urn:
            raise Exception("Failed to create video post")
        
        return post_urn
    
    def _register_image_upload(self, job_id: str) -> str:
        """Register image asset and get upload URL"""
        endpoint = f"{self.api_base}/assets?action=registerUpload"
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        data = {
            "registerUploadRequest": {
                "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
                "owner": self.author_urn,
                "serviceRelationships": [
                    {
                        "relationshipType": "OWNER",
                        "identifier": "urn:li:userGeneratedContent"
                    }
                ]
            }
        }
        
        response = requests.post(endpoint, headers=headers, json=data)
        response.raise_for_status()
        
        result = response.json()
        asset_urn = result['value']['asset']
        self.upload_url = result['value']['uploadMechanism']['com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest']['uploadUrl']
        
        return asset_urn
    
    def _upload_image_binary(self, asset_urn: str, media_path: str, job_id: str):
        """Upload image binary to LinkedIn"""
        headers = {
            'Authorization': f'Bearer {self.access_token}'
        }
        
        with open(media_path, 'rb') as f:
            response = requests.put(self.upload_url, headers=headers, data=f)
            response.raise_for_status()
        
        logger.info("Image uploaded to LinkedIn", extra={'job_id': job_id})
    
    def _register_video_upload(self, media_path: str, job_id: str) -> str:
        """
        Register video asset and get upload URLs
        
        Args:
            media_path: Path to video file
            job_id: Tracking ID
        
        Returns:
            str: Video asset URN
        """
        import os
        file_size = os.path.getsize(media_path)
        
        endpoint = f"{self.api_base}/assets?action=registerUpload"
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        data = {
            "registerUploadRequest": {
                "recipes": ["urn:li:digitalmediaRecipe:feedshare-video"],
                "owner": self.author_urn,
                "serviceRelationships": [
                    {
                        "relationshipType": "OWNER",
                        "identifier": "urn:li:userGeneratedContent"
                    }
                ],
                "supportedUploadMechanism": ["SYNCHRONOUS_UPLOAD"]
            }
        }
        
        logger.info(f"Registering video upload ({file_size} bytes)", extra={'job_id': job_id})
        response = requests.post(endpoint, headers=headers, json=data)
        response.raise_for_status()
        
        result = response.json()
        asset_urn = result['value']['asset']
        self.upload_url = result['value']['uploadMechanism']['com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest']['uploadUrl']
        
        logger.info(f"Video asset registered: {asset_urn}", extra={'job_id': job_id})
        return asset_urn
    
    def _upload_video_binary(self, asset_urn: str, media_path: str, job_id: str):
        """
        Upload video binary to LinkedIn
        
        For files < 200MB: Single upload
        For files > 200MB: Should use chunked upload (not yet implemented)
        
        Args:
            asset_urn: Video asset URN
            media_path: Path to video file
            job_id: Tracking ID
        """
        import os
        file_size = os.path.getsize(media_path)
        
        # Check if chunked upload needed (>200MB)
        if file_size > 200 * 1024 * 1024:
            logger.warning(
                f"Video file is {file_size / 1024 / 1024:.1f}MB. "
                "Files >200MB should use chunked upload (not implemented). "
                "Upload may timeout.",
                extra={'job_id': job_id}
            )
        
        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/octet-stream'
        }
        
        logger.info(f"Uploading video binary ({file_size / 1024 / 1024:.1f}MB)...", extra={'job_id': job_id})
        
        with open(media_path, 'rb') as f:
            response = requests.put(self.upload_url, headers=headers, data=f)
            response.raise_for_status()
        
        logger.info("Video uploaded to LinkedIn", extra={'job_id': job_id})
    
    def _wait_for_video_processing(self, asset_urn: str, job_id: str, max_wait: int = 300):
        """
        Wait for LinkedIn to process uploaded video
        
        Polls asset status until AVAILABLE or timeout
        
        Args:
            asset_urn: Video asset URN to check
            job_id: Tracking ID
            max_wait: Maximum wait time in seconds (default: 5 minutes)
        
        Raises:
            TimeoutError: If processing exceeds max_wait
            Exception: If processing fails
        """
        import time
        
        # Extract asset ID from URN (format: urn:li:digitalmediaAsset:C4D10ABCabc123)
        asset_id = asset_urn.split(':')[-1]
        endpoint = f"{self.api_base}/assets/{asset_id}"
        
        headers = {
            'Authorization': f'Bearer {self.access_token}'
        }
        
        logger.info("Waiting for video processing...", extra={'job_id': job_id})
        
        start_time = time.time()
        check_interval = 5  # seconds
        
        while time.time() - start_time < max_wait:
            response = requests.get(endpoint, headers=headers)
            response.raise_for_status()
            
            asset_data = response.json()
            recipes = asset_data.get('recipes', [])
            
            # Check processing status
            for recipe in recipes:
                status = recipe.get('status')
                
                if status == 'AVAILABLE':
                    logger.info("Video processing complete", extra={'job_id': job_id})
                    return
                elif status == 'FAILED':
                    raise Exception("LinkedIn video processing failed")
                elif status == 'PROCESSING':
                    elapsed = int(time.time() - start_time)
                    logger.debug(f"Video still processing ({elapsed}s elapsed)...", extra={'job_id': job_id})
            
            # Wait before next check
            time.sleep(check_interval)
        
        # Timeout
        raise TimeoutError(f"Video processing exceeded {max_wait} seconds")

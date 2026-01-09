"""
Media Hosting Service - Upload and host media files publicly

Supports multiple backends:
1. AWS S3 (production recommended)
2. Cloudinary (easier setup)
3. Temporary local server (testing only)

Usage:
    from utils.media_hosting import get_media_host
    
    host = get_media_host()  # Auto-detects from env
    url = host.upload(file_path)
"""

import os
from pathlib import Path
from typing import Protocol
from logger import logger
import mimetypes


class MediaHost(Protocol):
    """Protocol for media hosting implementations"""
    
    def upload(self, file_path: str, job_id: str = "unknown") -> str:
        """
        Upload file and return public URL
        
        Args:
            file_path: Local file path
            job_id: Tracking ID
        
        Returns:
            str: Public URL to access file
        """
        ...
    
    def delete(self, url: str) -> bool:
        """Delete file from hosting (optional)"""
        ...


class S3MediaHost:
    """AWS S3 media hosting implementation"""
    
    def __init__(self, bucket_name: str, region: str = "us-east-1"):
        """
        Initialize S3 hosting
        
        Requires:
            - AWS_ACCESS_KEY_ID environment variable
            - AWS_SECRET_ACCESS_KEY environment variable
            - boto3 package (pip install boto3)
        
        Args:
            bucket_name: S3 bucket name
            region: AWS region
        """
        try:
            import boto3
            self.s3 = boto3.client('s3', region_name=region)
            self.bucket = bucket_name
            self.region = region
            logger.info(f"S3 media host initialized: {bucket_name}")
        except ImportError:
            raise ImportError("boto3 required for S3 hosting. Install: pip install boto3")
        except Exception as e:
            logger.error(f"S3 initialization failed: {e}")
            raise
    
    def upload(self, file_path: str, job_id: str = "unknown") -> str:
        """Upload to S3 and return public URL"""
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Generate S3 key (path in bucket)
        file_name = f"{job_id}_{path.name}"
        s3_key = f"uploads/{file_name}"
        
        # Detect content type
        content_type, _ = mimetypes.guess_type(str(path))
        if not content_type:
            content_type = 'application/octet-stream'
        
        try:
            logger.info(f"Uploading to S3: {s3_key}", extra={'job_id': job_id})
            
            # Upload with public-read ACL
            self.s3.upload_file(
                str(path),
                self.bucket,
                s3_key,
                ExtraArgs={
                    'ContentType': content_type,
                    'ACL': 'public-read'
                }
            )
            
            # Construct public URL
            url = f"https://{self.bucket}.s3.{self.region}.amazonaws.com/{s3_key}"
            
            logger.info(f"Upload complete: {url}", extra={'job_id': job_id})
            return url
            
        except Exception as e:
            logger.error(f"S3 upload failed: {e}", extra={'job_id': job_id})
            raise
    
    def delete(self, url: str) -> bool:
        """Delete file from S3"""
        try:
            # Extract key from URL
            s3_key = url.split(f"{self.bucket}.s3.{self.region}.amazonaws.com/")[1]
            self.s3.delete_object(Bucket=self.bucket, Key=s3_key)
            logger.info(f"Deleted from S3: {s3_key}")
            return True
        except Exception as e:
            logger.error(f"S3 delete failed: {e}")
            return False


class CloudinaryMediaHost:
    """Cloudinary media hosting implementation"""
    
    def __init__(self):
        """
        Initialize Cloudinary hosting
        
        Requires:
            - CLOUDINARY_URL environment variable (from Cloudinary dashboard)
            - cloudinary package (pip install cloudinary)
        """
        try:
            import cloudinary
            import cloudinary.uploader
            
            # Auto-configure from CLOUDINARY_URL env var
            cloudinary.config()
            
            self.cloudinary = cloudinary
            logger.info("Cloudinary media host initialized")
        except ImportError:
            raise ImportError("cloudinary required. Install: pip install cloudinary")
        except Exception as e:
            logger.error(f"Cloudinary initialization failed: {e}")
            raise
    
    def upload(self, file_path: str, job_id: str = "unknown") -> str:
        """Upload to Cloudinary and return public URL"""
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        try:
            logger.info(f"Uploading to Cloudinary: {path.name}", extra={'job_id': job_id})
            
            # Upload file
            result = self.cloudinary.uploader.upload(
                str(path),
                public_id=f"{job_id}_{path.stem}",
                resource_type="auto",  # Auto-detect image/video
                folder="content_uploads"
            )
            
            url = result['secure_url']
            logger.info(f"Upload complete: {url}", extra={'job_id': job_id})
            return url
            
        except Exception as e:
            logger.error(f"Cloudinary upload failed: {e}", extra={'job_id': job_id})
            raise
    
    def delete(self, url: str) -> bool:
        """Delete file from Cloudinary"""
        try:
            # Extract public_id from URL
            public_id = url.split('/')[-1].split('.')[0]
            result = self.cloudinary.uploader.destroy(public_id)
            return result.get('result') == 'ok'
        except Exception as e:
            logger.error(f"Cloudinary delete failed: {e}")
            return False


class LocalFileHost:
    """
    TESTING ONLY - Local file server for development
    
    WARNING: This is NOT suitable for production. Use S3 or Cloudinary.
    Requires running a local file server on public IP or ngrok tunnel.
    """
    
    def __init__(self, base_url: str):
        """
        Initialize local file hosting
        
        Args:
            base_url: Base URL where files are served (e.g., http://your-ip:8000)
        """
        self.base_url = base_url.rstrip('/')
        logger.warning("Using LocalFileHost - NOT suitable for production!")
    
    def upload(self, file_path: str, job_id: str = "unknown") -> str:
        """
        Return URL to local file
        
        NOTE: File must be accessible at base_url/filename
        You need to run a file server separately.
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Construct URL
        url = f"{self.base_url}/{path.name}"
        
        logger.warning(
            f"Local file URL generated: {url}. "
            "Ensure file is accessible at this URL!",
            extra={'job_id': job_id}
        )
        
        return url
    
    def delete(self, url: str) -> bool:
        """No-op for local files"""
        return True


def get_media_host() -> MediaHost:
    """
    Factory function to create media host based on environment
    
    Checks environment variables in order:
    1. S3_BUCKET_NAME → S3MediaHost
    2. CLOUDINARY_URL → CloudinaryMediaHost
    3. LOCAL_FILE_SERVER_URL → LocalFileHost (testing only)
    
    Returns:
        MediaHost: Configured media host instance
    
    Raises:
        ValueError: If no hosting configuration found
    """
    # Check for S3
    bucket_name = os.getenv('S3_BUCKET_NAME')
    if bucket_name:
        region = os.getenv('AWS_REGION', 'us-east-1')
        return S3MediaHost(bucket_name, region)
    
    # Check for Cloudinary
    cloudinary_url = os.getenv('CLOUDINARY_URL')
    if cloudinary_url:
        return CloudinaryMediaHost()
    
    # Check for local file server (testing only)
    local_url = os.getenv('LOCAL_FILE_SERVER_URL')
    if local_url:
        logger.warning("Using local file server - NOT for production!")
        return LocalFileHost(local_url)
    
    # No hosting configured
    raise ValueError(
        "No media hosting configured. Set one of:\n"
        "  - S3_BUCKET_NAME (recommended for production)\n"
        "  - CLOUDINARY_URL (easier setup)\n"
        "  - LOCAL_FILE_SERVER_URL (testing only)"
    )


# Convenience function for direct usage
def upload_media(file_path: str, job_id: str = "unknown") -> str:
    """
    Upload media file using configured host
    
    Args:
        file_path: Local file to upload
        job_id: Tracking ID
    
    Returns:
        str: Public URL to access file
    """
    host = get_media_host()
    return host.upload(file_path, job_id)

"""
Test Suite for Media Hosting

Tests for media hosting backends
"""

import pytest
from pathlib import Path
from utils.media_hosting import get_media_host, LocalFileHost
import os


class TestMediaHosting:
    """Test suite for media hosting service"""
    
    def test_local_file_host_initialization(self):
        """Test local file host initializes"""
        host = LocalFileHost("http://localhost:8000")
        assert host.base_url == "http://localhost:8000"
    
    def test_local_file_host_url_generation(self):
        """Test local file host generates URLs"""
        host = LocalFileHost("http://localhost:8000")
        
        # Create a temporary test file
        test_file = Path("test_media.mp4")
        test_file.write_text("test")
        
        try:
            url = host.upload(str(test_file), "test_job")
            assert url == "http://localhost:8000/test_media.mp4"
        finally:
            test_file.unlink()
    
    def test_get_media_host_without_config(self):
        """Test media host factory requires configuration"""
        # Clear any existing env vars
        old_s3 = os.getenv('S3_BUCKET_NAME')
        old_cloudinary = os.getenv('CLOUDINARY_URL')
        old_local = os.getenv('LOCAL_FILE_SERVER_URL')
        
        try:
            if 'S3_BUCKET_NAME' in os.environ:
                del os.environ['S3_BUCKET_NAME']
            if 'CLOUDINARY_URL' in os.environ:
                del os.environ['CLOUDINARY_URL']
            if 'LOCAL_FILE_SERVER_URL' in os.environ:
                del os.environ['LOCAL_FILE_SERVER_URL']
            
            with pytest.raises(ValueError, match="No media hosting configured"):
                get_media_host()
        finally:
            # Restore original env vars
            if old_s3:
                os.environ['S3_BUCKET_NAME'] = old_s3
            if old_cloudinary:
                os.environ['CLOUDINARY_URL'] = old_cloudinary
            if old_local:
                os.environ['LOCAL_FILE_SERVER_URL'] = old_local


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

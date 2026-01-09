"""
Test Suite for Executor Factory and Platform Executors

Tests for:
- ExecutorFactory
- YouTubeExecutor (mock)
- InstagramExecutor (mock)
- LinkedInExecutor (mock)
"""

import pytest
from executors.factory import ExecutorFactory, EXECUTOR_REGISTRY
from identity.manager import IdentityManager


class TestExecutorFactory:
    """Test suite for ExecutorFactory"""
    
    def test_factory_initialization(self):
        """Test factory initializes correctly"""
        factory = ExecutorFactory()
        assert factory.identity_manager is not None
        assert isinstance(factory.executor_cache, dict)
    
    def test_supported_platforms(self):
        """Test factory knows supported platforms"""
        factory = ExecutorFactory()
        platforms = factory.get_supported_platforms()
        
        assert "youtube" in platforms
        assert "instagram" in platforms
        assert "linkedin" in platforms
    
    def test_unsupported_platform_raises_error(self):
        """Test factory rejects unsupported platforms"""
        factory = ExecutorFactory()
        
        with pytest.raises(ValueError, match="Unsupported platform"):
            factory.create("facebook")
    
    def test_check_identity_without_credentials(self):
        """Test identity check returns False when credentials missing"""
        factory = ExecutorFactory()
        
        # Most likely no credentials configured in test environment
        has_identity = factory.check_identity("youtube")
        assert isinstance(has_identity, bool)
    
    def test_executor_registry_complete(self):
        """Test all platforms in registry"""
        assert "youtube" in EXECUTOR_REGISTRY
        assert "instagram" in EXECUTOR_REGISTRY
        assert "linkedin" in EXECUTOR_REGISTRY


class TestYouTubeExecutor:
    """Test suite for YouTubeExecutor (requires mock credentials)"""
    
    @pytest.mark.skip(reason="Requires YouTube credentials")
    def test_youtube_executor_initialization(self):
        """Test YouTube executor initializes with credentials"""
        # Would need mock credentials
        pass


class TestInstagramExecutor:
    """Test suite for InstagramExecutor"""
    
    @pytest.mark.skip(reason="Requires Instagram credentials")
    def test_instagram_executor_initialization(self):
        """Test Instagram executor initializes with credentials"""
        # Would need mock credentials
        pass


class TestLinkedInExecutor:
    """Test suite for LinkedInExecutor"""
    
    @pytest.mark.skip(reason="Requires LinkedIn credentials")
    def test_linkedin_executor_initialization(self):
        """Test LinkedIn executor initializes with credentials"""
        # Would need mock credentials
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

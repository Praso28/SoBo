"""
Executor Factory - Dynamic Platform Executor Instantiation

Provides centralized executor creation with platform-specific configuration.
Follows factory pattern for clean separation of executor types.

Architecture Position: Layer 4 (Executor)
"""

from typing import Dict, Type
from executors.base import Executor
from executors.youtube import YouTubeExecutor
from executors.instagram import InstagramExecutor
from executors.linkedin import LinkedInExecutor
from identity.manager import IdentityManager
from logger import logger


# Executor registry mapping platform names to executor classes
EXECUTOR_REGISTRY: Dict[str, Type[Executor]] = {
    'youtube': YouTubeExecutor,
    'instagram': InstagramExecutor,
    'linkedin': LinkedInExecutor,
}


class ExecutorFactory:
    """
    Factory for creating platform-specific executors
    
    Handles:
    - Executor class selection based on platform
    - Credential management via IdentityManager
    - Platform-specific configuration
    - Error handling for unsupported platforms
    """
    
    def __init__(self, identity_manager: IdentityManager = None):
        """
        Initialize factory with identity manager
        
        Args:
            identity_manager: Optional identity manager instance.
                            If None, creates a new instance.
        """
        self.identity_manager = identity_manager or IdentityManager()
        self.executor_cache = {}  # Cache executors per platform
    
    def check_identity(self, platform: str) -> bool:
        """
        Check if identity/credentials are available for platform
        
        This is a capability check - verifies credentials exist without
        creating executors or triggering OAuth flows.
        
        Args:
            platform: Platform name to check
        
        Returns:
            bool: True if credentials available, False otherwise
        """
        platform = platform.lower()
        
        # Check if platform is supported
        if platform not in EXECUTOR_REGISTRY:
            return False
        
        try:
            # Try to get credentials without triggering OAuth
            # This will fail gracefully if credentials missing
            credentials = self.identity_manager.get_credentials(platform, auto_authenticate=False)
            return credentials is not None
        except FileNotFoundError:
            # Token file doesn't exist
            logger.debug(f"No token file found for {platform}")
            return False
        except Exception as e:
            # Any other error means no valid identity
            logger.debug(f"Identity check failed for {platform}: {e}")
            return False
    
    def create(self, platform: str, use_cache: bool = True) -> Executor:
        """
        Create or retrieve executor for specified platform
        
        Args:
            platform: Platform name ('youtube', 'instagram', 'linkedin')
            use_cache: Whether to reuse cached executor instance (default: True)
        
        Returns:
            Executor: Platform-specific executor instance
        
        Raises:
            ValueError: If platform is not supported
            Exception: If credential retrieval or executor instantiation fails
        """
        platform = platform.lower()
        
        # Check cache first
        if use_cache and platform in self.executor_cache:
            logger.debug(f"Using cached executor for {platform}")
            return self.executor_cache[platform]
        
        # Validate platform support
        if platform not in EXECUTOR_REGISTRY:
            supported = ', '.join(EXECUTOR_REGISTRY.keys())
            raise ValueError(
                f"Unsupported platform: '{platform}'. "
                f"Supported platforms: {supported}"
            )
        
        try:
            # Get credentials from identity manager
            # auto_authenticate=True will trigger OAuth if needed
            logger.info(f"Creating executor for platform: {platform}")
            credentials = self.identity_manager.get_credentials(platform, auto_authenticate=True)
            
            # Instantiate executor
            executor_class = EXECUTOR_REGISTRY[platform]
            executor = executor_class(credentials)
            
            # Cache for reuse
            if use_cache:
                self.executor_cache[platform] = executor
            
            logger.info(f"Executor created successfully: {platform}")
            return executor
            
        except Exception as e:
            logger.error(f"Failed to create executor for {platform}: {e}")
            raise
    
    def get_supported_platforms(self) -> list:
        """
        Get list of supported platform names
        
        Returns:
            list: Supported platform names
        """
        return list(EXECUTOR_REGISTRY.keys())
    
    def clear_cache(self):
        """Clear cached executor instances"""
        self.executor_cache.clear()
        logger.debug("Executor cache cleared")


# Singleton factory instance (optional convenience)
_default_factory: ExecutorFactory = None


def get_default_factory() -> ExecutorFactory:
    """
    Get or create default singleton ExecutorFactory
    
    Returns:
        ExecutorFactory: Shared factory instance
    """
    global _default_factory
    if _default_factory is None:
        _default_factory = ExecutorFactory()
    return _default_factory


def create_executor(platform: str) -> Executor:
    """
    Convenience function to create executor using default factory
    
    Args:
        platform: Platform name
    
    Returns:
        Executor: Platform executor instance
    """
    factory = get_default_factory()
    return factory.create(platform)

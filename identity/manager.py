from identity.providers.youtube import YouTubeIdentityProvider
from identity.providers.instagram import InstagramIdentityProvider
from identity.providers.linkedin import LinkedInIdentityProvider

class IdentityManager:
    def __init__(self):
        self.providers = {
            "youtube": YouTubeIdentityProvider(),
            "instagram": InstagramIdentityProvider(),
            "linkedin": LinkedInIdentityProvider(),
        }

    def get_credentials(self, platform: str, auto_authenticate: bool = False):
        """
        Get credentials for platform
        
        Args:
            platform: Platform name ('youtube', 'instagram', 'linkedin')
            auto_authenticate: If True, trigger OAuth when credentials missing.
                             If False, raise exception instead.
        
        Returns:
            Credentials object for the platform
        
        Raises:
            ValueError: If platform not supported
            FileNotFoundError: If credentials missing and auto_authenticate=False
        """
        if platform not in self.providers:
            raise ValueError(f"No identity provider for platform '{platform}'")

        return self.providers[platform].get_credentials(auto_authenticate=auto_authenticate)

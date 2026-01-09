"""
Instagram Identity Provider - OAuth2 Authentication

Handles Instagram Graph API authentication:
1. App creation on Facebook Developer Portal
2. OAuth flow for access token
3. Instagram Business Account connection
4. Token refresh

Setup Steps:
1. Create Facebook App at developers.facebook.com
2. Add Instagram Graph API product
3. Configure OAuth redirect URIs
4. Get App ID and App Secret
5. Run authentication flow

Token Scopes Required:
- instagram_basic
- instagram_content_publish
- pages_read_engagement (for Page-Instagram connection)
"""

import os
import json
from pathlib import Path
from typing import Optional, Dict
from logger import logger


# Configuration
TOKEN_PATH = "identity/store/instagram_token.json"
CLIENT_ID_ENV = "INSTAGRAM_APP_ID"
CLIENT_SECRET_ENV = "INSTAGRAM_APP_SECRET"

# OAuth endpoints
OAUTH_AUTHORIZE_URL = "https://www.facebook.com/v19.0/dialog/oauth"
OAUTH_TOKEN_URL = "https://graph.facebook.com/v19.0/oauth/access_token"
OAUTH_EXCHANGE_URL = "https://graph.facebook.com/v19.0/oauth/access_token"  # Exchange short for long-lived

# Required scopes
SCOPES = [
    "instagram_basic",
    "instagram_content_publish", 
    "pages_read_engagement",
    "pages_show_list"
]


class InstagramIdentityProvider:
    """
    Instagram Graph API identity provider
    
    Manages OAuth flow and token persistence for Instagram Business Accounts.
    Tokens are long-lived (60 days) and can be refreshed.
    """
    
    def __init__(self):
        """Initialize Instagram identity provider"""
        self.app_id = os.getenv(CLIENT_ID_ENV)
        self.app_secret = os.getenv(CLIENT_SECRET_ENV)
        self.token_path = Path(TOKEN_PATH)
        
        # Ensure token directory exists
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
    
    def get_credentials(self, auto_authenticate: bool = False) -> Dict[str, str]:
        """
        Get Instagram credentials
        
        Args:
            auto_authenticate: If True, start OAuth flow when credentials missing.
                             If False, raise exception instead.
        
        Returns:
            dict: {
                "access_token": str,
                "instagram_account_id": str,
                "expires_at": int (optional)
            }
        
        Raises:
            FileNotFoundError: When credentials missing and auto_authenticate=False
            ValueError: When app credentials not configured
        """
        # Check for stored token
        if self.token_path.exists():
            try:
                with open(self.token_path, 'r') as f:
                    creds = json.load(f)
                
                # Validate credentials
                if self._validate_credentials(creds):
                    logger.info("Instagram credentials loaded from storage")
                    return creds
                else:
                    logger.warning("Stored Instagram credentials invalid")
            except Exception as e:
                logger.error(f"Failed to load Instagram credentials: {e}")
        
        # No valid credentials found
        if not auto_authenticate:
            raise FileNotFoundError(
                f"No valid Instagram credentials found at {self.token_path}. "
                "Run authentication flow first or pass auto_authenticate=True."
            )
        
        # Start OAuth flow
        return self._authenticate()
    
    def _validate_credentials(self, creds: Dict) -> bool:
        """
        Validate credential structure
        
        Args:
            creds: Credentials dictionary
        
        Returns:
            bool: True if valid, False otherwise
        """
        required_fields = ['access_token', 'instagram_account_id']
        return all(field in creds for field in required_fields)
    
    def _authenticate(self) -> Dict[str, str]:
        """
        Run OAuth authentication flow
        
        Returns:
            dict: New credentials
        
        Raises:
            ValueError: If app credentials not configured
            Exception: If OAuth flow fails
        """
        if not self.app_id or not self.app_secret:
            raise ValueError(
                f"Instagram app credentials not configured. Set environment variables:\n"
                f"  - {CLIENT_ID_ENV}\n"
                f"  - {CLIENT_SECRET_ENV}\n"
                "Get these from: https://developers.facebook.com/apps"
            )
        
        logger.info("Starting Instagram OAuth flow")
        
        # Step 1: Get authorization code
        print("\n" + "="*70)
        print("INSTAGRAM AUTHENTICATION")
        print("="*70)
        print("\n1. Visit this URL in your browser:\n")
        
        redirect_uri = "https://localhost"  # Can be any registered redirect URI
        scope_string = ",".join(SCOPES)
        
        auth_url = (
            f"{OAUTH_AUTHORIZE_URL}"
            f"?client_id={self.app_id}"
            f"&redirect_uri={redirect_uri}"
            f"&scope={scope_string}"
            f"&response_type=code"
        )
        
        print(auth_url)
        print("\n2. Authorize the app")
        print("3. Copy the 'code' parameter from the redirect URL\n")
        
        auth_code = input("Enter authorization code: ").strip()
        
        if not auth_code:
            raise ValueError("Authorization code required")
        
        # Step 2: Exchange code for access token
        import requests
        
        token_params = {
            'client_id': self.app_id,
            'client_secret': self.app_secret,
            'redirect_uri': redirect_uri,
            'code': auth_code
        }
        
        response = requests.get(OAUTH_TOKEN_URL, params=token_params)
        response.raise_for_status()
        
        token_data = response.json()
        short_lived_token = token_data['access_token']
        
        logger.info("Short-lived token obtained")
        
        # Step 3: Exchange short-lived for long-lived token (60 days)
        exchange_params = {
            'grant_type': 'fb_exchange_token',
            'client_id': self.app_id,
            'client_secret': self.app_secret,
            'fb_exchange_token': short_lived_token
        }
        
        response = requests.get(OAUTH_EXCHANGE_URL, params=exchange_params)
        response.raise_for_status()
        
        long_lived_data = response.json()
        access_token = long_lived_data['access_token']
        
        logger.info("Long-lived token obtained (60 days)")
        
        # Step 4: Get Instagram Business Account ID
        print("\n4. Getting Instagram Account ID...")
        
        # Get Facebook Pages
        pages_response = requests.get(
            "https://graph.facebook.com/v19.0/me/accounts",
            params={'access_token': access_token}
        )
        pages_response.raise_for_status()
        pages = pages_response.json().get('data', [])
        
        if not pages:
            raise Exception("No Facebook Pages found. Instagram must be connected to a Page.")
        
        # Get Instagram account from first page
        page_id = pages[0]['id']
        page_access_token = pages[0]['access_token']
        
        ig_response = requests.get(
            f"https://graph.facebook.com/v19.0/{page_id}",
            params={
                'fields': 'instagram_business_account',
                'access_token': page_access_token
            }
        )
        ig_response.raise_for_status()
        
        ig_account_id = ig_response.json().get('instagram_business_account', {}).get('id')
        
        if not ig_account_id:
            raise Exception(
                "No Instagram Business Account linked to Page. "
                "Connect an Instagram Business Account in Facebook Page settings."
            )
        
        # Step 5: Save credentials
        creds = {
            'access_token': access_token,
            'instagram_account_id': ig_account_id
        }
        
        with open(self.token_path, 'w') as f:
            json.dump(creds, f, indent=2)
        
        print(f"\nAuthentication successful!")
        print(f"Credentials saved to: {self.token_path}")
        print(f"Instagram Account ID: {ig_account_id}\n")
        
        logger.info("Instagram authentication complete")
        
        return creds


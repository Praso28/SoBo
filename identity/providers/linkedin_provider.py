"""
LinkedIn Identity Provider - OAuth2 Authentication

Handles LinkedIn API authentication:
1. App creation on LinkedIn Developer Portal
2. OAuth 2.0 flow for access token
3. Token refresh

Setup Steps:
1. Create LinkedIn App at https://www.linkedin.com/developers/apps
2. Add "Sign In with LinkedIn" and "Share on LinkedIn" products
3. Configure OAuth 2.0 redirect URLs
4. Get Client ID and Client Secret
5. Request API access if needed

Token Scopes Required:
- r_liteprofile (basic profile)
- w_member_social (post content)
- r_organization_social (if posting as organization)
"""

import os
import json
from pathlib import Path
from typing import Optional, Dict
from logger import logger


# Configuration
TOKEN_PATH = "identity/store/linkedin_token.json"
CLIENT_ID_ENV = "LINKEDIN_CLIENT_ID"
CLIENT_SECRET_ENV = "LINKEDIN_CLIENT_SECRET"

# OAuth endpoints
OAUTH_AUTHORIZE_URL = "https://www.linkedin.com/oauth/v2/authorization"
OAUTH_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"

# Required scopes
SCOPES = ["r_liteprofile", "w_member_social"]


class LinkedInIdentityProvider:
    """
    LinkedIn API identity provider
    
    Manages OAuth 2.0 flow and token persistence for LinkedIn publishing.
    LinkedIn tokens are typically valid for 60 days.
    """
    
    def __init__(self):
        """Initialize LinkedIn identity provider"""
        self.client_id = os.getenv(CLIENT_ID_ENV)
        self.client_secret = os.getenv(CLIENT_SECRET_ENV)
        self.token_path = Path(TOKEN_PATH)
        
        # Ensure token directory exists
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
    
    def get_credentials(self, auto_authenticate: bool = False) -> Dict[str, str]:
        """
        Get LinkedIn credentials
        
        Args:
            auto_authenticate: If True, start OAuth flow when credentials missing.
                             If False, raise exception instead.
        
        Returns:
            dict: {
                "access_token": str,
                "person_id": str (optional),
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
                    logger.info("LinkedIn credentials loaded from storage")
                    return creds
                else:
                    logger.warning("Stored LinkedIn credentials invalid")
            except Exception as e:
                logger.error(f"Failed to load LinkedIn credentials: {e}")
        
        # No valid credentials found
        if not auto_authenticate:
            raise FileNotFoundError(
                f"No valid LinkedIn credentials found at {self.token_path}. "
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
        return 'access_token' in creds
    
    def _authenticate(self) -> Dict[str, str]:
        """
        Run OAuth authentication flow
        
        Returns:
            dict: New credentials
        
        Raises:
            ValueError: If app credentials not configured
            Exception: If OAuth flow fails
        """
        if not self.client_id or not self.client_secret:
            raise ValueError(
                f"LinkedIn app credentials not configured. Set environment variables:\n"
                f"  - {CLIENT_ID_ENV}\n"
                f"  - {CLIENT_SECRET_ENV}\n"
                "Get these from: https://www.linkedin.com/developers/apps"
            )
        
        logger.info("Starting LinkedIn OAuth flow")
        
        # Step 1: Get authorization code
        print("\n" + "="*70)
        print("LINKEDIN AUTHENTICATION")
        print("="*70)
        print("\n1. Visit this URL in your browser:\n")
        
        redirect_uri = "https://localhost/callback"  # Must match app settings
        scope_string = " ".join(SCOPES)
        state = "random_state_string"  # Use random string in production
        
        auth_url = (
            f"{OAUTH_AUTHORIZE_URL}"
            f"?response_type=code"
            f"&client_id={self.client_id}"
            f"&redirect_uri={redirect_uri}"
            f"&scope={scope_string}"
            f"&state={state}"
        )
        
        print(auth_url)
        print("\n2. Authorize the app")
        print("3. Copy the 'code' parameter from the redirect URL\n")
        
        auth_code = input("Enter authorization code: ").strip()
        
        if not auth_code:
            raise ValueError("Authorization code required")
        
        # Step 2: Exchange code for access token
        import requests
        
        token_data = {
            'grant_type': 'authorization_code',
            'code': auth_code,
            'redirect_uri': redirect_uri,
            'client_id': self.client_id,
            'client_secret': self.client_secret
        }
        
        headers = {'Content-Type': 'application/x-www-form-urlencoded'}
        
        response = requests.post(OAUTH_TOKEN_URL, data=token_data, headers=headers)
        response.raise_for_status()
        
        token_response = response.json()
        access_token = token_response['access_token']
        expires_in = token_response.get('expires_in', 5184000)  # Default 60 days
        
        logger.info(f"Access token obtained (expires in {expires_in} seconds)")
        
        # Step 3: Get user profile (person ID)
        print("\n3. Getting LinkedIn profile...")
        
        profile_response = requests.get(
            "https://api.linkedin.com/v2/me",
            headers={'Authorization': f'Bearer {access_token}'}
        )
        profile_response.raise_for_status()
        
        person_id = profile_response.json().get('id')
        
        # Step 4: Save credentials
        creds = {
            'access_token': access_token,
            'person_id': person_id,
            'expires_in': expires_in
        }
        
        with open(self.token_path, 'w') as f:
            json.dump(creds, f, indent=2)
        
        print(f"\nAuthentication successful!")
        print(f"Credentials saved to: {self.token_path}")
        print(f"Person ID: {person_id}\n")
        
        logger.info("LinkedIn authentication complete")
        
        return creds

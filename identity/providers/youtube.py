import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN_PATH = "identity/store/tokens.json"
CLIENT_SECRET = "credentials.json"


class YouTubeIdentityProvider:
    def get_credentials(self, auto_authenticate: bool = False):
        """
        Get YouTube credentials
        
        Args:
            auto_authenticate: If True, trigger OAuth flow when credentials missing.
                             If False, raise exception instead.
        
        Returns:
            Credentials: Valid Google credentials
        
        Raises:
            FileNotFoundError: When credentials missing and auto_authenticate=False
            Exception: When credentials invalid and cannot be refreshed
        """
        creds = None

        if os.path.exists(TOKEN_PATH):
            creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                # Try to refresh existing credentials
                try:
                    creds.refresh(Request())
                    # Save refreshed credentials
                    os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
                    with open(TOKEN_PATH, "w") as token:
                        token.write(creds.to_json())
                except Exception as e:
                    if not auto_authenticate:
                        raise Exception(f"Failed to refresh credentials: {e}")
                    creds = None
            
            # If still no valid creds, check if we should authenticate
            if not creds:
                if not auto_authenticate:
                    raise FileNotFoundError(
                        f"No valid credentials found at {TOKEN_PATH}. "
                        "Run authentication flow first or pass auto_authenticate=True."
                    )
                
                # Trigger OAuth flow
                if not os.path.exists(CLIENT_SECRET):
                    raise FileNotFoundError(
                        f"Client secret file not found: {CLIENT_SECRET}. "
                        "Download from Google Cloud Console."
                    )
                
                flow = InstalledAppFlow.from_client_secrets_file(
                    CLIENT_SECRET, SCOPES
                )
                creds = flow.run_local_server(port=0)

                # Save new credentials
                os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
                with open(TOKEN_PATH, "w") as token:
                    token.write(creds.to_json())

        return creds

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
import json
import logging

from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from app.database import get_db
from app.models.settings import SystemSetting
from app.services.security import encrypt_string
from app.services.calendar import SCOPES
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/calendar", tags=["Google Calendar OAuth2"])

def get_oauth_flow() -> Flow:
    """
    Initializes the OAuth2 Flow object using variables from settings.
    """
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=400,
            detail="Google OAuth Client ID or Client Secret is not configured in .env."
        )

    client_config = {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_REDIRECT_URI]
        }
    }
    
    flow = Flow.from_client_config(
        client_config,
        scopes=SCOPES
    )
    flow.redirect_uri = settings.GOOGLE_REDIRECT_URI
    return flow

@router.get("/login")
def google_login():
    """
    Redirects the user to Google's OAuth2 consent page.
    Requests offline access to obtain a refresh token.
    """
    try:
        flow = get_oauth_flow()
        authorization_url, _ = flow.authorization_url(
            access_type="offline",
            prompt="select_account consent",
            include_granted_scopes="true"
        )
        return RedirectResponse(url=authorization_url)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating auth URL: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to generate Google auth URL: {str(e)}")

@router.get("/callback")
def google_callback(
    code: str = Query(...),
    state: str = Query(None),
    db: Session = Depends(get_db)
):
    """
    Receives authorization code from Google, exchanges it for credentials,
    extracts the connected user's email, and saves the tokens encrypted in the DB.
    """
    try:
        flow = get_oauth_flow()
        flow.fetch_token(code=code)
        credentials = flow.credentials

        # Retrieve connected email using OAuth2 userinfo service
        email = "Unknown Google Account"
        try:
            oauth_service = build("oauth2", "v2", credentials=credentials)
            user_info = oauth_service.userinfo().get().execute()
            email = user_info.get("email", email)
        except Exception as o_err:
            logger.warning(f"Could not retrieve user info email: {str(o_err)}")

        token_data = {
            "token": credentials.token,
            "refresh_token": credentials.refresh_token,
            "email": email
        }

        # Encrypt and save to database
        serialized = json.dumps(token_data)
        encrypted = encrypt_string(serialized)

        setting = db.query(SystemSetting).filter(SystemSetting.key == "google_oauth_token").first()
        if not setting:
            setting = SystemSetting(key="google_oauth_token", value=encrypted)
            db.add(setting)
        else:
            setting.value = encrypted

        db.commit()
        logger.info(f"Google Calendar OAuth token successfully saved for {email}.")

        # Redirect user back to settings dashboard with query params
        # This allows the React app to display a success toast and switch to the settings tab
        return RedirectResponse(url="/?tab=settings&google_connected=true")
    except Exception as e:
        logger.error(f"OAuth Callback exchange failure: {str(e)}")
        return RedirectResponse(url="/?tab=settings&google_error=true")

@router.post("/disconnect")
def google_disconnect(db: Session = Depends(get_db)):
    """
    Disconnects the Google account by deleting stored credentials.
    """
    setting = db.query(SystemSetting).filter(SystemSetting.key == "google_oauth_token").first()
    if not setting:
        raise HTTPException(status_code=400, detail="Google account is not connected.")

    db.delete(setting)
    db.commit()
    return {"status": "success", "message": "Google account successfully disconnected."}

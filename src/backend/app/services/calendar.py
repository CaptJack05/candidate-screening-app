import json
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta, timezone

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from app.models.settings import SystemSetting
from app.services.security import encrypt_string, decrypt_string
from app.config import settings

logger = logging.getLogger(__name__)

# Scopes required: calendar events and user email
SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/userinfo.email"
]

def get_google_credentials(db: Session) -> Optional[Credentials]:
    """
    Retrieves and decrypts stored Google OAuth credentials.
    Automatically refreshes credentials if expired and saves them back to DB.
    """
    setting = db.query(SystemSetting).filter(SystemSetting.key == "google_oauth_token").first()
    if not setting:
        return None

    try:
        decrypted = decrypt_string(setting.value)
        token_info = json.loads(decrypted)

        credentials = Credentials(
            token=token_info.get("token"),
            refresh_token=token_info.get("refresh_token"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.GOOGLE_CLIENT_ID,
            client_secret=settings.GOOGLE_CLIENT_SECRET
        )

        if credentials.expired and credentials.refresh_token:
            logger.info("Google OAuth token expired. Refreshing...")
            credentials.refresh(Request())
            
            # Save refreshed credentials
            refreshed_info = {
                "token": credentials.token,
                "refresh_token": credentials.refresh_token or token_info.get("refresh_token"),
                "email": token_info.get("email") # Preserve cached email
            }
            setting.value = encrypt_string(json.dumps(refreshed_info))
            db.commit()

        return credentials
    except Exception as e:
        logger.error(f"Error loading or refreshing Google credentials: {str(e)}")
        return None

def create_calendar_event(
    db: Session,
    candidate_name: str,
    candidate_email: str,
    job_title: str,
    scheduled_at: datetime,
    duration_minutes: int = 45
) -> Optional[Dict[str, str]]:
    """
    Creates a Google Calendar event with Google Meet enabled.
    Returns a dict with 'event_id' and 'meet_link', or None on failure.
    """
    credentials = get_google_credentials(db)
    if not credentials:
        logger.error("No active Google OAuth credentials found for calendar scheduling.")
        return None

    try:
        service = build("calendar", "v3", credentials=credentials)
        
        # Ensure timezone-aware datetime or default to UTC
        start_time = scheduled_at
        if start_time.tzinfo is None:
            start_time = start_time.replace(tzinfo=timezone.utc)
            
        end_time = start_time + timedelta(minutes=duration_minutes)

        event_body = {
            "summary": f"Technical Interview: {candidate_name} - {job_title}",
            "description": f"Candidate Screening Interview with {candidate_name} for the '{job_title}' position.\nGenerated automatically via Visl AI screening platform.",
            "start": {
                "dateTime": start_time.isoformat(),
                "timeZone": "UTC"
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": "UTC"
            },
            "attendees": [
                {"email": candidate_email}
            ],
            "conferenceData": {
                "createRequest": {
                    "requestId": f"meet_{uuid_timestamp()}",
                    "conferenceSolutionKey": {"type": "hangoutsMeet"}
                }
            }
        }

        logger.info(f"Creating Google Calendar event for candidate {candidate_email}")
        event = service.events().insert(
            calendarId="primary",
            body=event_body,
            conferenceDataVersion=1
        ).execute()

        event_id = event.get("id")
        
        # Locate Google Meet video conference link
        meet_link = None
        conference_data = event.get("conferenceData", {})
        entry_points = conference_data.get("entryPoints", [])
        for entry in entry_points:
            if entry.get("entryPointType") == "video":
                meet_link = entry.get("uri")
                break

        # Fallback to general event HTML link if no Meet link is found
        if not meet_link:
            meet_link = event.get("htmlLink")

        return {
            "event_id": event_id,
            "meet_link": meet_link
        }
    except Exception as e:
        logger.error(f"Failed to create Google Calendar event: {str(e)}")
        return None

def uuid_timestamp() -> str:
    """Helper to generate unique requestId for conferencing requests"""
    import uuid
    return str(uuid.uuid4())[:18]

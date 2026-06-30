from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
import json
import smtplib

from app.database import get_db
from app.models.settings import SystemSetting
from app.services.security import encrypt_string, decrypt_string

router = APIRouter(prefix="/api/settings", tags=["Settings"])

class SMTPSettings(BaseModel):
    host: str
    port: int
    username: str
    password: str
    sender_email: str

@router.post("/smtp")
def save_smtp_settings(config: SMTPSettings, db: Session = Depends(get_db)):
    """
    Saves SMTP credentials encrypted in the database.
    """
    try:
        config_dict = config.model_dump()
        serialized = json.dumps(config_dict)
        encrypted = encrypt_string(serialized)
        
        # Save to database
        setting = db.query(SystemSetting).filter(SystemSetting.key == "smtp_config").first()
        if not setting:
            setting = SystemSetting(key="smtp_config", value=encrypted)
            db.add(setting)
        else:
            setting.value = encrypted
            
        db.commit()
        return {"status": "success", "message": "SMTP settings saved successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save settings: {str(e)}")

@router.get("/smtp")
def get_smtp_settings(db: Session = Depends(get_db)):
    """
    Retrieves SMTP settings, masking the password.
    """
    setting = db.query(SystemSetting).filter(SystemSetting.key == "smtp_config").first()
    if not setting:
        return {
            "configured": False,
            "host": "",
            "port": 587,
            "username": "",
            "sender_email": ""
        }
        
    try:
        decrypted = decrypt_string(setting.value)
        config_dict = json.loads(decrypted)
        # Mask password
        config_dict["password"] = "••••••••"
        config_dict["configured"] = True
        return config_dict
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to load and decrypt SMTP settings.")

@router.post("/smtp/test")
def test_smtp_connection(config: SMTPSettings):
    """
    Validates the SMTP credentials by attempting a connection handshake.
    """
    try:
        # SMTP connection handshake check
        server = smtplib.SMTP(config.host, config.port, timeout=10.0)
        server.ehlo()
        if config.port == 587 or "starttls" in config.host.lower():
            server.starttls()
            server.ehlo()
        server.login(config.username, config.password)
        server.quit()
        return {"status": "success", "message": "Successfully connected and authenticated with SMTP server."}
    except Exception as e:
        return {"status": "error", "message": f"SMTP Authentication failed: {str(e)}"}


@router.get("/status")
def get_integration_status(db: Session = Depends(get_db)):
    """
    Returns high-level configuration status for all integrations (SMTP, Google OAuth).
    Used by the frontend settings page to show connected/disconnected badges.
    """
    smtp_setting = db.query(SystemSetting).filter(SystemSetting.key == "smtp_config").first()
    google_setting = db.query(SystemSetting).filter(SystemSetting.key == "google_oauth_token").first()

    smtp_configured = False
    smtp_host = ""
    if smtp_setting:
        try:
            decrypted = decrypt_string(smtp_setting.value)
            config_dict = json.loads(decrypted)
            smtp_configured = bool(config_dict.get("host"))
            smtp_host = config_dict.get("host", "")
        except Exception:
            pass

    google_connected = False
    google_email = ""
    if google_setting:
        try:
            decrypted = decrypt_string(google_setting.value)
            token_dict = json.loads(decrypted)
            google_connected = True
            google_email = token_dict.get("email", "Connected Account")
        except Exception:
            # Fallback if decryption fails or format is old
            google_connected = True

    return {
        "smtp": {
            "configured": smtp_configured,
            "host": smtp_host
        },
        "google_oauth": {
            "connected": google_connected,
            "email": google_email
        }
    }

@router.post("/reset")
def reset_project(db: Session = Depends(get_db)):
    """
    Resets the database and populates it with the default job description and candidate dataset.
    """
    import os
    import csv
    from app.models.job import Job
    from app.models.candidate import Candidate
    from app.models.evaluation import Evaluation
    from app.models.github_analysis import GitHubAnalysis
    from app.models.settings import SystemSetting

    try:
        # 1. Clear all existing data
        db.query(Evaluation).delete()
        db.query(GitHubAnalysis).delete()
        db.query(Candidate).delete()
        db.query(Job).delete()
        db.query(SystemSetting).delete()
        db.commit()

        # 2. Seed default Job Description
        description_text = (
            "About myNachiketa\n"
            "myNachiketa is India's only D2C brand that develops products to bring the knowledge of Gita & Vedas to children. "
            "We design innovative products in the form of videos, books, games, workshops, etc. and market them through Youtube, Instagram, and Amazon.\n\n"
            "Role: GTM Engineering Intern\n"
            "As a GTM Engineering Intern, you will design, build, and optimize the AI-driven systems behind myNachiketa's go-to-market engine. "
            "You will leverage LLMs, AI agents, automation tools, APIs, and data systems to improve efficiency, personalization, decision-making, "
            "and growth across platforms such as Amazon, Flipkart, Meesho, Meta, Shiprocket, Delhivery, and other e-commerce channels.\n\n"
            "Responsibilities:\n"
            "- Build AI-Powered GTM Infrastructure: Design and develop workflows across marketing, sales, operations, and content.\n"
            "- Strategic Automation: Develop AI agents and automated workflows to reduce manual work across teams.\n"
            "- Analytics & Conversion Optimization: Create dashboards and monitoring systems that surface actionable insights.\n"
            "- Cross-Functional Collaboration: Work closely with Marketing, Sales, Product, and Operations teams.\n\n"
            "Key Requirements:\n"
            "- Strong interest in AI, automation, growth, and technology.\n"
            "- Understanding of APIs, data workflows, and automation platforms.\n"
            "- Strong problem-solving and analytical skills.\n\n"
            "Preferred Skills:\n"
            "- Experience with LLMs such as GPT, Claude, Gemini, or open-source models.\n"
            "- Understanding of e-commerce ecosystems and marketplace operations (Preferred).\n"
            "- Experience with SQL, dashboards, or data visualization tools (Preferred).\n\n"
            "Salary: 20k/month\n"
            "Period: 2-3months\n"
            "Location: Gurgaon, Haryana"
        )
        
        default_job = Job(
            title="GTM Engineering - Intern",
            description=description_text
        )
        db.add(default_job)
        db.commit()
        db.refresh(default_job)

        # 3. Seed default candidates from CSV file
        backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        project_root = os.path.dirname(backend_dir)
        csv_path = os.path.join(project_root, "test_data", "sample_candidates.csv")
        
        if os.path.exists(csv_path):
            with open(csv_path, mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    cgpa_val = None
                    if row.get("cgpa") and row.get("cgpa").strip().lower() != "none":
                        try:
                            cgpa_val = float(row.get("cgpa"))
                        except ValueError:
                            pass
                            
                    github_val = row.get("github")
                    if github_val and (github_val.strip().lower() == "none" or github_val.strip() == ""):
                        github_val = None
                        
                    candidate = Candidate(
                        name=row.get("name"),
                        email=row.get("email"),
                        college=row.get("college"),
                        branch=row.get("branch"),
                        cgpa=cgpa_val,
                        github_url=github_val,
                        resume_drive_link=row.get("resume"),
                        status="UPLOADED",
                        job_id=default_job.id
                    )
                    db.add(candidate)
            db.commit()

        return {"status": "success", "message": "Project successfully reset to default state."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to reset project: {str(e)}")

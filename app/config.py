import os
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
PLAYBOOK_DIR = APP_DIR / "playbooks"
TEMPLATE_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"


class Settings:
    app_name: str = os.getenv("APP_NAME", "OpsPilot")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/opspilot.db")
    ssh_host: str = os.getenv("SSH_HOST", "127.0.0.1")
    ssh_port: int = int(os.getenv("SSH_PORT", "2222"))
    ssh_username: str = os.getenv("SSH_USERNAME", "opspilot")
    ssh_password: str = os.getenv("SSH_PASSWORD", "")
    ssh_timeout_seconds: int = int(os.getenv("SSH_TIMEOUT_SECONDS", "10"))
    approval_actor: str = os.getenv("APPROVAL_ACTOR", "ops-admin")
    alert_webhook_url: str = os.getenv("ALERT_WEBHOOK_URL", "")
    alert_webhook_platform: str = os.getenv("ALERT_WEBHOOK_PLATFORM", "discord").lower()
    alert_telegram_chat_id: str = os.getenv("ALERT_TELEGRAM_CHAT_ID", "")


settings = Settings()

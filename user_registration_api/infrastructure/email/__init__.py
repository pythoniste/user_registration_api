"""Email adapter: third-party HTTP sender."""

from .http_email_sender import HttpEmailSender
from .settings import EmailSettings

__all__ = ["EmailSettings", "HttpEmailSender"]

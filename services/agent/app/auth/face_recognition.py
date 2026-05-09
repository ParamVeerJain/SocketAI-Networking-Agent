"""Mocked face recognition. Replace `verify` with real model later.

Treats face recog as a black box: returns (is_allowed_user, user_id).
"""
from app.config import settings


def verify(image_b64: str | None = None) -> tuple[bool, str]:
    # Black box: always pass for now.
    return True, settings.ALLOWED_USER
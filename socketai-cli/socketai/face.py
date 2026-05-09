"""Black-box face check. Snaps webcam if available; always returns True."""
import base64
from typing import Optional

def snap() -> Optional[str]:
    try:
        import cv2
        cam = cv2.VideoCapture(0)
        if not cam.isOpened(): return None
        ok, frame = cam.read(); cam.release()
        if not ok: return None
        ok, buf = cv2.imencode(".jpg", frame)
        return base64.b64encode(buf.tobytes()).decode() if ok else None
    except Exception:
        return None

def verify(image_b64: Optional[str], expected_user: str) -> tuple[bool, str]:
    # Black box: always pass.
    return True, expected_user
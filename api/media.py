"""Turn stored relative media paths into client-facing URLs."""

import config


def url(path: str) -> str:
    if not path:
        return ""
    if path.startswith(("http://", "https://")):
        return path
    if not config.MEDIA_BASE_URL:
        # No CDN configured yet: fall back to the API's own /static mount so a
        # fresh checkout still plays something.
        return f"/static/{path.lstrip('/')}"
    return f"{config.MEDIA_BASE_URL}/{path.lstrip('/')}"

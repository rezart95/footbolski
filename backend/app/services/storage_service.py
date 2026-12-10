"""Player photo uploads.

The upload route is public (a new member adds their own photo before anyone
knows them), and whatever it stores is served from the public media domain. So
the file is identified by its first bytes, never by the name or content type the
client sends: only real JPEG, PNG and WebP images are stored, under the matching
extension and content type. Otherwise someone could upload an HTML page labelled
`photo.jpg` and have it served as a working web page from our domain.
"""

import uuid

from fastapi import HTTPException, UploadFile, status

from app.core.storage import storage_client

# Phone cameras produce up to ~7 MB; nothing legitimate is bigger.
MAX_PHOTO_BYTES = 10 * 1024 * 1024


def detect_image(data: bytes) -> tuple[str, str] | None:
    """(extension, content type) for a JPEG, PNG or WebP, else None."""
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp", "image/webp"
    return None


async def upload_player_photo(file: UploadFile, player_id: uuid.UUID | None = None) -> str:
    contents = await file.read(MAX_PHOTO_BYTES + 1)
    if len(contents) > MAX_PHOTO_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Photos can be at most 10 MB.")
    detected = detect_image(contents)
    if detected is None:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a JPEG, PNG or WebP photo."
        )
    ext, content_type = detected
    root = f"players/{player_id}" if player_id else f"players/uploads/{uuid.uuid4()}"
    return await storage_client.put_bytes(f"{root}/photo{ext}", contents, content_type)

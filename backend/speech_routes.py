"""Session-bound audio conversion without automatic tool execution."""

from collections import deque
from time import monotonic
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend.auth_routes import guard_write
from backend.booking_routes import Actor
from backend.models import Role
from backend.speech import (
    FORMATS, MAX_AUDIO, SpeechProvider, SpeechText, get_speech_provider, matches_audio,
)

router = APIRouter(prefix="/api/speech", tags=["Speech"], dependencies=[Depends(guard_write)])
_recent: deque[tuple[float, UUID]] = deque()


async def authorized_provider(user: Actor) -> SpeechProvider:
    if user.role not in (Role.kisan, Role.vyapari):
        raise HTTPException(403, "Access denied")
    # Single-worker development budget. No awaits between checking and reserving.
    now = monotonic()
    while _recent and _recent[0][0] <= now - 60:
        _recent.popleft()
    if len(_recent) >= 60 or sum(uid == user.id for _, uid in _recent) >= 10:
        raise HTTPException(429, "Speech limit reached", headers={"Retry-After": "60"})
    provider = get_speech_provider()
    _recent.append((now, user.id))
    return provider


Provider = Annotated[SpeechProvider, Depends(authorized_provider)]
BINARY = {"schema": {"type": "string", "format": "binary"}}


@router.post("/synthesize", response_class=Response,
             responses={200: {"content": {"audio/mpeg": BINARY}}})
async def synthesize(message: SpeechText, provider: Provider) -> Response:
    return Response(await provider.synthesize(message), media_type="audio/mpeg")


@router.post("/transcribe", openapi_extra={"requestBody": {
    "required": True, "content": {media: BINARY for media in FORMATS},
}})
async def transcribe(request: Request, provider: Provider) -> SpeechText:
    media = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if media not in FORMATS:
        raise HTTPException(415, "Expected WAV, WebM or MP3")
    audio = bytearray()
    async for chunk in request.stream():
        if len(audio) + len(chunk) > MAX_AUDIO:
            raise HTTPException(413, "Audio exceeds 5 MiB")
        audio.extend(chunk)
    if not matches_audio(audio, media):
        raise HTTPException(422, "Invalid audio container")
    return await provider.transcribe(bytes(audio), media)

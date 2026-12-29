"""One authenticated, interruptible speech conversion per WebSocket."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import aclosing, suppress
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.auth import Identity, resolve_session
from backend.auth_routes import COOKIE
from backend.database import engine
from backend.speech import SpeechError, SpeechProvider, SpeechText
from backend.speech_fallback import MAX_PCM, is_local
from backend.speech_routes import authorized_provider

router = APIRouter()
_active: set[UUID] = set()


class Listen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["transcribe"]
    account_id: UUID


class Speak(SpeechText):
    type: Literal["synthesize"]
    account_id: UUID


START = TypeAdapter(Annotated[Listen | Speak, Field(discriminator="type")])


class InvalidStream(Exception):
    pass


def identity(token: str) -> Identity | None:
    with Session(engine) as db:
        return resolve_session(db, token)


async def receive(ws: WebSocket) -> dict:
    event = await ws.receive()
    if event["type"] == "websocket.disconnect":
        raise WebSocketDisconnect()
    return event


async def input_loop(ws: WebSocket, queue: asyncio.Queue[bytes | None], listening: bool) -> None:
    total = 0
    while True:
        event = await receive(ws)
        if not listening:
            raise InvalidStream()
        if event.get("text") == "end" and total:
            await queue.put(None)
            listening = False
            continue
        frame = event.get("bytes")
        if not frame or len(frame) % 2 or not 640 <= len(frame) <= 16000:
            raise InvalidStream()
        total += len(frame)
        if total > MAX_PCM:
            raise InvalidStream()
        await queue.put(frame)


async def convert(ws: WebSocket, provider: SpeechProvider, start: Speak | Listen,
                  queue: asyncio.Queue[bytes | None], user: Identity) -> None:
    async def frames() -> AsyncIterator[bytes]:
        while (frame := await queue.get()) is not None:
            yield frame

    async def partial(message: SpeechText) -> None:
        await ws.send_json({"type": "partial", "text": message.text})

    if isinstance(start, Speak):
        async with aclosing(provider.stream_audio(SpeechText(text=start.text))) as chunks:
            first = True
            async for chunk in chunks:
                if first and is_local(provider):
                    await ws.send_json({"type": "fallback", "provider": "local"})
                first = False
                await ws.send_bytes(chunk)
        await ws.send_json({"type": "done"})
    else:
        message = await provider.stream_text(frames(), partial)
        if await run_in_threadpool(identity, ws.cookies[COOKIE]) != user:
            raise InvalidStream()
        if is_local(provider):
            await ws.send_json({"type": "fallback", "provider": "local"})
        await ws.send_json({"type": "final", "text": message.text})


async def monitor_session(token: str, user: Identity) -> None:
    while True:
        await asyncio.sleep(3)
        if await run_in_threadpool(identity, token) != user:
            raise InvalidStream()


async def interact(ws: WebSocket, user: Identity, start: Listen | Speak) -> None:
    if user.id in _active:
        raise HTTPException(429)
    provider = await authorized_provider(user)
    _active.add(user.id)
    try:
        await ws.send_json({"type": "ready"})
        queue = asyncio.Queue[bytes | None](maxsize=8)
        reader = asyncio.create_task(input_loop(ws, queue, isinstance(start, Listen)))
        worker = asyncio.create_task(convert(ws, provider, start, queue, user))
        monitor = asyncio.create_task(monitor_session(ws.cookies[COOKIE], user))
        tasks = (reader, worker, monitor)
        try:
            finished, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in finished:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        _active.discard(user.id)


@router.websocket("/api/speech/stream")
async def voice(ws: WebSocket) -> None:
    scheme = "https" if ws.url.scheme == "wss" else "http"
    if (ws.headers.getlist("origin") != [f"{scheme}://{ws.url.netloc}"]
            or not ws.cookies.get(COOKIE)):
        await ws.close(code=1008)
        return
    code = 1000
    try:
        user = await run_in_threadpool(identity, ws.cookies[COOKIE])
        if user is None:
            raise InvalidStream()
        await ws.accept()
        async with asyncio.timeout(5):
            raw = (await receive(ws)).get("text")
            if not raw or len(raw) > 4096:
                raise InvalidStream()
            start = START.validate_json(raw)
            if start.account_id != user.id:
                raise InvalidStream()
        async with asyncio.timeout(45):
            await interact(ws, user, start)
    except WebSocketDisconnect:
        return
    except (InvalidStream, ValidationError):
        code = 1008
    except HTTPException as exc:
        code = 1013 if exc.status_code == 429 else 1008
    except (TimeoutError, SpeechError, SQLAlchemyError):
        code = 1011
    with suppress(WebSocketDisconnect, OSError):
        await ws.close(code=code)

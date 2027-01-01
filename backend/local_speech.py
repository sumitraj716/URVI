"""Optional local speech worker. No provider keys or user data in process arguments."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError

from backend.speech import MAX_AUDIO, SpeechError, SpeechText, SpeechUnavailable, matches_audio

ROOT = Path(__file__).resolve().parents[1] / ".local/speech"
PYTHON = ROOT / "venv/bin/python"
WORKER = Path(__file__).with_name("speech_worker.py")
FORMATS = {"audio/wav": "wav", "audio/mpeg": "mp3", "audio/webm": "webm", "audio/pcm": "pcm"}
_slots = asyncio.Semaphore(2)


def installed() -> bool:
    return PYTHON.is_file() and (ROOT / "ggml-small.bin").is_file()


async def _run(data: bytes, *command: str) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        *command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL, env={"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"},
    )
    try:
        result, _ = await proc.communicate(data)
        if proc.returncode or len(result) > MAX_AUDIO:
            raise SpeechUnavailable()
        return result
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()


async def _convert(data: bytes, mode: str) -> bytes:
    try:
        async with asyncio.timeout(12), _slots:
            if mode == "encode":
                with TemporaryDirectory() as directory:
                    path = Path(directory) / "speech.wav"
                    await _say(data, path)
                    if path.stat().st_size > MAX_AUDIO:
                        raise SpeechUnavailable()
                    data = path.read_bytes()
            return await _run(data, str(PYTHON), "-I", str(WORKER), mode)
    except (OSError, TimeoutError):
        raise SpeechUnavailable() from None


async def _say(data: bytes, path: Path) -> None:
    voices = await _run(b"", "/usr/bin/say", "-v", "?")
    if not any(line.startswith(b"Lekha ") and b"hi_IN" in line for line in voices.splitlines()):
        raise SpeechUnavailable()
    await _run(data, "/usr/bin/say", "-v", "Lekha", "-r", "155", "--file-format=WAVE",
               "--data-format=LEI16@16000", "-o", str(path))


class LocalSpeech:
    async def synthesize(self, message: SpeechText) -> bytes:
        if "[[" in message.text or "\x00" in message.text:
            raise SpeechError()
        audio = await _convert(message.text.encode(), "encode")
        if not matches_audio(audio, "audio/mpeg"):
            raise SpeechError()
        return audio

    async def transcribe(self, audio: bytes, media: str) -> SpeechText:
        raw = await _convert(audio, FORMATS[media])
        try:
            return SpeechText(text=raw.decode("utf-8"))
        except (UnicodeError, ValidationError):
            raise SpeechError() from None

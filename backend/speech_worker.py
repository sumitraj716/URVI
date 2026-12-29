"""One local conversion per isolated process. Only stdin/stdout carry content."""

import io
import sys
from pathlib import Path

import av
import numpy as np

MODEL = Path(__file__).resolve().parents[1] / ".local/speech/ggml-small.bin"


def decode(data: bytes, fmt: str) -> np.ndarray:
    if fmt == "pcm":
        return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768
    samples = []
    size = 0
    resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
    with av.open(io.BytesIO(data), format=fmt, options={"protocol_whitelist": "pipe"}) as src:
        for frame in src.decode(audio=0):
            for out in resampler.resample(frame):
                size += out.samples
                if size > 30 * 16000:
                    raise ValueError()
                samples.append(out.to_ndarray().flatten())
        samples.extend(out.to_ndarray().flatten() for out in resampler.resample(None))
    return np.concatenate(samples)


def transcribe(data: bytes, fmt: str) -> bytes:
    from pywhispercpp.model import Model

    audio = decode(data, fmt)
    if not 1600 <= audio.size <= 30 * 16000 or not np.isfinite(audio).all():
        raise ValueError()
    if np.max(np.abs(audio)) < 0.001 or not MODEL.is_file():
        raise ValueError()
    engine = Model(str(MODEL), context_params={"use_gpu": False}, n_threads=4,
                   language="hi", translate=False, print_progress=False, print_realtime=False)
    vocabulary = "हिंदी में बातचीत। खाद, यूरिया, डीएपी, पोटाश, बोरी, स्टॉक, बिक्री।"
    segments = engine.transcribe(audio, initial_prompt=vocabulary, no_context=True)
    text = " ".join(segment.text.strip() for segment in segments)
    if not text or vocabulary in text:
        raise ValueError()
    return text.encode()


def encode(data: bytes) -> bytes:
    output = io.BytesIO()
    with av.open(io.BytesIO(data), format="wav") as src, av.open(output, "w", format="mp3") as dest:
        stream = dest.add_stream("libmp3lame", rate=44100)
        stream.cctx.layout = "mono"
        stream.cctx.bit_rate = 128000
        for frame in src.decode(audio=0):
            for packet in stream.encode(frame):
                dest.mux(packet)
        for packet in stream.encode(None):
            dest.mux(packet)
    return output.getvalue()


if __name__ == "__main__":
    mode = sys.argv[1]
    payload = sys.stdin.buffer.read()
    result = encode(payload) if mode == "encode" else transcribe(payload, mode)
    sys.stdout.buffer.write(result)

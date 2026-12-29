"""Fixed synthetic examples only. Never execute a tool or print a transcript."""

import argparse
import asyncio
from dataclasses import dataclass
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from backend.agents.conversation import Memory, Turn, details
from backend.agents.language import Style
from backend.agents.vyapari_intent import topic_words
from backend.auth import Identity
from backend.models import Role
from backend.sales import Period
from backend.speech import SpeechError, SpeechText
from backend.speech_fallback import configured_speech, is_local


@dataclass(frozen=True)
class Example:
    role: Role
    style: Style
    phrase: str
    product: str
    bags: int | None = None
    period: Period | None = None


CASES = (
    Example(Role.kisan, "hindi", "डी ए पी की दो बोरियाँ बुक कर दीजिए।", "dap", bags=2),
    Example(Role.kisan, "bhojpuri", "हमरा खातिर दू बोरी यूरिया बुक कर दीं।", "urea", bags=2),
    Example(Role.kisan, "hinglish", "Potash ki teen bori book kar do.", "potash", bags=3),
    Example(Role.vyapari, "hindi", "आज यूरिया की कितनी बिक्री हुई?", "urea", period="today"),
    Example(Role.vyapari, "bhojpuri", "आजु डीएपी के केतना बिक्री भइल बा?", "dap", period="today"),
    Example(Role.vyapari, "hinglish", "Aaj NPK ki sales kitni hui?", "npk", period="today"),
)


def differences(case: Example, text: str) -> list[str]:
    """Compare local interpretation only, before any graph, database or model call."""
    actor = Identity(id=uuid4(), username="example", role=case.role)
    state = Memory()
    try:
        details(state, Turn(message=text), actor)
    except (ValidationError, HTTPException):
        return ["rejected"]
    fields = state.fields
    checks = {
        "style": state.language == case.style,
        "product": fields.product == case.product,
        "action": fields.action == ("book" if case.bags else None),
        "bags": fields.bags == case.bags,
        "period": state.period == case.period,
    }
    if case.role == Role.vyapari:
        checks["sales_word"] = bool({"बिक्री", "sales", "bikri", "सेल्स"} & set(topic_words(text)))
    return [label for label, ok in checks.items() if not ok]


async def evaluate(live: bool) -> int:
    failed = 0
    for case in CASES:
        text = case.phrase
        if live:
            speaker, listener = configured_speech(), configured_speech()
            audio = await speaker.synthesize(SpeechText(text=text))
            text = (await listener.transcribe(audio, "audio/mpeg")).text
            if is_local(speaker) or is_local(listener):
                print("Local conversion used", flush=True)
        issues = differences(case, text)
        failed += bool(issues)
        print(case.role, case.style, ", ".join(issues) or "pass", flush=True)
    print(f"{len(CASES) - failed}/{len(CASES)} matched")
    return int(bool(failed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use six speech round trips (hosted calls use credits)")
    try:
        raise SystemExit(asyncio.run(evaluate(parser.parse_args().live)))
    except SpeechError:
        raise SystemExit("Speech conversion unavailable. Evaluation incomplete.") from None

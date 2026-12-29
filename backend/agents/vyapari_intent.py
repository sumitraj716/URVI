"""Classify only recognized shop terms. Resolve report filters locally."""

import re
from typing import Literal, cast, get_args

from backend.agents.language import ADVICE, BHOJPURI, PRODUCTS, select_words
from backend.llm import ChatProvider, ChatRequest, Message, ProviderError
from backend.sales import Period

Intent = Literal["inventory", "low_stock", "bookings", "sales", "help"]
Status = Literal["pending", "accepted", "ready", "collected", "rejected", "cancelled"]
STATUSES: dict[Status, set[str]] = {
    "pending": {"pending", "पेंडिंग", "लंबित"},
    "accepted": {"accepted", "स्वीकृत"},
    "ready": {"ready", "तैयार"},
    "collected": {"collected"},
    "rejected": {"rejected"},
    "cancelled": {"cancelled", "canceled", "रद्द"},
}
TOPICS = set("""
my show check shop today total how much many last days week month all time
inventory stock bags available reserved balance remaining price quantity fertilizer
low alert alerts threshold shortage empty out running short khatam kam bacha
booking bookings order orders requests status pickup collection history new
sales sale sold revenue gross walk counter bikri bika kitna kitni kitne aaj
add remove receive update change accept reject mark collect record confirm
आज आजु कितना कितनी कितने कुल दुकान स्टॉक खाद बोरी पैकेट बचा बाकी दाम उपलब्ध कम खत्म कमी
बुकिंग ऑर्डर पिकअप स्थिति नई नया आया आई बिक्री बिका बिकी बेचा बेची सेल हिसाब
जोड़ो घटाओ बढ़ाओ बेचो मंजूर करो करें दिखाओ बताओ हफ्ते दिन महीना
""".split()) | ADVICE | BHOJPURI | set().union(*STATUSES.values()) | {
    alias for names in PRODUCTS.values() for alias in names
}

RULES = """Classify an Indian fertilizer retailer's topic words with exactly one label.
inventory = available or reserved stock, prices, stock adjustments.
low_stock = shortage, low stock alerts or packs running out.
bookings = orders, booking requests, acceptance, rejection, readiness or pickup.
sales = sales, gross revenue, bags sold or recording a sale.
help = unclear or unrelated. Output only the lowercase label.
Examples: 'यूरिया स्टॉक कितना' -> inventory, 'कम स्टॉक' -> low_stock,
'आज बिक्री' -> sales, 'pending booking' -> bookings.
Respond with one of inventory, low_stock, bookings, sales, help. No punctuation."""


def topic_words(text: str) -> list[str]:
    return select_words(text, TOPICS)


def reporting_period(text: str) -> Period | None:
    text = text.lower()
    if re.search(r"\b7\s*(?:d(?:ays?)?|दिन)|सात दिन", text):
        return "7d"
    if re.search(r"\b30\s*(?:d(?:ays?)?|दिन)|तीस दिन", text):
        return "30d"
    if re.search(r"\ball time\b|अब तक|शुरू से", text):
        return "all"
    if re.search(r"\btoday\b|\baaj\b|आज", text):
        return "today"
    return None


def unsupported_period(text: str) -> bool:
    return bool(re.search(
        r"\b(yesterday|tomorrow|kal|week|month|year|days?)\b|कल|हफ्ते|महीने|महीना|साल|दिन|\b\d+d\b",
        text.lower(),
    ))


async def classify(provider: ChatProvider, words: list[str]) -> Intent:
    reply = await provider.chat(ChatRequest(messages=(
        Message(role="system", content=RULES),
        Message(role="user", content=" ".join(words)),
    ), temperature=0, max_tokens=512))
    if reply.finish_reason != "stop" or reply.content not in get_args(Intent):
        raise ProviderError("invalid_response")
    return cast(Intent, reply.content)

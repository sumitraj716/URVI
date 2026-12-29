"""Reduce farmer text to known topic words before model classification."""

from typing import Literal, cast, get_args

from backend.agents.language import ADVICE, BHOJPURI, PRODUCTS, select_words, style
from backend.llm import ChatProvider, ChatRequest, Message, ProviderError

Intent = Literal["profile", "availability", "bookings", "book", "cancel", "help"]
NEAR = {"near", "nearby", "paas", "पास", "नजदीक", "नज़दीक", "आसपास"}
TOPICS = set("""
my farm profile land area acres crop village district details खेत जानकारी जमीन ज़मीन फसल गांव गाँव
प्रोफाइल प्रोफ़ाइल मेरी मेरा कितना कितनी khet fasal zameen
show find check available availability stock price shop dealer fertilizer fertiliser bags bag
खाद उर्वरक दुकान दुकानदार स्टॉक उपलब्ध बोरी दाम कीमत कहाँ कहां मिलेगी मिलेगा चाहिए
khad khaad dukan dukaan chahiye hai milega
book reserve request order booking bookings status history pending ready pickup collection collect
cancel cancellation stop बुक बुकिंग ऑर्डर रद्द कैंसिल स्थिति तैयार कब लेना उठाना करें करो करना
कर दीजिए do karo karna dikhao hua kab lena
use how much कैसे
""".split()) | ADVICE | NEAR | BHOJPURI | {alias for names in PRODUCTS.values() for alias in names}

RULES = """Classify a farmer's topic words. Return exactly one lowercase label, nothing else.
profile = own farm details or crop. availability = fertilizer stock, prices, shops or finding bags.
bookings = existing order status, history or pickup. book = request a new reservation.
cancel = cancel an existing booking. help = unclear, unrelated, or agricultural advice.
Examples: 'हमरा यूरिया चाहीं' -> availability, 'मेरी बुकिंग कहाँ' -> bookings."""


def topic_words(text: str) -> list[str]:
    return select_words(text, TOPICS)


async def classify(provider: ChatProvider, words: list[str]) -> Intent:
    reply = await provider.chat(ChatRequest(messages=(
        Message(role="system", content=RULES),
        Message(role="user", content=" ".join(words)),
    ), temperature=0, max_tokens=512))
    if reply.finish_reason != "stop" or reply.content not in get_args(Intent):
        raise ProviderError("invalid_response")
    return cast(Intent, reply.content)

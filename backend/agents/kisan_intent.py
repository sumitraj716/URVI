"""Reduce farmer text to known topic words before model classification."""

from typing import Literal

from backend.agents.language import ADVICE, BHOJPURI, PRODUCTS, select_words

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

def topic_words(text: str) -> list[str]:
    return select_words(text, TOPICS)


def asks_to_speak(text: str, words: list[str]) -> bool:
    """Recognize a standalone request for voice without overriding a business topic."""
    fillers = {"hai", "do", "karo", "karna", "करो", "कर", "करें", "दीजिए", "करना", "कैसे", "how"}
    if set(words) - BHOJPURI - fillers:
        return False
    return bool(select_words(text, {
        "बोल", "बोलो", "बोलकर", "बोलिए", "बोलिये", "बोलीं", "आवाज़", "आवाज", "सुनाओ",
        "bol", "bolo", "boliye", "bolke", "awaaz", "awaz", "speak", "talk", "aloud",
    }))

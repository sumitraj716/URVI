"""Shared vocabulary and local filters. No role permissions or model calls."""

import re
from typing import Literal

Style = Literal["hindi", "bhojpuri", "hinglish"]
PRODUCTS = {
    "urea": ("urea", "यूरिया", "युरिया"),
    "dap": ("dap", "डीएपी", "डायमोनियम"),
    "npk": ("npk", "एनपीके"),
    "potash": ("potash", "पोटाश"),
    "mop": ("mop", "एमओपी"),
    "ssp": ("ssp", "एसएसपी"),
}
ADVICE = {"dose", "dosage", "apply", "डालें", "डालना", "मात्रा", "खुराक"}
BHOJPURI = {"हमरा", "हमार", "बा", "बानी", "चाहीं", "चाही", "खातिर", "बाटे", "दू", "रउआ", "केतना", "भइल", "आजु", "कइसे", "बाड़े"}


# Speech recognition can split the letters of a fertilizer name.
_LETTERS = {
    "डी ए पी": "डीएपी", "एन पी के": "एनपीके", "डी एपी": "डीएपी",
    "d a p": "dap", "n p k": "npk",
}
_COUNTS = {
    "एक": 1, "दो": 2, "दू": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5,
    "ek": 1, "do": 2, "teen": 3, "chaar": 4, "paanch": 5,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
}
_NUMBER = r"(?:-?[0-9०-९]+|" + "|".join(_COUNTS) + ")"
_BAGS = re.compile(
    rf"(?<![\w.\u0900-\u0963])({_NUMBER})\s*(?:bags?|bori|बोरियाँ|बोरियां|बोरी|बैग)(?![\w\u0900-\u0963])",
    re.IGNORECASE,
)


def bag_counts(text: str, *, follow_up: bool = False) -> list[int]:
    """Only infer a new booking from a standalone quantity after availability."""
    text = text.lower().rstrip("।.!? ")
    if follow_up:
        text = re.sub(r"\s+(?:चाहीं|चाहिए|chahiye)$", "", text)
        if not _BAGS.fullmatch(text):
            return []
    if re.fullmatch(r"[0-9०-९]{1,5}", text):
        return [int(text)]
    counts = []
    for match in _BAGS.finditer(text):
        prefix = text[:match.start()].rstrip()
        if re.search(rf"(?<![\w\u0900-\u0963]){_NUMBER}\s*(?:या|और|or|to|se|से|[-/,])?\s*$", prefix):
            raise ValueError("Ambiguous bag count")
        raw = match[1]
        counts.append(_COUNTS[raw] if raw in _COUNTS else int(raw))
    return counts


def select_words(text: str, vocabulary: set[str]) -> list[str]:
    text = text.lower()
    for letters, product in _LETTERS.items():
        pattern = r"[.\s]+".join(letters.split())
        text = re.sub(rf"(?<![\w\u0900-\u0963]){pattern}(?![\w\u0900-\u0963])", product, text)
    return [word for word in re.findall(r"[a-z0-9_\u0900-\u0963\u0966-\u097f]+", text)
            if word in vocabulary]


def style(text: str, words: list[str]) -> Style:
    if BHOJPURI.intersection(words):
        return "bhojpuri"
    return "hindi" if re.search(r"[\u0900-\u097f]", text) else "hinglish"


def product_terms(product: str | None, words: set[str]) -> list[str]:
    terms = {product.casefold()} if product else words
    aliases = [alias for names in PRODUCTS.values() if set(names).intersection(terms)
               for alias in names]
    if product and not aliases:
        aliases = list(terms)
    return aliases

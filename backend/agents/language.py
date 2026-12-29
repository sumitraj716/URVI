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
BHOJPURI = {"हमरा", "हमार", "बा", "बानी", "चाहीं", "चाही", "खातिर", "बाटे", "दू"}


def select_words(text: str, vocabulary: set[str]) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9_\u0900-\u0963\u0966-\u097f]+", text.lower())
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

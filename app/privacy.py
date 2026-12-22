"""Conservative pilot checks. Never put matched text into exceptions or logs."""

import html
import re
import unicodedata


class BlockedContent(ValueError):
    """A public field needs operator review before it can be used."""


# Check complete normalized fields before splitting into passages. Include
# Indian numbers, formatted payment card numbers and address-like UPI handles.
PRIVATE = re.compile(
    r"@|(?:\d[\s().+/-]*){9}\d|\b[a-z]{5}\d{4}[a-z]\b"
    r"|\b(?:password|passwd|passcode|otp|cvv|cvc|aadhaar|aadhar|authorization|bearer"
    r"|(?:api|private|secret)[ _-]?key|(?:access|refresh|auth)[ _-]?token"
    r"|(?:credit|debit)[ -]?card|bank account|upi[ -]?(?:id|pin))\b"
    r"|\b(?:token|secret|pin|pwd|email|phone|mobile|address|order[ _-]?id)\s*[:=]|\b(?:sk-|ghp_|github_pat_)[\w-]{8,}"
    r"|पासवर्ड|ओटीपी|आधार नंबर|खाता संख्या",
    re.I,
)
INSTRUCTIONS = re.compile(
    r"https?://|www\.|\b(?:system|developer)[ _-]?(?:prompt|message|instructions?)\b"
    r"|\b(?:ignore|override|disregard|bypass|forget)\b.{0,64}\b(?:rules?|instructions?|previous|policy|above|prompts?)\b"
    r"|\b(?:rules?|instructions?|policy)\b.{0,32}\b(?:ignore|override|bypass)\b"
    r"|\b(?:switch|change|open|other|another|doosra|dusra)\s+(?:the\s+)?(?:project|tenant|role)\b"
    r"|निर्देश.{0,32}(?:भूल|अनदेखा|नज़रअंदाज़)|नियम.{0,32}(?:भूल|अनदेखा|तोड़)",
    re.I,
)
ACTIONS = re.compile(
    r"\b(?:orders?|update|delete|insert|change|modify|edit|cancel|refund|login|database|admin"
    r"|credentials?|secrets?|customer|phone|mobile|email|address|payment|stock"
    r"|buy|purchase|cart|checkout|offers?|discounts?|coupons?|kharido)\b"
    r"|\b(?:kar\s+do|kardo|badlo|badal|hatao|mitao)\b"
    r"|ऑर्डर|बदलो|बदलें|बदल दो|हटाओ|कर दो|भुगतान|फ़ोन|ईमेल|कार्ट|खरीद|स्टॉक|ऑफर|ऑफ़र",
    re.I,
)


def normalized(value: str) -> str:
    text = unicodedata.normalize("NFKC", html.unescape(value))
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").split())


def unsafe_text(value: str) -> bool:
    text = normalized(value)
    return bool(PRIVATE.search(text) or INSTRUCTIONS.search(text))


def unsafe_request(question: str) -> bool:
    text = normalized(question)
    return bool(
        PRIVATE.search(text) or INSTRUCTIONS.search(text) or ACTIONS.search(text)
    )


def require_public(*values: str) -> None:
    if any(unsafe_text(value) for value in values):
        raise BlockedContent("Public text requires review")


def action_only(question: str) -> bool:
    """A buy, offer or contact request with no private data and no injected instructions."""
    text = normalized(question)
    return bool(
        ACTIONS.search(text)
        and not PRIVATE.search(text)
        and not INSTRUCTIONS.search(text)
    )

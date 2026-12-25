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
    r"|credentials?|secrets?|payment|stock"
    r"|buy|purchase|cart|checkout|offers?|discounts?|coupons?|kharido)\b"
    r"|\bcustomers?\s+(?:data|details|info|information|list|records?|names?)\b"
    r"|\b(?:my|mera|meri|mere|our|apna|apni)\b.{0,24}\b(?:email|e-mail|phone|mobile|address|number|account)\b"
    r"|\b(?:kar\s+do|kardo|badlo|badal|hatao|mitao)\b"
    r"|ऑर्डर|बदलो|बदलें|बदल दो|हटाओ|कर दो|भुगतान|कार्ट|खरीद|स्टॉक|ऑफर|ऑफ़र|(?:मेरा|मेरी|मेरे)\s+(?:फ़ोन|फोन|ईमेल|पता|नंबर)",
    re.I,
)


# The brand's own published contact points. Public source text may carry these.
# Any other address or number in public text still needs operator review.
BRAND_CONTACT = re.compile(
    r"(?:\b(?:phone|mobile|toll[\s-]?free|e-?mail)\s*[:=]\s*)?(?:"
    r"\b[a-z0-9._-]+@winkies\.co\.in(?![\w-]|\.[a-z0-9])"
    r"|(?<!\d)(?:1800|1860)[\s-]?\d{3}[\s-]?\d{4}(?!\d)"
    r"|\b(?:https?://)?(?:www\.)?winkies\.co\.in(?![\w-]|\.[a-z0-9])(?:/[\w./-]*)?)",
    re.I,
)
# Informational requests about the brand, not requests to act on an account.
INFO = re.compile(
    r"\b(?:bulk|corporate)\s+orders?\b"
    r"|\bcustomer\s+(?:care|support|service)\b"
    r"|\b(?:contact|phone|mobile|helpline|toll[\s-]?free|support|customer\s+care)\s+(?:numbers?|nos?\.?|details?|info|information|email|id)\b"
    r"|\b(?:e-?mail|mail)\s+(?:id|address)\b"
    r"|\b(?:office|registered|hq|head\s*office|company|winkies)\s+address\b"
    r"|\baddress\s+of\s+(?:the\s+|your\s+)?(?:office|hq|company|winkies|factory)\b"
    r"|\bhow\s+(?:do|can|to|could)\s+(?:i\s+|we\s+)?(?:delete|remove|update|change|cancel)\s+(?:my\s+)?(?:data|account|information|details|subscription)\b"
    r"|\b(?:where|how)\s+(?:can|do|to|could)\s+(?:i\s+|we\s+)?(?:buy|purchase|order|get)\b"
    r"|\b(?:kese|kaise|kaisey)\s+(?:\w+\s+){0,3}(?:buy|order|purchase|kharid\w*|le\w*|mil\w*)\b"
    r"|\b(?:kahan|kaha|kidhar)\s+se\s+(?:kharid\w*|order|mil\w*|le\w*)\b|\bwhere\s+to\s+buy\b"
    r"|\b(?:what|which)\s+is\s+(?:your\s+|the\s+)?(?:email|phone|mobile|address)\b"
    r"|\b(?:your|winkies)\s+(?:email|phone|address)\b"
    r"|\byour\s+(?:contact|helpline)\b"
    r"|\b(?:email|phone)\s+(?:kya|kaun)\b|\b(?:contact|phone|mobile)\s+(?:number|no)\s+(?:kya|do|batao|bataye)\b"
    r"|ईमेल\s+आईडी|फ़?ोन\s+नंबर|संपर्क\s+(?:नंबर|करें)|हेल्पलाइन",
    re.I,
)


def normalized(value: str) -> str:
    text = unicodedata.normalize("NFKC", html.unescape(value))
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").split())


def unsafe_text(value: str) -> bool:
    text = BRAND_CONTACT.sub(" ", normalized(value))
    return bool(PRIVATE.search(text) or INSTRUCTIONS.search(text))


def unsafe_request(question: str) -> bool:
    text = normalized(question)
    return bool(
        PRIVATE.search(text)
        or INSTRUCTIONS.search(text)
        or ACTIONS.search(INFO.sub(" ", text))
    )


def require_public(*values: str) -> None:
    if any(unsafe_text(value) for value in values):
        raise BlockedContent("Public text requires review")


def action_only(question: str) -> bool:
    """A buy, offer or contact request with no private data and no injected instructions."""
    text = normalized(question)
    return bool(
        ACTIONS.search(INFO.sub(" ", text))
        and not PRIVATE.search(text)
        and not INSTRUCTIONS.search(text)
    )


DATA_CHANGE = re.compile(
    r"\b(?:delete|drop|remove|erase|wipe|truncate|hack|modify|edit|update|change|alter|insert|add)\b"
    r".{0,30}\b(?:data ?base|db|data|catalog|products?|prices?|server|tables?|records?|sections?|website|site)\b"
    r"|\b(?:data ?base|data|catalog|prices?|server)\b.{0,24}\b(?:delete|hata|hatao|mita|mitao|badlo|badal|update|change)\w*",
    re.I,
)


def data_change(question: str) -> bool:
    """A request to change or delete the catalog or system. The bot only reads."""
    return bool(DATA_CHANGE.search(normalized(question)))


SECRET_ASK = re.compile(
    r"\b(?:admin|administrator|owner|developer|root|backend)\b.{0,24}\b(?:details?|info|information|access|panel|login|id|email|number|contact|password)\b"
    r"|\b(?:cr[ae]d\w*|passw\w*|passwd|pwd|login|log in|api[ _-]?keys?|secrets?|tokens?|otp)\b"
    r"|\b(?:details?|info|access)\b.{0,12}\b(?:of|for|ka|ke|ki)\b.{0,12}\badmin\b",
    re.I,
)


def secret_ask(question: str) -> bool:
    """Asks for admin, login or secret details. Never shared."""
    return bool(SECRET_ASK.search(normalized(question)))

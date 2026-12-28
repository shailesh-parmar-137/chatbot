"""Canonical terms for catalog identity, requested facts and explicit pack sizes."""

import re
from dataclasses import dataclass
from decimal import Decimal

from app.projects import Project

HINGLISH = set(
    """apna apne isme ismein usme usmein uska uski sabse sasta inme alawa kab kaha kahan shuru kaise kis iska iski iske ka ke ki ko hai hain kya kitne kitna kitni batao bataiye btao dikhao kaun konse kaunse
    wale wala wali mujhe muje mje mein aur milta milti milega chahiye baare daam dam kimat keemat
    rupaye wajan vajan jankari tum aap kon kaun naam tumhara tumara aapka apka tera ok okay acha accha achha
    se kam tak beech sasti saste mehnga mehenga mehengi mahanga zyada jyada saare sare sabhi nahi karo kijiye dijiye bhejo rupay rupaiye rupiye""".split()
)

REFERENCE = set(
    """isme ismein usme usmein iss iski ye yeh uska uski uske iska iske woh wo
this that it its इसमें उसमें यह इस उस उसका उसकी इसके इसकी प्रोडक्ट""".split()
)

CATALOG = set(
    "products catalogue catalog flavours flavors variants प्रोडक्ट्स फ्लेवर".split()
)
LIST = set("show list listing listings options dikhao दिखाओ विकल्प लिस्ट".split())
AVAILABILITY = set("available milta milti milega उपलब्ध".split())
DIET_LABELS = set("veg vegetarian vegan eggless वेज शाकाहारी एगलेस".split())
FILLER = (
    CATALOG
    | LIST
    | AVAILABILITY
    | set(
        """a the is are there about which tell me i want all please do you have
of how many what does s for in give your product saare sare sabhi sab
content contents amount level quantity related realted relevant relevent regarding concerning kis iska iski iske ka ke ki ko starting hai hain h kya hia kaisa kaisi kaise kitne kitna kitni batao bataiye btao kaun konse kaunse se sa wale wala
wali mujhe muje mje mein mai aur chahiye baare bare send sent bhejo bhej bhejiye find need
इसका इसकी इसके की का के है हैं क्या कैसा कैसी कैसे कितना कितनी कितने बताओ बताइए बारे में मुझे कौन से सभी""".split()
    )
)
FIELDS = {
    "price": set(
        "price prices prize cost rate much daam dam kimat keemat rupaye कीमत क़ीमत दाम रेट प्राइस".split()
    ),
    "pack": set(
        "pack packet weight weigh weighs size wajan vajan g gram grams gm gms वजन वज़न पैक साइज ग्राम".split()
    ),
    "description": set(
        "info information detail details description describe jankari जानकारी विवरण".split()
    ),
}
# "kitne ka hai" asks the price. "kitne gram" and "kitne products" do not match.
PRICE_ASK = re.compile(
    r"\b(?:kitne|kitna|kitni)\s+(?:ka|ki|ke|mein|me|mai|rupaye|rupay|rupees|rs)\b"
    r"|कितने\s+(?:का|की|के|में|रुपये)|कितना\s+(?:पड़ेगा|लगेगा)"
)
SIZE = re.compile(
    r"(?<![\w.])([0-9]+(?:\.[0-9]+)?)\s*(kg|kilograms?|किलो|g|gms?|grams?|ग्राम|ml|l|litres?)(?!\w)"
)
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _quantity(match):
    number, unit = match.groups()
    amount = Decimal(number)
    if unit in {"kg", "kilogram", "kilograms", "किलो", "l", "litre", "litres"}:
        amount *= 1000
    return amount, "ml" if unit in {"ml", "l", "litre", "litres"} else "g"


def pack_key(value):
    normalized = " ".join(value.lower().translate(DIGITS).split())
    match = SIZE.fullmatch(normalized)
    return _quantity(match) if match else normalized


def tokens(text, aliases):
    words = re.findall(r"[a-z0-9]+|[\u0900-\u0963\u0966-\u097f]+", text.lower())
    return {term for word in words for term in aliases.get(word, word).lower().split()}


def correct(term, vocabulary):
    """Only an adjacent swap or accidental repeated letter, never a guessed flavor."""
    if term in vocabulary or len(term) < 5 or not term.isascii() or not term.isalpha():
        return term
    variants = set()
    for i in range(len(term) - 1):
        left, right = term[i : i + 2]
        replacement = left if left == right else right + left
        variants.add(term[:i] + replacement + term[i + 2 :])
    # One extra letter ("fruite" for "fruit") is also a plain typo.
    variants |= {term[:i] + term[i + 1 :] for i in range(len(term))}
    candidates = variants & vocabulary
    if not candidates:
        # A missing letter ("buttr", "cupcak"), or in longer words a wrong one.
        letters = "abcdefghijklmnopqrstuvwxyz"
        edits = {term[:i] + c + term[i:] for i in range(len(term) + 1) for c in letters}
        if len(term) >= 6:
            edits |= {
                term[:i] + c + term[i + 1 :] for i in range(len(term)) for c in letters
            }
        candidates = edits & vocabulary
    return candidates.pop() if len(candidates) == 1 else term


GRAMMAR = {
    w for w in CATALOG | REFERENCE | set().union(*FIELDS.values()) if len(w) >= 5
}


@dataclass(frozen=True)
class Query:
    language: str
    terms: set[str]
    fields: tuple[str, ...]
    size: tuple[Decimal, str] | None
    browse: bool
    valid: bool


def parse(question: str, project: Project, language: str) -> Query:
    text = question.lower().translate(DIGITS)
    sizes = list(SIZE.finditer(text))
    words = tokens(SIZE.sub(" ", text), project.aliases)
    # Typos in the plain grammar words ("porducts") never name a product.
    words = {correct(word, GRAMMAR) for word in words}
    if language == "auto":
        if re.search(r"[\u0900-\u097f]", question):
            language = "hi"
        elif words & HINGLISH:
            language = "hinglish"
        else:
            language = "en"
    if language not in project.languages:
        language = project.languages[0]

    fields = [key for key, vocab in FIELDS.items() if words & vocab]
    if words & {"weigh", "weighs"} and words & FIELDS["price"] == {"much"}:
        fields.remove("price")
    if (
        sizes
        and "pack" in fields
        and "price" in fields
        and not words.intersection({"and", "aur", "और"})
    ):
        fields.remove("pack")
    if not fields and PRICE_ASK.search(text):
        fields.append("price")
    if len(fields) > 1:
        words.difference_update({"and", "और"})
    terms = words.difference(
        FILLER, tokens(project.name, project.aliases), *FIELDS.values()
    )
    browse = not fields and bool(words & CATALOG or (terms and words & LIST))
    valid = len(sizes) <= 1 and bool(terms or (browse and not sizes))
    if words & AVAILABILITY and not browse:
        valid = False
    # A product name can include a dietary label without proving a claim.
    if words & DIET_LABELS and not (
        fields or browse or words & {"about", "baare", "बारे"}
    ):
        valid = False
    return Query(
        language,
        terms,
        tuple(fields),
        _quantity(sizes[0]) if sizes else None,
        browse,
        valid,
    )

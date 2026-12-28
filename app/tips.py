"""Follow-up questions offered under a "could not find that" reply.

Built from what the visitor was asking about (price, nutrition, pack) and from real product
names in the active catalog, so the buttons are never a fixed list and never invent a product.
"""

import re

PRICE = re.compile(
    r"price|cost|rate|daam|dam|kimat|keemat|sast[ai]|cheap|mehn|mahan|costly|expensive|rs\b|"
    r"rupe|inr|₹|under|se kam|budget|कीमत|दाम|सस्त",
    re.I,
)
NUTRITION = re.compile(
    r"nutrition|protein|calor|sugar|fat|carb|kcal|energy|cholesterol|sodium|fibre|fiber|पोषण",
    re.I,
)
PACK = re.compile(r"pack|weight|gram|\bgm\b|\bg\b|size|vajan|वज़न|वजन", re.I)


def product_names(index):
    """Cheapest product first, then others in name order. Real names only."""
    rows = [p for p in index.products.values() if p["name"]]

    def key(p):
        try:
            return (0, float(p["price"]), p["name"])
        except ValueError:
            return (1, 0.0, p["name"])

    return [p["name"] for p in sorted(rows, key=key)]


def make(question, index, project):
    names = product_names(index)
    first = names[0] if names else None
    other = next((n for n in sorted(names) if n != first), None)
    if PRICE.search(question):
        items = ["cheapest cake", "cake under 100"]
        items += [f"{n} price" for n in (first, other) if n]
    elif NUTRITION.search(question):
        items = [f"{n} nutrition" for n in (other, first) if n]
        items += ["cheapest cake"]
    elif PACK.search(question):
        items = [f"{n} pack size" for n in (other, first) if n]
        items += ["cake under 100"]
    else:
        items = []
    items += project.suggestions
    out = []
    for item in items:
        if item not in out and len(item) <= 80:
            out.append(item)
    return out[:4]

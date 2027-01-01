import re

CATEGORIES = {
    "Food": "waakye kenkey banku fufu rice jollof food lunch breakfast supper dinner water drink bread yam egg eggs tomatoes",
    "Transport": "trotro taxi uber bolt yango okada fare fuel petrol diesel bus transport",
    "Airtime & Data": "airtime data credit bundle internet",
    "Bills": "rent light electricity ecg prepaid bill fees",
    "Health": "medicine drugs hospital clinic pharmacy",
}

NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
MONEY = re.compile(
    rf"(?:ghs|gh₵|ghc|₵)\s*({NUM})|({NUM})\s*(?:ghana\s+)?(?:cedis?|ghs|ghc)", re.I)


def categorise(item):
    words = set(re.findall(r"[a-z]+", item.lower()))
    for name, keys in CATEGORIES.items():
        if words & set(keys.split()):
            return name
    return "Other"


ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
WORDS = {w: n for n, w in enumerate(ONES, 1)} | {w: n * 10 for n, w in enumerate(TENS, 2)}


def digits(text):
    """Turn spoken numbers below 100 before 'cedis' into digits."""
    def swap(m):
        return str(sum(WORDS[w] for w in re.findall(r"[a-z]+", m[0].lower()))) + " "
    unit = "|".join(ONES[:9])
    word = rf"(?:(?:{'|'.join(TENS)})(?:[ -](?:{unit}))?|{'|'.join(sorted(WORDS, key=len, reverse=True))})"
    return re.sub(rf"\b{word}\s+(?=(?:ghana\s+)?cedis?\b)", swap, text, flags=re.I)


def parse(text):
    """Return a list of (amount, item, category)."""
    parts = []
    for piece in re.split(r",\s+|\band\b|\bthen\b|\balso\b|\.\s+", digits(text).strip(), flags=re.I):
        if parts and not (re.search(r"\d", piece) and re.search(r"\d", parts[-1])):
            parts[-1] += " and " + piece
        else:
            parts.append(piece)

    results = []
    for part in parts:
        match = MONEY.search(part) or re.search(rf"({NUM})", part)
        if not match:
            continue
        amount = float(next(g for g in match.groups() if g).replace(",", ""))
        rest = part[:match.start()] + " " + part[match.end():]
        found = re.search(r"\b(?:on|for)\b(.*\w.*)", rest, re.I)
        item = found.group(1) if found else re.sub(
            r"\b(i|spent|paid|bought|used|cedis?)\b|\b(for|on)\b(?=\W*$)", "", rest, flags=re.I)
        item = " ".join(item.split()).strip(" .,!?") or "unspecified"
        results.append((amount, item, categorise(item)))
    return results

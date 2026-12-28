"""Make Arabic captions display right-to-left on TikTok/Instagram/Facebook/YouTube,
and remove hashtags that TikTok blocks.

1) Every non-empty line starts with RLM (U+200F) so the paragraph is RTL even if it starts
   with a German word, a digit or an emoji; '@'/'#' before Latin letters get LRM (U+200E) so
   '@blickdear' / '#Deutschland' are not flipped to 'blickdear@' / 'Deutschland#'.
2) BLOCKED HASHTAGS (Sultan's rule 28.12.2026): TikTok removed the hashtag #الشيشة from the
   Tabaksteuer video of 28.12.2026 ("Hashtag entfernt" – it may be linked to content against the
   Community Guidelines). Hashtags about tobacco/shisha/smoking/vaping, alcohol, drugs/cannabis,
   weapons and gambling are therefore removed automatically from every caption (all platforms),
   and the removed tags are printed to stderr. The topic itself may still be covered as neutral
   news in the text – only the hashtags go. Use neutral topic tags instead (e.g. #ضرائب_2027,
   #أسعار_2027, #غلاء_الأسعار).

Usage: python3 rtl_caption.py in.txt > out.txt   (or import fix_rtl)"""
import re, sys

RLM, LRM = "\u200f", "\u200e"

# word stems (lower case) – a hashtag containing any of them is removed
BLOCKED_STEMS = [
    # tobacco / shisha / smoking / vaping
    "شيش", "أرجيل", "ارجيل", "نرجيل", "سجائر", "سيجار", "سجاير", "دخان", "تدخين", "مدخن", "تبغ", "معسل", "فيب",
    "shisha", "hookah", "zigarett", "zigarre", "rauch", "tabak", "vape", "vaping", "ecig", "e_zigarette", "liquid", "nikotin", "nicotine", "smok", "cigar",
    # alcohol
    "كحول", "خمر", "بيرة", "نبيذ", "alkohol", "alcohol", "bier", "beer", "wein", "wine", "vodka", "wodka",
    # drugs / cannabis
    "مخدر", "حشيش", "كانابيس", "قنب", "cannabis", "kiffen", "weed", "drogen", "drug", "marihuana", "thc",
    # weapons
    "سلاح", "أسلحة", "اسلحة", "waffe", "weapon", "messer",
    # gambling
    "قمار", "مراهن", "glücksspiel", "gluecksspiel", "gambling", "casino", "kasino", "wetten", "betting",
]

HASHTAG_RE = re.compile(r"(?:\u200e)?#[\w\u0600-\u06FF]+")


def _blocked(tag: str) -> bool:
    t = tag.lstrip("\u200e#").lower()
    return any(s in t for s in BLOCKED_STEMS)


def strip_blocked_hashtags(text: str):
    removed = []

    def repl(m):
        tag = m.group(0)
        if _blocked(tag):
            removed.append(tag.lstrip("\u200e"))
            return ""
        return tag

    out = []
    for line in text.split("\n"):
        new = HASHTAG_RE.sub(repl, line)
        if new != line:
            new = re.sub(r"[ \t]{2,}", " ", new).strip()
        out.append(new)
    return "\n".join(out), removed


def fix_rtl(text: str) -> str:
    text = text.replace(RLM, "").replace(LRM, "")
    text, removed = strip_blocked_hashtags(text)
    if removed:
        sys.stderr.write("rtl_caption.py: removed blocked hashtags: " + " ".join(removed) + "\n")
    out = []
    for line in text.split("\n"):
        if line.strip():
            line = re.sub(r"(?<![\w])([@#])(?=[A-Za-zÄÖÜäöüß0-9_])", LRM + r"\1", line)
            line = RLM + line
        out.append(line)
    return "\n".join(out)


if __name__ == "__main__":
    sys.stdout.write(fix_rtl(open(sys.argv[1], encoding="utf-8").read()))

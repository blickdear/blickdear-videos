"""Make Arabic captions display right-to-left on TikTok/Instagram/Facebook/YouTube.
Every non-empty line starts with RLM (U+200F) so the paragraph is RTL even if it starts
with a German word, a digit or an emoji; '@'/'#' before Latin letters get LRM (U+200E) so
'@blickdear' / '#Deutschland' are not flipped to 'blickdear@' / 'Deutschland#'.
Usage: python3 rtl_caption.py in.txt > out.txt   (or import fix_rtl)"""
import re, sys
RLM, LRM = "\u200f", "\u200e"
def fix_rtl(text: str) -> str:
    out = []
    for line in text.replace(RLM, "").replace(LRM, "").split("\n"):
        if line.strip():
            line = re.sub(r"(?<![\w])([@#])(?=[A-Za-zÄÖÜäöüß0-9_])", LRM + r"\1", line)
            line = RLM + line
        out.append(line)
    return "\n".join(out)
if __name__ == "__main__":
    sys.stdout.write(fix_rtl(open(sys.argv[1], encoding="utf-8").read()))

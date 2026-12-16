"""Whisper check of German word recordings: which language does it hear, and which word?
usage: check_de.py <library dir> <word.wav>...  -> updates <library dir>/check.json"""
import sys, json, os, subprocess
import numpy as np
from faster_whisper import WhisperModel
lib = sys.argv[1]; wm = WhisperModel("medium", device="cpu", compute_type="int8"); p = os.path.join(lib, "check.json")
res = json.load(open(p)) if os.path.exists(p) else {}
def hear(f, **kw):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f, "-af", "adelay=400:all=1,apad=pad_dur=0.6", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    seg, info = wm.transcribe(np.frombuffer(raw, np.float32), beam_size=5, **kw); return " ".join(x.text.strip() for x in seg), info
for f in sys.argv[2:]:
    t, i = hear(f); pr = dict(i.all_language_probs or []); s, si = hear(f[:-4] + "__satz.mp3")
    res[os.path.basename(f)] = {"word_heard": t, "word_lang": i.language, "p_de": round(pr.get("de", 0), 3), "sentence_heard": s, "sentence_lang": si.language}
json.dump(res, open(p, "w"), ensure_ascii=False, indent=1)

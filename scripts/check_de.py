"""Whisper check of short German word clips: which language does it hear, and which word?"""
import sys, glob, json, os, subprocess
import numpy as np
from faster_whisper import WhisperModel
job = sys.argv[1]; wm = WhisperModel("medium", device="cpu", compute_type="int8"); out = []
for c in sorted(glob.glob(job + "/*.wav")):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", c, "-af", "adelay=400:all=1,apad=pad_dur=0.6", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    seg, info = wm.transcribe(a, beam_size=5); auto = " ".join(x.text for x in seg); p = dict(info.all_language_probs or [])
    seg, _ = wm.transcribe(a, language="de", beam_size=5, word_timestamps=True); seg = list(seg)
    out.append({"clip": os.path.basename(c), "lang": info.language, "p": {k: round(p.get(k, 0), 3) for k in ("de", "en", "ar", "nl")}, "auto": auto,
                "de": " ".join(x.text for x in seg), "wp": [[w.word, round(w.probability, 3)] for x in seg for w in x.words]})
json.dump(out, open(job + "/check.json", "w"), ensure_ascii=False, indent=1)

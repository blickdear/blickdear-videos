"""German words for the Arabic narration (config.json: "german": "sentence").
Each word is recorded inside a full German sentence (so the voice speaks real German), cut out at the pauses,
and stored in the shared library tts/_de/<word>__<voice>.wav, which every later video reuses.
Delete a library file to have that word recorded again."""
import os, json, re, base64, subprocess, sys
import numpy as np
LIB, SR = "tts/_de", 44100
new_words = []
def slug(w): return re.sub(r"\W+", "_", w.lower()).strip("_")
def decode(f):
    return np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).copy()
def save(x, f):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", f], input=x.astype(np.float32).tobytes(), check=True)
def loud(x):
    y = x[np.abs(x) > .01]; return float(np.sqrt((y ** 2).mean())) if len(y) else 0.0
def cut(x, s, e):
    """Grow the aligned span [s, e] outwards to the pauses around the word, so no first or last consonant is lost."""
    h = int(.01 * SR); env = np.array([np.sqrt((x[i:i + h] ** 2).mean()) for i in range(0, len(x) - h, h)]); q = env.max() * .012
    a, b = int(s * 100), int(e * 100)
    lo = a
    for i in range(a + 3, max(0, a - 60), -1):
        if i < len(env) and (env[max(0, i - 6):i] < q).all(): lo = i; break
    else: lo = max(0, a - 3)
    hi = None
    for i in range(max(b - 8, lo + 10), min(len(env), b + 40)):
        if (env[i:i + 12] < q).all(): hi = i; break
    if hi is None: hi = b + 5
    y = x[max(0, lo - 2) * h:(hi + 3) * h].copy(); n = int(.006 * SR)
    y[:n] *= np.linspace(0, 1, n); y[-3 * n:] *= np.linspace(1, 0, 3 * n); return y
def word(api, vid, vname, model, w):
    os.makedirs(LIB, exist_ok=True); f = os.path.join(LIB, f"{slug(w)}__{vname}.wav")
    if not os.path.exists(f):
        text = f"Das Thema heute heißt: „{w}“. Danach geht es weiter."
        r = json.loads(api(f"/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128", {"text": text, "model_id": model, "language_code": "de",
            "voice_settings": {"stability": .6, "similarity_boost": .8, "style": .1, "use_speaker_boost": True}}))
        full = f[:-4] + "__satz.mp3"; open(full, "wb").write(base64.b64decode(r["audio_base64"]))
        al = r["alignment"]; i = "".join(al["characters"]).index(w); j = i + len(w) - 1
        save(cut(decode(full), al["character_start_times_seconds"][i], al["character_end_times_seconds"][j]), f)
        new_words.append(f); print("new German word", w)
    return f
def check():
    """Whisper listens to every new word and its sentence; results in tts/_de/check.json."""
    if not new_words: return
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "faster-whisper"], check=True)
        subprocess.run([sys.executable, "scripts/check_de.py", LIB, *new_words], check=True)
    except Exception as ex: print("check failed", ex)

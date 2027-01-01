"""Generate speech for every tts/<job>/<n>.txt that has no audio yet (ElevenLabs API).
Config per job: tts/<job>/config.json {"voices": {...name: voice_id}, "models": [...]} (optional)."""
import os, json, glob, sys, re, subprocess, tempfile, urllib.request
from importlib.util import find_spec
if not find_spec("numpy"): subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--user", "--break-system-packages", "numpy"], check=True); import site; sys.path.append(site.getusersitepackages())
import tts_de
KEY = os.environ.get("ELEVENLABS_API_KEY")
if not KEY: sys.exit("ELEVENLABS_API_KEY secret missing")
def api(path, data=None):
    req = urllib.request.Request("https://api.elevenlabs.io" + path, headers={"xi-api-key": KEY, "Content-Type": "application/json"},
                                 data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=120) as r: return r.read()
# save the voice list once so Claude can pick suitable voices later
try:
    v = json.loads(api("/v1/voices"))
    json.dump([{"name": x["name"], "voice_id": x["voice_id"], "labels": x.get("labels"), "category": x.get("category")} for x in v["voices"]],
              open("tts/voices.json", "w"), ensure_ascii=False, indent=1)
except Exception as e: print("voices list failed:", e)
try:
    m = json.loads(api("/v1/models"))
    json.dump([{"model_id": x["model_id"], "name": x.get("name"), "languages": [l.get("language_id") for l in x.get("languages", [])][:80]} for x in m],
              open("tts/models.json", "w"), ensure_ascii=False, indent=1)
except Exception as e: print("models list failed:", e)
try:
    sub = json.loads(api("/v1/user/subscription"))
    json.dump({k: sub.get(k) for k in ("tier", "status", "character_count", "character_limit", "next_character_count_reset_unix", "can_extend_character_limit", "allowed_to_extend_character_limit", "max_character_limit_extension", "voice_slots_used", "voice_limit", "professional_voice_slots_used", "professional_voice_limit", "can_use_instant_voice_cloning", "can_use_professional_voice_cloning", "billing_period", "character_refresh_period", "currency")}, open("tts/usage.json", "w"), indent=1)
except Exception as e: print("usage failed:", e, getattr(e, "read", lambda: b"")()[:200])
# Arabic voices from the shared Voice Library (native speakers) so Claude can compare more natural voices
try:
    allv = []
    for q in ("language=ar&sort=trending", "language=ar&sort=cloned_by_count", "language=ar&use_cases=narrative_story", "language=ar&use_cases=informative_educational", "language=ar&category=professional"):
        r = json.loads(api(f"/v1/shared-voices?page_size=100&{q}"))
        for x in r.get("voices", []):
            if x["voice_id"] not in {a["voice_id"] for a in allv}:
                allv.append({k: x.get(k) for k in ("name", "voice_id", "public_owner_id", "gender", "age", "accent", "language", "locale", "descriptive", "use_case", "category", "description", "cloned_by_count", "usage_character_count_1y", "free_users_allowed", "preview_url", "verified_languages")})
    json.dump(allv, open("tts/shared_voices_ar.json", "w"), ensure_ascii=False, indent=1); print("shared ar voices:", len(allv))
except Exception as e: print("shared voices failed:", e, getattr(e, "read", lambda: b"")()[:300])
def ensure_shared(cfg):
    """config "shared": {name: [public_owner_id, voice_id]} -> add to My Voices once, use the new voice id"""
    if not cfg.get("shared"): return
    mine = {x["name"]: x["voice_id"] for x in json.loads(api("/v1/voices"))["voices"]}
    for name, (owner, vid) in cfg["shared"].items():
        nm = "bd_" + name
        if nm not in mine:
            try: mine[nm] = json.loads(api(f"/v1/voices/add/{owner}/{vid}", {"new_name": nm}))["voice_id"]; print("added", nm)
            except Exception as e:
                print("add failed, trying the library voice id directly", nm, e)
                cfg.setdefault("voices", {})[name] = vid; continue
        cfg.setdefault("voices", {})[name] = mine[nm]
default = {"voices": {"george": "JBFqnCBsd6RMkjVDRZzb"}, "models": ["eleven_multilingual_v2"]}
def tts(vid, model, text, lang, settings, prev=None, nxt=None):
    body = {"text": text, "model_id": model, "voice_settings": settings}
    if lang: body["language_code"] = lang
    if prev: body["previous_text"] = prev
    if nxt: body["next_text"] = nxt
    try:
        return api(f"/v1/text-to-speech/{vid}?output_format=mp3_44100_192", body)
    except Exception as e:
        print("retry without extras:", e, getattr(e, "read", lambda: b"")()[:300])
        for k in ("previous_text", "next_text"): body.pop(k, None)
        return api(f"/v1/text-to-speech/{vid}?output_format=mp3_44100_192", body)

def trimmed(src, dst):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-af",
        "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse",
        "-ar", "44100", "-ac", "1", dst], check=True)

default = {"voices": {"george": "JBFqnCBsd6RMkjVDRZzb"}, "models": ["eleven_multilingual_v2"]}
for job in sorted(glob.glob("tts/*/")):
    cfgp = os.path.join(job, "config.json")
    cfg = json.load(open(cfgp)) if os.path.exists(cfgp) else default
    ensure_shared(cfg)
    settings = cfg.get("voice_settings", {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True})
    for txt in sorted(glob.glob(os.path.join(job, "*.txt"))):
        if "__" in os.path.basename(txt): continue  # generated files (e.g. *.stt.txt transcripts) are not narration
        text = open(txt, encoding="utf-8").read().strip()
        base = txt[:-4]
        for vname, vid in cfg["voices"].items():
            for model in cfg["models"]:
                out = f"{base}__{vname}__{model}.mp3"
                if os.path.exists(out): continue
                try:
                    if "<de>" not in text:
                        open(out, "wb").write(tts(vid, model, text, cfg.get("language_code"), settings)); print("ok", out); continue
                    # segmented: German terms spoken with language_code de, the rest with the main language
                    parts = [p for p in re.split(r"(<de>.*?</de>)", text) if p.strip()]
                    segs = [(p[4:-5].strip(), "de") if p.startswith("<de>") else (p.strip(), cfg.get("language_code")) for p in parts]
                    segs = [(t, l) for t, l in segs if re.search(r"\w", t)]  # drop punctuation-only pieces
                    plain = [t for t, _ in segs]
                    tmp = tempfile.mkdtemp(); files = []
                    for k, (t, lang) in enumerate(segs):
                        if lang == "de" and cfg.get("german") == "sentence":  # recorded in a German sentence, shared library
                            files.append(tts_de.word(api, vid, vname, model, t)); continue
                        raw = os.path.join(tmp, f"{k}.mp3"); open(raw, "wb").write(tts(vid, model, t, lang, settings,
                            " ".join(plain[:k])[-300:] or None, " ".join(plain[k+1:])[:300] or None))
                        tw = os.path.join(tmp, f"{k}.wav"); trimmed(raw, tw); files.append(tw)
                    if cfg.get("german") == "sentence":  # German words as loud as the Arabic around them
                        ar = [tts_de.loud(tts_de.decode(f)) for f, (_, l) in zip(files, segs) if l != "de"]
                        for k, (f, (_, l)) in enumerate(zip(list(files), segs)):
                            x = tts_de.decode(f)
                            if l == "de" and ar and tts_de.loud(x): x = (x * (sum(ar) / len(ar) / tts_de.loud(x))).clip(-.97, .97)
                            files[k] = os.path.join(tmp, f"n{k}.wav"); tts_de.save(x, files[k])
                    gap = os.path.join(tmp, "gap.wav")
                    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.09", gap], check=True)
                    seq = []
                    for k, f in enumerate(files):
                        seq.append(f)
                        if k < len(files) - 1: seq.append(gap)
                    lst = os.path.join(tmp, "l.txt"); open(lst, "w").write("".join(f"file '{f}'\n" for f in seq))
                    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:a", "libmp3lame", "-b:a", "128k", out], check=True)
                    print("ok (segmented)", out)
                except Exception as e:
                    msg = getattr(e, "read", lambda: b"")().decode(errors="ignore")
                    print("FAIL", out, e, msg[:300])

# --- pronunciation check: transcribe each generated clip back with ElevenLabs Speech-to-Text (config "stt_check": true)
def stt(path):
    import uuid
    b = "----bd" + uuid.uuid4().hex
    data = open(path, "rb").read()
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"model_id\"\r\n\r\nscribe_v1\r\n"
            f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n").encode() + data + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text", data=body,
                                 headers={"xi-api-key": KEY, "Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=180) as r: return json.loads(r.read())
for job in sorted(glob.glob("tts/*/")):
    cfgp = os.path.join(job, "config.json")
    if not os.path.exists(cfgp) or not json.load(open(cfgp)).get("stt_check"): continue
    for mp3 in sorted(glob.glob(os.path.join(job, "*.mp3"))):
        outp = mp3[:-4] + ".stt.txt"
        if os.path.exists(outp): continue
        try:
            r = stt(mp3); open(outp, "w", encoding="utf-8").write(r.get("text", "")); print("stt ok", outp)
        except Exception as e:
            print("STT FAIL", mp3, e, getattr(e, "read", lambda: b"")()[:300])

tts_de.check()

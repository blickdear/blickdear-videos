"""Generate speech for every tts/<job>/<n>.txt that has no audio yet (ElevenLabs API).
Config per job: tts/<job>/config.json {"voices": {...name: voice_id}, "models": [...]} (optional)."""
import os, json, glob, sys, urllib.request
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
default = {"voices": {"george": "JBFqnCBsd6RMkjVDRZzb"}, "models": ["eleven_multilingual_v2"]}
for job in sorted(glob.glob("tts/*/")):
    cfgp = os.path.join(job, "config.json")
    cfg = json.load(open(cfgp)) if os.path.exists(cfgp) else default
    for txt in sorted(glob.glob(os.path.join(job, "*.txt"))):
        text = open(txt, encoding="utf-8").read().strip()
        base = txt[:-4]
        for vname, vid in cfg["voices"].items():
            for model in cfg["models"]:
                out = f"{base}__{vname}__{model}.mp3"
                if os.path.exists(out): continue
                body = {"text": text, "model_id": model, "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True}}
                if model == "eleven_v3": body["voice_settings"] = {"stability": 0.5}
                if cfg.get("language_code"): body["language_code"] = cfg["language_code"]
                if cfg.get("voice_settings"): body["voice_settings"] = cfg["voice_settings"]
                try:
                    try:
                        audio = api(f"/v1/text-to-speech/{vid}?output_format=mp3_44100_128", body)
                    except Exception as e1:
                        if "language_code" not in body: raise
                        print("retry without language_code:", e1, getattr(e1, "read", lambda: b"")()[:200])
                        body.pop("language_code"); audio = api(f"/v1/text-to-speech/{vid}?output_format=mp3_44100_128", body)
                    open(out, "wb").write(audio); print("ok", out)
                except Exception as e:
                    msg = getattr(e, "read", lambda: b"")().decode(errors="ignore")
                    print("FAIL", out, e, msg[:300])

"""Opt-in: record German words inside a full German sentence, cut the word out, and check it with Whisper.
Runs only for tts/<job>/words.json: {"voice": id, "models": [...], "settings": {...}, "words": [{"id","word","carrier"}], "refs": [{"id","file","start","end"}]}"""
import os, json, glob, base64, subprocess, sys
def run(api):
    for cfgp in sorted(glob.glob("tts/*/words.json")):
        job = os.path.dirname(cfgp); rep = os.path.join(job, "report.json")
        if os.path.exists(rep):
            if not os.path.exists(os.path.join(job, "check.json")):
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "faster-whisper"]); subprocess.run([sys.executable, "scripts/check_de.py", job])
            continue
        cfg = json.load(open(cfgp, encoding="utf-8")); report = []; clips = []
        for w in cfg["words"]:
            for m in cfg["models"]:
                base = os.path.join(job, f"{w['id']}__{m}")
                try:
                    r = json.loads(api(f"/v1/text-to-speech/{cfg['voice']}/with-timestamps?output_format=mp3_44100_128",
                        {"text": w["carrier"], "model_id": m, "language_code": "de", "voice_settings": cfg["settings"]}))
                    open(base + "__full.mp3", "wb").write(base64.b64decode(r["audio_base64"]))
                    al = r["alignment"]; txt = "".join(al["characters"]); i = txt.index(w["word"]); j = i + len(w["word"]) - 1
                    s, e = al["character_start_times_seconds"][i], al["character_end_times_seconds"][j]
                    report.append({"clip": base, "start": s, "end": e})
                    cut = base + "__cut.wav"
                    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(max(0, s - .06)), "-to", str(e + .12), "-i", base + "__full.mp3", "-ac", "1", cut], check=True)
                    clips.append((report[-1], cut))
                except Exception as ex:
                    report.append({"clip": base, "error": str(ex) + " " + getattr(ex, "read", lambda: b"")().decode(errors="ignore")[:300]})
        for f in cfg.get("refs", []):
            cut = os.path.join(job, f"ref_{f['id']}.wav")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(f["start"]), "-to", str(f["end"]), "-i", f["file"], "-ac", "1", cut], check=True)
            report.append({"clip": "ref_" + f["id"]}); clips.append((report[-1], cut))
        json.dump(report, open(rep, "w"), ensure_ascii=False, indent=1)
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "faster-whisper"], check=True)
            subprocess.run([sys.executable, "scripts/check_de.py", job], check=True)
        except Exception as ex: print("check failed", ex)

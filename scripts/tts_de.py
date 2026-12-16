"""Opt-in: record German words inside a full German sentence, cut the word out, and check it with Whisper.
Runs only for tts/<job>/words.json: {"voice": id, "models": [...], "settings": {...}, "words": [{"id","word","carrier"}], "refs": [{"id","file","start","end"}]}"""
import os, json, glob, base64, subprocess, sys
def run(api):
    for cfgp in sorted(glob.glob("tts/*/words.json")):
        job = os.path.dirname(cfgp); rep = os.path.join(job, "report.json")
        if os.path.exists(rep): continue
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
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "faster-whisper"], check=True)
            from faster_whisper import WhisperModel
            wm = WhisperModel("small", device="cpu", compute_type="int8")
            for r, c in clips:
                seg, info = wm.transcribe(c, beam_size=5); r["auto"] = " ".join(x.text for x in seg)
                p = dict(info.all_language_probs or []); r["lang"] = info.language; r["p"] = {k: round(p.get(k, 0), 3) for k in ("de", "en", "ar", "nl")}
                seg, _ = wm.transcribe(c, language="de", beam_size=5); seg = list(seg)
                r["de"] = " ".join(x.text for x in seg); r["logprob"] = round(sum(x.avg_logprob for x in seg) / max(1, len(seg)), 3)
        except Exception as ex: report.append({"whisper_error": str(ex)})
        json.dump(report, open(rep, "w"), ensure_ascii=False, indent=1)

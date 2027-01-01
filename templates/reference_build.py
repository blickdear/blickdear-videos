import sys, subprocess, re, os, asyncio, json
job, html_src, out, N = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]); mid_after = int(sys.argv[5]); preview = len(sys.argv)>6
J=f"/home/claude/blickdear-videos/tts/{job}"; TEMPO=float(os.environ.get("TEMPO","1.08")); VOICE=os.environ.get("VOICE","brian"); MUSIC=os.environ.get("MUSIC","1")=="1"
C="/home/claude/blickdear-videos/tts/_common"  # fixed clips generated once (Sultan 1.1.2027): m = mid-video follow line, end = fixed CTA ending
def prep(name, src=None):
    src=src or f"{J}/{name}__{VOICE}__eleven_v4.mp3"
    if not os.path.exists(src) and os.path.exists(f"{C}/{name}__{VOICE}__eleven_v4.mp3"): src=f"{C}/{name}__{VOICE}__eleven_v4.mp3"
    dst=f"vx_{name}.wav"
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y","-i",src,"-af",(f"atempo={TEMPO}" if TEMPO!=1 else "anull"),"-ar","44100",dst],check=True)
    return dst, float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",dst]))
# HOOK (approved 23.12.2026): scene 0 may be split into 0a (question to the viewer), 0b (key number), 0c (promise of what follows).
# They are joined with 0.2 s gaps into one clip; the voice starts at 0.05 s; H = sub-phase ends for the hook HTML.
H=None
if os.path.exists(f"{J}/0a__{VOICE}__eleven_v4.mp3"):
    parts=[prep(k) for k in ("0a","0b","0c") if os.path.exists(f"{J}/{k}__{VOICE}__eleven_v4.mp3")]
    ins=[];fl=[]
    for k,(pp,dd) in enumerate(parts): ins+=["-i",pp]; fl.append(f"[{k}]apad=pad_dur=0.2[p{k}]")
    fl.append("".join(f"[p{k}]" for k in range(len(parts)))+f"concat=n={len(parts)}:v=0:a=1[a]")
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y",*ins,"-filter_complex",";".join(fl),"-map","[a]","vx_0.wav"],check=True)
    d0=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0","vx_0.wav"]))
    H=[];acc=0.05
    for pp,dd in parts: acc+=dd+0.2; H.append(round(acc-0.1,2))
    clips={"0":("vx_0.wav",d0)}
    clips.update({str(i):prep(str(i)) for i in range(1,N)})
else:
    clips={str(i):prep(str(i)) for i in range(N)}
clips['m']=prep('m')
# COMMON CTA END: the last scene's txt holds only «والآنَ أخبِرْنا أنت: <question>؟»; the fixed ending (tts/_common/end) is appended after 0.3 s,
# and the three button clicks come from tts/_common/end_clicks.json (seconds into the end clip), so data-clicks/data-sfx of the CTA are set here.
CLK=None; q=str(N-1)
if not os.path.exists(f"{J}/end__{VOICE}__eleven_v4.mp3") and os.path.exists(f"{C}/end__{VOICE}__eleven_v4.mp3") and "بالعربي" not in open(f"{J}/{q}.txt").read():
    ep,ed=prep("end"); qp,qd=clips[q]
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y","-i",qp,"-i",ep,"-filter_complex","[0]apad=pad_dur=0.3[x];[x][1]concat=n=2:v=0:a=1[a]","-map","[a]","vx_cta.wav"],check=True)
    clips[q]=("vx_cta.wav",qd+0.3+ed)
    CLK=[round(0.25+qd+0.3+o,2) for o in json.load(open(f"{C}/end_clicks.json"))]
lead,tail,gap=0.25,0.5,0.35
S=[];place=[];t=0;MB=[0,0]
for i in range(N):
    p,d=clips[str(i)]; ld=0.05 if (i==0 and H) else lead; L=ld+d+tail; place.append((p,t+ld))
    if i==mid_after:
        mp,md=clips['m']; ms=t+lead+d+gap; place.append((mp,ms)); MB=[ms-0.1,ms+md+0.4]; L=lead+d+gap+md+tail
    if i==N-1: L=max(L,9,(CLK[-1]+2.5) if CLK else 0)
    S.append([round(t,2),round(t+L,2)]); t+=L
total=round(t,2)
h=open(html_src).read()
h=re.sub(r"const S=\[\[.*?\]\];","const S="+json.dumps(S)+";",h); h=h.replace("let MB=[0,0];",f"let MB={json.dumps([round(x,2) for x in MB])};")
if H: h=re.sub(r"const H=\[.*?\];","const H="+json.dumps(H)+";",h)
if CLK:
    h=re.sub(r'data-clicks="[^"]*"','data-clicks="'+",".join(map(str,CLK))+'"',h)
    i0=h.index(f'id="s{N-1}"'); seg=h[max(0,i0-200):i0+200]; mm=re.search(r"data-sfx='([^']*)'",seg)
    ev0=[e for e in (json.loads(mm.group(1)) if mm else []) if e[1] not in ("click","ding")]+[[c,"click"] for c in CLK]+[[round(CLK[-1]+0.1,2),"ding"]]
    new_seg=re.sub(r"data-sfx='[^']*'","data-sfx='"+json.dumps(ev0)+"'",seg) if mm else seg.replace(f'id="s{N-1}"',f'id="s{N-1}" data-sfx=\''+json.dumps(ev0)+'\'')
    h=h[:max(0,i0-200)]+new_seg+h[i0+200:]
    print("CTA clicks:",CLK)
open("build3.html","w").write(h)
from playwright.async_api import async_playwright
FPS=30
async def m():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--allow-file-access-from-files"])
        pg=await b.new_page(viewport={"width":1080,"height":1920})
        await pg.goto("file:///home/claude/video/build3.html"); await pg.evaluate("document.fonts.ready")
        if preview:
            from PIL import Image
            ts=[0]+[ (a+b)/2+1.5 for a,b in S[1:]]+[ (MB[0]+MB[1])/2 ]
            ims=[]
            for k,tt in enumerate(ts):
                await pg.evaluate(f"render({tt})"); await pg.screenshot(path=f"pv_{k}.png"); ims.append(Image.open(f"pv_{k}.png").resize((540,960)))
            c=Image.new('RGB',(540*4,960*((len(ims)+3)//4)))
            for k,im in enumerate(ims): c.paste(im,((k%4)*540,(k//4)*960))
            c.save("pv_sheet.png"); await b.close(); return
        for i,(a,e) in enumerate(S):
            n=round((e-a)*FPS); tmp=f"ww{i}.tmp.mp4"
            ff=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","image2pipe","-framerate",str(FPS),"-c:v","mjpeg","-i","-","-c:v","libx264","-crf","23","-preset","veryfast","-pix_fmt","yuv420p","-r",str(FPS),tmp],stdin=subprocess.PIPE)
            for k in range(n):
                await pg.evaluate(f"render({a+k/FPS})"); ff.stdin.write(await pg.screenshot(type="jpeg",quality=92))
            ff.stdin.close(); assert ff.wait()==0; os.rename(tmp,f"ww{i}.mp4")
        await b.close()
asyncio.run(m())
print(S,MB,total)
if preview: sys.exit()
open("ww.txt","w").write("".join(f"file 'ww{i}.mp4'\n" for i in range(N)))
subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y","-f","concat","-safe","0","-i","ww.txt","-c","copy","ww_silent.mp4"],check=True)
ins=[];fl=[]
for k,(p,st) in enumerate(place):
    ins+=["-i",p]; fl.append(f"[{k}]adelay={int(st*1000)}:all=1[a{k}]")
fl.append("".join(f"[a{k}]" for k in range(len(place)))+f"amix=inputs={len(place)}:normalize=0,apad=whole_dur={total},loudnorm=I=-15:TP=-1.5:LRA=7,aresample=44100[a]")
subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y",*ins,"-filter_complex",";".join(fl),"-map","[a]","-t",str(total),"-ac","2","ww_voice.wav"],check=True)
# new sound effects (whoosh on cuts, click per list row, pop on follow badge, per-scene data-sfx from the html)
ev=[[a,"whoosh"] for a,b in S[1:]]
html_txt=open("build3.html").read()
for i in range(1,N):
    blk=html_txt[html_txt.index(f'id="s{i}"'):]; blk=blk[:blk.index(f'id="s{i+1}"')] if f'id="s{i+1}"' in blk else blk
    ev+=[[S[i][0]+0.6+0.35*j,"click"] for j in range(len(re.findall(r'class="r"',blk)))]
    mm=re.search(r"data-sfx='([^']*)'",html_txt[html_txt.index(f'id="s{i}"')-200:html_txt.index(f'id="s{i}"')+200])
    if mm: ev+=[[S[i][0]+dt,k] for dt,k in json.loads(mm.group(1))]
if MB[0]>0: ev.append([MB[0]+0.1,"pop"])
if H:  # hook sounds: pop on chip 1 (t=0) and chip 2 (~64% of clip 0a), whoosh at each phase change, cash when the big number lands
    ev+=[[0.02,"pop"],[0.05+0.64*(H[0]-0.15),"pop"],[H[0],"whoosh"],[H[0]+0.8,"cash"]]+([[H[1],"whoosh"]] if len(H)>1 else [])
subprocess.run(["python3","sfx.py",str(total),json.dumps(ev),"ww_sfx.wav"],check=True)
if MUSIC:
    subprocess.run(["python3","music_gen.py",str(total),json.dumps([s[0] for s in S[1:]]),"ww_music.wav"],check=True)
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y","-i","ww_voice.wav","-i","ww_music.wav","-i","ww_sfx.wav","-filter_complex",
      "[1]volume=0.22[m];[m][0]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[md];[2]volume=0.55[s];[0][md][s]amix=inputs=3:normalize=0,alimiter=limit=0.9[a]","-map","[a]","-ac","2","ww_mix.wav"],check=True)
else:
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y","-i","ww_voice.wav","-i","ww_sfx.wav","-filter_complex",
      "[1]volume=0.55[s];[0][s]amix=inputs=2:normalize=0,alimiter=limit=0.92[a]","-map","[a]","-ac","2","ww_mix.wav"],check=True)
subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y","-i","ww_silent.mp4","-i","ww_mix.wav","-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","192k","-shortest",out],check=True)

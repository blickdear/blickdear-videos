"""Synthesized sound effects track: python3 sfx.py <duration> '<json [[t,"type"],...]>' out.wav
types: whoosh (peak at t), click, pop, ding, cash, shutter, riser (ends at t)"""
import sys, json, wave
import numpy as np
sr = 44100
rng = np.random.default_rng(3)

def env(n, a, r):
    e = np.ones(n); a = int(a * sr); r = int(r * sr)
    if a: e[:a] = np.linspace(0, 1, a)
    if r: e[-r:] *= np.exp(-np.linspace(0, 6, r))
    return e

def lp(x, k):  # simple one-pole lowpass, k in (0,1)
    y = np.empty_like(x); s = 0.0
    for i, v in enumerate(x): s += k * (v - s); y[i] = s
    return y

def whoosh():
    n = int(0.55 * sr); t = np.arange(n) / sr
    noise = rng.standard_normal(n)
    # band sweep: mix of lowpassed noises with moving balance
    lo = lp(noise, 0.05); hi = noise - lp(noise, 0.25)
    sweep = np.sin(np.pi * t / t[-1])
    x = lo * (1 - sweep) * 2.2 + hi * sweep * 0.9
    shape = np.exp(-((t - 0.32) / 0.13) ** 2)
    return x * shape * 0.5, 0.32

def click():
    n = int(0.05 * sr); t = np.arange(n) / sr
    x = (np.sin(2 * np.pi * 2400 * t) * 0.6 + rng.standard_normal(n) * 0.5) * np.exp(-t * 180)
    x2 = np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 120) * 0.4
    return (x + x2) * 0.55, 0.0

def pop():
    n = int(0.12 * sr); t = np.arange(n) / sr
    f = 900 * np.exp(-t * 18) + 250
    return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 30) * 0.6, 0.0

def ding():
    n = int(1.2 * sr); t = np.arange(n) / sr
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in
            [(1318.5, 1, 3.2), (2637, .35, 5), (3956, .15, 7), (1975.5, .25, 4)])
    return x * env(n, 0.002, 0) * 0.32, 0.0

def cash():
    a, _ = click(); a2, _ = click()
    n = int(1.0 * sr); t = np.arange(n) / sr
    bell = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 4.5) for f in (2093, 2637, 3136)) / 3
    shimmer = rng.standard_normal(n) * np.exp(-t * 9) * 0.15
    out = np.zeros(int(1.15 * sr))
    out[:len(a)] += a; s = int(0.07 * sr); out[s:s + len(a2)] += a2
    s = int(0.13 * sr); out[s:s + n] += (bell * 0.45 + shimmer) * 0.8
    return out * 0.9, 0.13

def shutter():
    n = int(0.2 * sr); out = np.zeros(n)
    for s in (0, int(0.07 * sr)):
        m = int(0.04 * sr); t = np.arange(m) / sr
        out[s:s + m] += rng.standard_normal(m) * np.exp(-t * 120) * 0.7
    return out, 0.0

def lowpop():
    n = int(0.35 * sr); t = np.arange(n) / sr
    f = 180 - 90 * (t / t[-1])
    x = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 14)
    return x * env(n, 0.003, 0) * 0.55, 0.0

def riser():
    n = int(1.4 * sr); t = np.arange(n) / sr
    f = 200 + 1600 * (t / t[-1]) ** 2
    x = np.sin(2 * np.pi * np.cumsum(f) / sr) * 0.15 + (rng.standard_normal(n) - lp(rng.standard_normal(n), .2)) * 0.25
    return x * (t / t[-1]) ** 2 * 0.6, 1.4

if __name__ == "__main__":
    D = float(sys.argv[1]); ev = json.loads(sys.argv[2]); out = sys.argv[3]
    buf = np.zeros(int(D * sr) + sr)
    for tt, kind in ev:
        x, off = globals()[kind]()
        s = int((tt - off) * sr)
        if s < 0: x = x[-s:]; s = 0
        buf[s:s + len(x)] += x[:len(buf) - s]
    buf = buf[:int(D * sr)]
    buf = np.clip(buf, -0.95, 0.95)
    st = np.repeat((buf * 32767).astype(np.int16)[:, None], 2, axis=1)
    w = wave.open(out, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(st.tobytes()); w.close()
    print("sfx events:", len(ev))

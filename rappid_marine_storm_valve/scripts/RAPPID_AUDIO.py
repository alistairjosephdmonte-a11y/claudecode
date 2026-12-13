"""Restrained sound-design guide for the 15 s film (system python3 + numpy), 48 kHz stereo, exactly 15.000 s.
    python3 scripts/RAPPID_AUDIO.py
No voiceover is generated (brief: use the approved external VO recording). Cues follow the 30 fps timeline."""
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR, DUR, FPS = 48000, 15.0, 30
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(9)


def sec(frame):
    return (frame - 1) / FPS


def env(a, b, c=None, d=None):
    """Piecewise-linear envelope: rise a->b, hold, fall c->d (seconds)."""
    e = np.clip((t - a) / max(b - a, 1e-3), 0, 1)
    if c is not None:
        e *= np.clip((d - t) / max(d - c, 1e-3), 0, 1)
    return e


def smooth_noise(cut_hz):
    n = rng.standard_normal(N)
    k = max(1, int(SR / cut_hz))
    return np.convolve(n, np.ones(k) / k, mode="same")


def hit(at, f0, decay, level, bright=0.0):
    out = np.zeros(N)
    i = int(at * SR)
    tt = np.arange(N - i) / SR
    out[i:] = level * np.exp(-tt / decay) * (np.sin(2 * np.pi * f0 * tt * (1 - 0.15 * tt)) + bright * rng.standard_normal(N - i) * np.exp(-tt / (decay / 6)))
    return out


mix = np.zeros(N)
# minimal score: low fifth pad, slow swell
pad = 0.020 * (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t) + 0.3 * np.sin(2 * np.pi * 110 * t))
mix += pad * env(0, 1.5, 14.0, 15.0) * (1 + 0.15 * np.sin(2 * np.pi * 0.2 * t))
# opening: subtle impact + restrained industrial pulse
mix += hit(0.02, 48, 0.6, 0.30, 0.05)
pulse = np.sin(2 * np.pi * 40 * t) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 1.0 * t))) * np.exp(-((t % 1.0) / 0.25))
mix += 0.06 * pulse * env(0.0, 0.3, 2.6, 3.0)
# water: natural flow noise following the flow speed (starts 131, full 150-181, slows to 0 by 240, small reverse swirl to 315)
spd = np.interp(t, [0, sec(131), sec(150), sec(181), sec(240), sec(270), sec(315), DUR], [0, 0, 1, 1, 0.05, 0.35, 0, 0])
water = smooth_noise(2500) - smooth_noise(180)
gurgle = smooth_noise(30)
mix += 0.22 * water * spd * (1 + 0.6 * gurgle / (np.abs(gurgle).max() + 1e-9))
# rising mechanical tension 6-9 s (frames 181-270)
f_t = 90 + 60 * np.clip((t - 6.0) / 3.5, 0, 1)
mix += 0.035 * np.sin(2 * np.pi * np.cumsum(f_t) / SR) * env(6.0, 8.5, 10.2, 10.6)
# disc seating at frame 315 (10.47 s): restrained, damped
mix += hit(sec(315), 190, 0.09, 0.22, 0.25) + hit(sec(315) + 0.004, 2300, 0.02, 0.025)
# brand impact at frame 391
mix += hit(sec(391), 42, 1.2, 0.30, 0.03) + 0.015 * np.sin(2 * np.pi * 880 * t) * env(sec(391), sec(395), 14.2, 15.0) * np.exp(-np.clip(t - sec(391), 0, None))
mix *= 0.8 / np.max(np.abs(mix))
fade = np.clip((DUR - t) / 0.08, 0, 1)
mix *= fade
st = np.stack([mix, np.roll(mix, 120)], axis=1)
pcm = (np.clip(st, -1, 1) * 32767).astype(np.int16)
os.makedirs(os.path.join(ROOT, "audio"), exist_ok=True)
out = os.path.join(ROOT, "audio", "RAPPID_SFX_GUIDE_15S.wav")
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", out, f"{N / SR:.3f}s")

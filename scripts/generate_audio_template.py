#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy"]
# ///
"""
Autentica Engenharia - 10K Seguidores Motion Audio Engine (18.00s @ 120 BPM / 30 fps)

Produces a studio-mastered 48 kHz stereo WAV at -14.0 LUFS / <= -1.0 dBTP:
  public/audio/autentica-10k-master.wav

Aesthetic: Apple Keynote / Braun Clean Tech / Premium Agency
Key: A Major / F# Minor (open add9 / maj9 / sus4 voicings)
Tempo: 120 BPM (0.500s per beat = 15 frames @ 30 fps)
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import wave
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

SR = 48000
DURATION = 18.6
TAIL_PAD = 2.5
N_OUT = int(round(DURATION * SR))  # 892,800 samples exact
N_WORK = int(round((DURATION + TAIL_PAD) * SR))
RNG = np.random.default_rng(10000)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_WAV = PROJECT_ROOT / "public" / "audio" / "autentica-10k-master.wav"
SFX_CACHE_DIR = Path(tempfile.gettempdir()) / "autentica_remotion_sfx"

REMOTION_SFX_URLS = {
    "whoosh": "https://remotion.media/whoosh.wav",
    "whip": "https://remotion.media/whip.wav",
    "switch": "https://remotion.media/switch.wav",
}

NOTE_SEMITONES = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
    "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}


def note_hz(name: str) -> float:
    m = re.fullmatch(r"([A-G][#b]?)(-?\d+)", name.strip())
    if not m:
        raise ValueError(f"Invalid note: {name}")
    semi = NOTE_SEMITONES[m.group(1)]
    octave = int(m.group(2))
    midi = (octave + 1) * 12 + semi
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def pan_gains(pan: float) -> tuple[float, float]:
    """Constant-power stereo pan in [-1.0, +1.0]."""
    angle = (np.clip(pan, -1.0, 1.0) + 1.0) * 0.25 * math.pi
    return math.cos(angle), math.sin(angle)


def add_stereo(
    buf: np.ndarray,
    sig: np.ndarray,
    start_sec: float,
    gain: float = 1.0,
    pan: float = 0.0,
) -> None:
    """Mix mono or stereo signal into stereo buffer at exact sample offset."""
    idx = int(round(start_sec * SR))
    if idx >= buf.shape[0]:
        return
    if sig.ndim == 1:
        gl, gr = pan_gains(pan)
        st = np.column_stack((sig * (gl * gain), sig * (gr * gain)))
    else:
        st = sig * gain
        if pan != 0.0:
            gl, gr = pan_gains(pan)
            st = np.column_stack((st[:, 0] * gl * 1.4142, st[:, 1] * gr * 1.4142))

    if idx < 0:
        st = st[-idx:]
        idx = 0
    end = min(buf.shape[0], idx + st.shape[0])
    length = end - idx
    if length > 0:
        buf[idx:end] += st[:length]


# ---------------------------------------------------------------------------
# Studio DSP Primitives (Pure NumPy, Zero-Aliasing, Click-Free)
# ---------------------------------------------------------------------------


def fft_filter(
    x: np.ndarray,
    low_hz: float | None = None,
    high_hz: float | None = None,
    order: int = 4,
) -> np.ndarray:
    """Smooth zero-phase Butterworth-magnitude FFT filter for mono or stereo."""
    n = x.shape[0]
    nfft = 1 << (n - 1).bit_length()
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)
    mag = np.ones_like(freqs)
    if low_hz is not None and low_hz > 0:
        with np.errstate(divide="ignore"):
            ratio = np.where(freqs > 0, low_hz / freqs, 1e12)
        mag *= 1.0 / np.sqrt(1.0 + np.minimum(ratio, 1e6) ** (2 * order))
        mag[0] = 0.0
    if high_hz is not None and high_hz > 0:
        ratio = freqs / high_hz
        mag *= 1.0 / np.sqrt(1.0 + np.minimum(ratio, 1e6) ** (2 * order))

    if x.ndim == 1:
        X = np.fft.rfft(x, nfft)
        return np.fft.irfft(X * mag, nfft)[:n]
    out = np.empty_like(x)
    for ch in range(x.shape[1]):
        X = np.fft.rfft(x[:, ch], nfft)
        out[:, ch] = np.fft.irfft(X * mag, nfft)[:n]
    return out


def tv_lowpass_ola(
    x: np.ndarray,
    cutoff_curve: np.ndarray,
    q: float = 0.75,
    block: int = 1024,
) -> np.ndarray:
    """Smooth 75%-overlap Hann OLA time-varying 2-pole resonant low-pass filter."""
    mono = x.ndim == 1
    sig = x[:, None] if mono else x
    n, chs = sig.shape
    hop = block // 4
    nfft = block * 2
    win = np.hanning(block)
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)

    out = np.zeros_like(sig)
    norm = np.zeros(n, dtype=np.float64)

    for pos in range(0, n, hop):
        end = min(pos + block, n)
        seg_len = end - pos
        center = min(pos + block // 2, len(cutoff_curve) - 1)
        fc = float(np.clip(cutoff_curve[center], 40.0, 20000.0))

        # Analog-like 2-pole resonant low-pass magnitude (smooth musical knee)
        r = freqs / fc
        denom = np.sqrt((1.0 - r * r) ** 2 + (r / max(q, 0.35)) ** 2)
        H = 1.0 / np.maximum(denom, 1e-6)
        # Gentle additional 1-pole ultrasonic roll-off for silkiness
        H *= 1.0 / np.sqrt(1.0 + (r * 0.85) ** 2)

        w = win[:seg_len]
        for ch in range(chs):
            frame = np.zeros(nfft, dtype=np.float64)
            frame[:seg_len] = sig[pos:end, ch] * w
            filtered = np.fft.irfft(np.fft.rfft(frame) * H, nfft)[:seg_len]
            out[pos:end, ch] += filtered
        norm[pos:end] += w

    out /= np.maximum(norm[:, None], 1e-6)
    return out[:, 0] if mono else out


def tv_bandpass_ola(
    x: np.ndarray,
    center_curve: np.ndarray,
    q: float = 1.6,
    block: int = 1024,
) -> np.ndarray:
    """Smooth 75%-overlap Hann OLA time-varying resonant bandpass filter."""
    mono = x.ndim == 1
    sig = x[:, None] if mono else x
    n, chs = sig.shape
    hop = block // 4
    nfft = block * 2
    win = np.hanning(block)
    freqs = np.fft.rfftfreq(nfft, 1.0 / SR)

    out = np.zeros_like(sig)
    norm = np.zeros(n, dtype=np.float64)

    for pos in range(0, n, hop):
        end = min(pos + block, n)
        seg_len = end - pos
        center = min(pos + block // 2, len(center_curve) - 1)
        fc = float(np.clip(center_curve[center], 60.0, 16000.0))

        r = freqs / fc
        with np.errstate(divide="ignore", invalid="ignore"):
            H = np.where(
                freqs > 0,
                (r / q) / np.sqrt((1.0 - r * r) ** 2 + (r / q) ** 2),
                0.0,
            )

        w = win[:seg_len]
        for ch in range(chs):
            frame = np.zeros(nfft, dtype=np.float64)
            frame[:seg_len] = sig[pos:end, ch] * w
            filtered = np.fft.irfft(np.fft.rfft(frame) * H, nfft)[:seg_len]
            out[pos:end, ch] += filtered
        norm[pos:end] += w

    out /= np.maximum(norm[:, None], 1e-6)
    return out[:, 0] if mono else out


def soft_saturate(x: np.ndarray, drive: float = 1.2) -> np.ndarray:
    if drive <= 1e-3:
        return x
    return np.tanh(x * drive) / math.tanh(drive)


def studio_reverb(
    x: np.ndarray,
    rt60: float = 1.7,
    predelay_ms: float = 18.0,
    hp_hz: float = 210.0,
    damp_hz: float = 3400.0,
) -> np.ndarray:
    """Lush decorrelated stereo plate/hall reverb via multi-band sculpted IR FFT convolution."""
    ir_len = int(round((rt60 * 1.35 + predelay_ms / 1000.0) * SR))
    t = np.arange(ir_len, dtype=np.float64) / SR
    pre = predelay_ms / 1000.0
    dt = np.maximum(t - pre, 0.0)
    active = t >= pre

    # Smooth onset envelope after pre-delay
    onset = np.clip((t - pre) / 0.018, 0.0, 1.0)
    onset = 0.5 - 0.5 * np.cos(math.pi * onset)

    # Low-mid body decays at rt60; highs decay faster like real acoustic air
    env_lo = np.where(active, onset * np.exp(-6.907755 * dt / rt60), 0.0)
    env_hi = np.where(active, onset * np.exp(-6.907755 * dt / (rt60 * 0.42)), 0.0)

    ir = np.zeros((ir_len, 2), dtype=np.float64)
    for ch in range(2):
        noise_lo = RNG.standard_normal(ir_len)
        noise_hi = RNG.standard_normal(ir_len)
        body_lo = fft_filter(noise_lo * env_lo, low_hz=hp_hz, high_hz=damp_hz, order=2)
        body_hi = fft_filter(noise_hi * env_hi, low_hz=damp_hz * 0.8, high_hz=11500.0, order=2)
        tail = body_lo + 0.35 * body_hi

        # Subtle studio early reflections for spatial width
        er_times = [0.014, 0.023, 0.034, 0.047, 0.062] if ch == 0 else [0.017, 0.028, 0.039, 0.053, 0.068]
        er_gains = [0.42, -0.32, 0.26, -0.20, 0.14]
        for et, eg in zip(er_times, er_gains):
            idx = int(round(et * SR))
            if idx < ir_len:
                tail[idx] += eg * 0.35
        ir[:, ch] = tail

    # Normalize IR energy cleanly
    rms = np.sqrt(np.mean(ir * ir) + 1e-12)
    ir /= rms * math.sqrt(ir_len) * 0.22

    # Linear FFT convolution
    n = x.shape[0]
    nfft = 1 << (n + ir_len - 1).bit_length()
    out = np.zeros_like(x)
    for ch in range(2):
        # Cross-feed slight stereo diffusion (85% direct, 15% opposite channel)
        src = 0.85 * x[:, ch] + 0.15 * x[:, 1 - ch]
        Y = np.fft.rfft(src, nfft) * np.fft.rfft(ir[:, ch], nfft)
        out[:, ch] = np.fft.irfft(Y, nfft)[:n]
    return out


def ping_pong_delay(
    x: np.ndarray,
    delay_sec: float = 0.375,
    feedback: float = 0.30,
    lp_hz: float = 1900.0,
    hp_hz: float = 280.0,
    taps: int = 6,
) -> np.ndarray:
    """Warm filtered stereo ping-pong delay (dotted 8th = 0.375s @ 120 BPM)."""
    n = x.shape[0]
    wet = np.zeros_like(x)
    cur = fft_filter(x, low_hz=hp_hz, high_hz=lp_hz, order=2)
    delay_samp = int(round(delay_sec * SR))
    gain = 1.0
    for tap in range(1, taps + 1):
        gain *= feedback if tap > 1 else 0.52
        shift = tap * delay_samp
        if shift >= n:
            break
        # Alternate stereo swap on each tap
        src = cur[:, ::-1] if (tap % 2 == 1) else cur
        wet[shift:] += src[: n - shift] * gain
        cur = fft_filter(cur, low_hz=hp_hz, high_hz=max(lp_hz * (0.82 ** tap), 650.0), order=2)
    return wet


def mono_low_end(x: np.ndarray, crossover_hz: float = 125.0) -> np.ndarray:
    """Keep sub frequencies mono while preserving wide upper stereo image."""
    lo = fft_filter(x, high_hz=crossover_hz, order=4)
    hi = x - lo
    lo_mono = 0.5 * (lo[:, 0] + lo[:, 1])
    return np.column_stack((lo_mono + hi[:, 0], lo_mono + hi[:, 1]))


# ---------------------------------------------------------------------------
# Remotion Official SFX Loader (Optional Cached Layer + Clean DSP Fallback)
# ---------------------------------------------------------------------------


def load_remotion_sfx(name: str) -> np.ndarray | None:
    """Fetch/cache official Remotion SFX and convert cleanly to 48kHz stereo float64."""
    SFX_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = SFX_CACHE_DIR / f"{name}.wav"
    conv_path = SFX_CACHE_DIR / f"{name}_48k_st.wav"

    if not raw_path.exists():
        url = REMOTION_SFX_URLS.get(name)
        if not url:
            return None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "AutenticaAudioEngine/1.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw_path.write_bytes(resp.read())
        except Exception:
            return None

    if not conv_path.exists() and raw_path.exists():
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_path),
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            str(conv_path),
        ]
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            return None

    if not conv_path.exists():
        return None

    with wave.open(str(conv_path), "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        arr = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
        return arr.reshape(-1, 2)


def time_stretch_resample(sig: np.ndarray, rate: float) -> np.ndarray:
    """Resample audio by playback speed factor `rate` (e.g. 0.75 = slower/deeper)."""
    n_in = sig.shape[0]
    n_out = max(1, int(round(n_in / rate)))
    x_old = np.linspace(0.0, 1.0, n_in)
    x_new = np.linspace(0.0, 1.0, n_out)
    if sig.ndim == 1:
        return np.interp(x_new, x_old, sig)
    return np.column_stack([np.interp(x_new, x_old, sig[:, c]) for c in range(sig.shape[1])])


# ---------------------------------------------------------------------------
# Instrument Synthesizers (Apple Keynote / Braun Clean Tech Palette)
# ---------------------------------------------------------------------------


def synth_pad_chord(
    notes: Sequence[str],
    dur: float,
    attack: float = 0.22,
    release: float = 0.45,
) -> np.ndarray:
    """Lush bandlimited 4-voice stereo analog pad chord (zero aliasing)."""
    total = dur + release
    n = int(round(total * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float64)

    # Smooth cosine-shaped attack + exponential release
    env = np.ones(n, dtype=np.float64)
    n_att = min(n, max(1, int(round(attack * SR))))
    env[:n_att] = 0.5 - 0.5 * np.cos(math.pi * np.linspace(0.0, 1.0, n_att))
    rel_start = min(n, int(round(dur * SR)))
    if rel_start < n:
        rel_t = np.linspace(0.0, 1.0, n - rel_start)
        env[rel_start:] = 0.5 * (1.0 + np.cos(math.pi * rel_t)) * np.exp(-1.4 * rel_t)

    detunes_cents = [-6.5, -2.2, 2.2, 6.5]
    pans = [-0.58, -0.20, 0.20, 0.58]

    for note in notes:
        f0 = note_hz(note)
        for cents, pan in zip(detunes_cents, pans):
            freq = f0 * (2.0 ** (cents / 1200.0))
            phase0 = RNG.uniform(0.0, 2.0 * math.pi)
            # Slow organic pitch vibrato/drift (0.35 Hz, +-1.5 cents)
            drift = 0.0009 * np.sin(2.0 * math.pi * (0.32 + RNG.uniform(0.0, 0.12)) * t + phase0)
            phase = 2.0 * math.pi * freq * t + np.cumsum(drift) * (2.0 * math.pi * freq / SR) + phase0

            voice = np.zeros(n, dtype=np.float64)
            # Bandlimited warm saw/triangle hybrid (harmonics 1..10, gentle roll-off)
            for k in range(1, 11):
                if freq * k >= 10500.0:
                    break
                amp = (1.0 / (k ** 1.48)) * (1.0 if k % 2 == 1 else 0.62)
                voice += amp * np.sin(k * phase)
            gl, gr = pan_gains(pan)
            out[:, 0] += voice * gl
            out[:, 1] += voice * gr

    out /= max(len(notes) * 2.6, 1.0)
    return out * env[:, None]


def synth_felt_pluck(
    note: str,
    dur: float = 0.55,
    vel: float = 1.0,
    bright: float = 1.0,
) -> np.ndarray:
    """Signature Clean-Tech Rhodes / Felt-Mallet Pluck with harmonic decay."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f0 = note_hz(note)

    # Smooth 3.5ms attack eliminates any click
    att = np.clip(t / 0.0035, 0.0, 1.0)
    att = 0.5 - 0.5 * np.cos(math.pi * att)

    # Fundamental decays slowly, upper partials decay much faster (organic acoustic physics!)
    d1 = np.exp(-t / (0.28 + 0.14 * dur))
    d2 = np.exp(-t / (0.11 * bright + 0.04))
    d3 = np.exp(-t / (0.055 * bright + 0.02))
    d4 = np.exp(-t / 0.022)

    w = 2.0 * math.pi * f0 * t
    sig = (
        1.00 * d1 * np.sin(w)
        + 0.36 * bright * d2 * np.sin(2.0 * w + 0.25)
        + 0.13 * bright * d3 * np.sin(3.0 * w + 0.6)
        + 0.06 * bright * d4 * np.sin(4.0 * w + 1.1)
    )
    # Soft glassy tine transient (7th harmonic / Rhodes bell kiss)
    if f0 * 6.0 < 12000.0:
        sig += 0.045 * bright * np.exp(-t / 0.016) * np.sin(6.0 * w)

    # Subtle felt mallet puff (bandpassed short noise)
    puff = fft_filter(RNG.standard_normal(n), low_hz=900.0, high_hz=3200.0, order=2)
    sig += 0.028 * bright * puff * np.exp(-t / 0.009)

    # Tail cosine fade to guarantee zero click at end
    tail_fade = np.ones(n, dtype=np.float64)
    n_fade = min(n, int(round(0.03 * SR)))
    tail_fade[-n_fade:] = 0.5 * (1.0 + np.cos(math.pi * np.linspace(0.0, 1.0, n_fade)))

    return sig * att * tail_fade * vel * 0.58


def synth_bass_note(
    note: str,
    dur: float,
    vel: float = 1.0,
    warmth: float = 1.0,
    cutoff_hz: float = 420.0,
) -> np.ndarray:
    """Clean modern sub + saturated octave harmonic body (reads on phone & studio monitors)."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f0 = note_hz(note)

    att = np.clip(t / 0.008, 0.0, 1.0)
    att = 0.5 - 0.5 * np.cos(math.pi * att)
    rel_len = min(n, int(round(0.045 * SR)))
    rel = np.ones(n, dtype=np.float64)
    rel[-rel_len:] = 0.5 * (1.0 + np.cos(math.pi * np.linspace(0.0, 1.0, rel_len)))

    # Tight musical decay with slight sustain hold
    body_env = 0.65 + 0.35 * np.exp(-t / 0.16)

    w = 2.0 * math.pi * f0 * t
    sub = np.sin(w)
    # Warm mid-bass harmonic layer for iPhone/Instagram speaker translation
    mid = (
        0.52 * np.sin(2.0 * w + 0.15)
        + 0.22 * np.sin(3.0 * w + 0.4)
        + 0.09 * np.sin(4.0 * w)
    ) * np.exp(-t / 0.24)
    mid = soft_saturate(mid * (1.0 + 0.65 * warmth), drive=1.45)
    mid = fft_filter(mid, low_hz=75.0, high_hz=cutoff_hz, order=3)

    sig = (0.76 * sub + 0.46 * warmth * mid) * att * rel * body_env * vel
    return sig


def synth_kick(soft: bool = False) -> np.ndarray:
    """Warm, punchy, controlled clean-tech studio kick (translates on studio & iPhone)."""
    dur = 0.19 if not soft else 0.22
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # Exponential pitch sweep: 165 Hz -> 48 Hz (or 105 -> 45 Hz for soft half-time)
    f_start = 168.0 if not soft else 104.0
    f_end = 48.0 if not soft else 45.0
    tau_f = 0.026 if not soft else 0.042
    freq = f_end + (f_start - f_end) * np.exp(-t / tau_f)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR

    att = np.clip(t / 0.0018, 0.0, 1.0)
    amp_env = att * np.exp(-t / (0.066 if not soft else 0.095))
    # Clean zero tail
    fade = np.ones(n, dtype=np.float64)
    nf = int(round(0.025 * SR))
    fade[-nf:] = 0.5 * (1.0 + np.cos(math.pi * np.linspace(0.0, 1.0, nf)))

    body = np.sin(phase) * amp_env * fade
    body = soft_saturate(body, drive=1.38 if not soft else 1.12)

    if not soft:
        # Tight chest knock (95 Hz) + crisp woody beater transient (1.1..3.2 kHz)
        knock = np.sin(2.0 * math.pi * 98.0 * t) * np.exp(-t / 0.022) * 0.24
        click_n = fft_filter(RNG.standard_normal(n), low_hz=1100.0, high_hz=3400.0, order=2)
        click = click_n * np.exp(-t / 0.0042) * 0.30
        out = body + knock + click
    else:
        out = fft_filter(body, high_hz=240.0, order=3)

    return out * (1.02 if not soft else 0.64)


def synth_rim_snap(soft: bool = False) -> np.ndarray:
    """Refined studio organic rimshot + silky stereo-ready finger-snap (beats 2 & 4)."""
    dur = 0.13
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # Woody resonant rim core (tight acoustic body)
    wood = (
        0.70 * np.sin(2.0 * math.pi * 810.0 * t * (1.0 + 0.16 * np.exp(-t / 0.0038)))
        + 0.52 * np.sin(2.0 * math.pi * 1680.0 * t)
        + 0.25 * np.sin(2.0 * math.pi * 2480.0 * t)
    ) * np.exp(-t / 0.013)

    # Silky layered air snap (slight 6.5ms organic double-snap flam)
    air1 = fft_filter(RNG.standard_normal(n), low_hz=1950.0, high_hz=8800.0, order=2)
    snap_env = np.exp(-t / 0.024) + 0.60 * np.where(t > 0.0065, np.exp(-(t - 0.0065) / 0.017), 0.0)
    air = air1 * snap_env * 0.58

    att = np.clip(t / 0.0010, 0.0, 1.0)
    sig = (wood * 0.72 + air) * att
    if soft:
        sig = fft_filter(sig, low_hz=480.0, high_hz=4000.0, order=2) * 0.44
    return sig * 0.68


def synth_hihat(open_hat: bool = False, vel: float = 1.0) -> np.ndarray:
    """Swiss-precision high-frequency micro-shaker/hi-hat (silky, crisp, never harsh)."""
    dur = 0.12 if open_hat else 0.046
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR

    noise = RNG.standard_normal(n)
    # Subtle metallic partials blended with silky sculpted air & crisp shaker body
    metal = (
        np.sin(2.0 * math.pi * 6620.0 * t)
        + 0.72 * np.sin(2.0 * math.pi * 8740.0 * t)
        + 0.52 * np.sin(2.0 * math.pi * 10680.0 * t)
    ) * 0.16
    hat = fft_filter(noise + metal, low_hz=5600.0, high_hz=13800.0, order=3)

    att = np.clip(t / 0.0014, 0.0, 1.0)
    tau = 0.038 if open_hat else 0.013
    env = att * np.exp(-t / tau)
    fade = np.ones(n, dtype=np.float64)
    nf = min(n, int(round(0.008 * SR)))
    fade[-nf:] = np.linspace(1.0, 0.0, nf)
    return hat * env * fade * vel * 0.34


# ---------------------------------------------------------------------------
# Frame-Synced Studio Sound Design (SFX Generators)
# ---------------------------------------------------------------------------


def synth_encoder_tick(pitch_mult: float = 1.0, intensity: float = 1.0) -> np.ndarray:
    """Braun / Leica precision rotary-encoder mechanical tick (~18ms)."""
    dur = 0.028
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # Tactile damped woody-metal micro-resonators
    f1 = 1750.0 * pitch_mult
    f2 = 3420.0 * pitch_mult
    f3 = 5680.0 * pitch_mult
    body = (
        0.55 * np.sin(2.0 * math.pi * f1 * t) * np.exp(-t / 0.0055)
        + 0.42 * np.sin(2.0 * math.pi * f2 * t) * np.exp(-t / 0.0032)
        + 0.22 * np.sin(2.0 * math.pi * f3 * t) * np.exp(-t / 0.0018)
    )
    imp = fft_filter(RNG.standard_normal(n), low_hz=2200.0, high_hz=8500.0, order=2)
    transient = imp * np.exp(-t / 0.0014) * 0.45

    att = np.clip(t / 0.0005, 0.0, 1.0)
    return (body + transient) * att * 0.52 * intensity


def synth_ui_microclick(note: str = "E5", intensity: float = 1.0) -> np.ndarray:
    """Refined Apple-style tactile UI click with subtle pitched glass-wood resonance."""
    dur = 0.062
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f0 = note_hz(note)

    ping = (
        0.72 * np.sin(2.0 * math.pi * f0 * t) * np.exp(-t / 0.020)
        + 0.34 * np.sin(2.0 * math.pi * f0 * 2.0 * t) * np.exp(-t / 0.009)
    )
    click = fft_filter(RNG.standard_normal(n), low_hz=2600.0, high_hz=9400.0, order=2)
    click *= np.exp(-t / 0.0022) * 0.48

    att = np.clip(t / 0.0006, 0.0, 1.0)
    return (ping + click) * att * 0.62 * intensity


def synth_swept_whoosh(
    dur: float = 0.34,
    f_start: float = 180.0,
    f_peak: float = 1150.0,
    f_end: float = 240.0,
    peak_pos: float = 0.48,
    pan_start: float = -0.35,
    pan_end: float = 0.35,
    q: float = 1.4,
) -> np.ndarray:
    """Velvety stereo aerodynamic filtered noise whoosh with directional pan motion."""
    n = int(round(dur * SR))
    u = np.linspace(0.0, 1.0, n)

    # Smooth bell-shaped envelope peaking at peak_pos
    env = np.where(
        u <= peak_pos,
        0.5 - 0.5 * np.cos(math.pi * (u / max(peak_pos, 1e-4))),
        0.5 + 0.5 * np.cos(math.pi * ((u - peak_pos) / max(1.0 - peak_pos, 1e-4))),
    )
    env = env ** 1.35

    # Frequency trajectory
    curve = np.where(
        u <= peak_pos,
        f_start * ((f_peak / f_start) ** (u / max(peak_pos, 1e-4))),
        f_peak * ((f_end / f_peak) ** ((u - peak_pos) / max(1.0 - peak_pos, 1e-4))),
    )

    noise_l = RNG.standard_normal(n)
    noise_r = 0.65 * noise_l + 0.76 * RNG.standard_normal(n)
    st = np.column_stack((noise_l, noise_r))
    swept = tv_bandpass_ola(st, curve, q=q, block=512)
    # Add gentle warm low air cushion
    cushion = fft_filter(st, low_hz=90.0, high_hz=360.0, order=2) * 0.32
    sig = (swept * 1.45 + cushion) * env[:, None]

    # Pan sweep across stereo image
    pans = pan_start + (pan_end - pan_start) * u
    angles = (np.clip(pans, -1.0, 1.0) + 1.0) * 0.25 * math.pi
    sig[:, 0] *= np.cos(angles) * 1.4142
    sig[:, 1] *= np.sin(angles) * 1.4142
    return sig * 0.55


def synth_climax_impact_lock() -> np.ndarray:
    """Frame 118 (3.933s) 10 MIL CLIMAX: Round deep sub-drop (55Hz->32Hz) + crystalline lock."""
    dur = 0.68
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # 1. Deep controlled round sub drop: 58 Hz -> 32 Hz (smooth 3ms attack, clean exponential tail)
    sub_f = 32.0 + 26.0 * np.exp(-t / 0.145)
    sub_phase = 2.0 * math.pi * np.cumsum(sub_f) / SR
    sub_att = np.clip(t / 0.003, 0.0, 1.0)
    sub_att = 0.5 - 0.5 * np.cos(math.pi * sub_att)
    sub_env = sub_att * np.exp(-t / 0.21)
    # Fade end cleanly
    nf = int(round(0.08 * SR))
    sub_env[-nf:] *= 0.5 * (1.0 + np.cos(math.pi * np.linspace(0.0, 1.0, nf)))
    sub = np.sin(sub_phase) * sub_env * 0.92

    # 2. Tight chest-punch low-mid kick transient (140 Hz -> 54 Hz, 55ms)
    punch_f = 54.0 + 86.0 * np.exp(-t / 0.022)
    punch_p = 2.0 * math.pi * np.cumsum(punch_f) / SR
    punch = np.sin(punch_p) * np.clip(t / 0.0018, 0.0, 1.0) * np.exp(-t / 0.048) * 0.58

    # 3. Crystalline mechanical lock snap + Aadd9 glassy shimmer (stereo wide!)
    lock_n = fft_filter(RNG.standard_normal(n), low_hz=2600.0, high_hz=11000.0, order=2)
    lock_snap = lock_n * np.exp(-t / 0.011) * 0.34

    shimmer_l = np.zeros(n, dtype=np.float64)
    shimmer_r = np.zeros(n, dtype=np.float64)
    for note, pan, tau, g in [
        ("A5", -0.35, 0.26, 0.22),
        ("E6", 0.38, 0.22, 0.16),
        ("B5", -0.18, 0.30, 0.14),
        ("C#6", 0.22, 0.24, 0.12),
    ]:
        f = note_hz(note)
        gl, gr = pan_gains(pan)
        tone = np.sin(2.0 * math.pi * f * t) * np.clip(t / 0.004, 0.0, 1.0) * np.exp(-t / tau) * g
        shimmer_l += tone * gl
        shimmer_r += tone * gr

    # Soft air tail burst
    air = fft_filter(
        np.column_stack((RNG.standard_normal(n), RNG.standard_normal(n))),
        low_hz=600.0,
        high_hz=4500.0,
        order=2,
    ) * (np.clip(t / 0.008, 0.0, 1.0) * np.exp(-t / 0.12))[:, None] * 0.18

    mono_core = soft_saturate(sub + punch, drive=1.18)
    out = np.column_stack((mono_core + lock_snap + shimmer_l, mono_core + lock_snap + shimmer_r)) + air
    return out


def synth_build_riser(dur: float = 1.24) -> np.ndarray:
    """Clean, silky, non-shrill aerodynamic + harmonic tension riser (2.60s..3.84s)."""
    n = int(round(dur * SR))
    u = np.linspace(0.0, 1.0, n)
    t = u * dur

    # Smooth accelerating curve ending in a crisp cutoff before the 90ms pre-drop breath
    env = (u ** 1.65) * np.clip((1.0 - u) / 0.035, 0.0, 1.0)
    # Filtered noise air sweep (never shrill: caps cleanly at 2600 Hz)
    curve = 240.0 * ((2500.0 / 240.0) ** (u ** 1.4))
    noise = np.column_stack((RNG.standard_normal(n), RNG.standard_normal(n)))
    air = tv_bandpass_ola(noise, curve, q=1.5, block=512) * env[:, None] * 0.42

    # Warm rising harmonic sheen (E4 -> A4 gentle glide + B4 fifth anchor)
    f_glide = note_hz("E4") * ((note_hz("A4") / note_hz("E4")) ** (u ** 1.7))
    ph = 2.0 * math.pi * np.cumsum(f_glide) / SR
    sheen_l = np.sin(ph) * 0.18 + 0.11 * np.sin(2.0 * math.pi * note_hz("B4") * t)
    sheen_r = np.sin(ph + 0.35) * 0.18 + 0.11 * np.sin(2.0 * math.pi * note_hz("E5") * t)
    sheen = np.column_stack((sheen_l, sheen_r)) * (env ** 1.2)[:, None]

    return air + sheen


def synth_logo_chime() -> np.ndarray:
    """Frame 478 (15.933s): Minimalist warm luxury harmonic chime (Autêntica logo settle)."""
    dur = 2.05
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float64)

    # Micro-arpeggiated pure warm glass-Rhodes harmonics in Aadd9 (refined luxury signature)
    partials = [
        ("A4", 0.000, 0.34, 1.15, -0.14),
        ("E5", 0.015, 0.34, 1.05, 0.20),
        ("A5", 0.030, 0.32, 0.96, -0.08),
        ("B5", 0.044, 0.25, 0.88, -0.34),
        ("C#6", 0.058, 0.22, 0.80, 0.34),
        ("E6", 0.072, 0.13, 0.65, 0.12),
    ]
    for note, delay_s, amp, tau, pan in partials:
        f = note_hz(note)
        dt = np.maximum(t - delay_s, 0.0)
        active = t >= delay_s
        att = np.clip(dt / 0.0055, 0.0, 1.0)
        att = 0.5 - 0.5 * np.cos(math.pi * att)
        env = np.where(active, att * np.exp(-dt / tau), 0.0)
        # Pure glassy fundamental + delicate decaying 2nd harmonic kiss
        tone = (
            np.sin(2.0 * math.pi * f * dt)
            + 0.20 * np.exp(-dt / 0.12) * np.sin(4.0 * math.pi * f * dt + 0.3)
        ) * env * amp
        gl, gr = pan_gains(pan)
        out[:, 0] += tone * gl
        out[:, 1] += tone * gr

    # Smooth fade-out at end
    nf = int(round(0.25 * SR))
    out[-nf:] *= (0.5 * (1.0 + np.cos(math.pi * np.linspace(0.0, 1.0, nf))))[:, None]
    return out


# ---------------------------------------------------------------------------
# Sidechain Envelope Builder
# ---------------------------------------------------------------------------


def build_sidechain_curve(
    kick_times: Sequence[float],
    depth: float = 0.65,
    attack_s: float = 0.005,
    release_s: float = 0.15,
) -> np.ndarray:
    """Clean studio ducking gain curve triggered at each kick/impact."""
    curve = np.ones(N_WORK, dtype=np.float64)
    n_att = max(1, int(round(attack_s * SR)))
    n_rel = max(1, int(round(release_s * SR)))
    att_shape = np.linspace(0.0, 1.0, n_att)
    rel_shape = np.exp(-np.linspace(0.0, 4.2, n_rel))

    for kt in kick_times:
        i0 = int(round(kt * SR))
        i1 = min(N_WORK, i0 + n_att)
        if i0 < N_WORK and i1 > i0:
            duck = 1.0 - depth * att_shape[: i1 - i0]
            curve[i0:i1] = np.minimum(curve[i0:i1], duck)
        i2 = min(N_WORK, i1 + n_rel)
        if i1 < N_WORK and i2 > i1:
            duck = 1.0 - depth * rel_shape[: i2 - i1]
            curve[i1:i2] = np.minimum(curve[i1:i2], duck)
    return curve


# ---------------------------------------------------------------------------
# Full Composition & Arrangement (18.00s @ 120 BPM, Locked to 30fps Storyboard)
# ---------------------------------------------------------------------------


def build_mix() -> tuple[np.ndarray, dict]:
    print("[1/5] Loading optional official Remotion SFX layers...")
    rem_whoosh = load_remotion_sfx("whoosh")
    rem_whip = load_remotion_sfx("whip")
    rem_switch = load_remotion_sfx("switch")
    print(
        f"      Remotion SFX loaded: whoosh={rem_whoosh is not None}, "
        f"whip={rem_whip is not None}, switch={rem_switch is not None}"
    )

    pad_bus = np.zeros((N_WORK, 2), dtype=np.float64)
    pluck_bus = np.zeros((N_WORK, 2), dtype=np.float64)
    bass_bus = np.zeros((N_WORK, 2), dtype=np.float64)
    drum_bus = np.zeros((N_WORK, 2), dtype=np.float64)
    sfx_bus = np.zeros((N_WORK, 2), dtype=np.float64)

    # -----------------------------------------------------------------------
    # 1. PAD CHORDS (Key: A Major / F# minor - luminous clean tech voicings)
    # -----------------------------------------------------------------------
    print("[2/5] Synthesizing warm clean-tech harmonic pad & dynamic filter curve...")
    chord_plan = [
        # (start, dur, notes, gain, attack, release)
        (0.000, 1.500, ["F#2", "C#3", "E3", "G#3", "A3"], 0.42, 0.25, 0.45),
        (1.500, 1.100, ["D2", "A2", "C#3", "E3", "F#3"], 0.48, 0.20, 0.35),
        (2.600, 1.220, ["E2", "B2", "D3", "F#3", "A3", "B3"], 0.62, 0.18, 0.14),
        # CLIMAX DROP @ 3.933s (f118) - Scene 2 centered 10 MIL hold (3.933..5.600)
        (3.933, 1.667, ["A2", "E3", "B3", "C#4", "E4"], 0.84, 0.04, 0.35),
        # Scene 3A (5.600..9.400, +2s extended energetic groove)
        (5.900, 1.000, ["F#2", "C#3", "G#3", "A3", "E4"], 0.80, 0.08, 0.32),
        (6.900, 1.000, ["D2", "A2", "C#3", "E3", "F#4"], 0.82, 0.08, 0.32),
        (7.900, 0.850, ["B2", "F#3", "A3", "C#4", "D4"], 0.78, 0.06, 0.28),
        (8.750, 0.650, ["E2", "B2", "F#3", "A3", "B3"], 0.74, 0.06, 0.24),
        # Scene 3B (9.400..12.400, agile words + extended groove)
        (9.900, 1.200, ["C#3", "A3", "B3", "E4"], 0.80, 0.05, 0.30),
        (11.100, 1.250, ["F#2", "C#3", "G#3", "A3", "E4"], 0.76, 0.08, 0.35),
        # Scene 4 Gratitude (12.400..15.600) - warm & emotional
        (12.400, 1.700, ["D2", "A2", "C#3", "E3", "F#3", "A3"], 0.78, 0.22, 0.45),
        (14.100, 1.500, ["E2", "B2", "C#3", "F#3", "G#3"], 0.74, 0.22, 0.40),
        # Scene 5 Outro (15.600..18.600) - open luminous resolution
        (15.600, 1.450, ["A2", "E3", "B3", "C#4", "E4", "G#4"], 0.54, 0.16, 1.45),
    ]
    for st, dur, notes, g, att, rel in chord_plan:
        ch = synth_pad_chord(notes, dur, attack=att, release=rel)
        add_stereo(pad_bus, ch, st, gain=g)

    # Dynamic filter automation for Pad (opens dramatically during build-up!)
    t_grid = np.arange(N_WORK, dtype=np.float64) / SR
    pad_cutoff = np.interp(
        t_grid,
        [0.0, 1.5, 2.6, 3.82, 3.86, 3.93, 4.10, 5.36, 5.60, 5.90, 9.25, 9.40, 9.90, 12.40, 15.55, 15.70, 17.00, 18.40],
        [520, 720, 800, 3250, 880, 2950, 2750, 2500, 1150, 2700, 2500, 1150, 2650, 1550, 1380, 1950, 1250, 680],
    )
    pad_bus = tv_lowpass_ola(pad_bus, pad_cutoff, q=0.82, block=1024)
    # Clean 85ms breath dip right before 3.933s 10 MIL impact + editorial cut breaths at 5.60s & 9.40s
    breath_mask = np.ones(N_WORK, dtype=np.float64)
    for t_start, t_end, floor_val in [
        (3.835, 3.928, 0.06),
        (5.400, 5.860, 0.58),
        (9.300, 9.840, 0.58),
    ]:
        b0 = int(round(t_start * SR))
        b1 = int(round(t_end * SR))
        ramp = min(int(round(0.024 * SR)), (b1 - b0) // 3)
        breath_mask[b0 : b0 + ramp] = np.minimum(breath_mask[b0 : b0 + ramp], np.linspace(1.0, floor_val, ramp))
        breath_mask[b0 + ramp : b1 - ramp] = np.minimum(breath_mask[b0 + ramp : b1 - ramp], floor_val)
        breath_mask[b1 - ramp : b1] = np.minimum(breath_mask[b1 - ramp : b1], np.linspace(floor_val, 1.0, ramp))
    pad_bus *= breath_mask[:, None]
    pad_bus = fft_filter(pad_bus, low_hz=155.0, order=2)

    # -----------------------------------------------------------------------
    # 2. CLEAN-TECH FELT PLUCKS / ELECTRIC KEYS MOTIF (120 BPM Synced)
    # -----------------------------------------------------------------------
    print("[3/5] Synthesizing clean-tech felt plucks, bassline & precision drums...")
    pluck_events: list[tuple[float, str, float, float, float, float]] = [
        # (time, note, dur, vel, bright, pan)
        # Scene 1 Hook (0.00..2.50): sleek 120 BPM minimalist pulse (slightly richer intro hook)
        (0.000, "F#3", 0.45, 0.72, 0.72, -0.25),
        (0.250, "C#4", 0.40, 0.58, 0.68, 0.25),
        (0.500, "E4", 0.45, 0.72, 0.74, -0.18),
        (0.750, "A4", 0.42, 0.64, 0.76, 0.28),
        (1.000, "G#4", 0.45, 0.70, 0.78, -0.22),
        (1.250, "E4", 0.40, 0.58, 0.74, 0.22),
        (1.500, "D4", 0.48, 0.74, 0.80, -0.26),
        (1.750, "F#4", 0.42, 0.64, 0.82, 0.26),
        (2.000, "A4", 0.46, 0.76, 0.86, -0.20),
        (2.250, "E4", 0.42, 0.68, 0.88, 0.20),
        (2.500, "C#4", 0.35, 0.60, 0.84, 0.00),
    ]

    # Scene 2A Build-up (2.62..3.80): rising pulsing muted arps opening in brightness
    build_notes = ["E3", "B3", "E4", "F#4", "A4", "B4", "E4", "F#4", "A4", "B4", "C#5", "E5"]
    for i, bn in enumerate(build_notes):
        t_pos = 2.65 + i * 0.098
        if t_pos <= 3.79:
            prog = i / max(len(build_notes) - 1, 1)
            pluck_events.append((t_pos, bn, 0.24, 0.52 + 0.38 * prog, 0.65 + 0.75 * prog, -0.32 if i % 2 == 0 else 0.32))

    # Scene 2 Hero Climax (3.933..5.350) + Scene 3A (5.900..9.250) + Scene 3B (9.900..12.350)
    drop_motif = [
        # Scene 2 Hero Climax: Aadd9 (3.933..5.350)
        (3.933, "A4", 0.60, 0.96, 1.25, 0.00),
        (3.933, "E4", 0.60, 0.78, 1.10, -0.32),
        (3.933, "C#4", 0.60, 0.74, 1.05, 0.32),
        (4.183, "E4", 0.36, 0.64, 1.05, 0.28),
        (4.433, "B4", 0.45, 0.84, 1.18, -0.24),
        (4.683, "A4", 0.38, 0.70, 1.08, 0.24),
        (4.933, "C#5", 0.50, 0.92, 1.22, -0.18),
        (5.183, "B4", 0.34, 0.68, 1.08, 0.30),
        # Scene 3A (5.900..9.250): F#m9 -> Dmaj9 -> Bm9 -> E9sus4
        (5.900, "A4", 0.52, 0.90, 1.18, -0.22),
        (5.900, "C#4", 0.52, 0.72, 1.00, 0.30),
        (6.150, "G#4", 0.38, 0.68, 1.05, 0.26),
        (6.400, "E4", 0.45, 0.80, 1.12, -0.28),
        (6.650, "A4", 0.38, 0.72, 1.10, 0.24),
        (6.900, "F#4", 0.55, 0.92, 1.20, -0.20),
        (6.900, "D4", 0.55, 0.72, 1.00, 0.30),
        (7.150, "A4", 0.38, 0.74, 1.12, 0.28),
        (7.400, "C#5", 0.48, 0.88, 1.20, -0.22),
        (7.650, "B4", 0.38, 0.70, 1.05, 0.25),
        (7.900, "D5", 0.50, 0.90, 1.22, -0.18),
        (7.900, "F#4", 0.50, 0.72, 1.05, 0.30),
        (8.150, "C#5", 0.36, 0.70, 1.10, 0.26),
        (8.400, "A4", 0.45, 0.84, 1.15, -0.26),
        (8.650, "B4", 0.36, 0.72, 1.12, 0.26),
        (8.900, "E5", 0.45, 0.88, 1.20, -0.20),
        (9.150, "B4", 0.30, 0.66, 1.05, 0.28),
        # Scene 3B (9.900..12.350): Aadd9/C# -> F#m9 crisp continuation
        (9.900, "C#5", 0.50, 0.92, 1.22, -0.18),
        (9.900, "A4", 0.50, 0.74, 1.05, 0.28),
        (10.150, "B4", 0.36, 0.70, 1.08, 0.25),
        (10.400, "A4", 0.45, 0.84, 1.14, -0.24),
        (10.650, "E4", 0.38, 0.68, 1.04, 0.24),
        (10.900, "C#5", 0.48, 0.86, 1.18, -0.20),
        (11.150, "B4", 0.36, 0.70, 1.06, 0.26),
        (11.400, "A4", 0.45, 0.82, 1.12, -0.22),
        (11.650, "E4", 0.38, 0.68, 1.02, 0.22),
        (11.900, "G#4", 0.45, 0.74, 0.98, -0.18),
        # Scene 4 Gratitude (12.400..15.600): Tender, spacious warm felt-Rhodes melody
        (12.600, "F#4", 0.95, 0.78, 0.82, -0.18),
        (12.600, "A3", 0.95, 0.58, 0.72, 0.22),
        (13.100, "E4", 0.80, 0.66, 0.78, 0.20),
        (13.100, "C#5", 0.85, 0.38, 0.75, -0.32),
        (13.600, "C#4", 0.88, 0.72, 0.76, -0.16),
        (14.100, "G#4", 0.95, 0.76, 0.82, 0.18),
        (14.100, "B3", 0.95, 0.56, 0.70, -0.22),
        (14.600, "F#4", 0.82, 0.68, 0.78, -0.18),
        (14.600, "B4", 0.80, 0.36, 0.74, 0.30),
        (15.100, "E4", 0.85, 0.64, 0.74, 0.16),
        # Scene 5 Outro (15.600): Luminous rolled resolving tonic Amaj9 chord
        (15.600, "A3", 1.55, 0.56, 0.76, -0.26),
        (15.635, "E4", 1.50, 0.60, 0.80, 0.20),
        (15.670, "B4", 1.45, 0.58, 0.82, -0.16),
        (15.705, "C#5", 1.45, 0.62, 0.85, 0.26),
    ]
    pluck_events.extend(drop_motif)

    for t_s, note, dur, vel, bright, pan in pluck_events:
        p = synth_felt_pluck(note, dur=dur, vel=vel, bright=bright)
        add_stereo(pluck_bus, p, t_s, gain=0.72, pan=pan)

    # Add signature dotted-eighth stereo ping-pong delay to plucks!
    pluck_delay = ping_pong_delay(pluck_bus, delay_sec=0.375, feedback=0.28, lp_hz=1850.0, hp_hz=280.0)
    pluck_bus = pluck_bus + pluck_delay * 0.48
    # Keep pre-drop breath pocket clean
    pluck_bus *= breath_mask[:, None]

    # -----------------------------------------------------------------------
    # 3. CLEAN SUB + MODERN PULSE BASSLINE
    # -----------------------------------------------------------------------
    bass_events: list[tuple[float, str, float, float, float, float]] = [
        # (time, note, dur, vel, warmth, cutoff)
        # Scene 1 Intro: soft low-passed sub heartbeat on beats
        (0.000, "F#1", 0.42, 0.48, 0.45, 220.0),
        (0.500, "F#1", 0.42, 0.46, 0.45, 230.0),
        (1.000, "F#1", 0.42, 0.50, 0.50, 250.0),
        (1.500, "D2", 0.42, 0.52, 0.55, 270.0),
        (2.000, "D2", 0.42, 0.56, 0.60, 290.0),
        # Scene 2A Build: rising bass tension pulse stopping cleanly before breath
        (2.650, "E1", 0.32, 0.58, 0.72, 340.0),
        (3.000, "E1", 0.28, 0.64, 0.80, 400.0),
        (3.300, "E2", 0.24, 0.70, 0.88, 480.0),
        (3.560, "E2", 0.24, 0.74, 0.95, 540.0),
        # Scene 2 Hero Drop (3.933..5.350): Driving clean-tech bass groove
        (3.933, "A1", 0.46, 0.92, 1.05, 440.0),
        (4.433, "A1", 0.34, 0.86, 1.00, 420.0),
        (4.808, "A1", 0.20, 0.74, 0.95, 400.0),
        (5.058, "E2", 0.28, 0.80, 1.00, 440.0),
        # Scene 3A (5.900..9.250) after 5.60s editorial micro-break
        (5.900, "F#1", 0.46, 0.92, 1.05, 430.0),
        (6.400, "F#1", 0.42, 0.86, 1.00, 420.0),
        (6.900, "D2", 0.46, 0.92, 1.05, 450.0),
        (7.400, "D2", 0.42, 0.86, 1.00, 430.0),
        (7.900, "B1", 0.46, 0.90, 1.05, 440.0),
        (8.400, "B1", 0.42, 0.86, 1.00, 430.0),
        (8.900, "E2", 0.38, 0.88, 1.05, 460.0),
        # Scene 3B (9.900..12.350) after 9.40s editorial micro-break
        (9.900, "C#2", 0.46, 0.90, 1.05, 450.0),
        (10.400, "C#2", 0.42, 0.86, 1.00, 430.0),
        (10.900, "F#1", 0.46, 0.90, 1.04, 430.0),
        (11.400, "F#1", 0.42, 0.84, 1.00, 410.0),
        (11.900, "F#1", 0.38, 0.76, 0.90, 380.0),
        # Scene 4 Gratitude (12.400..15.600): Deep warm sustained half-time foundation
        (12.600, "D2", 1.48, 0.78, 0.72, 310.0),
        (14.100, "E2", 1.48, 0.76, 0.70, 300.0),
        # Scene 5 Outro (15.600..17.800): Pure warm resolving tonic sub anchor decaying smoothly
        (15.600, "A1", 2.05, 0.52, 0.45, 220.0),
    ]
    for t_s, note, dur, vel, warmth, cut in bass_events:
        b = synth_bass_note(note, dur=dur, vel=vel, warmth=warmth, cutoff_hz=cut)
        add_stereo(bass_bus, b, t_s, gain=0.80, pan=0.0)

    # -----------------------------------------------------------------------
    # 4. CLEAN-TECH PRECISION DRUMS (Kick, Studio Rim/Snap, Micro-Shaker Hats)
    # -----------------------------------------------------------------------
    kick_hard = synth_kick(soft=False)
    kick_soft = synth_kick(soft=True)
    rim_main = synth_rim_snap(soft=False)
    rim_soft = synth_rim_snap(soft=True)

    hard_kicks = [
        4.433, 4.933,
        5.900, 6.400, 6.900, 7.400, 7.900, 8.400, 8.900,
        9.900, 10.400, 10.900, 11.400, 11.900,
    ]
    soft_kicks = [12.600, 13.600, 14.600]  # Half-time warm pulse in Scene 4 Gratitude

    for kt in hard_kicks:
        add_stereo(drum_bus, kick_hard, kt, gain=1.08, pan=0.0)
    for kt in soft_kicks:
        add_stereo(drum_bus, kick_soft, kt, gain=0.72, pan=0.0)

    # Crisp studio rim/snap on beats 2 & 4
    rim_times = [4.433, 6.400, 7.400, 8.400, 10.400, 11.400]
    for rt in rim_times:
        add_stereo(drum_bus, rim_main, rt, gain=0.94, pan=0.05)
    # Subtle soft organic brush pulse on beat 3 of Scene 4
    add_stereo(drum_bus, rim_soft, 13.600, gain=0.40, pan=-0.06)

    # Milimetric 16th-note Hi-Hat / Micro-Shaker groove
    hat_sections = [
        (3.933, 5.360),    # Scene 2 Hero Drop
        (5.900, 9.280),    # Scene 3A (+2s extended)
        (9.900, 12.300),   # Scene 3B (+1.2s extended)
    ]
    vel_pattern = [0.92, 0.38, 0.78, 0.46]
    for sec_start, sec_end in hat_sections:
        step = 0
        while True:
            ht = sec_start + step * 0.125
            if ht >= sec_end - 0.02:
                break
            is_open = (step % 8 == 6)  # Subtle airy offbeat lift every half-bar
            vel = vel_pattern[step % 4] * (1.10 if is_open else 1.0)
            pan = -0.22 if (step % 2 == 0) else 0.22
            add_stereo(drum_bus, synth_hihat(open_hat=is_open, vel=vel), ht, gain=0.88, pan=pan)
            step += 1

    # Sidechain bass & pad cleanly to kick + 3.933s climax sub-impact
    all_duck_triggers = [3.933] + hard_kicks
    sc_bass = build_sidechain_curve(all_duck_triggers, depth=0.68, attack_s=0.004, release_s=0.145)
    sc_pad = build_sidechain_curve(all_duck_triggers, depth=0.34, attack_s=0.006, release_s=0.170)
    sc_soft = build_sidechain_curve(soft_kicks, depth=0.32, attack_s=0.008, release_s=0.220)
    bass_bus *= (sc_bass * sc_soft)[:, None]
    pad_bus *= sc_pad[:, None]

    # -----------------------------------------------------------------------
    # 5. FRAME-SYNCED SOUND DESIGN (ALL 11 EXACT CUES @ 48 kHz)
    # -----------------------------------------------------------------------
    print("[4/5] Layering frame-locked Sound Design (11 storyboard SFX cues)...")
    sfx_log: list[dict] = []

    # Cue 1: 0.00s (f0) - Precision micro-click + subtle startup air whoosh
    add_stereo(sfx_bus, synth_encoder_tick(pitch_mult=1.22, intensity=0.98), 0.003, gain=0.78, pan=0.0)
    add_stereo(
        sfx_bus,
        synth_swept_whoosh(dur=0.28, f_start=260, f_peak=1450, f_end=340, peak_pos=0.35, pan_start=-0.25, pan_end=0.25),
        0.000,
        gain=0.52,
    )
    sfx_log.append({"frame": 0, "time_s": 0.000, "cue": "startup_click_and_air"})

    # Cue 2: 1.40, 1.65, 1.90, 2.15, 2.40s (f42..72) - 5 subtle encoder ticks (9.995 -> 9.999)
    hook_ticks = [1.40, 1.65, 1.90, 2.15, 2.40]
    for i, tt in enumerate(hook_ticks):
        tick = synth_encoder_tick(pitch_mult=0.96 + 0.035 * i, intensity=0.78 + 0.06 * i)
        add_stereo(sfx_bus, tick, tt, gain=0.66, pan=-0.12 + 0.06 * i)
    sfx_log.append({"frame": "42..72", "time_s": hook_ticks, "cue": "hook_5_encoder_ticks"})

    # Cue 3: 2.533s (f76) - Clean filtered whip for diagonal transition
    add_stereo(
        sfx_bus,
        synth_swept_whoosh(dur=0.24, f_start=240, f_peak=1750, f_end=320, peak_pos=0.45, pan_start=-0.50, pan_end=0.50, q=1.8),
        2.440,
        gain=0.62,
    )
    if rem_whip is not None:
        whip_clean = fft_filter(rem_whip, low_hz=220.0, high_hz=6400.0, order=3)
        add_stereo(sfx_bus, whip_clean, 2.490, gain=0.34, pan=0.10)
    sfx_log.append({"frame": 76, "time_s": 2.533, "cue": "scene1_to_2_diagonal_whip"})

    # Cue 4: 2.733s..3.86s (f82..116) - Accelerating precision odometer ticks + clean riser
    add_stereo(sfx_bus, synth_build_riser(dur=1.24), 2.600, gain=0.72)
    # 16 ticks following arranqueTardio acceleration across 2.733s..3.855s
    u_ticks = np.linspace(0.0, 1.0, 16)
    # Accelerating spacing: slower start, tighter cluster near 3.85s
    odo_tick_times = [round(2.733 + (3.855 - 2.733) * (1.0 - (1.0 - u) ** 1.65), 4) for u in u_ticks]
    for i, tt in enumerate(odo_tick_times):
        prog = i / max(len(odo_tick_times) - 1, 1)
        tick = synth_encoder_tick(pitch_mult=0.92 + 0.58 * prog, intensity=0.58 + 0.42 * prog)
        add_stereo(sfx_bus, tick, tt, gain=0.64, pan=-0.16 + 0.32 * prog)
    sfx_log.append({"frame": "82..116", "time_s": [odo_tick_times[0], odo_tick_times[-1]], "count": len(odo_tick_times), "cue": "odometer_accel_ticks_and_riser"})

    # Cue 5: 3.933s (f118) - CLIMAX 10 MIL: Deep round sub-impact + crystalline lock transient
    add_stereo(sfx_bus, synth_climax_impact_lock(), 3.933, gain=1.02)
    sfx_log.append({"frame": 118, "time_s": 3.933, "cue": "climax_10mil_sub_impact_and_lock"})

    # Cue 6: 5.600s (f168) - Clean whip transition from Scene 2 directly into Scene 3A
    add_stereo(
        sfx_bus,
        synth_swept_whoosh(dur=0.25, f_start=250, f_peak=1800, f_end=310, peak_pos=0.46, pan_start=0.52, pan_end=-0.52, q=1.75),
        5.500,
        gain=0.64,
    )
    if rem_whip is not None:
        whip_3a = fft_filter(rem_whip, low_hz=240.0, high_hz=6200.0, order=3)
        add_stereo(sfx_bus, whip_3a, 5.555, gain=0.36, pan=-0.12)
    sfx_log.append({"frame": 168, "time_s": 5.600, "cue": "scene3a_whip"})

    # Cue 7: 9.400s (f282) - Switch + Whoosh (Scene 3B) + 3 agile micro-clicks (9.533, 9.733, 9.933)
    add_stereo(
        sfx_bus,
        synth_swept_whoosh(dur=0.22, f_start=260, f_peak=1650, f_end=350, peak_pos=0.44, pan_start=-0.42, pan_end=0.42, q=1.6),
        9.320,
        gain=0.56,
    )
    if rem_switch is not None:
        sw_len = min(rem_switch.shape[0], int(round(0.095 * SR)))
        sw = fft_filter(rem_switch[:sw_len], low_hz=300.0, high_hz=7200.0, order=2)
        nf = int(round(0.02 * SR))
        sw[-nf:] *= np.linspace(1.0, 0.0, nf)[:, None]
        add_stereo(sfx_bus, sw, 9.392, gain=0.38)
    else:
        add_stereo(sfx_bus, synth_encoder_tick(pitch_mult=1.35, intensity=1.0), 9.400, gain=0.65)
    if rem_whoosh is not None:
        wh_3b = fft_filter(rem_whoosh, low_hz=280.0, high_hz=5800.0, order=2)
        add_stereo(sfx_bus, wh_3b, 9.355, gain=0.28)

    # 3 agile tactile micro-clicks: inovacao (9.533s / f286), precisao (9.733s / f292), tecnologia (9.933s / f298)
    word_clicks = [(9.533, "E5", -0.28), (9.733, "F#5", 0.00), (9.933, "A5", 0.28)]
    for ct, cnote, cpan in word_clicks:
        add_stereo(sfx_bus, synth_ui_microclick(note=cnote, intensity=1.0), ct, gain=0.88, pan=cpan)
    sfx_log.append({"frame": 282, "time_s": 9.400, "cue": "scene3b_switch_whoosh_and_3_microclicks", "clicks_s": [9.533, 9.733, 9.933]})

    # Cue 8: 12.400s (f372) - Soft airy sweep into Scene 4 Gratitude
    add_stereo(
        sfx_bus,
        synth_swept_whoosh(dur=0.54, f_start=260, f_peak=1450, f_end=380, peak_pos=0.45, pan_start=-0.35, pan_end=0.35, q=1.15),
        12.180,
        gain=0.58,
    )
    sfx_log.append({"frame": 372, "time_s": 12.400, "cue": "scene4_airy_sweep"})

    # Cue 9: 15.600s (f468) - Clean diagonal whoosh into Scene 5 Outro
    add_stereo(
        sfx_bus,
        synth_swept_whoosh(dur=0.34, f_start=210, f_peak=1320, f_end=260, peak_pos=0.46, pan_start=-0.50, pan_end=0.50, q=1.5),
        15.460,
        gain=0.58,
    )
    if rem_whoosh is not None:
        wh_5 = fft_filter(time_stretch_resample(rem_whoosh, rate=0.82), low_hz=200.0, high_hz=5000.0, order=2)
        add_stereo(sfx_bus, wh_5, 15.540, gain=0.26, pan=0.14)
    sfx_log.append({"frame": 468, "time_s": 15.600, "cue": "scene5_diagonal_whoosh"})

    # Cue 10: 16.533s (f496) - Minimalist warm harmonic chime (Autêntica logo settle)
    chime = synth_logo_chime()
    add_stereo(sfx_bus, chime, 16.533, gain=0.94)
    sfx_log.append({"frame": 496, "time_s": 16.533, "cue": "logo_harmonic_chime"})

    # -----------------------------------------------------------------------
    # 6. STUDIO SPACE (REVERB), BUS GLUE & EXACT 18.000s TRIM
    # -----------------------------------------------------------------------
    print("[5/5] Applying studio stereo reverb, bus polish & mastering...")
    # Dedicated airy studio hall reverb on melodic stems + subtle room on rim/SFX
    rev_send = pad_bus * 0.42 + pluck_bus * 0.40 + sfx_bus * 0.26
    rev_wet = studio_reverb(rev_send, rt60=1.70, predelay_ms=18.0, hp_hz=220.0, damp_hz=3300.0)

    # Subtle short room glue on drums (only upper mids/highs so kick stays punchy & dry)
    drum_room = studio_reverb(
        fft_filter(drum_bus, low_hz=480.0, high_hz=9000.0, order=2),
        rt60=0.52,
        predelay_ms=8.0,
        hp_hz=480.0,
        damp_hz=5000.0,
    )

    mix = (
        pad_bus * 0.72
        + pluck_bus * 0.84
        + bass_bus * 0.96
        + drum_bus * 1.04
        + sfx_bus * 1.00
        + rev_wet * 0.44
        + drum_room * 0.18
    )

    # Cut cleanly to exact 18.000s (864,000 samples)
    mix = mix[:N_OUT].copy()

    # Keep sub (<125 Hz) tight mono + remove sub-sonic DC rumble (<26 Hz)
    mix = mono_low_end(mix, crossover_hz=125.0)
    mix = fft_filter(mix, low_hz=26.0, high_hz=18500.0, order=3)

    # Gentle warm analog bus saturation glue
    peak_raw = float(np.max(np.abs(mix))) + 1e-12
    mix = mix / peak_raw * 0.88
    mix = soft_saturate(mix, drive=1.16)

    # Graceful organic natural decay across final 1.80s + mandatory smooth 0.15s fade to absolute zero
    t_out = np.arange(N_OUT, dtype=np.float64) / SR
    tail_env = np.ones(N_OUT, dtype=np.float64)
    idx_decay = t_out >= 16.80
    u_dec = np.clip((t_out[idx_decay] - 16.80) / (18.45 - 16.80), 0.0, 1.0)
    tail_env[idx_decay] = np.exp(-2.15 * (u_dec ** 1.45))
    idx_fade = t_out >= 18.45
    u_fade = np.clip((t_out[idx_fade] - 18.45) / 0.15, 0.0, 1.0)
    tail_env[idx_fade] *= 0.5 * (1.0 + np.cos(math.pi * u_fade))
    # Tiny 3ms fade-in at t=0.000s to guarantee zero startup DC click
    n_in = int(round(0.003 * SR))
    tail_env[:n_in] *= 0.5 - 0.5 * np.cos(math.pi * np.linspace(0.0, 1.0, n_in))
    mix *= tail_env[:, None]

    # Pre-master headroom normalization (-2.0 dBFS peak before 2-pass FFmpeg loudnorm)
    peak = float(np.max(np.abs(mix))) + 1e-12
    mix = mix * (db_to_lin(-2.0) / peak)

    meta = {
        "bpm": 120,
        "beat_sec": 0.500,
        "key": "A Major / F# Minor",
        "hard_kicks_s": hard_kicks,
        "soft_kicks_s": soft_kicks,
        "rim_snaps_s": rim_times,
        "sfx_cues": sfx_log,
    }
    return mix, meta


def write_wav_pcm24(path: Path, stereo: np.ndarray) -> None:
    """Write 24-bit stereo WAV cleanly without external libraries."""
    clipped = np.clip(stereo, -1.0, 1.0 - 1.0 / 8388608.0)
    ints = np.round(clipped * 8388607.0).astype(np.int32)
    # Pack 24-bit little-endian signed integers
    b0 = (ints & 0xFF).astype(np.uint8)
    b1 = ((ints >> 8) & 0xFF).astype(np.uint8)
    b2 = ((ints >> 16) & 0xFF).astype(np.uint8)
    packed = np.stack((b0, b1, b2), axis=-1).reshape(-1).tobytes()

    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(3)
        wf.setframerate(SR)
        wf.writeframes(packed)


def master_with_ffmpeg(premaster: Path, final_out: Path) -> dict:
    """2-pass EBU R128 loudnorm (-14 LUFS, TP <= -1.0 dBTP, LRA=8) + exact 18.000s trim."""
    final_out.parent.mkdir(parents=True, exist_ok=True)

    # Pass 1: Measure loudness statistics (TP=-1.1 guarantees final true peak <= -1.0 dBTP)
    pass1_cmd = [
        "ffmpeg", "-y", "-hide_banner",
        "-i", str(premaster),
        "-af", "loudnorm=I=-14:TP=-1.1:LRA=8:print_format=json",
        "-f", "null", "-",
    ]
    res1 = subprocess.run(pass1_cmd, capture_output=True, text=True, check=True)
    json_match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res1.stderr, re.DOTALL)
    if not json_match:
        raise RuntimeError(f"Could not parse loudnorm pass 1 JSON:\n{res1.stderr}")
    stats = json.loads(json_match.group(0))

    # Pass 2: Linear transparent loudness normalization + exact 18.000s trim + smooth tail fade
    ln_filter = (
        f"loudnorm=I=-14:TP=-1.1:LRA=8:linear=true:"
        f"measured_I={stats['input_i']}:"
        f"measured_LRA={stats['input_lra']}:"
        f"measured_TP={stats['input_tp']}:"
        f"measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']},"
        f"aresample={SR},"
        f"atrim=start=0:end=18.600,asetpts=PTS-STARTPTS,"
        f"afade=t=out:st=18.45:d=0.15:curve=hsin"
    )
    pass2_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(premaster),
        "-af", ln_filter,
        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
        str(final_out),
    ]
    subprocess.run(pass2_cmd, check=True)
    return stats


def main() -> int:
    mix, meta = build_mix()
    with tempfile.TemporaryDirectory(prefix="autentica_audio_") as tmpdir:
        premaster = Path(tmpdir) / "premaster_24bit.wav"
        write_wav_pcm24(premaster, mix)
        stats = master_with_ffmpeg(premaster, OUTPUT_WAV)

    print(f"\nMaster written to: {OUTPUT_WAV}")
    print(f"Pass-1 measured: I={stats['input_i']} LUFS, TP={stats['input_tp']} dBTP, LRA={stats['input_lra']} LU")
    print(f"SFX cues synced: {len(meta['sfx_cues'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Procedural retro-maritime sound effects synthesizer & PipeWire/ALSA player."""

from __future__ import annotations

import math
import os
import random
import shutil
import struct
import subprocess
import time
import wave
from pathlib import Path
from typing import Dict, List, Optional


SAMPLE_RATE = 22050


def _clamp16(v: float) -> int:
    v = max(-0.96, min(0.96, v))
    return int(v * 32767.0)


def _write_wav(path: Path, samples: List[float]) -> None:
    raw = bytearray(len(samples) * 2)
    for i, s in enumerate(samples):
        struct.pack_into("<h", raw, i * 2, _clamp16(s))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(raw))


def _synth_cannon(duration: float = 0.46, gain: float = 0.72, deep: bool = False) -> List[float]:
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(109 if deep else 101)
    lp = 0.0
    sub_lp = 0.0
    phase = 0.0
    out: List[float] = []
    base_f = 28.0 if deep else 32.0
    decay = 5.4 if deep else 7.2
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = base_f + (92.0 if deep else 112.0) * math.exp(-t * (11.0 if deep else 14.0))
        phase += math.tau * freq / SAMPLE_RATE
        boom = (math.sin(phase) + 0.35 * math.sin(phase * 0.5)) * math.exp(-t * decay) * 0.92
        white = rng.uniform(-1.0, 1.0)
        lp = lp * 0.87 + white * 0.13
        sub_lp = sub_lp * 0.94 + white * 0.06
        thunder = (lp * 0.70 + sub_lp * 0.85) * math.exp(-t * (7.5 if deep else 10.5))
        snap = (rng.uniform(-1.0, 1.0) * 0.40 if t < 0.025 else 0.0) * math.exp(-t * 48.0)
        out.append(math.tanh((boom + thunder + snap) * 1.55) * gain)
    return out


def _synth_barrage() -> List[float]:
    single = _synth_cannon(duration=0.38, gain=0.60, deep=True)
    offsets = (0, int(SAMPLE_RATE * 0.09), int(SAMPLE_RATE * 0.18))
    total = offsets[-1] + len(single)
    out = [0.0] * total
    for idx, off in enumerate(offsets):
        scale = 1.0 - idx * 0.08
        for i, v in enumerate(single):
            out[off + i] += v * scale
    return [math.tanh(v) * 0.72 for v in out]


def _synth_hit(crit: bool = False) -> List[float]:
    """Multi-snap wood-shatter crunch & crash impact."""
    dur = 0.40 if crit else 0.32
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(202 if crit else 203)
    lp = 0.0
    phase = 0.0
    ring_p1 = 0.0
    ring_p2 = 0.0
    snap_times = (0.0, 0.032, 0.075, 0.125)
    out: List[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 50.0 + 160.0 * math.exp(-t * 22.0)
        phase += math.tau * freq / SAMPLE_RATE
        thud = (math.sin(phase) + 0.4 * math.sin(phase * 1.7)) * math.exp(-t * 10.5) * 0.78
        w = rng.uniform(-1.0, 1.0)
        lp = lp * 0.62 + w * 0.38
        crash_env = math.exp(-t * 11.5)
        snaps = 0.0
        for st_t in snap_times:
            dt_s = t - st_t
            if 0.0 <= dt_s < 0.045:
                snaps += rng.uniform(-1.0, 1.0) * math.exp(-dt_s * 75.0) * 0.72
        ring = 0.0
        if crit:
            ring_p1 += math.tau * 740.0 / SAMPLE_RATE
            ring_p2 += math.tau * 1110.0 / SAMPLE_RATE
            ring = (math.sin(ring_p1) * 0.30 + math.sin(ring_p2) * 0.22) * math.exp(-t * 8.5)
        out.append(math.tanh((thud + lp * crash_env * 0.95 + snaps + ring) * 1.45) * 0.65)
    return out


def _synth_player_hit() -> List[float]:
    n = int(SAMPLE_RATE * 0.38)
    rng = random.Random(303)
    lp = 0.0
    phase = 0.0
    out: List[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 36.0 + 82.0 * math.exp(-t * 14.0)
        phase += math.tau * freq / SAMPLE_RATE
        thud = (math.sin(phase) + 0.42 * math.sin(phase * 2.1)) * math.exp(-t * 8.5)
        w = rng.uniform(-1.0, 1.0)
        lp = lp * 0.76 + w * 0.24
        snap = w * math.exp(-abs(t - 0.04) * 65.0) * 0.55
        out.append(math.tanh((thud * 0.8 + lp * math.exp(-t * 10.5) * 0.75 + snap) * 1.5) * 0.65)
    return out


def _synth_splash() -> List[float]:
    n = int(SAMPLE_RATE * 0.24)
    rng = random.Random(404)
    lp = 0.0
    prev = 0.0
    out: List[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.04) * math.pi * 0.5) * math.exp(-t * 12.0)
        w = rng.uniform(-1.0, 1.0)
        lp = lp * 0.78 + w * 0.22
        hp = lp - prev * 0.65
        prev = lp
        out.append(hp * env * 0.42)
    return out


def _synth_keg() -> List[float]:
    n = int(SAMPLE_RATE * 0.52)
    rng = random.Random(505)
    lp = 0.0
    phase = 0.0
    out: List[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 26.0 + 82.0 * math.exp(-t * 9.0)
        phase += math.tau * freq / SAMPLE_RATE
        sub = math.sin(phase) * math.exp(-t * 5.2) * 0.90
        lp = lp * 0.86 + rng.uniform(-1.0, 1.0) * 0.14
        roar = lp * math.exp(-t * 7.2) * 0.95
        out.append(math.tanh((sub + roar) * 1.5) * 0.68)
    return out


def _synth_notes(notes: List[tuple[float, float, float]], gain: float = 0.40, bright: float = 0.25) -> List[float]:
    total = int(SAMPLE_RATE * (max(st + dur for _, st, dur in notes) + 0.05))
    out = [0.0] * total
    for freq, start, dur in notes:
        i0 = int(start * SAMPLE_RATE)
        nn = int(dur * SAMPLE_RATE)
        for j in range(nn):
            if i0 + j >= total:
                break
            t = j / SAMPLE_RATE
            atk = min(1.0, t / 0.012)
            dec = math.exp(-t * (4.5 / max(0.08, dur)))
            val = (
                math.sin(math.tau * freq * t)
                + bright * math.sin(math.tau * freq * 2.0 * t)
                + (bright * 0.4) * math.sin(math.tau * freq * 3.0 * t)
            )
            out[i0 + j] += val * atk * dec * gain
    return [math.tanh(v) * 0.55 for v in out]


def _synth_bell() -> List[float]:
    """Two-strike brass harbor ship's bell."""
    total = int(SAMPLE_RATE * 0.62)
    out = [0.0] * total
    for start in (0.0, 0.20):
        i0 = int(start * SAMPLE_RATE)
        nn = int(0.42 * SAMPLE_RATE)
        for j in range(nn):
            if i0 + j >= total:
                break
            t = j / SAMPLE_RATE
            atk = min(1.0, t / 0.005)
            val = (
                math.sin(math.tau * 784.0 * t) * math.exp(-t * 7.0) * 0.65
                + math.sin(math.tau * 1568.0 * t) * math.exp(-t * 11.0) * 0.30
                + math.sin(math.tau * 2160.0 * t) * math.exp(-t * 16.0) * 0.16
            )
            out[i0 + j] += val * atk * 0.48
    return [math.tanh(v) * 0.50 for v in out]


def _synth_boss_horn() -> List[float]:
    n = int(SAMPLE_RATE * 0.65)
    out: List[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        atk = min(1.0, t / 0.08)
        rel = math.exp(-max(0.0, t - 0.35) * 6.5)
        vib = 1.0 + math.sin(math.tau * 4.5 * t) * 0.008
        f1 = 73.42 * vib
        f2 = 110.0 * vib
        horn = (
            math.sin(math.tau * f1 * t) * 0.55
            + math.sin(math.tau * f1 * 2.0 * t) * 0.28
            + math.sin(math.tau * f1 * 3.0 * t) * 0.14
            + math.sin(math.tau * f2 * t) * 0.35
        )
        out.append(math.tanh(horn * 1.2) * atk * rel * 0.52)
    return out


class SoundBank:
    """Synthesizes and plays lightweight maritime sound effects asynchronously."""

    COOLDOWNS: Dict[str, float] = {
        "cannon": 0.07,
        "cannon_far": 0.08,
        "barrage": 0.15,
        "hit": 0.06,
        "crit": 0.08,
        "player_hit": 0.12,
        "splash": 0.14,
        "keg": 0.12,
        "sink": 0.18,
        "coin": 0.06,
        "upgrade": 0.08,
        "patch": 0.10,
        "port_bell": 0.25,
        "autopirate": 0.30,
        "boss": 0.40,
        "level_up": 0.25,
        "curiosity": 0.08,
        "sunk": 0.40,
    }

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._player = self._detect_player()
        self._cache_dir = Path("/tmp") / f"pirate_strip_sfx_{os.getuid()}_v2"
        self._files: Dict[str, Path] = {}
        self._last_played: Dict[str, float] = {}
        self._procs: List[subprocess.Popen] = []
        if self._player is not None:
            self._prepare_sounds()

    @staticmethod
    def _detect_player() -> Optional[str]:
        for cmd in ("pw-play", "paplay", "aplay"):
            path = shutil.which(cmd)
            if path:
                return path
        return None

    def _prepare_sounds(self) -> None:
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            return

        builders = {
            "cannon": lambda: _synth_cannon(duration=0.40, gain=0.66, deep=False),
            "cannon_far": lambda: _synth_cannon(duration=0.56, gain=0.76, deep=True),
            "barrage": lambda: _synth_barrage(),
            "hit": lambda: _synth_hit(crit=False),
            "crit": lambda: _synth_hit(crit=True),
            "player_hit": lambda: _synth_player_hit(),
            "splash": lambda: _synth_splash(),
            "keg": lambda: _synth_keg(),
            "sink": lambda: _synth_notes(
                [(392.0, 0.0, 0.12), (493.88, 0.08, 0.14), (587.33, 0.16, 0.24)],
                gain=0.38,
                bright=0.28,
            ),
            "coin": lambda: _synth_notes(
                [(987.77, 0.0, 0.09), (1318.51, 0.06, 0.18)],
                gain=0.32,
                bright=0.32,
            ),
            "upgrade": lambda: _synth_notes(
                [(440.0, 0.0, 0.10), (554.37, 0.07, 0.11), (659.25, 0.14, 0.13), (880.0, 0.21, 0.24)],
                gain=0.36,
                bright=0.24,
            ),
            "patch": lambda: _synth_notes(
                [(220.0, 0.0, 0.06), (293.66, 0.08, 0.08)],
                gain=0.38,
                bright=0.14,
            ),
            "port_bell": _synth_bell,
            "autopirate": lambda: _synth_notes(
                [(392.0, 0.0, 0.12), (493.88, 0.09, 0.12), (587.33, 0.18, 0.14), (783.99, 0.27, 0.30)],
                gain=0.38,
                bright=0.32,
            ),
            "boss": _synth_boss_horn,
            "level_up": lambda: _synth_notes(
                [(523.25, 0.0, 0.11), (659.25, 0.08, 0.11), (783.99, 0.16, 0.12), (1046.50, 0.24, 0.28)],
                gain=0.36,
                bright=0.30,
            ),
            "curiosity": lambda: _synth_notes(
                [(659.25, 0.0, 0.10), (830.61, 0.06, 0.12), (987.77, 0.12, 0.18)],
                gain=0.30,
                bright=0.22,
            ),
            "sunk": lambda: _synth_notes(
                [(329.63, 0.0, 0.22), (261.63, 0.18, 0.22), (220.0, 0.36, 0.40)],
                gain=0.38,
                bright=0.20,
            ),
        }

        for name, fn in builders.items():
            wav_path = self._cache_dir / f"{name}.wav"
            try:
                if not wav_path.exists():
                    _write_wav(wav_path, fn())
                self._files[name] = wav_path
            except OSError:
                continue

    def _reap(self) -> None:
        if not self._procs:
            return
        self._procs = [p for p in self._procs if p.poll() is None]

    def play(self, name: str) -> None:
        if not self.enabled or self._player is None:
            return
        wav_path = self._files.get(name)
        if wav_path is None:
            return

        now = time.monotonic()
        cd = self.COOLDOWNS.get(name, 0.08)
        if now - self._last_played.get(name, 0.0) < cd:
            return
        self._last_played[name] = now

        self._reap()
        if len(self._procs) >= 6:
            return

        try:
            proc = subprocess.Popen(
                [self._player, str(wav_path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._procs.append(proc)
        except OSError:
            pass

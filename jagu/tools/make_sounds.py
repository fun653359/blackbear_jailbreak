"""효과음·배경음 생성기 (개발용 도구, 게임 실행에는 필요 없음).

실행: python tools/make_sounds.py  →  assets/sfx/*.ogg  (ffmpeg로 wav → ogg 변환, 웹에서도 재생되게)
jsfxr처럼 사각파·삼각파·잡음을 조합해 8비트 느낌 소리를 만든다.
※ 생성형 AI(Claude)가 작성한 소리 생성 코드. CREDITS.md에 기록.
"""
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "sfx")
os.makedirs(OUT, exist_ok=True)
SR = 22050
rng = np.random.default_rng(7)


def t(dur):
    return np.arange(int(SR * dur)) / SR


def square(freq, dur, duty=0.5):
    f = np.broadcast_to(freq, t(dur).shape) if np.ndim(freq) else np.full(int(SR * dur), freq)
    phase = np.cumsum(f) / SR
    return np.where((phase % 1.0) < duty, 1.0, -1.0)


def tri(freq, dur):
    f = np.full(int(SR * dur), freq) if not np.ndim(freq) else freq
    phase = np.cumsum(f) / SR
    return 2 * np.abs(2 * (phase % 1.0) - 1) - 1


def noise(dur):
    return rng.uniform(-1, 1, int(SR * dur))


def sweep(f0, f1, dur):
    return np.linspace(f0, f1, int(SR * dur))


def env(sig, attack=0.005, decay=None):
    n = len(sig)
    e = np.ones(n)
    a = max(1, int(SR * attack))
    e[:a] = np.linspace(0, 1, a)
    if decay is None:
        e *= np.linspace(1, 0, n) ** 1.5
    return sig * e


def lowpass(sig, k=6):
    kernel = np.ones(k) / k
    return np.convolve(sig, kernel, mode="same")


def write(name, sig, vol=0.5):
    sig = np.clip(sig * vol, -1, 1)
    data = (sig * 32767).astype("<i2").tobytes()
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)


def cat(*parts):
    return np.concatenate(parts)


NOTE = {n: 440 * 2 ** ((i - 9) / 12) for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def hz(name, octave):
    return NOTE[name] * 2 ** (octave - 4)


def sfx():
    write("ui_move", env(square(880, 0.045, 0.25)), 0.25)
    write("ui_select", cat(env(square(660, 0.05, 0.25)), env(square(990, 0.08, 0.25))), 0.3)
    write("pickup", cat(*[env(square(hz(n, 6), 0.06, 0.25)) for n in ("C", "E", "G")]), 0.3)
    door = lowpass(noise(0.12), 10) * 0.8 + tri(110, 0.12) * 0.6
    write("door", cat(env(door), env(square(220, 0.08, 0.1)) * 0.4), 0.55)
    static = lowpass(noise(0.6), 2) * (0.6 + 0.4 * np.sin(t(0.6) * 40))
    write("tv", cat(env(static, decay=None), env(square(1320, 0.12, 0.5))), 0.35)
    write("skill", env(square(sweep(300, 1200, 0.25), 0.25, 0.3)), 0.3)
    write("alert", cat(env(square(1400, 0.07)), np.zeros(int(SR * 0.03)), env(square(1400, 0.1))), 0.3)
    write("suspicious", env(square(sweep(500, 820, 0.16), 0.16, 0.3)), 0.25)
    write("punch", env(lowpass(noise(0.08), 4) + tri(150, 0.08)), 0.6)
    write("takedown", cat(env(lowpass(noise(0.1), 3) + tri(120, 0.1)), env(square(sweep(500, 120, 0.25), 0.25, 0.4)) * 0.5), 0.6)
    write("hurt", env(square(sweep(600, 180, 0.22), 0.22, 0.4)), 0.4)
    wasted = cat(env(tri(hz("A", 3), 0.35)), env(tri(hz("F", 3), 0.35)), env(tri(hz("D", 3), 0.7)))
    write("wasted", wasted + lowpass(noise(len(wasted) / SR), 20) * 0.15, 0.6)
    write("slip", env(square(sweep(1300, 260, 0.32), 0.32, 0.5)), 0.3)
    siren = np.where((t(0.9) * 4).astype(int) % 2 == 0, 1.0, 0.0)
    write("alarm", env(square(np.where(siren > 0, 900, 650), 0.9, 0.5), decay=None) * 0.8, 0.3)
    honk = square(400, 0.35, 0.5) * 0.5 + square(505, 0.35, 0.5) * 0.5
    write("honk", env(honk, decay=None) * np.linspace(1, 0.6, len(honk)), 0.35)
    write("crash", env(lowpass(noise(0.6), 3) + tri(sweep(90, 40, 0.6), 0.6) * 0.8), 0.6)
    chime = sum(env(square(f, 0.4, 0.15)) * w for f, w in ((1568, 0.5), (2093, 0.35), (2637, 0.25)))
    write("freeze", chime, 0.3)
    write("dash", env(lowpass(noise(0.22), 2) * np.linspace(0.3, 1, int(SR * 0.22))), 0.35)
    jingle = cat(*[env(square(hz(n, o), d, 0.3)) for n, o, d in (("C", 5, 0.1), ("E", 5, 0.1), ("G", 5, 0.1), ("C", 6, 0.35))])
    write("clear", jingle, 0.3)
    write("step_noise", env(lowpass(noise(0.05), 3)), 0.25)
    write("wrong", env(square(140, 0.18, 0.5)), 0.3)
    # 피그마 반영: 간수 발소리, TV 치지직(반복용), 능력 3종, 무전기 부수기
    write("guard_step", env(lowpass(noise(0.07), 5) + tri(70, 0.07) * 0.6), 0.5)
    st = lowpass(noise(1.0), 2) * (0.7 + 0.3 * np.sin(t(1.0) * 2 * np.pi * 7))
    write("tv_static", st, 0.35)  # 1초짜리, 끝과 처음이 이어지게 반복 재생
    meow = square(np.concatenate([np.linspace(500, 900, int(SR * 0.12)), np.linspace(900, 420, int(SR * 0.22))]), 0.34, 0.3)
    write("cat", env(meow) + env(lowpass(noise(0.34), 2)) * 0.25, 0.3)
    write("capture", cat(env(square(sweep(300, 900, 0.18), 0.18, 0.4)), env(square(hz("C", 6), 0.08, 0.3)),
                         env(square(hz("G", 6), 0.16, 0.3))), 0.3)
    write("radio_break", cat(env(square(1800, 0.05, 0.5)), env(lowpass(noise(0.18), 2))), 0.4)
    write("lights", cat(env(square(220, 0.04, 0.5)), np.zeros(int(SR * 0.05)),
                        env(square(sweep(700, 120, 0.35), 0.35, 0.5))), 0.3)


def drum_hat(dur=0.04):
    return env(noise(dur) * 0.4)


def drum_kick(dur=0.12):
    return env(tri(sweep(150, 45, dur), dur))


def place(track, sig, at):
    i = int(at * SR)
    j = min(len(track), i + len(sig))
    track[i:j] += sig[: j - i]


def bgm_prison():
    bpm = 88
    beat = 60 / bpm
    bars = 8
    total = bars * 4 * beat
    track = np.zeros(int(total * SR) + SR)
    prog = [("A", "C", "E"), ("F", "A", "C"), ("G", "B", "D"), ("E", "G#", "B")] * 2
    for b, chord in enumerate(prog):
        root = chord[0]
        for k in range(4):
            at = (b * 4 + k) * beat
            place(track, env(tri(hz(root, 2), beat * 0.9)) * 0.55, at)
            if k % 2 == 0:
                place(track, drum_kick() * 0.5, at)
            place(track, drum_hat() * 0.25, at + beat / 2)
        # 조용한 아르페지오 (발끝으로 걷는 느낌)
        for k, n in enumerate(chord * 2 + chord[:2]):
            octv = 4 if n in ("A", "B", "G#") and chord[0] == "E" else 4
            at = b * 4 * beat + k * beat / 2
            place(track, env(square(hz(n, octv), beat * 0.35, 0.2)) * 0.12, at)
    return track[: int(total * SR)]


def bgm_boss():
    bpm = 150
    beat = 60 / bpm
    bars = 8
    total = bars * 4 * beat
    track = np.zeros(int(total * SR) + SR)
    roots = ["E", "E", "C", "D"] * 2
    lead = ["E", "G", "B", "E", "D", "B", "G", "B"]
    for b, root in enumerate(roots):
        for k in range(8):
            at = (b * 4) * beat + k * beat / 2
            place(track, env(square(hz(root, 2), beat * 0.4, 0.5)) * 0.25, at)
            place(track, drum_hat(0.03) * 0.25, at)
        for k in range(4):
            if k % 2 == 0:
                place(track, drum_kick() * 0.6, (b * 4 + k) * beat)
            else:
                place(track, env(lowpass(noise(0.1), 2)) * 0.35, (b * 4 + k) * beat)
        for k, n in enumerate(lead):
            at = b * 4 * beat + k * beat / 2
            o = 5 if b % 2 == 0 else 4
            place(track, env(square(hz(n, o), beat * 0.3, 0.25)) * 0.1, at)
    return track[: int(total * SR)]


def bgm_title():
    bpm = 70
    beat = 60 / bpm
    total = 8 * 4 * beat
    track = np.zeros(int(total * SR) + SR)
    prog = [("A", "C", "E"), ("D", "F", "A"), ("E", "G#", "B"), ("A", "C", "E")] * 2
    for b, chord in enumerate(prog):
        pad = env(tri(hz(chord[0], 2), beat * 3.8), decay=None)
        place(track, pad * np.linspace(1, 0.2, len(pad)) * 0.4, b * 4 * beat)
        for k, n in enumerate(chord + chord[1:2]):
            place(track, env(tri(hz(n, 5), beat * 0.9)) * 0.18, (b * 4 + k) * beat)
    return track[: int(total * SR)]


if __name__ == "__main__":
    sfx()
    write("bgm_prison", bgm_prison(), 0.45)
    write("bgm_boss", bgm_boss(), 0.45)
    write("bgm_title", bgm_title(), 0.45)
    import shutil
    import subprocess
    if shutil.which("ffmpeg"):
        for name in os.listdir(OUT):
            if name.endswith(".wav"):
                src = os.path.join(OUT, name)
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-c:a", "libvorbis",
                                "-q:a", "3", src[:-4] + ".ogg"], check=True)
                os.remove(src)
    print(sorted(os.listdir(OUT)))

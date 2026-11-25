"""애니메이션 시연 영상 만들기 (발표·보고서용).

게임을 화면 없이 돌리면서 장면을 정해진 대본대로 연출하고, 프레임을 ffmpeg로 바로 넘겨 mp4로 만든다.
    python tools/record_demo.py                  → demo/animation_demo.mp4 (약 40초, 1280×720, 30fps, 소리 없음)
    python tools/record_demo.py --preview        → demo/preview_*.png (영상 대신 중요한 순간 몇 장만)

필요: ffmpeg (영상 만들 때만)
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from src import settings as S  # noqa: E402
from src.ui import text  # noqa: E402

T = S.TILE_SIZE
DT = 1 / 30
W, H = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
V = pygame.Vector2

# 미리보기로 저장할 순간: (장면 이름, 프레임 번호)
PREVIEW = {("title", 60), ("trap", 120), ("dummy", 45), ("key_door", 40), ("tv", 60), ("combat", 18),
           ("combat", 40), ("combat", 75), ("combat", 150), ("taxi", 55), ("taxi", 90), ("taxi", 140),
           ("result", 90), ("wasted", 70), ("laundry", 30), ("laundry", 110), ("cctv", 40), ("cctv", 70)}


class Recorder:
    def __init__(self, app, out, preview):
        self.app, self.out, self.preview = app, out, preview
        self.files, self.proc, self.caption = [], None, ""

    def begin(self, name, caption):
        self.name, self.i, self.caption = name, 0, caption
        if not self.preview:
            self.part = self.out / f"scene_{len(self.files):02d}_{name}.part.mp4"
            self.proc = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                 "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                 "-pix_fmt", "yuv420p", str(self.part)], stdin=subprocess.PIPE)

    def run(self, n, each=None):
        for k in range(n):
            if each:
                each(k)
            self.app.step(DT)
            frame = self.app.screen.copy()
            if self.caption:   # 영상 위 설명 자막 (게임 화면에는 없음)
                label = text.render(self.caption, "b", (255, 255, 255), 2, outline=(0, 0, 0))
                box = pygame.Surface((label.get_width() + 28, label.get_height() + 14), pygame.SRCALPHA)
                box.fill((0, 0, 0, 170))
                r = box.get_rect(midbottom=(W // 2, H - 116))   # 아래 능력 바 바로 위
                frame.blit(box, r)
                frame.blit(label, label.get_rect(center=r.center))
            if self.proc:
                self.proc.stdin.write(pygame.image.tobytes(frame, "RGB"))
            elif (self.name, self.i) in PREVIEW:
                pygame.image.save(frame, str(self.out / f"preview_{self.name}_{self.i:03d}.png"))
            self.i += 1

    def end(self):
        if self.proc:
            self.proc.stdin.close()
            if self.proc.wait() == 0:
                final = self.part.with_name(self.part.name.replace(".part", ""))
                self.part.rename(final)
                self.files.append(final)
            else:
                raise SystemExit(f"ffmpeg 실패: {self.name}")
            self.proc = None

    def join(self, target):
        lst = self.out / "scenes.txt"
        lst.write_text("".join(f"file '{f.name}'\n" for f in self.files), encoding="utf-8")
        tmp = target.with_name(target.stem + ".part.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-c", "copy", str(tmp)], check=True)
        tmp.rename(target)
        for f in self.files:
            f.unlink()
        lst.unlink()


# ── 대본 도우미 ──
def play(app):
    return app.top


def place(scene, tile):
    w = scene.world
    p = w.player
    p.hitbox.center = (int((tile[0] + 0.5) * T), int((tile[1] + 0.5) * T))
    p._origin = V(p.hitbox.topleft)
    w._update_visible()
    scene.camera.snap(p.pos)


def steer(scene, move=(0, 0), run=False):
    scene.world.player._read_input = lambda: (V(move), run)


def aim(scene, point):
    scene._aim = lambda: V(point)


def start_stage(app, stage_id, equipped=None, intro=2.2):
    from src.scenes.play import PlayScene
    if equipped is not None:
        app.save["skills"] = [s for s in equipped if s]
        app.save["equipped"] = list(equipped)
    app.reset_to(PlayScene(app, stage_id))
    sc = app.top
    sc.intro_timer = intro
    steer(sc)
    aim(sc, sc.world.player.pos + V(200, 0))
    return sc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "demo"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    import random
    random.seed(3)
    import src.game as game_module
    game_module.SAVE_PATH = out / "_demo_save.json"
    app = game_module.App()
    app.audio.ok = False
    app.cursor.draw = lambda surface: None   # 화면 없는 환경이라 마우스 커서는 숨김
    rec = Recorder(app, out, args.preview)

    # 1. 타이틀
    rec.begin("title", "타이틀: 제목이 떨어지고 글자가 출렁, 아래로 추격전")
    rec.run(100)
    rec.end()

    # 2. 스테이지 1 — 전환·자막·달리기 먼지·가시·바나나
    sc = start_stage(app, 1, [None, None, None])
    rec.begin("trap", "네모 조각 전환 → 스테이지 자막 → 달리기 먼지, 가시, 바나나")
    rec.run(70)
    steer(sc, (1, 0), True)
    aim(sc, sc.world.player.pos + V(600, 0))
    rec.run(60)
    steer(sc)
    rec.run(25)
    rec.end()

    # 3. 연습용 간수가 발견 → '?' 흔들림, '!' 튀어나옴, 알림이 미끄러져 내려옴
    g = sc.world.guards[0]
    f = V(round(g.facing.x), round(g.facing.y))
    place(sc, (g.tile[0] + int(f.x * 3), g.tile[1] + int(f.y * 3)))
    aim(sc, g.pos)
    rec.begin("dummy", "간수가 발견: '?'가 흔들리다 '!'가 톡 튀어나옴")
    rec.run(80)
    rec.end()

    # 4. 열쇠 줍기(HUD로 날아감) → 감옥문이 위로 올라가며 열림
    w = sc.world
    place(sc, (23, 11))
    rec.begin("key_door", "열쇠가 HUD로 날아가고, 감옥문이 스르륵 올라감")
    rec.run(6)
    w.interact()
    rec.run(30)
    place(sc, (24, 7))
    aim(sc, V(25.5 * T, 7.5 * T))
    rec.run(6)
    w.interact()
    rec.run(36)
    rec.end()

    # 5. 진짜 TV 시청 → TV 꺼짐 → 능력 획득 (고리·반짝이·칸 튀어나옴)
    place(sc, (31, 5))
    aim(sc, V(31.5 * T, 4.5 * T))
    rec.begin("tv", "TV를 보면 방송이 크게 뜨고 (능력마다 채널이 다름), 끝나면 새 밈 능력")
    rec.run(6)
    w.interact()
    rec.run(int(S.TV_WATCH_TIME * 30) + 60)
    rec.end()

    # 6. 출구 → 꽃가루 → 결과 화면 별
    place(sc, (38, 7))
    steer(sc, (1, 0))
    rec.begin("result", "탈출! 꽃가루 → 별이 하나씩 튀어나옴")
    rec.run(150)
    rec.end()

    # 6-2. 세탁실 — 빨래 바구니에 숨기, 환풍구로 기어가기
    sc = start_stage(app, 3, ["cat", "lights", "freeze"], intro=0.4)
    w = sc.world
    rec.begin("laundry", "새 요소: 빨래 바구니에 쏙 숨기 → 환풍구로 기어가기")
    place(sc, w.hides[0].tile)
    rec.run(8)
    w.interact()
    rec.run(50)
    w.interact()
    place(sc, (3, 5))
    steer(sc, (0, 1))
    rec.run(75)
    steer(sc)
    rec.end()

    # 6-3. 감시탑 — CCTV에 찍히면 경보, 불 좀 꺼줄래로 화면 끄기
    sc = start_stage(app, 4, ["lights", "freeze", "confuse"], intro=0.4)
    w = sc.world
    cam = w.cctvs[1]
    place(sc, (cam.tile[0], cam.tile[1] + 3))
    aim(sc, cam.pos)
    rec.begin("cctv", "새 요소: CCTV — 1초 찍히면 경보, '불 좀 꺼줄래'로 화면 끄기")
    rec.run(45)
    w.cast_skill(0, cam.pos)
    rec.run(40)
    rec.end()

    # 7. 스테이지 2 — 일시정지 창, 무전기 탈취, 냥냥펀치, 그물 포획
    sc = start_stage(app, 2, ["cat", "capture", "freeze"], intro=0.4)
    w = sc.world
    rec.begin("combat", "등 뒤 무전기 탈취 → 냥냥펀치(타격 멈춤) → 그물로 포획, 쓰러짐")
    rec.run(10)
    g = w.guards[0]
    back = g.pos - g.facing.normalize() * (T * 0.8)   # 간수 바로 등 뒤
    w.player.hitbox.center = (round(back.x), round(back.y))
    w.player._origin = V(w.player.hitbox.topleft)
    w._update_visible()
    sc.camera.snap(w.player.pos)
    aim(sc, g.pos)
    w.player.facing = (g.pos - w.player.feet).normalize()
    w.attack()
    rec.run(26)
    w.cast_skill(0, g.pos)
    rec.run(26)
    w.cast_skill(1, g.pos)
    rec.run(70)
    # 얼음땡
    g1 = w.guards[1]
    place(sc, (g1.tile[0], g1.tile[1] + 2) if w.passable(g1.tile[0], g1.tile[1] + 2) else (30, 4))
    rec.run(4)
    w.cast_skill(2, g1.pos)
    rec.run(45)
    rec.end()

    # 8. 택시 보스 — 부릉부릉 예고, 가즈아 잔상, 돌진 흙먼지, 쾅(납작·별), 마지막 한 방 꽃가루
    from src.levels import STAGE_COUNT
    sc = start_stage(app, STAGE_COUNT, ["dash", "cat", "freeze"], intro=0.6)
    w = sc.world
    taxi = w.taxi
    place(sc, (12, 6))
    aim(sc, taxi.pos)
    rec.begin("taxi", "택시: 부릉부릉 → 가즈아 잔상으로 피하기 → 쾅! → 마지막 한 방")
    rec.run(30)
    taxi.rect.center = (int(12.5 * T), int(3.5 * T))
    taxi._origin = V(taxi.rect.topleft)
    taxi._set_dir(V(0, 1))
    taxi.state, taxi.timer = "windup", S.TAXI_WINDUP_TIME
    w.say(taxi, "빵빵!")
    rec.run(14)
    aim(sc, w.player.pos + V(400, 0))
    w.player.facing = V(1, 0)
    w.cast_skill(0, w.player.pos + V(400, 0))
    rec.run(40)
    steer(sc, (-1, 0), True)
    aim(sc, taxi.pos)
    rec.run(10)
    steer(sc)
    taxi.hp = 1
    w.attack()
    rec.run(110)
    rec.end()

    # 9. 게임 오버 — WASTED가 쾅 찍힘
    sc = start_stage(app, 2, intro=0.0)
    rec.begin("wasted", "잡히면: 흑백 화면에 WASTED가 쾅")
    rec.run(10)
    sc.world.fail("간수에게 검거됐다!")
    rec.run(110)
    rec.end()

    if args.preview:
        print("미리보기:", sorted(p.name for p in out.glob("preview_*.png")))
    else:
        target = out / "animation_demo.mp4"
        rec.join(target)
        print("영상:", target)
    save = out / "_demo_save.json"
    if save.exists():
        save.unlink()


if __name__ == "__main__":
    main()

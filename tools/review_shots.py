"""리뷰용 스크린샷 한 벌 찍기: 타이틀부터 엔딩까지 주요 화면을 PNG로 저장한다.

    python tools/review_shots.py 출력폴더

비평가·창작가 피드백 루프에서 '지금 게임이 어떻게 보이는지'를 같은 조건으로 비교하려고 만든 도구.
(화면 없이 돌아가는 SDL dummy 드라이버, 무작위 씨앗 고정)
"""
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pygame  # noqa: E402

import record_demo as R  # noqa: E402
import src.game as G  # noqa: E402
from src import settings as S  # noqa: E402

T = S.TILE_SIZE
V = pygame.Vector2


def main(out):
    random.seed(7)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    G.SAVE_PATH = out / "_save.json"
    if G.SAVE_PATH.exists():
        G.SAVE_PATH.unlink()
    app = G.App()
    app.audio.ok = False
    app.cursor.draw = lambda s: None

    def run(n):
        for _ in range(n):
            app.step(1 / 30)

    def shot(name, n=0):
        run(n)
        pygame.image.save(app.screen, str(out / f"{name}.png"))

    from src.scenes.menus import HowToScene, PauseScene, RecordsScene
    from src.scenes.stage_select import StageSelectScene
    from src.scenes.title import TitleScene

    app.reset_to(TitleScene(app))
    shot("01_title", 60)
    app.save["unlocked"] = 5
    app.save["skills"] = ["cat", "lights", "freeze", "dash"]
    app.save["equipped"] = ["cat", "lights", "freeze"]
    app.save["stars"] = {"1": 3, "2": 2}
    app.reset_to(StageSelectScene(app))
    shot("02_stage_select", 50)
    app.reset_to(HowToScene(app))
    shot("03_howto", 40)

    # 스테이지 1: 시작 + 힌트
    sc = R.start_stage(app, 1, ["cat", "lights", "freeze"], intro=0)
    shot("04_stage1_start", 45)
    g = sc.world.guards[0]
    f = V(round(g.facing.x), round(g.facing.y))
    R.place(sc, (g.tile[0] + int(f.x * 3), g.tile[1] + int(f.y * 3)))
    R.aim(sc, g.pos)
    shot("05_stage1_spotted", 50)
    # TV 방송
    w = sc.world
    R.place(sc, (31, 5))
    R.aim(sc, V(31.5 * T, 4.5 * T))
    run(4)
    w.interact()
    shot("06_tv_broadcast", 30)
    run(int(S.TV_WATCH_TIME * 30) + 30)
    # 일시정지
    app.push(PauseScene(app, sc))
    shot("07_pause", 20)
    app.pop()
    run(5)
    # 결과 화면
    R.place(sc, (38, 7))
    R.steer(sc, (1, 0))
    run(80)
    shot("08_result", 70)

    # 스테이지 2: 복도 간수
    sc = R.start_stage(app, 2, ["cat", "lights", "freeze"], intro=0)
    run(40)
    R.place(sc, (12, 9))
    shot("09_stage2_corridor", 60)
    # 스테이지 3: 세탁실
    sc = R.start_stage(app, 3, ["cat", "lights", "freeze"], intro=0)
    run(40)
    R.place(sc, (15, 6))
    shot("10_stage3_laundry", 40)
    # 스테이지 4: 감시 복도 CCTV
    sc = R.start_stage(app, 4, ["cat", "lights", "freeze"], intro=0)
    run(40)
    R.place(sc, (12, 9))
    shot("11_stage4_cctv", 50)
    # 스테이지 5: 보스
    sc = R.start_stage(app, 5, ["freeze", "lights", "capture"], intro=0)
    run(40)
    w = sc.world
    tx = w.taxi
    tx.rect.center = (8.5 * T, 9.5 * T)
    tx._origin = V(tx.rect.topleft)
    R.place(sc, (17, 9))
    tx._set("roam", 9)
    tx.charge_cd = 9
    tx._start_windup(w, V(1, 0), feint_ok=False)
    shot("12_boss_windup", 12)
    R.place(sc, (17, 13))
    tx._set("roam", 9)
    tx._start_trunk(w)
    shot("13_boss_luggage", 26)
    # 게임 오버 (WASTED)
    sc = R.start_stage(app, 2, ["cat", "lights", "freeze"], intro=0)
    run(40)
    R.place(sc, (12, 8))
    sc.world.fail("간수에게 검거됐다!")
    shot("14_wasted", 40)
    run(60)
    shot("15_gameover_menu", 30)
    app.reset_to(RecordsScene(app))
    shot("16_records", 40)
    print("saved to", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "review")

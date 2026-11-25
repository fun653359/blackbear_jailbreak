"""택시기사 보스 분석 — 자동 플레이 봇이 여러 판 싸운 통계 + 녹화 (밸런스 조절·리뷰용 개발 도구).

사용:  python tools/boss_review.py 출력폴더 [--runs 8] [--no-video]
만드는 것:
  report.md / report.json   패턴이 몇 번 나왔는지, 무엇에 맞았는지, 페이즈별 시간·기절 횟수, 클리어율
  noskill_phaseN.png        능력 없이 싸운 판: 페이즈마다 가장 바쁜 12초를 0.5초 간격 24장 (시간·페이즈·패턴·HP 표시)
  skills_phaseN.png         능력(구르기·얼음땡·그물)을 쓴 판: 같은 방식
  patterns.md               패턴 설명 (코드를 안 읽는 사람용 — taxi.py 맨 위 설명 그대로)
"""
import json
import os
import random
import sys
from collections import Counter, defaultdict

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import pygame  # noqa: E402

DT = 1 / 60
LOADOUTS = {"능력 없음": [None, None, None], "구르기·얼음땡·그물": ["dash", "freeze", "capture"]}
SLOW_REACT = 0.4      # 초보자 대신: 예고를 보고 0.4초 뒤에야 반응하는 봇 (공정성 아래쪽 경계 확인용)
HIT_SOURCES = {"player_hit_by_taxi": "택시에 치임", "taxi_door_hit": "문짝", "taxi_honk": "경적 충격파",
               "taxi_bag_land": "여행 가방", "taxi_lane_hit": "콜 택시(유령 차선)", "taxi_fire_hit": "불 타이어"}


def _instrument(w, log):
    """보스가 들어가는 상태와 플레이어가 맞은 원인을 기록하도록 감싼다 (게임 규칙은 그대로)."""
    taxi = w.taxi
    real_set = taxi._set

    def spy_set(state, timer):
        if state != taxi.state:
            log["states"][taxi.phase][state] += 1
        return real_set(state, timer)
    taxi._set = spy_set
    real_note = taxi._note_threat

    def spy_note(fam):                                   # 택시가 센 위협 계열을 그대로 기록 (같은 계열 3연속 검사)
        log["families"].append(fam)
        return real_note(fam)
    taxi._note_threat = spy_note
    for name, label in HIT_SOURCES.items():
        real = getattr(w, name)

        def wrap(*a, _real=real, _label=label, **k):
            before = w.player.hp
            out = _real(*a, **k)
            lost = before - w.player.hp
            if lost > 0:
                log["hits"][taxi.phase][_label] += lost
            return out
        setattr(w, name, wrap)


def _initiative_open(w):
    """지금 플레이어가 '먼저 칠' 수 있나: 택시 기절(때리기) / 캐리어를 들었고 카운터가 들어감 / 떨어지는 가방을 받을 수 있음
    / 정면 승부 예고(막기). 이 순간들 사이 간격 = 주도권 간격 (기다리기만 하는 시간)."""
    taxi = w.taxi
    if taxi.vulnerable:
        return True
    if w.bag_stack and taxi.counter_ready(w.player.feet):
        return True
    if w.catch_target() is not None:
        return True
    return taxi.chicken and taxi.state == "windup"


def _gaps(times, start, end):
    """기회 시작 시각들 → 간격 목록 (페이즈 시작부터 첫 기회, 마지막 기회부터 페이즈 끝까지 포함)."""
    pts = [start] + sorted(times) + [end]
    return [b - a for a, b in zip(pts, pts[1:]) if b - a > 0]


def _streaks(fams, k=3):
    """같은 계열 위협이 k번 이상 연속된 횟수."""
    out, run = 0, 1
    for a, b in zip(fams, fams[1:]):
        run = run + 1 if a == b else 1
        if run == k:
            out += 1
    return out


def fight(assets, seed, loadout, record=None, max_time=420.0, react=None):
    """봇이 보스와 한 판. record=(scene, frames 리스트)면 화면도 찍는다. react: 반응 시간(초) 바꾸기."""
    import qa_bot
    old_react = qa_bot.BOSS_REACT
    if react is not None:
        qa_bot.BOSS_REACT = react
    from src.systems.save_load import default_save
    from src.world import World
    random.seed(seed)
    save = default_save()
    save["skills"] = [s for s in loadout if s]
    save["equipped"] = list(loadout)
    if record:
        scene = record[0]
        w = scene.world
    else:
        w = World(5, assets, qa_bot.QuietAudio(), save, lighting=False)
    w.save["equipped"] = list(loadout)                    # 장착은 저장 데이터에서 읽는다
    log = {"states": defaultdict(Counter), "hits": defaultdict(Counter), "phase_time": Counter(), "stuns": Counter(),
           "taxi_hits": 0, "no_escape": Counter(), "skill_read": 0, "stun_use": [], "whiff": 0,
           "families": [], "init_times": defaultdict(list)}
    _instrument(w, log)
    bot = qa_bot.Bot(w, random.Random(seed), True)
    bot.start_delay = 0.0
    real_escape = bot._boss_escape

    def spy_escape(bad, _real=real_escape):
        """위험한 곳에 서 있는데 빠질 안전한 칸이 없다 = 예고를 읽어도 못 피하는 순간 (0이어야 공정)."""
        out = _real(bad)
        if out is None and bad(w.player.feet):
            log["no_escape"][w.taxi.state] += 1
        return out
    bot._boss_escape = spy_escape
    real_read = w._skill_read

    def spy_read(taxi, _real=real_read):
        log["skill_read"] += 1
        return _real(taxi)
    w._skill_read = spy_read
    real_float = w.float_text

    def spy_float(pos, msg, *a, _real=real_float, **k):
        if msg == "헛손질!":
            log["whiff"] += 1
        return _real(pos, msg, *a, **k)
    w.float_text = spy_float
    last_hp = w.taxi.hp
    prev = w.taxi.state
    stun = None                                                       # 지금 기절: [원인, 그때 HP, 흑곰과 거리(칸)]
    was_open = False                                                  # 직전 프레임에 '주도권 기회'가 열려 있었나
    n = 0
    while w.status == "playing" and w.time < max_time:
        move, run = bot.act()
        if record and w.hitstop > 0:
            w.hitstop = max(0.0, w.hitstop - DT)
        else:
            w.update(DT, None, move_override=(move, run))
        log["phase_time"][w.taxi.phase] += DT
        is_open = _initiative_open(w)                                 # 주도권 기회: 때리기·카운터·받기·막기가 되는 순간
        if is_open and not was_open:
            log["init_times"][w.taxi.phase].append(w.time)
        was_open = is_open
        if w.taxi.state == "crashed" and prev != "crashed":          # 기절에 들어간 순간 (원인별)
            log["stuns"][w.taxi.stun_kind] += 1
            first = 1 if w.taxi.stun_kind == "parry" else 0            # 패리는 들어가는 순간 한 대가 이미 들어감
            stun = [w.taxi.stun_kind, w.taxi.hp + first, w.taxi.pos.distance_to(w.player.feet) / qa_bot.T]
        if stun and w.taxi.state != "crashed":                         # 기절이 끝남: 몇 대 때렸나 (기절 효율)
            log["stun_use"].append((stun[0], stun[1] - w.taxi.hp, round(stun[2], 1)))
            stun = None
        prev = w.taxi.state
        if w.taxi.hp < last_hp:
            log["taxi_hits"] += last_hp - w.taxi.hp
            last_hp = w.taxi.hp
        n += 1
        if record:
            scene.camera.follow(scene._cam_target(), DT)          # 실제 게임과 같은 보스 카메라
            if n % 15 == 0:                                  # 0.25초마다 한 장 (작게 + 무슨 상황인지 글자)
                scene.draw(scene.app.screen)
                record[1].append((pygame.transform.smoothscale(scene.app.screen, (400, 225)),
                                  w.time, w.taxi.phase, w.taxi.state, w.player.hp))
    qa_bot.BOSS_REACT = old_react
    log["rush"] = w.taxi.rush_count
    log["counters"] = w.taxi.counters
    log["parries"] = w.taxi.parries
    log["chickens"] = getattr(w.taxi, "chickens", 0)
    log["catches"] = w.catches
    log["surcharges"] = w.surcharges
    log["streak3"] = _streaks(log["families"])
    p2 = [t for t in log["init_times"].get(2, [])]
    if log["phase_time"].get(2, 0) > 1 and w.taxi.phase >= 2:      # 2페이즈 주도권 간격 (2페이즈를 다 지나간 판만 끝 시각이 정확)
        start = log["phase_time"][1]
        log["p2_gaps"] = _gaps(p2, start, start + log["phase_time"][2])
    else:
        log["p2_gaps"] = []
    del log["init_times"]
    rescued = w.taxi.state == "defeated"
    return {"seed": seed, "result": "cleared" if rescued else ("failed" if w.status == "failed" else "timeout"),
            "time": round(w.time, 1), "phase_reached": w.taxi.phase, "hp_left": w.player.hp,
            "reason": w.fail_reason, "log": log}


def summarize(runs):
    out = {"runs": len(runs), "cleared": sum(r["result"] == "cleared" for r in runs)}
    out["deaths_by_phase"] = Counter(r["phase_reached"] for r in runs if r["result"] == "failed")
    states, hits, ptime, stuns = defaultdict(Counter), defaultdict(Counter), Counter(), Counter()
    noesc = Counter()
    for r in runs:
        noesc.update(r["log"]["no_escape"])
        for ph, c in r["log"]["states"].items():
            states[ph].update(c)
        for ph, c in r["log"]["hits"].items():
            hits[ph].update(c)
        ptime.update(r["log"]["phase_time"])
        stuns.update(r["log"]["stuns"])
    n = max(1, len(runs))
    out["avg_states_per_fight"] = {ph: {k: round(v / n, 1) for k, v in c.most_common()} for ph, c in sorted(states.items())}
    out["avg_damage_taken"] = {ph: {k: round(v / n, 2) for k, v in c.most_common()} for ph, c in sorted(hits.items())}
    out["avg_phase_seconds"] = {ph: round(v / n, 1) for ph, v in sorted(ptime.items())}
    out["avg_stuns"] = {k: round(v / n, 1) for k, v in stuns.most_common()}
    out["no_escape_frames"] = dict(noesc)
    out["avg_skill_read"] = round(sum(r["log"]["skill_read"] for r in runs) / n, 2)
    out["avg_rush"] = round(sum(r["log"].get("rush", 0) for r in runs) / n, 2)
    gaps = [g for r in runs for g in r["log"].get("p2_gaps", [])]
    out["p2_gap_avg"] = round(sum(gaps) / len(gaps), 2) if gaps else None
    out["p2_gap_max"] = round(max(gaps), 1) if gaps else None
    for key in ("counters", "parries", "chickens", "whiff", "catches", "surcharges", "streak3"):
        out["avg_" + key] = round(sum(r["log"].get(key, 0) for r in runs) / n, 2)
    use = defaultdict(list)                                          # 기절 원인별: (평균 때린 수, 한 대도 못 때린 비율, 평균 거리)
    for r in runs:
        for kind, hits, dist in r["log"].get("stun_use", []):
            use[kind].append((hits, dist))
    out["stun_use"] = {k: (round(sum(h for h, _ in v) / len(v), 2), round(sum(h == 0 for h, _ in v) / len(v), 2),
                           round(sum(d for _, d in v) / len(v), 1)) for k, v in sorted(use.items())}
    cleared = [r["time"] for r in runs if r["result"] == "cleared"]
    out["avg_clear_time"] = round(sum(cleared) / len(cleared), 1) if cleared else None
    out["results"] = [(r["seed"], r["result"], r["time"], r["phase_reached"], r["hp_left"]) for r in runs]
    return out


def to_markdown(summaries):
    lines = ["# 택시기사 보스 — 봇 통계", "",
             "봇 = 사람처럼 예고를 보고 0.25초 뒤에 반응, 위험 지역은 BFS로 피하고 기절하면 달려가서 때림 (`tools/qa_bot.py`).", ""]
    for name, s in summaries.items():
        lines += [f"## 장착: {name} — 클리어 {s['cleared']}/{s['runs']}", ""]
        if s["avg_clear_time"]:
            lines.append(f"- 클리어한 판 평균 시간: {s['avg_clear_time']}초")
        lines.append(f"- 죽은 페이즈: {dict(s['deaths_by_phase']) or '없음'}")
        lines.append(f"- 페이즈별 평균 머문 시간(초): {s['avg_phase_seconds']}")
        lines.append(f"- 택시 기절 평균 횟수(원인별): {s['avg_stuns']}")
        lines.append(f"- 못 피하는 순간(no_escape, 전체 판 합계 프레임 — 0이어야 공정): {s['no_escape_frames'] or 0}")
        lines.append(f"- 능력 간파당한 횟수(판당): {s['avg_skill_read']}")
        lines.append(f"- 막차 러시아워 횟수(판당): {s['avg_rush']}")
        lines.append(f"- 캐리어 카운터(판당): {s.get('avg_counters', 0)} · 정면 승부(판당): {s.get('avg_chickens', 0)}"
                     f" · 패리 성공: {s.get('avg_parries', 0)} · 헛손질: {s.get('avg_whiff', 0)}")
        lines.append(f"- 가방 받기(판당): {s.get('avg_catches', 0)} · 할증(맞아서 택시 체력 +1, 판당): {s.get('avg_surcharges', 0)}"
                     f" · 같은 계열 위협 3연속(판당, 0이어야 함): {s.get('avg_streak3', 0)}")
        lines.append(f"- 2페이즈 주도권 간격(때리기·카운터·받기 기회 사이, 초): 평균 {s.get('p2_gap_avg')} · 최대 {s.get('p2_gap_max')}")
        lines.append("- 기절 효율 (원인: 평균 때린 수, 한 대도 못 때린 비율, 기절 순간 흑곰과 거리(칸)): "
                     f"{s.get('stun_use', {})}")
        lines.append("- 한 판 평균 패턴 사용 횟수 (페이즈별, 상태 이름):")
        for ph, c in s["avg_states_per_fight"].items():
            lines.append(f"  - {ph}페이즈: {c}")
        lines.append("- 한 판 평균 받은 피해 (페이즈별, 원인):")
        for ph, c in s["avg_damage_taken"].items():
            lines.append(f"  - {ph}페이즈: {c}")
        hp = [r[4] for r in s["results"] if r[1] == "cleared"]
        if hp:
            lines.append(f"- 클리어한 판 평균 남은 HP: {sum(hp) / len(hp):.1f}/5")
        total = sum(s["avg_phase_seconds"].values()) or 1
        lines.append("- 페이즈 시간 비율(%): " + str({ph: round(100 * v / total) for ph, v in s["avg_phase_seconds"].items()}))
        lines.append(f"- 판별 결과 (시드, 결과, 시간, 도달 페이즈, 남은 HP): {s['results']}")
        lines.append("")
    lines += ["상태 이름: roam=돌아다님, windup=돌진 예고, charge=돌진, feint=가짜 예고, drift=미끄러지며 재조준, "
              "rev_wind/reverse=후진 예고/후진, trunk=가방 던지기, door/door_hit=문짝, honk=경적, call=콜 택시, "
              "crashed=기절(공격 기회), frozen=얼음, confused=혼란, shift=페이즈 전환. "
              "기절 원인: counter=캐리어 카운터, parry=정면 승부 패리, overheat=엔진 과열, barrier=방벽, wall=벽", ""]
    return "\n".join(lines)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--runs", type=int, default=8)
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    pygame.init()
    pygame.display.set_mode((1280, 720))
    from src.resources import load_assets
    assets = load_assets()
    summaries = {}
    for name, loadout in LOADOUTS.items():
        runs = [fight(assets, args.seed + i, loadout) for i in range(args.runs)]
        summaries[name] = summarize(runs)
        print(name, "clear", summaries[name]["cleared"], "/", args.runs)
    name = f"능력 없음 · 느린 반응 {SLOW_REACT}초 (초보자 대신)"
    runs = [fight(assets, args.seed + 1000 + i, LOADOUTS["능력 없음"], react=SLOW_REACT) for i in range(args.runs)]
    summaries[name] = summarize(runs)
    print(name, "clear", summaries[name]["cleared"], "/", args.runs)
    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as f:
        json.dump(summaries, f, ensure_ascii=False, indent=1, default=dict)
    with open(os.path.join(args.out, "report.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(summaries))
    from src.entities import taxi as taxi_mod
    with open(os.path.join(args.out, "patterns.md"), "w", encoding="utf-8") as f:
        f.write("# 택시기사 패턴 설명 (taxi.py 맨 위 설명)\n\n" + taxi_mod.__doc__)
    if args.no_video:
        return
    import src.game as G
    from pathlib import Path
    G.SAVE_PATH = Path(args.out) / "_save.json"
    app = G.App()
    app.audio.ok = False
    app.cursor.draw = lambda s: None
    from src.scenes.play import PlayScene
    from src.ui import text
    for tag, loadout in (("noskill", LOADOUTS["능력 없음"]), ("skills", LOADOUTS["구르기·얼음땡·그물"])):
        app.save["skills"] = [x for x in loadout if x]
        app.save["equipped"] = list(loadout)
        app.reset_to(PlayScene(app, 5))
        frames = []
        res = fight(assets, args.seed, loadout, record=(app.top, frames))
        print("recorded", tag, res["result"], res["time"], "s")
        # 페이즈마다 가장 바쁜 12초(돌아다니기 말고 다른 패턴이 많은 구간)를 0.5초 간격 24장으로
        for ph in (1, 2, 3):
            idx = [k for k, f in enumerate(frames) if f[2] == ph]
            if len(idx) < 8:
                continue
            best, best_score = idx[0], -1
            for st in idx:
                win = [f for f in frames[st:st + 48] if f[2] == ph]
                score = sum(f[3] not in ("roam", "intro") for f in win)
                if score > best_score:
                    best, best_score = st, score
            picks = frames[best:best + 48:2]
            sheet = pygame.Surface((400 * 4, 225 * 6))
            for k, (img, t, phs, state, hp) in enumerate(picks):
                x, y = (k % 4) * 400, (k // 4) * 225
                sheet.blit(img, (x, y))
                label = f"{t:5.1f}s  P{phs}  {state}  HP{hp}"
                lab = text.render(label, "s", (255, 255, 255), 2, outline=(0, 0, 0))
                sheet.blit(lab, (x + 6, y + 4))
                pygame.draw.rect(sheet, (0, 0, 0), (x, y, 400, 225), 2)
            pygame.image.save(sheet, os.path.join(args.out, f"{tag}_phase{ph}.png"))
    if os.path.exists(G.SAVE_PATH):
        os.remove(G.SAVE_PATH)

if __name__ == "__main__":
    main()

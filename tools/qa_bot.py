"""QA 봇: 게임을 자동으로 여러 판 플레이하고 보고서를 만든다.  (QA 총괄: 김태건)

실행:  python tools/qa_bot.py --runs 8
결과:  qa_report/QA_REPORT.md, qa_report/results.json, qa_report/*.png

검사 항목
1. 자동 테스트 (pytest) 결과
2. 지도 검사 — 클리어 가능 여부와 최소 걸음 수 (상태 공간 BFS)
3. 캠페인 플레이 — 간수가 켜진 상태에서 1→2→3 스테이지를 이어서 플레이 (실패하면 최대 3번 재도전)
   봇은 간수 시야를 피해 기다리거나 돌아가고, 등 뒤에서 무전기를 뺏고, 쫓기면 밈 능력을 쓴다.
   택시전은 돌진 줄을 피하고 박았을 때 때린다.
4. 성능 — 화면까지 그릴 때 프레임당 시간
5. 화면 무작위 입력 — 메뉴·장면을 마구 눌러 오류가 나는지

※ 봇은 사람이 아니다. 클리어율은 '난이도 감'을 보는 참고값으로만 쓴다.
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
import traceback

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from src import settings as S  # noqa: E402
from src.levels import STAGE_COUNT, load_stage  # noqa: E402
from src.systems import guard_fsm as F  # noqa: E402
from src.systems.level_check import check  # noqa: E402
from src.systems.pathfinding import bfs_path  # noqa: E402
from src.systems.save_load import default_save  # noqa: E402
from src.systems.sight import has_line_of_sight, in_view_cone  # noqa: E402

T = S.TILE_SIZE
DT = 1 / 60


class QuietAudio:
    def play(self, *a, **k):
        pass

    def loop(self, *a, **k):
        pass

    def stop_loops(self):
        pass

    def music(self, *a):
        pass

    def stop_music(self):
        pass

    def set_volumes(self, *a):
        pass


BOSS_REACT = 0.25      # 택시전 반응 속도(초): 사람 평균 반응 시간 정도
PARRY_TRY = 0.8        # 정면 승부 때 비키지 않고 패리를 노려 보는 확률 (나머지는 그냥 비킨다)
CATCH_TRY = 0.6       # 2페이즈부터 내 발밑으로 오는 가방을 피하지 않고 받아 보는 확률
PARRY_JITTER = 0.25    # 패리 타이밍 오차(표준편차) = 반응 시간 × 이 값 (초) — 빠른 봇 0.06초, 느린 봇 0.1초


def center(tile):
    return pygame.Vector2((tile[0] + 0.5) * T, (tile[1] + 0.5) * T)


# ═══════════════════════════════════════════════════════════════
# 플레이 봇
# ═══════════════════════════════════════════════════════════════
class Bot:
    def __init__(self, world, rnd, use_tv=True):
        self.use_tv = use_tv
        self.w = world
        self.rnd = rnd
        self._catch_plan = {}       # 가방 받기: 가방마다 (받을지, 누를 시점) — 택시전
        self.danger = set()
        self.danger_timer = 0.0
        self.target = None          # (kind, obj, goal_tile)
        self.waited = 0.0
        self.log = []
        # 판마다 다른 '사람 같은' 성향: 시작 지연, 참을성, 무전기 탈취 대담함
        self.start_delay = rnd.uniform(0.0, 3.0)
        self.patience = rnd.uniform(3.0, 9.0)
        self.bold = rnd.random()
        self.flee_goal = None
        self.avoid = set()
        self.cam_danger = set()

    # ── 위험 칸: 지금 간수 시야에 들어가는 칸 ──
    def _update_danger(self):
        w = self.w
        danger = set()
        for g in w.guards:
            if g.ko or g.dummy or g.blind > 0 or g.fsm.disabled or g.state == F.CONFUSED:
                continue
            if not g.shows_cone:                  # 선글라스·조는 졸보: 시야 대신 바로 옆만 위험
                for y in range(g.tile[1] - 1, g.tile[1] + 2):
                    for x in range(g.tile[0] - 1, g.tile[0] + 2):
                        if w.passable(x, y):
                            danger.add((x, y))
                continue
            rng = g.view_range() / T + 0.5
            gx, gy = g.tile
            r = int(rng) + 1
            for y in range(gy - r, gy + r + 1):
                for x in range(gx - r, gx + r + 1):
                    if not w.passable(x, y):
                        continue
                    c = center((x, y))
                    near = c.distance_to(g.pos) < 1.6 * T
                    if near or (in_view_cone(g.pos, g.facing, c, g.fov + 20, rng * T)
                                and has_line_of_sight(g.tile, (x, y), w.blocks_sight)):
                        danger.add((x, y))
        cam_danger = set()
        for cam in w.cctvs:     # CCTV 시야 (경보까지 0.8초 걸려서 뛰어 지나가면 된다 → 따로 모음)
            if cam.disabled:
                continue
            ct = (int(cam.pos.x // T), int(cam.pos.y // T))
            r = int(S.CCTV_RANGE) + 1
            for y in range(ct[1] - r, ct[1] + r + 1):
                for x in range(ct[0] - r, ct[0] + r + 1):
                    c = center((x, y))
                    if w.passable(x, y) and in_view_cone(cam.pos, cam.facing, c, S.CCTV_FOV + 10, S.CCTV_RANGE * T) \
                            and has_line_of_sight(ct, (x, y), w.blocks_sight):
                        cam_danger.add((x, y))
        self.cam_danger = cam_danger
        if any(c.suspicion > 0.45 for c in w.cctvs):
            danger |= cam_danger          # 이미 오래 찍히는 중이면 시야 밖으로 피한다
        from src.tiles import VENT
        self.danger = {t for t in danger if w.tilemap.get(*t) != VENT}   # 환풍구 안은 안전

    def _trap_tiles(self):
        from src.entities.items import AlarmPlate, Banana
        return {t.tile for t in self.w.traps
                if (isinstance(t, Banana) and t.active) or isinstance(t, AlarmPlate)}

    def _spike_unsafe(self, tile):
        """가시가 솟아 있거나 0.6초 안에 솟을 칸이면 True."""
        from src.entities.items import Spikes
        for t in self.w.traps:
            if isinstance(t, Spikes) and t.tile == tile:
                x = (self.w.time + t.phase) % t.period
                return x < S.SPIKE_UP_TIME or t.period - x < 0.6
        return False

    def _safe_passable(self, x, y):
        return self.w.passable(x, y) and (x, y) not in self.danger and (x, y) not in self.avoid

    # ── 목표 고르기: 열쇠 → 문 → 진짜 TV → 출구 ──
    def _neighbors(self, tiles):
        out = []
        for x, y in tiles:
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if self.w.passable(*n) and n not in out:
                    out.append(n)
        return out

    def _choose_target(self):
        w = self.w
        here = w.player.tile
        reach = lambda t: bfs_path(here, t, w.passable) is not None  # noqa: E731
        for k in w.keys:
            if not k.taken and reach(k.tile):
                return ("key", k, k.tile)
        if w.keys_held:
            for d in w.doors:
                if not d.opened:
                    for n in self._neighbors(d.tiles):
                        if reach(n):
                            return ("door", d, n)
        for tv in w.tvs:
            if self.use_tv and not tv.used and not tv.fake:
                for n in self._neighbors([tv.tile]):
                    if reach(n):
                        return ("tv", tv, n)
        if w.stage.exits:
            return ("exit", None, w.stage.exits[0])
        return None

    # ── 매 프레임 입력 결정 ──
    def act(self):
        w = self.w
        p = w.player
        if w.time < self.start_delay:
            return (0, 0), False
        self.danger_timer -= DT
        if self.danger_timer <= 0:
            self._update_danger()
            self.danger_timer = 0.15
        if w.taxi:
            return self._boss()
        self.avoid = self._trap_tiles()
        hide = self._hide_logic()
        if hide is not None:
            return hide
        if self._fight_or_flee():
            return self._flee()
        if self.target is None or (self.target[0] == "key" and self.target[1].taken) \
                or (self.target[0] == "door" and self.target[1].opened) \
                or (self.target[0] == "tv" and self.target[1].used):
            self.target = self._choose_target()
        if self.target is None:
            return (0, 0), False
        kind, obj, goal = self.target
        if p.tile == goal and (p.feet - center(goal)).length() < 8:
            if kind in ("key", "door", "tv"):
                w.interact()
                self.target = None
            return (0, 0), False
        if p.tile in self.danger:
            return self._move_from_danger(run=False)
        path = bfs_path(p.tile, goal, self._safe_passable)
        if path is None:
            self.waited += DT
            if self.waited > self.patience:  # 너무 오래 막히면 위험을 무릅쓰고 간다
                path = bfs_path(p.tile, goal, w.passable)
            else:
                return (0, 0), False
        self.waited = 0.0
        nxt = path[0] if path else goal
        if nxt != p.tile and self._spike_unsafe(nxt) and not self._spike_unsafe(p.tile):
            return (0, 0), False      # 가시가 들어갈 때까지 기다린다
        run = nxt in self.cam_danger  # CCTV 시야는 금지가 아니라 '빨리 뛰어서 지나갈 곳'
        return self._toward(center(nxt)), run

    def _toward(self, point):
        d = point - self.w.player.feet
        if d.length() < 3:
            return (0, 0)
        d = d.normalize()
        return (d.x, d.y)

    def _move_from_danger(self, run):
        w = self.w
        here = w.player.tile
        best = None
        from collections import deque
        q = deque([here])
        seen = {here}
        while q:
            cur = q.popleft()
            if cur not in self.danger and cur != here:
                best = cur
                break
            x, y = cur
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n not in seen and w.passable(*n):
                    seen.add(n)
                    q.append(n)
        if best is None:
            return (0, 0), run
        path = bfs_path(here, best, w.passable) or [best]
        return self._toward(center(path[0])), run

    def _flee(self):
        """쫓기면 쫓는 간수에게서 가장 멀어지는 칸(8걸음 안)으로 달린다."""
        w = self.w
        p = w.player
        chasers = [g for g in w.guards if not g.ko and not g.dummy and g.state == F.CHASE]
        if not chasers:
            return (0, 0), False
        from src.systems.pathfinding import bfs_distances
        if self.flee_goal is None or p.tile == self.flee_goal or self.rnd.random() < 0.02:
            dist = bfs_distances(p.tile, w.passable, max_dist=8)
            from src.tiles import VENT
            def score(t):   # 멀수록, 환풍구(간수 못 들어옴)일수록 좋다
                return (min(center(t).distance_to(g.pos) for g in chasers) - 12 * (t in self.danger)
                        + 400 * (w.tilemap.get(*t) == VENT))
            self.flee_goal = max(dist, key=score)
        path = bfs_path(p.tile, self.flee_goal, w.passable)
        if not path:
            self.flee_goal = None
            return (0, 0), True
        return self._toward(center(path[0])), True

    def _hide_logic(self):
        """쫓길 때 가까운 빨래 바구니로 숨는다. 숨어 있으면 쫓는 간수가 없어지고 2초 뒤 나온다."""
        w = self.w
        p = w.player
        chasers = [g for g in w.guards if not g.ko and not g.dummy and g.state in (F.CHASE, F.SEARCH)]
        if w.hiding is not None:
            self.hide_quiet = 0.0 if chasers else getattr(self, "hide_quiet", 0.0) + DT
            if self.hide_quiet > 2.0:
                w.interact()
                self.log.append("unhide")
                self.hide_quiet = 0.0
            return (0, 0), False
        if not w.hides or not any(g.state == F.CHASE for g in chasers) or any(g.sees_player for g in chasers):
            return None                   # 보는 앞에서 숨으면 바구니까지 쫓아와 잡는다
        near = min(chasers, key=lambda g: g.pos.distance_to(p.feet))
        if near.pos.distance_to(p.feet) < 2.5 * T:
            return None
        spot = min(w.hides, key=lambda h: h.pos.distance_to(p.feet))
        if spot.pos.distance_to(p.feet) > 3.5 * T:
            return None
        if p.tile == spot.tile:
            w.interact()
            self.log.append("hide")
            return (0, 0), False
        path = bfs_path(p.tile, spot.tile, w.passable)
        if not path:
            return None
        return self._toward(center(path[0])), True

    def _ready(self, sid):
        w = self.w
        return sid in w.equipped and sid not in w.sealed and w.cooldowns.get(sid, 0) <= 0

    def _cast(self, sid, aim):
        w = self.w
        slot = w.equipped.index(sid)
        w.cast_skill(slot, aim)
        self.log.append(sid)

    def _fight_or_flee(self):
        """True면 이번 프레임은 도망 이동."""
        w = self.w
        p = w.player
        feet = p.feet
        chasers = [g for g in w.guards if not g.ko and not g.dummy and g.state == F.CHASE]
        # 등 뒤 무전기 탈취 기회 (공격 능력이 있거나 대담한 판에서만)
        armed = any(self._ready(s) for s in ("capture", "cat", "lights", "invis", "freeze"))
        for g in w.guards:
            if g.ko or g.dummy or not g.radio or g.state == F.CHASE or not (armed or self.bold > 0.6):
                continue
            if g.pos.distance_to(feet) < S.ATTACK_RANGE * T * 0.9 and g.is_back_to(feet):
                w.attack()
                self.log.append("radio")
                return False
        # 무전기 없는 간수 → 포획
        for g in w.guards:
            if not g.ko and not g.dummy and not g.radio and self._ready("capture") and g.pos.distance_to(feet) < 5 * T:
                self._cast("capture", g.pos)
                return False
        if not chasers:
            return False
        near = min(chasers, key=lambda g: g.pos.distance_to(feet))
        d = near.pos.distance_to(feet) / T
        for sid in ("lights", "invis", "freeze", "confuse"):
            if d < 4.5 and self._ready(sid):
                self._cast(sid, near.pos)
                return True
        if d < 1.6 and self._ready("cat"):
            p.facing = (near.pos - feet).normalize() if d > 0 else p.facing
            self._cast("cat", near.pos)
        if d < 2.5 and self._ready("dash"):
            away = feet - near.pos
            p.facing = away.normalize() if away.length() else p.facing
            self._cast("dash", feet + away)
        return True

    # ── 택시전 ──
    def _boss_bad(self, taxi, skip=None):
        """택시 패턴이 덮는 곳인지 판단하는 함수. 택시가 알려 주는 위험 지역(danger_zones)을 그대로 쓴다:
        유령 차선·돌진/후진 길·문짝·경적 범위·가방 낙하 원·불길. skip: 받으려는 가방 (그 원은 위험으로 안 친다)."""
        rects, circles = taxi.danger_zones(self.w.tilemap, react=BOSS_REACT)   # 사람처럼: 예고가 뜨고 조금 뒤에 알아챈다
        if skip is not None:
            circles = [(c, r) for c, r in circles if c != skip.target]
        rects = [r.inflate(40, 40) for r in rects]
        circles = [(c, r + 40) for c, r in circles]

        def bad(point):
            if any(r.collidepoint(point) for r in rects):
                return True
            return any(point.distance_to(c) < r for c, r in circles)
        return bad

    def _boss_escape(self, bad):
        """위험한 곳에 서 있으면 BFS로 가장 가까운 안전한 칸으로 달린다."""
        from src.systems.pathfinding import bfs_distances
        w = self.w
        p = w.player
        if not bad(p.feet):
            return None
        dist = bfs_distances(p.tile, w.passable, max_dist=9)
        safe = [t for t in dist if not bad(center(t))]
        if not safe:
            return None
        goal = min(safe, key=lambda t: (dist[t], center(t).distance_to(p.feet)))
        if goal == p.tile:
            return self._toward(center(goal))
        # 위험한 칸을 가로지르지 않는 길을 먼저 찾는다 (패턴이 겹칠 때 다른 차선을 밟고 지나가지 않게)
        path = bfs_path(p.tile, goal, lambda x, y: w.passable(x, y) and not bad(center((x, y))))
        if not path:
            path = bfs_path(p.tile, goal, w.passable)
        return self._toward(center(path[0])) if path else None

    def _boss_parry(self, taxi):
        """정면 승부: 예고가 뜰 때 한 번 '막을지/비킬지' 정하고, 막기로 했으면 제자리에서 기다리다
        택시 앞코가 (패리 창 가운데 + 사람 같은 타이밍 오차) 거리에 왔을 때 Space. 돌려주는 값: 이번 프레임 입력 또는 None."""
        from src.entities.taxi import PARRY_REACH
        w = self.w
        if taxi.state == "windup" and taxi.chicken:
            start = round(w.time - (taxi.total - taxi.timer), 2)      # 이번 예고가 시작된 시각 = 정면 승부 하나의 이름표
        else:
            start = None
        if start is not None and getattr(self, "_parry_key", None) != start:
            self._parry_key = start
            on_path = taxi.charge_path(w.tilemap).colliderect(w.player.hitbox)
            speed = taxi.charge_speed("charge")                  # 정면 승부 돌진 속도
            err = self.rnd.gauss(0.0, BOSS_REACT * PARRY_JITTER) * speed
            self._parry_plan = on_path and self.rnd.random() < PARRY_TRY
            self._parry_at = PARRY_REACH * 0.5 + err             # 이 거리에서 누른다 (오차가 크면 헛손질·늦음)
        if not getattr(self, "_parry_plan", False) or not taxi.chicken:
            return None
        if taxi.state == "charge":
            gap = taxi._front_gap(w.player)
            if gap is not None and gap <= self._parry_at:
                w.attack()
                self._parry_plan = False
        return (0, 0), False

    def _boss_bags(self, taxi, bad):
        """캐리어: 들고 있으면 카운터 기회(서서 준비 중, 반응 시간 뒤)나 멀리서 기절했을 때 던지고,
        손이 비었으면 안전한 바닥 캐리어를 BFS로 주우러 간다. 돌려주는 값: 이동 입력 또는 None."""
        from src.entities.taxi import BAG_CARRY_MAX, BAG_THROW_RANGE, COUNTER_STATES
        w = self.w
        p = w.player
        d = taxi.pos.distance_to(p.feet)
        if w.bag_stack and w.attack_cd <= 0 and d <= (BAG_THROW_RANGE - 0.3) * T and not taxi.chicken:
            seen = taxi.total - taxi.timer >= BOSS_REACT
            if (seen and taxi.counter_ready(p.feet)) or (taxi.vulnerable and d > 2.2 * T):
                w.attack()
        if len(w.bag_stack) >= BAG_CARRY_MAX or not taxi.ground_bags or taxi.vulnerable:
            return None
        bags = [b for b in taxi.ground_bags if not bad(b.pos)]
        if not bags:
            return None
        here = p.tile
        best, best_len = None, 9
        for b in bags:
            goal = (int(b.pos.x // T), int(b.pos.y // T))
            path = bfs_path(here, goal, lambda x, y: w.passable(x, y) and not bad(center((x, y))))
            if path is not None and len(path) < best_len:
                best, best_len = (b, path), len(path)
        if best is None:
            return None
        b, path = best
        return self._toward(center(path[0]) if path else b.pos), True

    def _boss_catch(self, taxi):
        """가방 받기 (2페이즈부터): 내 발밑으로 떨어지는 가방을 보면(반응 시간 뒤) CATCH_TRY 확률로 받기로 정하고,
        다른 위험이 없으면 제자리에서 착지 (CATCH_WINDOW 가운데 + 타이밍 오차) 전에 Space. 돌려주는 값: 입력 또는 None."""
        from src.entities.taxi import CATCH_FROM, CATCH_WINDOW
        w = self.w
        if taxi.phase < CATCH_FROM or len(w.bag_stack) >= 2:
            return None
        feet = w.player.feet
        for bag in taxi.bags:
            if bag.landed or bag.t < BOSS_REACT or feet.distance_to(bag.target) > bag.radius + 10:
                continue
            key = id(bag)
            if key not in self._catch_plan:
                self._catch_plan[key] = (self.rnd.random() < CATCH_TRY,
                                         CATCH_WINDOW * 0.5 + self.rnd.gauss(0.0, BOSS_REACT * PARRY_JITTER))
            want, at = self._catch_plan[key]
            if not want or self._boss_bad(taxi, skip=bag)(feet):
                return None                      # 받지 않기로 했거나 다른 위험과 겹치면 그냥 피한다
            left = bag.delay + bag.flight - bag.t
            if left <= at and w.attack_cd <= 0:
                w.attack()
            return (0, 0), False
        return None

    def _boss(self):
        w = self.w
        p = w.player
        taxi = w.taxi
        feet = p.feet
        tc = taxi.pos
        if taxi.state == "defeated":
            return (0, 0), False
        parry = self._boss_parry(taxi)
        if parry is not None:                     # 0) 정면 승부를 막기로 했으면 버틴다
            return parry
        catch = self._boss_catch(taxi)
        if catch is not None:                     # 0-1) 가방을 받기로 했으면 원 안에서 버틴다
            return catch
        bad = self._boss_bad(taxi)
        grab = self._boss_bags(taxi, bad)         # 캐리어 던지기(즉시)·줍기
        esc = self._boss_escape(bad)
        if esc is not None:                       # 1) 패턴이 덮는 곳이면 먼저 빠진다
            if taxi.state in ("windup", "drift", "charge", "rev_wind", "reverse") and self._ready("dash") and \
                    taxi.charge_path(w.tilemap).inflate(10, 10).collidepoint(feet) and tc.distance_to(feet) < 3 * T:
                p.facing = pygame.Vector2(esc) if esc != (0, 0) else p.facing
                self._cast("dash", feet + pygame.Vector2(esc) * 100)   # 구르기(무적)로 회피
            return esc, True
        if taxi.state in ("honk", "shift", "door", "door_hit", "lastcall"):
            return (0, 0), False
        if grab is not None:                      # 위험하지 않으면 바닥 캐리어부터 줍는다
            return grab
        if taxi.vulnerable:
            if tc.distance_to(feet) < 1.7 * T:
                w.attack()
                if self._ready("cat"):
                    p.facing = (tc - feet).normalize() if tc != feet else p.facing
                    self._cast("cat", tc)
                return (0, 0), False
            # 택시 옆(1.5칸 안) 칸 중 BFS로 가장 가까운 칸으로 달려간다
            from src.systems.pathfinding import bfs_distances
            dist = bfs_distances(p.tile, w.passable, max_dist=30)
            near = [t for t in dist if center(t).distance_to(tc) < 1.5 * T and not bad(center(t))]
            if near:
                goal = min(near, key=lambda t: dist[t])
                path = bfs_path(p.tile, goal, w.passable)
                if path:
                    return self._toward(center(path[0])), True
            return self._toward(tc), True
        if taxi.state in ("windup", "signal", "rev_wind") and self._ready("capture") and tc.distance_to(feet) < 5.5 * T:
            self._cast("capture", tc)                  # 사람처럼: 돌진 예고 때 던져야 헛바퀴(크게 기절)
        if taxi.state == "windup":
            if self._ready("freeze") and tc.distance_to(feet) < 4.5 * T:
                self._cast("freeze", tc)
            elif self._ready("lights"):
                self._cast("lights", tc)
        # 안전한 자리: 택시와 같은 줄을 피하고 3~6칸 거리, 2페이즈부터는 방벽(=) 뒤에 숨어 유인
        from src.tiles import BARRIER
        tt = taxi.tile
        best, best_score = None, -1e9
        here = p.tile
        for y in range(1, w.tilemap.height - 1):
            for x in range(1, w.tilemap.width - 1):
                if not w.passable(x, y) or bad(center((x, y))):
                    continue
                dist = math.hypot(x - tt[0], y - tt[1])
                aligned = abs(x - tt[0]) < 2 or abs(y - tt[1]) < 2
                score = -abs(dist - 4.5) - (6 if aligned else 0) - 0.15 * math.hypot(x - here[0], y - here[1])
                if taxi.phase >= 2:
                    # 방벽 바로 뒤(택시 반대편) 자리 = 택시가 돌진하면 방벽에 박는다
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        if w.tilemap.get(x + dx, y + dy) == BARRIER:
                            to_taxi = pygame.Vector2(tt[0] - x, tt[1] - y)
                            if to_taxi.dot(pygame.Vector2(dx, dy)) > 0:
                                score += 3
                if score > best_score:
                    best, best_score = (x, y), score
        path = bfs_path(here, best, w.passable) if best else None
        if path:
            return self._toward(center(path[0])), False
        return (0, 0), False


# ═══════════════════════════════════════════════════════════════
def play_stage(stage_id, save, assets, seed, max_time=360.0, use_tv=True):
    from src.world import World
    random.seed(seed)
    w = World(stage_id, assets, QuietAudio(), save, lighting=False)
    bot = Bot(w, random.Random(seed), use_tv)
    frames = 0
    stuck_since, stuck_tile = 0.0, w.player.tile
    trail = []
    while w.status == "playing" and w.time < max_time:
        move, run = bot.act()
        w.update(DT, None, move_override=(move, run))
        frames += 1
        if frames % 30 == 0:
            trail.append(w.player.tile)
        if w.player.tile != stuck_tile:
            stuck_tile, stuck_since = w.player.tile, w.time
        elif w.time - stuck_since > 40:
            return {"result": "stuck", "time": w.time, "where": list(w.player.tile), "trail": trail,
                    "skills_used": bot.log, "stats": w.stats}
    result = w.status if w.status != "playing" else "timeout"
    return {"result": result, "time": round(w.time, 1), "hp": w.player.hp, "reason": w.fail_reason,
            "where": list(w.player.tile), "trail": trail, "skills_used": bot.log, "stats": dict(w.stats)}


def campaign(assets, seed, attempts=3):
    save = default_save()
    log = []
    for sid in range(1, STAGE_COUNT + 1):
        cleared = False
        for a in range(attempts):
            r = play_stage(sid, save, assets, seed * 100 + sid * 10 + a)
            r.update({"stage": sid, "attempt": a + 1})
            r["stats"] = {k: v for k, v in r["stats"].items() if k != "skills_gained"}
            log.append(r)
            if r["result"] == "cleared":
                cleared = True
                break
        if not cleared:
            break
    return log, save


def measure_fps(app):
    from src.scenes.play import PlayScene
    out = {}
    for sid in range(1, STAGE_COUNT + 1):
        app.reset_to(PlayScene(app, sid))
        for _ in range(20):
            app.step(DT)
        t0 = time.perf_counter()
        for _ in range(240):
            app.step(DT)
        out[sid] = round((time.perf_counter() - t0) / 240 * 1000, 2)
    return out


def ui_monkey(app, frames=3000, seed=1):
    rnd = random.Random(seed)
    keys = [pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d, pygame.K_e, pygame.K_SPACE, pygame.K_ESCAPE,
            pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_TAB, pygame.K_RETURN, pygame.K_UP, pygame.K_DOWN]
    seen, errors = set(), []
    for i in range(frames):
        r = rnd.random()
        if r < 0.25:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=rnd.choice(keys), mod=0, unicode="", scancode=0))
        elif r < 0.3:
            pos = (rnd.randrange(S.WINDOW_WIDTH), rnd.randrange(S.WINDOW_HEIGHT))
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        try:
            app.step(DT)
        except Exception:  # noqa: BLE001 — QA는 오류를 모아서 보고한다
            errors.append(traceback.format_exc(limit=3))
            break
        seen.add(type(app.top).__name__)
        if not app.running:
            app.running = True
    return sorted(seen), errors


def heatmap(stage_id, points, path):
    """지도 위에 실패(잡힘·막힘) 위치를 빨간 점으로."""
    st = load_stage(stage_id)
    k = 16
    img = pygame.Surface((st.width * k, st.height * k))
    from src.tiles import SOLID
    for y, row in enumerate(st.tiles):
        for x, t in enumerate(row):
            img.fill((60, 62, 80) if t in SOLID else (24, 26, 40), (x * k, y * k, k - 1, k - 1))
    for x, y in st.keys:
        pygame.draw.circle(img, (255, 210, 60), (x * k + 8, y * k + 8), 4)
    for x, y, fake, _ in st.tvs:
        img.fill((255, 80, 80) if fake else (80, 230, 140), (x * k + 3, y * k + 3, 10, 10))
    for x, y in st.exits:
        img.fill((80, 160, 255), (x * k, y * k, k, k))
    for door in st.doors:
        for x, y in door:
            img.fill((230, 140, 40), (x * k + 2, y * k, k - 4, k - 1))
    for _kind, x, y in st.traps:
        pygame.draw.rect(img, (190, 90, 230), (x * k + 4, y * k + 4, k - 8, k - 8), 2)
    from src.tiles import VENT
    for y, row in enumerate(st.tiles):
        for x, t in enumerate(row):
            if t == VENT:
                img.fill((40, 140, 120), (x * k + 2, y * k + 2, k - 5, k - 5))
    for x, y in st.hides:
        pygame.draw.rect(img, (200, 150, 80), (x * k + 3, y * k + 3, k - 7, k - 7))
    for x, y, _ in st.cards:
        pygame.draw.rect(img, (255, 120, 200), (x * k + 5, y * k + 4, 6, 8))
    for c in st.cameras:
        x, y = c["tile"]
        pygame.draw.circle(img, (80, 200, 255), (x * k + 8, y * k + 8), 5, 2)
    for g in st.guards:
        for a, b in zip(g["route"], g["route"][1:] + g["route"][:1]):
            pygame.draw.line(img, (120, 140, 255), (a[0] * k + 8, a[1] * k + 8), (b[0] * k + 8, b[1] * k + 8), 1)
    sx, sy = st.spawn
    pygame.draw.circle(img, (255, 255, 255), (sx * k + 8, sy * k + 8), 5, 2)
    for x, y in points:
        pygame.draw.circle(img, (255, 40, 40), (x * k + 8, y * k + 8), 6)
    pygame.image.save(pygame.transform.scale(img, (img.get_width() * 2, img.get_height() * 2)), path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=8)
    ap.add_argument("--out", default=os.path.join(ROOT, "qa_report"))
    ap.add_argument("--skip-pytest", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    report = {}
    t_start = time.time()

    # 1. pytest
    if not args.skip_pytest:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, capture_output=True, text=True)
        report["pytest"] = (r.stdout.strip().splitlines() or ["?"])[-1]
    # 2. 지도
    report["levels"] = {sid: {"name": load_stage(sid).name, "clearable": check(load_stage(sid))[0],
                              "min_steps": check(load_stage(sid))[1], "par": load_stage(sid).par_time}
                        for sid in range(1, STAGE_COUNT + 1)}
    # 3. 캠페인
    import src.game as game_module
    from pathlib import Path
    game_module.SAVE_PATH = Path(args.out) / "_qa_save.json"
    app = game_module.App()
    app.audio.ok = False
    runs = []
    for seed in range(args.runs):
        log, save = campaign(app.assets, seed)
        runs.append({"seed": seed, "log": log, "skills": save.get("skills", [])})
        last = log[-1]
        print(f"캠페인 {seed + 1}/{args.runs}: 스테이지 {last['stage']}까지, 마지막 결과 {last['result']}")
    report["campaigns"] = runs
    # 3-2. 능력 없이 (TV도 안 씀) — 'TV 능력이 랜덤이어도 깰 수 있나' 확인
    bare = {}
    for sid in range(1, STAGE_COUNT + 1):
        res = []
        for seed in range(max(4, args.runs // 2)):
            r = play_stage(sid, default_save(), app.assets, 7000 + seed, use_tv=False)
            res.append({k: r.get(k) for k in ("result", "time", "hp", "reason", "where")})
        bare[sid] = res
        print(f"능력 없이 스테이지 {sid}: {sum(x['result'] == 'cleared' for x in res)}/{len(res)} 클리어")
    report["no_skill"] = bare
    # 4. 성능  5. 화면
    report["fps_ms"] = measure_fps(app)
    report["ui_seen"], report["ui_errors"] = ui_monkey(app)
    report["elapsed_sec"] = round(time.time() - t_start, 1)

    # 실패 위치 지도
    for sid in range(1, STAGE_COUNT + 1):
        pts = [tuple(r["where"]) for c in runs for r in c["log"] if r["stage"] == sid and r["result"] != "cleared"]
        pts += [tuple(r["where"]) for r in bare.get(sid, []) if r["result"] != "cleared"]
        heatmap(sid, pts, os.path.join(args.out, f"fail_map_stage{sid}.png"))

    with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1, default=str)
    write_markdown(report, args.out)
    print("보고서:", os.path.join(args.out, "QA_REPORT.md"))


def write_markdown(rep, out):
    lines = ["# QA 보고서 (자동 플레이 봇)", ""]
    if "pytest" in rep:
        lines += [f"- 자동 테스트: **{rep['pytest']}**"]
    lines += [f"- 화면 무작위 입력: 오류 **{len(rep['ui_errors'])}건**, 거친 화면 {', '.join(rep['ui_seen'])}",
              f"- 소요 시간: {rep['elapsed_sec']}초", "",
              "## 지도 검사", "| 스테이지 | 이름 | 클리어 가능 | 최소 걸음 | 기준 시간 |", "|:-:|---|:-:|:-:|:-:|"]
    for sid, v in rep["levels"].items():
        lines.append(f"| {sid} | {v['name']} | {'O' if v['clearable'] else 'X'} | {v['min_steps']} | {v['par']}초 |")
    lines += ["", "## 캠페인 플레이 (간수 켜짐, 스테이지당 최대 3번 도전)", "",
              "| 스테이지 | 첫 시도 클리어 | 결국 클리어 | 평균 클리어 시간 | 평균 남은 HP | 실패 원인 |",
              "|:-:|:-:|:-:|:-:|:-:|---|"]
    n = len(rep["campaigns"])
    for sid in range(1, STAGE_COUNT + 1):
        tries = [r for c in rep["campaigns"] for r in c["log"] if r["stage"] == sid]
        firsts = [r for r in tries if r["attempt"] == 1]
        first_ok = sum(1 for r in firsts if r["result"] == "cleared")
        clears = [r for r in tries if r["result"] == "cleared"]
        reasons = {}
        for r in tries:
            if r["result"] != "cleared":
                key = r.get("reason") or r["result"]
                reasons[key] = reasons.get(key, 0) + 1
        avg_t = f"{sum(r['time'] for r in clears) / len(clears):.0f}초" if clears else "-"
        avg_hp = f"{sum(r['hp'] for r in clears) / len(clears):.1f}" if clears else "-"
        reason_txt = ", ".join(f"{k} {v}회" for k, v in reasons.items()) or "-"
        lines.append(f"| {sid} | {first_ok}/{len(firsts)} | {len(clears)}/{n if sid == 1 else len(firsts)} | {avg_t} | {avg_hp} | {reason_txt} |")
    total = [r for c in rep["campaigns"] for r in c["log"]]
    used = {}
    for r in total:
        for s in r.get("skills_used", []):
            used[s] = used.get(s, 0) + 1
    lines += ["", "- 봇이 쓴 행동: " + (", ".join(f"{k} {v}회" for k, v in sorted(used.items(), key=lambda x: -x[1])) or "-"),
              f"- 처치 {sum(r['stats'].get('takedowns', 0) for r in total)}회, 무전기 탈취 {sum(r['stats'].get('radios', 0) for r in total)}회, "
              f"발각 {sum(1 for r in total if r['stats'].get('spotted'))}판", "",
              "## 능력 없이 플레이 (TV 안 씀, 주먹·무전기 탈취만 — 랜덤 능력이 안 좋게 나와도 깰 수 있나)",
              "| 스테이지 | 클리어 | 평균 시간 | 실패 원인 |", "|:-:|:-:|:-:|---|"]
    for sid, res in rep.get("no_skill", {}).items():
        ok = [r for r in res if r["result"] == "cleared"]
        why = {}
        for r in res:
            if r["result"] != "cleared":
                k = r.get("reason") or r["result"]
                why[k] = why.get(k, 0) + 1
        avg = f"{sum(r['time'] for r in ok) / len(ok):.0f}초" if ok else "-"
        lines.append(f"| {sid} | {len(ok)}/{len(res)} | {avg} | {', '.join(f'{k} {v}회' for k, v in why.items()) or '-'} |")
    lines += ["", "## 성능 (화면까지 그릴 때)", "| 스테이지 | 프레임당 | 60FPS 기준 |", "|:-:|:-:|:-:|"]
    for sid, ms in rep["fps_ms"].items():
        lines.append(f"| {sid} | {ms} ms | {'여유' if ms < 12 else ('빠듯' if ms < 16.7 else '느림')} |")
    lines += ["", "## 실패 위치 지도", "빨간 점 = 봇이 잡히거나 막힌 곳 · 파란 선 = 간수 순찰 경로 · 초록/빨간 네모 = 진짜/가짜 TV · 노란 점 = 열쇠 · 주황 = 문 · 보라 테두리 = 함정 · 흰 원 = 시작 · 하늘색 = 출구 · 청록 = 환풍구 · 갈색 = 숨는 곳 · 분홍 = 짤 카드 · 하늘 고리 = CCTV", ""]
    for sid in range(1, STAGE_COUNT + 1):
        lines.append(f"![스테이지 {sid}](fail_map_stage{sid}.png)")
    if rep["ui_errors"]:
        lines += ["", "## 화면 오류", "```", rep["ui_errors"][0], "```"]
    lines += ["", "> 봇은 간수 시야를 '정확히' 알고 움직이므로 사람보다 잠입은 잘하고, 즉흥 대처는 못한다.",
              "> 클리어율은 난이도 조정 참고값으로만 쓸 것."]
    with open(os.path.join(out, "QA_REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()

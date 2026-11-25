"""간수 AI.  — 상태: 서혜인(FSM) · 추격: 양다니엘(BFS) · 감지: 김태건(시야)

피그마 설정: 체력 200, 등 뒤를 잡으면 무전기를 뺏어 부숨(동료 호출 불가),
그다음 밈 능력으로 처치 가능. 걸을 때 발소리가 난다.
dummy=True 간수(1스테이지 연습용)는 감지만 하고 쫓아오지 않는다.

매 프레임 순서
1. 감지  : 시야(거리·시야각·브레젠험 벽 가림)로 플레이어가 보이는지 → 의심 게이지
2. 사건  : 게이지·소리·무전 등으로 FSM에 사건을 보내 상태를 바꾼다
3. 행동  : 지금 상태에 맞게 움직인다 (순찰 경로 / BFS 추격 / 수색 / 복귀)
"""
import math
import random

import pygame

from src import anim
from src import settings as S
from src.mathutil import turn_toward
from src.systems import guard_fsm as F
from src.systems.pathfinding import bfs_path, nearest_reachable
from src.systems.sight import can_detect, is_behind
from src.ui import text

T = S.TILE_SIZE
LOOK_DIRS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
DOWN, RIGHT, UP, LEFT = 0, 1, 2, 3


def center(tile):
    return pygame.Vector2((tile[0] + 0.5) * T, (tile[1] + 0.5) * T)


class Guard:
    def __init__(self, gid, gdef, frames):
        self.id = gid
        self.frames = frames
        self.pos = center(gdef["start"])          # 발 위치 (월드 좌표)
        self.route = [tuple(p) for p in gdef["route"]]
        self.mode = gdef.get("mode", "loop")
        self.wait = gdef.get("wait", 1.0)
        self.look = gdef.get("look", [])
        self.fsm = F.GuardFSM()
        first = self.look[0] if self.look else None
        self.facing = pygame.Vector2(LOOK_DIRS.get(first, (1, 0)))
        self.face_target = pygame.Vector2(self.facing)
        self.path = []
        self.route_i = 0
        self.route_dir = 1
        self.wait_timer = 0.0
        self.look_i = 0
        self.look_timer = self.wait
        self.suspicion = 0.0
        self.state_timer = 0.0
        self.lost_timer = 0.0
        self.repath_timer = 0.0
        self.search_timer = 0.0
        self.last_seen = None
        self.investigate = None
        self.anim_t = 0.0
        self.moving = False
        self.sees_player = False
        self.wander_timer = 0.0
        self.hp = S.GUARD_HP
        self.radio = True          # 무전기 (뺏기면 동료를 못 부름)
        self.dummy = gdef.get("dummy", False)
        self.blind = 0.0           # '불 좀 꺼줄래' 남은 시간
        self.hurt_flash = 0.0
        self.step_timer = 0.0
        self.dummy_icon = 0.0      # 연습용 간수가 '!' 를 띄우는 시간
        self.state_t = 0.0         # 지금 상태가 된 지 몇 초 (애니메이션용: '!' 튀어나오기, 쓰러지기)
        self._last_state = self.fsm.state

    # ── 기본 정보 ──
    @property
    def state(self):
        return self.fsm.state

    @property
    def tile(self):
        return (int(self.pos.x // T), int(self.pos.y // T))

    @property
    def ko(self):
        return self.fsm.state == F.KO

    def view_range(self):
        r = S.GUARD_ALERT_VIEW_RANGE if self.fsm.alert else S.GUARD_VIEW_RANGE
        return r * T

    # ── 사건 처리 ──
    def event(self, ev, world):
        changed, new = self.fsm.handle(ev)
        if changed:
            self._enter(new, world)
        return changed

    def _enter(self, state, world):
        self.path = []
        near = self.pos.distance_to(world.player.feet) < 12 * T
        if state == F.CHASE:
            self.suspicion = 1.0
            self.repath_timer = 0.0
            world.on_spotted(self)
            if near:
                world.audio.play("alert")
        elif state == F.SUSPICIOUS:
            if near:
                world.audio.play("suspicious", 0.7)
        elif state == F.SEARCH:
            self.search_timer = S.GUARD_SEARCH_TIME
            if self.last_seen is None:
                self.last_seen = self.tile
        elif state == F.RETURN:
            self.suspicion = 0.0
            target = nearest_reachable(self.tile, self.route, world.guard_passable) or self.route[0]
            self.route_i = self.route.index(target)
            self.path = self._path_to(target, world)
        elif state == F.STUNNED:
            self.state_timer = S.GUARD_STUN_TIME
        elif state == F.FROZEN:
            self.state_timer = S.FREEZE_TIME
        elif state == F.CONFUSED:
            self.state_timer = S.CONFUSE_TIME
            self.wander_timer = 0.0

    def hear(self, tile, world):
        """소리를 들음 → 그 칸으로 확인하러 간다 (추격 중이면 무시)."""
        if self.dummy:
            self.face_target = center(tile) - self.pos
            return
        if self.fsm.disabled or self.state in (F.CHASE, F.CONFUSED):
            return
        self.investigate = tile
        self.event(F.HEARD_NOISE, world)
        self.path = self._path_to(tile, world)
        self.face_target = (center(tile) - self.pos)

    def radio_call(self, tile, world):
        """동료의 무전 → 바로 추격."""
        if self.dummy or self.fsm.disabled or self.state == F.CONFUSED:
            return
        self.last_seen = tile
        self.lost_timer = -1.5  # 무전으로 왔으니 조금 더 끈질기게 쫓는다
        self.event(F.RADIO_CALL, world)

    def damage(self, amount, world):
        """피해를 받는다. HP가 0이 되면 처치(KO). 맞은 간수는 플레이어를 알아챈다."""
        if self.ko:
            return False
        self.hp = max(0, self.hp - amount)
        self.hurt_flash = 0.2
        if self.hp <= 0:
            self.fsm.handle(F.TAKEDOWN)
            world.on_guard_down(self)
            return True
        if not self.dummy and not self.fsm.disabled:
            self.last_seen = world.player.tile
            self.event(F.SAW_PLAYER, world)
        return False

    # ── 매 프레임 ──
    def update(self, dt, world):
        self.anim_t += dt
        self.moving = False
        self.blind = max(0.0, self.blind - dt)
        self.hurt_flash = max(0.0, self.hurt_flash - dt)
        self.dummy_icon = max(0.0, self.dummy_icon - dt)
        if self.fsm.state != self._last_state:
            self._last_state = self.fsm.state
            self.state_t = 0.0
        self.state_t += dt
        st = self.state
        if st == F.KO:
            return
        if st in (F.STUNNED, F.FROZEN, F.CONFUSED):
            self.state_timer -= dt
            if st == F.CONFUSED:
                self._wander(dt, world)
            if self.state_timer <= 0:
                self.event(F.TIMER_DONE, world)
                if self.state == F.CHASE:
                    self.last_seen = world.player.tile  # 맞고 일어나면 때린 사람 쪽으로
            self._turn(dt)
            return

        self._detect(dt, world)
        st = self.state
        if st == F.PATROL:
            self._patrol(dt, world)
        elif st == F.SUSPICIOUS:
            self._suspicious(dt, world)
        elif st == F.CHASE:
            self._chase(dt, world)
        elif st == F.SEARCH:
            self._search(dt, world)
        elif st == F.RETURN:
            if self._follow(dt, S.GUARD_PATROL_SPEED):
                self.event(F.BACK_ON_ROUTE, world)
                self.wait_timer = self.wait
        self._turn(dt)

    # 1. 감지 ------------------------------------------------------
    def _detect(self, dt, world):
        p = world.player
        self.sees_player = (
            p.invisible <= 0 and not world.player_hidden and self.blind <= 0
            and can_detect(self.pos, self.facing, p.feet, T, world.blocks_sight,
                           S.GUARD_FOV, self.view_range(), S.GUARD_NEAR_SENSE * T)
        )
        if self.sees_player:
            dist = self.pos.distance_to(p.feet)
            rate = S.GUARD_SUSPICION_RATE * max(0.35, 1.25 - dist / self.view_range())
            if dist < 1.6 * T:
                rate *= 3
            if self.fsm.alert:
                rate *= 1.6
            self.suspicion = min(1.0, self.suspicion + rate * dt)
            self.face_target = p.feet - self.pos
            self.last_seen = p.tile
            if self.dummy:  # 연습용: 들켜도 쫓아오지 않고 '!'만 띄운다
                if self.suspicion >= 1.0:
                    self.suspicion = 0.0
                    self.dummy_icon = 1.6
                    world.on_dummy_spotted(self)
                return
            if self.state in (F.PATROL, F.RETURN) and self.suspicion >= S.GUARD_GLIMPSE_AT:
                self.investigate = p.tile
                self.event(F.GLIMPSE, world)
            elif self.state == F.SEARCH:
                self.event(F.GLIMPSE, world)
            if self.suspicion >= 1.0:
                self.event(F.SAW_PLAYER, world)
        elif self.state != F.CHASE:
            self.suspicion = max(0.0, self.suspicion - S.GUARD_SUSPICION_DECAY * dt)

    # 2·3. 상태별 행동 ---------------------------------------------
    def _patrol(self, dt, world):
        if len(self.route) == 1:  # 제자리 경비: 두리번
            home = self.route[0]
            if self.tile != home and not self.path:
                self.path = self._path_to(home, world)
            if self.path:
                self._follow(dt, S.GUARD_PATROL_SPEED)
                return
            self.look_timer -= dt
            if self.look_timer <= 0 and self.look:
                self.look_i = (self.look_i + 1) % len(self.look)
                self.face_target = pygame.Vector2(LOOK_DIRS[self.look[self.look_i]])
                self.look_timer = self.wait
            return
        if self.path:
            if self._follow(dt, S.GUARD_PATROL_SPEED):
                self.wait_timer = self.wait
            return
        if self.wait_timer > 0:
            self.wait_timer -= dt
            return
        if self.tile == self.route[self.route_i]:
            self._advance_route()
        self.path = self._path_to(self.route[self.route_i], world)

    def _advance_route(self):
        n = len(self.route)
        if self.mode == "pingpong":
            if not 0 <= self.route_i + self.route_dir < n:
                self.route_dir *= -1
            self.route_i += self.route_dir
        else:
            self.route_i = (self.route_i + 1) % n

    def _suspicious(self, dt, world):
        if self.sees_player:
            return  # 멈춰서 노려봄 (게이지가 차는 중)
        target = self.investigate or self.last_seen or self.tile
        if not self.path and self.tile != target:
            self.path = self._path_to(target, world)
            if not self.path:
                self.event(F.ARRIVED, world)
                return
        if self._follow(dt, S.GUARD_SEARCH_SPEED) or self.tile == target:
            self.last_seen = target
            self.event(F.ARRIVED, world)

    def _chase(self, dt, world):
        p = world.player
        if self.sees_player:
            self.lost_timer = 0.0
        else:
            self.lost_timer += dt
            if self.lost_timer > S.GUARD_LOSE_TIME:
                self.event(F.LOST_PLAYER, world)
                return
        self.repath_timer -= dt
        if self.repath_timer <= 0:
            goal = p.tile if self.sees_player else (self.last_seen or p.tile)
            self.path = self._path_to(goal, world)  # ★ BFS 최단 경로
            self.repath_timer = S.GUARD_REPATH_TIME
        if self.path:
            self._follow(dt, S.GUARD_CHASE_SPEED)
        elif self.sees_player:
            self._step_toward(p.feet, dt, S.GUARD_CHASE_SPEED, world)
        if self.pos.distance_to(p.feet) < S.GUARD_CATCH_DIST * T and p.invisible <= 0:
            world.caught_by(self)

    def _search(self, dt, world):
        if self.last_seen and self.tile != self.last_seen:
            if not self.path:
                self.path = self._path_to(self.last_seen, world)
                if not self.path:
                    self.last_seen = self.tile
            if self.path:
                self._follow(dt, S.GUARD_SEARCH_SPEED)
                return
        self.search_timer -= dt
        if int(self.search_timer / 0.7) != int((self.search_timer + dt) / 0.7):
            a = random.uniform(0, math.tau)
            self.face_target = pygame.Vector2(math.cos(a), math.sin(a))
        if self.search_timer <= 0:
            self.event(F.SEARCH_DONE, world)

    def _wander(self, dt, world):
        self.wander_timer -= dt
        if self.wander_timer <= 0 or not self.path:
            x, y = self.tile
            opts = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if world.guard_passable(x + dx, y + dy)]
            self.path = [random.choice(opts)] if opts else []
            self.wander_timer = 0.7
        self._follow(dt, S.GUARD_PATROL_SPEED * 0.7)

    # ── 이동 도구 ──
    def _path_to(self, tile, world):
        return bfs_path(self.tile, tile, world.guard_passable) or []

    def _follow(self, dt, speed):
        """경로를 따라 이동. 경로 끝에 도착하면 True."""
        if not self.path:
            return True
        goal = center(self.path[0])
        delta = goal - self.pos
        dist = delta.length()
        step = speed * dt
        if dist <= step or dist < 1:
            self.pos = goal
            self.path.pop(0)
        else:
            move = delta / dist * step
            self.pos += move
            self.face_target = pygame.Vector2(move)
        self.moving = True
        return not self.path

    def _step_toward(self, point, dt, speed, world):
        delta = pygame.Vector2(point) - self.pos
        if delta.length() < 1:
            return
        move = delta.normalize() * speed * dt
        nxt = self.pos + move
        if world.guard_passable(int(nxt.x // T), int(nxt.y // T)):
            self.pos = nxt
            self.moving = True
            self.face_target = pygame.Vector2(move)

    def _turn(self, dt):
        self.facing = turn_toward(self.facing, self.face_target, 480 * dt)  # 초당 480도

    # ── 플레이어 공격 판정 ──
    def is_back_to(self, point):
        return is_behind(self.pos, self.facing, point, S.ATTACK_RANGE * T)

    # ── 그리기 ──
    def _dir_index(self):
        f = self.facing
        if abs(f.x) >= abs(f.y):
            return RIGHT if f.x > 0 else LEFT
        return DOWN if f.y > 0 else UP

    def draw(self, surface, camera):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        shadow = pygame.Surface((30, 10), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
        surface.blit(shadow, (sx - 15, sy + 4))
        frame = int(self.anim_t * 8) % 4 if self.moving else 0
        img = self.frames[self._dir_index()][frame]
        if self.ko:
            # 쓰러지기: 옆으로 툭 넘어지며 통통 튄 뒤 어두워진다
            k = anim.clamp01(self.state_t / 0.45)
            img = anim.rotated(self.frames[DOWN][0], 90 * anim.ease_out_bounce(k))
            if k >= 1:
                img = anim.tinted(img, (120, 120, 140), "mult")
            surface.blit(img, img.get_rect(midbottom=(sx, sy + 14)))
            return
        x, y, angle = sx, sy + 12, 0
        if self.moving:
            y -= 2 if frame in (1, 3) else 0                      # 걸을 때 통통
        st = self.state
        if st == F.FROZEN:
            img = anim.tinted(img, (150, 210, 255), "mult")
            x += int(self.anim_t * 40) % 3 - 1                     # 덜덜 떨림
        elif self.hurt_flash > 0:
            img = anim.tinted(img, (255, 120, 120))
            x += 4 if int(self.hurt_flash * 60) % 2 else -4        # 맞으면 좌우로 흔들림
        if st == F.STUNNED:
            angle = math.sin(self.anim_t * 9) * 7                  # 비틀비틀
        elif st == F.CONFUSED:
            angle = math.sin(self.anim_t * 5) * 10                 # 갸우뚱갸우뚱
        if angle:
            img = anim.rotated(img, angle)
        rect = img.get_rect(midbottom=(x, y))
        surface.blit(img, rect)
        if st == F.FROZEN:
            pygame.draw.rect(surface, (180, 230, 255), rect.inflate(6, 6), 2)
            for i in range(3):                                     # 얼음 반짝이
                a = self.anim_t * 3 + i * 2.1
                px = rect.centerx + int(math.cos(a) * rect.w * 0.45)
                py = rect.y + 12 + int((math.sin(a * 1.3) * 0.5 + 0.5) * (rect.h - 24))
                pygame.draw.rect(surface, (255, 255, 255), (px - 2, py - 2, 4, 4))

    def draw_icon(self, surface, camera, t):
        """머리 위 ? / ! 와 의심 게이지 (어둠 속에서도 보이는 UI)."""
        if self.ko:
            if self.state_t > 0.6:   # 기절: Zz가 천천히 떠오른다
                k = (self.state_t * 0.8) % 1.0
                zx, zy = camera.world_to_screen(self.pos.x + 20 + k * 14, self.pos.y - 30 - k * 30)
                anim.blit_alpha(surface, text.render("Zz", "b", (200, 210, 255), 2, outline=(0, 0, 20)),
                                (zx, zy), 255 * math.sin(k * math.pi))
            return
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y - 100)
        st = self.state
        self._draw_status_bar(surface, sx, sy)
        if self.blind > 0:
            for i in range(4):   # 머리 둘레를 도는 먹구름
                a = self.anim_t * 2 + i * math.tau / 4
                pygame.draw.circle(surface, (30, 30, 44), (int(sx + math.cos(a) * 22), int(sy + 50 + math.sin(a) * 8)), 9)
            self._icon(surface, "깜깜…", (sx, sy), "b", (170, 170, 200), 2, (0, 0, 0))
            return
        if self.dummy and self.dummy_icon > 0:
            self._icon(surface, "!", (sx, sy), "l", S.UI_RED, 3, (20, 0, 0), pop=True)
            return
        if st == F.CHASE:
            self._icon(surface, "!", (sx, sy), "l", S.UI_RED, 3, (20, 0, 0), pop=True)
        elif st in (F.SUSPICIOUS, F.SEARCH):
            self._icon(surface, "?", (sx, sy), "l", S.UI_GOLD, 3, (30, 20, 0), pop=True,
                       angle=math.sin(self.anim_t * 6) * 14)
        elif st == F.CONFUSED:
            self._icon(surface, "@_@", (sx, sy), "b", (180, 220, 255), 2, (0, 0, 20))
            for i in range(3):   # 머리 위를 도는 별
                a = self.anim_t * 5 + i * math.tau / 3
                pygame.draw.rect(surface, ((255, 120, 160), (120, 200, 255), (255, 230, 90))[i],
                                 (int(sx + math.cos(a) * 26) - 3, int(sy + 30 + math.sin(a) * 7) - 3, 6, 6))
        elif st == F.STUNNED:
            self._icon(surface, "x_x", (sx, sy), "b", (255, 230, 90), 2, (20, 10, 0))
        if self.dummy and 0 < self.suspicion < 1:
            self._icon(surface, "?", (sx, sy), "l", S.UI_GOLD, 3, (30, 20, 0), angle=math.sin(self.anim_t * 6) * 14)
        if 0 < self.suspicion < 1 and st in (F.PATROL, F.SUSPICIOUS, F.RETURN, F.SEARCH):
            w = 40
            pygame.draw.rect(surface, (10, 10, 16), (sx - w // 2 - 2, sy + 2, w + 4, 8))
            pygame.draw.rect(surface, S.UI_GOLD if self.suspicion < 0.7 else S.UI_RED,
                             (sx - w // 2, sy + 4, int(w * self.suspicion), 4))

    def _icon(self, surface, msg, pos, style, color, scale, outline, pop=False, angle=0):
        """머리 위 기호. pop이면 상태가 바뀐 순간 크게 튀어나왔다가 제자리로."""
        img = text.render(msg, style, color, scale, outline=outline)
        if pop:
            img = anim.scaled(img, anim.pop(self.state_t, 0.35, 1.8))
        if angle:
            img = anim.rotated(img, angle)
        surface.blit(img, img.get_rect(midbottom=pos))

    def _draw_status_bar(self, surface, sx, sy):
        """HP 막대(맞았을 때만)와 무전기 상태."""
        bx, by = sx - 24, sy + 14
        if self.hp < S.GUARD_HP:
            pygame.draw.rect(surface, (10, 10, 16), (bx - 2, by - 2, 52, 8))
            k = self.hp / S.GUARD_HP
            col = (110, 230, 140) if k > 0.5 else ((255, 200, 60) if k > 0.25 else S.UI_RED)
            pygame.draw.rect(surface, col, (bx, by, int(48 * k), 4))
        # 무전기: 작은 상자 + 안테나, 뺏기면 빨간 X
        rx, ry = sx + 30, sy + 6
        pygame.draw.rect(surface, (10, 10, 16), (rx - 1, ry - 1, 12, 10))
        pygame.draw.rect(surface, (90, 96, 120), (rx, ry, 10, 8))
        pygame.draw.line(surface, (180, 184, 200), (rx + 7, ry), (rx + 9, ry - 6), 2)
        if not self.radio:
            pygame.draw.line(surface, S.UI_RED, (rx - 3, ry - 6), (rx + 13, ry + 10), 3)
            pygame.draw.line(surface, S.UI_RED, (rx + 13, ry - 6), (rx - 3, ry + 10), 3)

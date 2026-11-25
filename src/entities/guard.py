"""간수 AI.  — 상태: 서혜인(FSM) · 추격: 양다니엘(BFS) · 감지: 김태건(시야)

피그마 설정: 체력 200, 등 뒤를 잡으면 무전기를 뺏어 부숨(동료 호출 불가),
그다음 밈 능력으로 처치 가능. 걸을 때 발소리가 난다.
dummy=True 간수(1스테이지 연습용)는 감지만 하고 쫓아오지 않는다.

매 프레임 순서
1. 감지  : 시야(거리·시야각·브레젠험 벽 가림)로 플레이어가 보이는지 → 의심 게이지
           사람처럼: 시야 가장자리·어두운 곳·가만히 서 있으면 늦게, 정면·횃불 밑·뛰면 빨리 알아챈다.
2. 사건  : 게이지·소리·무전 등으로 FSM에 사건을 보내 상태를 바꾼다
           작은 소리 한 번은 고개만 돌려 '응?' 하고, 또 들리거나 큰 소리면 확인하러 간다.
3. 행동  : 지금 상태에 맞게 움직인다 (순찰 경로 / BFS 추격 / 수색 / 복귀)
           수색은 마지막 목격 지점 근처 몇 군데를 직접 돌아보고, 포기한 뒤에도 한동안 경계(alertness)한다.

간수 종류 (약점과 강점을 하나씩)
  선글라스 밤에도 선글라스라 앞이 안 보인다(바로 옆에 와야 눈치챔) ↔ 귀가 두 배로 밝고 1.1배 빠르다
  졸보     가끔 꾸벅꾸벅 존다(아무것도 못 봄)     ↔  깨어 있으면 시야가 1.3배 멀고 넓다
  덩치     느리고 무전기가 없다                    ↔  HP 두 배, 포획 그물을 찢는다, 팔이 길다
  수다쟁이 계속 떠들어서 위치가 다 들킨다          ↔  알아채는 속도 1.5배, 보자마자 무전(범위 1.5배)
"""
import math
import random

import pygame

from src import anim
from src import settings as S
from src.mathutil import turn_toward
from src.systems import guard_fsm as F
from src.systems.pathfinding import bfs_distances, bfs_path, nearest_reachable
from src.systems.sight import can_detect, is_behind
from src.ui import text

# 간수 종류: 약점(debuff)과 강점(buff)
KINDS = {
    "normal": dict(label=None),
    "blind": dict(label="선글라스", color=(210, 210, 235), sight=False, hear_k=2.0, speed_k=1.1, feel=1.15),
    "sleepy": dict(label="졸보", color=(170, 190, 255), view_k=1.3, fov_k=1.2, awake=(4.5, 6.5), doze=(4.0, 5.5)),
    "brute": dict(label="덩치", color=(255, 160, 110), speed_k=0.75, hp_k=2.0, radio=False, net_immune=True,
                  catch_k=1.35, scale=1.2),
    "chatty": dict(label="수다쟁이", color=(255, 220, 120), rate_k=1.5, radio_k=1.5, chatter=True),
}
CHATTER = ["오늘 점심 뭐였지~", "어제 축구 봤어? 와 진짜…", "아 퇴근하고 싶다~", "흑곰 그 녀석 조용하네~",
           "치킨 먹고 싶다…", "내가 왕년에 말이야~", "이 무전기 배터리 왜 이래", "주말에 뭐 하지~"]
BARKS = {
    "glimpse": ["응?", "뭐야?", "방금 뭐가…"],
    "hear": ["무슨 소리지?", "응? 소리가…", "거기 누구 있어?"],
    "chase": ["거기 서!", "찾았다!", "흑곰이다!"],
    "search": ["어디 갔지…?", "분명 여기였는데…", "숨어 봤자야"],
    "giveup": ["기분 탓인가…", "쥐였나 보네", "에이, 아무것도 아니군"],
    "doze": ["하암…", "꾸벅…", "5분만…"],
    "wake": ["헉! 안 졸았어!", "음냐… 뭐지?", "졸, 졸긴 누가!"],
    "radio": ["지원 간다!", "출동!", "어디야? 지금 간다!"],
}

T = S.TILE_SIZE
LOOK_DIRS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
DOWN, RIGHT, UP, LEFT = 0, 1, 2, 3


def center(tile):
    return pygame.Vector2((tile[0] + 0.5) * T, (tile[1] + 0.5) * T)


_BIG = {}


def _big_frame(img, scale, px=3):
    """덩치 간수 그림: 원본 도트로 되돌려 정수 칸 수만큼 늘린 뒤 다시 px배 → 다른 캐릭터와 픽셀 크기가 같다."""
    key = (id(img), scale)
    out = _BIG.get(key)
    if out is None:
        w, h = img.get_width() // px, img.get_height() // px
        native = pygame.transform.scale(img, (w, h))
        bigger = pygame.transform.scale(native, (round(w * scale), round(h * scale)))
        out = pygame.transform.scale(bigger, (bigger.get_width() * px, bigger.get_height() * px))
        _BIG[key] = out
    return out



def down_frame(t):
    """처치된 지 t초 → 쓰러짐 그림 번호 (0 맞음 · 1 휘청 · 2 무릎 · 3 엎어짐)."""
    return 0 if t < 0.14 else 1 if t < 0.32 else 2 if t < 0.55 else 3

class Guard:
    def __init__(self, gid, gdef, frames, death_frames=None):
        self.id = gid
        self.frames = frames
        self.death_frames = death_frames          # 팀이 그린 쓰러짐 4프레임 (없으면 옆으로 넘어지는 회전)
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
        self.responding = None   # 무전 받고 달려가는 자리 (도착하면 None)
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
        # 자연스러운 감지
        self.react_t = 0.0         # 처음 뭔가 봤을 때 멈칫하는 시간
        self.look_t = 0.0          # 작은 소리에 고개만 돌려 바라보는 시간
        self.heard_t = 0.0         # 최근에 소리를 들은 뒤 남은 시간 (또 들리면 확인하러 감)
        self.alertness = 0.0       # 수색을 포기한 뒤에도 한동안 남는 경계심 (0~1)
        self.bark_cd = 0.0         # 혼잣말 쿨타임
        self.search_spots = []     # 수색 때 돌아볼 칸들
        self.glance_t = 0.0        # 순찰 중 멈춰서 두리번거리기
        # 종류
        self.dozing = False
        self.doze_t = 0.0
        self.groggy = 0.0
        self.flinch = 0.0          # 정면으로 맞고 움찔하는 시간 (기절 아님)
        self.chatter_t = random.uniform(1.5, 4.0)
        self.set_kind(gdef.get("kind", "normal"))

    def set_kind(self, kind):
        """간수 종류를 정한다 (약점·강점 수치)."""
        self.kind = kind
        self.kcfg = KINDS[kind]
        self.max_hp = int(S.GUARD_HP * self.kcfg.get("hp_k", 1.0))
        self.hp = self.max_hp
        self.radio = self.kcfg.get("radio", True)
        self.dozing = False
        if "awake" in self.kcfg:
            self.doze_t = random.uniform(*self.kcfg["awake"])

    @property
    def speed_k(self):
        return self.kcfg.get("speed_k", 1.0)

    @property
    def hear_k(self):
        return self.kcfg.get("hear_k", 1.0)

    @property
    def can_see(self):
        return self.kcfg.get("sight", True)

    @property
    def fov(self):
        return S.GUARD_FOV * self.kcfg.get("fov_k", 1.0)

    @property
    def radio_range(self):
        return S.RADIO_RANGE * self.kcfg.get("radio_k", 1.0)

    @property
    def catch_dist(self):
        return S.GUARD_CATCH_DIST * self.kcfg.get("catch_k", 1.0)

    @property
    def net_immune(self):
        return self.kcfg.get("net_immune", False)

    @property
    def shows_cone(self):
        """시야 부채꼴을 그릴지 (선글라스 간수·조는 중이면 없음)."""
        return self.can_see and not self.dozing

    def bark(self, world, kind, force=False):
        """상황에 맞는 혼잣말 (너무 자주 말하지 않게 쿨타임)."""
        if self.dummy or (self.bark_cd > 0 and not force):
            return
        world.say(self, random.choice(BARKS[kind]))
        self.bark_cd = 2.2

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
        r *= self.kcfg.get("view_k", 1.0) * (1 + 0.15 * self.alertness)
        return r * T

    # ── 사건 처리 ──
    def event(self, ev, world):
        changed, new = self.fsm.handle(ev)
        if changed:
            self._restart_state_clock()
            self._enter(new, world)
        return changed

    def _restart_state_clock(self):
        """상태가 바뀐 바로 그 순간 애니메이션 시계를 0으로 (히트스톱으로 update가 멈춰도 옛 시간이 안 남게)."""
        self._last_state = self.fsm.state
        self.state_t = 0.0

    def _enter(self, state, world):
        self.path = []
        near = self.pos.distance_to(world.player.feet) < 12 * T
        if state != F.PATROL:
            self.dozing = False                    # 무슨 일이 생기면 졸보도 깬다
        if state == F.CHASE:
            self.suspicion = 1.0
            self.repath_timer = 0.0
            self.react_t = 0.0
            world.on_spotted(self)
            self.bark(world, "chase", force=True)
            if near:
                world.audio.play("alert")
            if self.kcfg.get("chatter") and self.radio:   # 수다쟁이: 보자마자 무전으로 소문낸다 (범위 2배)
                world.radio(self)
        elif state == F.SUSPICIOUS:
            if near:
                world.audio.play("suspicious", 0.7)
        elif state == F.SEARCH:
            self.search_timer = S.GUARD_SEARCH_TIME
            if self.last_seen is None:
                self.last_seen = self.tile
            self.search_spots = self._pick_search_spots(world)
            self.bark(world, "search")
        elif state == F.RETURN:
            self.suspicion = 0.0
            self.alertness = 1.0                   # 포기했어도 한동안은 예민하다
            self.bark(world, "giveup")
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

    def hear(self, tile, world, loud=False):
        """소리를 들음.
        - 작은 소리(발소리) 한 번: 그쪽으로 고개만 돌리고 잠깐 바라본다 ('응?')
        - 또 들리거나, 큰 소리거나, 이미 경계 중이면: 그 칸으로 확인하러 간다
        - 선글라스 간수는 귀로만 살아서 바로 확인하러 가고, 가까우면 곧장 덮친다
        - 조는 졸보는 큰 소리에만 깬다"""
        if self.dummy:
            self.face_target = center(tile) - self.pos
            return
        if self.fsm.disabled or self.state == F.CONFUSED:
            return
        if self.state == F.CHASE:
            if not self.can_see:                   # 선글라스 간수는 소리로 쫓는다
                self.last_seen = tile
                self.lost_timer = 0.0
            return
        if self.dozing:
            if not loud:
                return
            self.dozing = False
            self.doze_t = random.uniform(*self.kcfg["awake"])
            self.bark(world, "wake", force=True)
        if not self.can_see and center(tile).distance_to(self.pos) < 3.2 * T:
            self.last_seen = tile                  # 선글라스 간수: 바로 옆 소리 → 덮친다
            self.event(F.SAW_PLAYER, world)
            return
        careful = loud or not self.can_see or self.heard_t > 0 or self.alertness > 0.5 or self.fsm.alert
        self.heard_t = 4.0
        self.face_target = center(tile) - self.pos
        if not careful:
            self.look_t = 1.1                      # 고개만 돌려 바라봄
            self.suspicion = max(self.suspicion, 0.12)
            self.bark(world, "hear")
            return
        self.investigate = tile
        self.react_t = 0.35 if self.state in (F.PATROL, F.RETURN) else 0.0
        if self.event(F.HEARD_NOISE, world):
            self.bark(world, "hear")
        self.path = self._path_to(tile, world)

    def radio_call(self, tile, world):
        """동료의 무전 → 그 자리까지 달려온다 (흑곰이 안 보여도 도착할 때까지 포기 안 함). 응답했으면 1."""
        if self.dummy or self.ko or self.fsm.disabled or self.state == F.CONFUSED:
            return 0
        self.last_seen = tile
        self.responding = tile               # 도착할 때까지 '놓쳤다'로 치지 않는다
        self.lost_timer = 0.0
        self.repath_timer = 0.0
        if self.state != F.CHASE:
            self.event(F.RADIO_CALL, world)
        self.bark(world, "radio", force=True)
        return 1

    def damage(self, amount, world):
        """피해를 받는다. HP가 0이 되면 처치(KO). 맞은 간수는 플레이어를 알아챈다."""
        if self.ko:
            return False
        self.hp = max(0, self.hp - amount)
        self.hurt_flash = 0.2
        if self.hp <= 0:
            self.fsm.handle(F.TAKEDOWN)
            self._restart_state_clock()                 # 맞은 순간부터 쓰러짐 1프레임 (안 그러면 무릎 그림이 먼저 번쩍)
            world.on_guard_down(self)
            return True
        self.dozing = False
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
        self.bark_cd = max(0.0, self.bark_cd - dt)
        self.heard_t = max(0.0, self.heard_t - dt)
        self.groggy = max(0.0, self.groggy - dt)
        if not self.fsm.alert:
            self.alertness = max(0.0, self.alertness - dt / 20)    # 경계심은 20초에 걸쳐 풀린다
        st = self.state
        if st == F.KO:
            return
        if self.kcfg.get("chatter") and st in (F.PATROL, F.RETURN) and self.blind <= 0:
            self.chatter_t -= dt                   # 수다쟁이: 혼잣말로 위치가 들통난다
            if self.chatter_t <= 0:
                world.say(self, random.choice(CHATTER))
                self.chatter_t = random.uniform(3.5, 6.0)
        if "awake" in self.kcfg and st == F.PATROL and not self.dummy:
            self.doze_t -= dt                      # 졸보: 깨어 있다 → 꾸벅꾸벅 → 다시 깸
            if self.doze_t <= 0:
                self.dozing = not self.dozing
                self.doze_t = random.uniform(*self.kcfg["doze" if self.dozing else "awake"])
                self.bark(world, "doze" if self.dozing else "wake", force=True)
                if self.dozing:
                    self.suspicion = 0.0
                else:
                    self.groggy = 0.9              # 막 깨서 눈을 비비는 중: 잠깐 흐리멍덩
        if self.dozing:
            self.sees_player = False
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
        if self.flinch > 0:                        # 정면 주먹: 잠깐 움찔하고 바로 쫓아온다
            self.flinch -= dt
            self.face_target = world.player.feet - self.pos if world.player.feet != self.pos else self.face_target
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
            if self._follow(dt, S.GUARD_PATROL_SPEED * self.speed_k):
                self.event(F.BACK_ON_ROUTE, world)
                self.wait_timer = self.wait
        self._turn(dt)

    # 1. 감지 ------------------------------------------------------
    def _detect(self, dt, world):
        p = world.player
        if self.can_see:
            self.sees_player = (
                p.invisible <= 0 and not world.player_hidden and self.blind <= 0
                and can_detect(self.pos, self.facing, p.feet, T, world.blocks_sight,
                               self.fov, self.view_range(), S.GUARD_NEAR_SENSE * T)
            )
        else:                                      # 선글라스 간수: 바로 옆에 와야 인기척으로 안다
            self.sees_player = (p.invisible <= 0 and not world.player_hidden
                                and self.pos.distance_to(p.feet) < self.kcfg["feel"] * T)
        if self.sees_player:
            self.suspicion = min(1.0, self.suspicion + self._sight_rate(world) * dt)
            if self.react_t <= 0:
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
                if self.event(F.GLIMPSE, world):
                    self.react_t = 0.45            # 멈칫! 하고 쳐다본 뒤 확인하러 간다
                    self.bark(world, "glimpse")
            elif self.state == F.SEARCH:
                self.event(F.GLIMPSE, world)
            if self.suspicion >= 1.0:
                self.event(F.SAW_PLAYER, world)
        elif self.state != F.CHASE:
            self.suspicion = max(0.0, self.suspicion - S.GUARD_SUSPICION_DECAY * dt)

    def _sight_rate(self, world):
        """의심 게이지가 차는 속도: 거리·시야 가장자리·움직임·밝기·경계심·종류."""
        p = world.player
        to = p.feet - self.pos
        dist = to.length()
        rate = S.GUARD_SUSPICION_RATE * max(0.35, 1.25 - dist / self.view_range())
        if dist < 1.6 * T:
            rate *= 3
        elif self.facing.length_squared() > 0 and dist > 0:      # 시야 가장자리는 흐릿하게
            cos = self.facing.normalize().dot(to / dist)
            edge = math.cos(math.radians(self.fov / 2))
            rate *= 0.45 + 0.55 * anim.clamp01((cos - edge) / max(1e-6, 1 - edge))
        if p.running and p.moving:
            rate *= 1.5                                           # 뛰면 눈에 확 띈다
        elif not p.moving:
            rate *= 0.6                                           # 가만히 있으면 잘 안 보인다
        if world.dark:
            lit = any(t.pos.distance_to(p.feet) < 2.6 * T for t in world.torches)
            rate *= 1.25 if lit else 0.8                          # 횃불 밑은 잘 보이고 어둠은 덜 보인다
        if self.fsm.alert:
            rate *= 1.6
        rate *= 1 + 0.6 * self.alertness
        if self.groggy > 0:
            rate *= 0.3                                           # 막 깬 졸보는 눈이 침침하다
        return rate * self.kcfg.get("rate_k", 1.0)

    # 2·3. 상태별 행동 ---------------------------------------------
    def _patrol(self, dt, world):
        if len(self.route) == 1:  # 제자리 경비: 두리번
            home = self.route[0]
            if self.tile != home and not self.path:
                self.path = self._path_to(home, world)
            if self.path:
                self._follow(dt, S.GUARD_PATROL_SPEED * self.speed_k)
                return
            self.look_timer -= dt
            if self.look_timer <= 0 and self.look:
                self.look_i = (self.look_i + 1) % len(self.look)
                self.face_target = pygame.Vector2(LOOK_DIRS[self.look[self.look_i]])
                self.look_timer = self.wait
            return
        if self.path:
            if self._follow(dt, S.GUARD_PATROL_SPEED * self.speed_k):
                self.wait_timer = self.wait
            return
        if self.look_t > 0:                        # 작은 소리 쪽을 바라보는 중
            self.look_t -= dt
            return
        if self.wait_timer > 0:
            self.wait_timer -= dt
            self.glance_t -= dt
            if self.glance_t <= 0:                 # 서 있는 동안 고개를 좌우로 돌려 본다
                self.glance_t = 0.6
                base = math.atan2(self.facing.y, self.facing.x)
                a = base + random.choice((-1, 1)) * math.radians(random.uniform(35, 70))
                self.face_target = pygame.Vector2(math.cos(a), math.sin(a))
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
        if self.react_t > 0:                       # 멈칫: 무슨 일인지 쳐다본다
            self.react_t -= dt
            self.face_target = center(self.investigate or self.tile) - self.pos
            return
        if self.sees_player:
            return  # 멈춰서 노려봄 (게이지가 차는 중)
        target = self.investigate or self.last_seen or self.tile
        if not self.path and self.tile != target:
            self.path = self._path_to(target, world)
            if not self.path:
                self.event(F.ARRIVED, world)
                return
        if self._follow(dt, S.GUARD_SEARCH_SPEED * self.speed_k) or self.tile == target:
            self.last_seen = target
            self.event(F.ARRIVED, world)

    def _chase(self, dt, world):
        p = world.player
        if self.sees_player:
            self.lost_timer = 0.0
            self.responding = None
        elif self.responding is not None and self.tile != self.responding:
            self.lost_timer = 0.0                    # 무전 받고 달려오는 중: 도착 전엔 포기하지 않는다
        else:
            self.responding = None
            self.lost_timer += dt
            if self.lost_timer > S.GUARD_LOSE_TIME:
                self.event(F.LOST_PLAYER, world)
                return
        self.repath_timer -= dt
        if self.repath_timer <= 0:
            goal = p.tile if self.sees_player else (self.responding or self.last_seen or p.tile)
            self.path = self._path_to(goal, world)  # ★ BFS 최단 경로
            self.repath_timer = S.GUARD_REPATH_TIME
        if self.path:
            self._follow(dt, S.GUARD_CHASE_SPEED * self.speed_k)
        elif self.sees_player:
            self._step_toward(p.feet, dt, S.GUARD_CHASE_SPEED * self.speed_k, world)
        if self.pos.distance_to(p.feet) < self.catch_dist * T and p.invisible <= 0:
            world.caught_by(self)

    def _pick_search_spots(self, world):
        """수색할 곳: 마지막 목격 지점 둘레 2~4걸음 안에서 서로 떨어진 칸 2~3개 (BFS 거리)."""
        center_tile = self.last_seen or self.tile
        dist = bfs_distances(center_tile, world.guard_passable, max_dist=4)
        cands = [t for t, d in dist.items() if 2 <= d <= 4]
        random.shuffle(cands)
        spots = []
        for t in cands:
            if all(abs(t[0] - o[0]) + abs(t[1] - o[1]) >= 3 for o in spots):
                spots.append(t)
            if len(spots) >= (3 if self.alertness > 0.3 else 2):
                break
        return spots

    def _search(self, dt, world):
        if self.last_seen and self.tile != self.last_seen:
            if not self.path:
                self.path = self._path_to(self.last_seen, world)
                if not self.path:
                    self.last_seen = self.tile
            if self.path:
                self._follow(dt, S.GUARD_SEARCH_SPEED * self.speed_k)
                return
        if self.path:                              # 다음 수색 지점으로 이동 중
            self._follow(dt, S.GUARD_SEARCH_SPEED * 0.8 * self.speed_k)
            return
        self.search_timer -= dt
        if int(self.search_timer / 0.55) != int((self.search_timer + dt) / 0.55):   # 두리번두리번
            base = math.atan2(self.facing.y, self.facing.x)
            a = base + random.choice((-1, 1)) * math.radians(random.uniform(50, 110))
            self.face_target = pygame.Vector2(math.cos(a), math.sin(a))
        if self.search_timer <= S.GUARD_SEARCH_TIME * 0.55 and self.search_spots:
            self.last_seen = self.search_spots.pop(0)                    # 다음 곳도 직접 가서 본다
            self.path = self._path_to(self.last_seen, world)
            self.search_timer = S.GUARD_SEARCH_TIME * 0.8
            return
        if self.search_timer <= 0:
            self.event(F.SEARCH_DONE, world)

    def _wander(self, dt, world):
        self.wander_timer -= dt
        if self.wander_timer <= 0 or not self.path:
            x, y = self.tile
            opts = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if world.guard_passable(x + dx, y + dy)]
            self.path = [random.choice(opts)] if opts else []
            self.wander_timer = 0.7
        self._follow(dt, S.GUARD_PATROL_SPEED * 0.7 * self.speed_k)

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
        speed = 620 if self.state == F.CHASE else 420 if self.fsm.alert or self.react_t > 0 else 260
        self.facing = turn_toward(self.facing, self.face_target, speed * dt)  # 평소엔 천천히 두리번

    # ── 플레이어 공격 판정 ──
    def is_back_to(self, point):
        if self.dozing:                            # 조는 중엔 앞에서 다가가도 모른다
            return self.pos.distance_to(point) <= S.ATTACK_RANGE * T
        return is_behind(self.pos, self.facing, point, S.ATTACK_RANGE * T)

    # ── 그리기 ──
    def _dir_index(self):
        f = self.facing
        if abs(f.x) >= abs(f.y):
            return RIGHT if f.x > 0 else LEFT
        return DOWN if f.y > 0 else UP

    def draw(self, surface, camera):
        sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
        from src.player import _shadow_image
        shadow = _shadow_image()                                  # 흑곰과 같은 도트 그림자
        sc = self.kcfg.get("scale", 1.0)
        if sc != 1.0:
            shadow = anim.scaled(shadow, sc)
        surface.blit(shadow, shadow.get_rect(center=(sx, sy + 9)))
        frame = int(self.anim_t * 8) % 4 if self.moving else 0
        img = self.frames[self._dir_index()][frame]
        if self.ko and self.death_frames:
            self._draw_down(surface, sx, sy)
            return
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
        scale = self.kcfg.get("scale", 1.0)
        if scale != 1.0:
            img = _big_frame(img, scale)                           # 덩치: 한 덩치 크다 (픽셀 크기는 그대로 3px)
        if self.dozing:                                            # 졸보: 꾸벅꾸벅 (고개가 숙여졌다 번쩍)
            nod = (self.anim_t * 0.9) % 1.0
            angle = -6 * anim.ease_in_cubic(min(1.0, nod / 0.8)) if nod < 0.8 else 0
            y += 2 if nod < 0.8 else 0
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
        if not self.can_see:
            self._draw_blind_gear(surface, rect)
        if st == F.FROZEN:
            pygame.draw.rect(surface, (180, 230, 255), rect.inflate(6, 6), 2)
            for i in range(3):                                     # 얼음 반짝이
                a = self.anim_t * 3 + i * 2.1
                px = rect.centerx + int(math.cos(a) * rect.w * 0.45)
                py = rect.y + 12 + int((math.sin(a * 1.3) * 0.5 + 0.5) * (rect.h - 24))
                pygame.draw.rect(surface, (255, 255, 255), (px - 2, py - 2, 4, 4))

    def _draw_blind_gear(self, surface, rect):
        """선글라스 간수: 밤에도 낀 까만 선글라스 (원본 16×32 도트 한 칸 = u px, 반짝 하이라이트 하나)."""
        d = self._dir_index()
        if d == UP:
            return
        u = rect.w / 16
        eye_y = rect.y + round(8 * rect.h / 32)
        x0 = {DOWN: 4, RIGHT: 7, LEFT: 3}[d]
        w = 8 if d == DOWN else 6
        pygame.draw.rect(surface, (10, 10, 14), (rect.x + round(x0 * u), eye_y, round(w * u), round(2 * u)))
        pygame.draw.rect(surface, (120, 200, 255), (rect.x + round((x0 + 1) * u), eye_y, round(u), round(u)))

    def _draw_down(self, surface, sx, sy):
        """처치: 팀이 그린 4프레임 — 맞음(빨갛게 번쩍, 뒤로 밀림) → 휘청 → 무릎 → 엎어짐(먼지 풀썩) → 그대로 기절."""
        t = self.state_t
        i = down_frame(t)
        img = self.death_frames[i]
        scale = self.kcfg.get("scale", 1.0)
        if scale != 1.0:
            img = _big_frame(img, scale)                           # 덩치는 쓰러져도 덩치
        x = sx
        if i == 0:
            img = anim.tinted(img, (255, 120, 120))
            x += (4 if int(t * 60) % 2 else -4)                    # 맞은 순간 좌우로 흔들림
        elif i == 3 and t > 1.0:
            img = anim.tinted(img, (150, 150, 172), "mult")        # 다 쓰러지면 살짝 어둡게 (끝났다는 표시)
        surface.blit(img, img.get_rect(midbottom=(x, sy + 12)))
        dust = t - 0.55                                            # 엎어지는 순간 바닥 먼지
        if 0 <= dust < 0.35:
            k = dust / 0.35
            a = int(200 * (1 - k))
            for side in (-1, 1):
                for n in range(2):
                    px = sx + side * (22 + 26 * k + n * 10) * scale
                    py = sy + 8 - n * 6 - 10 * k
                    size = 6 - n * 2
                    puff = pygame.Surface((size, size), pygame.SRCALPHA)
                    puff.fill((190, 180, 160, a))
                    surface.blit(puff, (round(px) // 2 * 2, round(py) // 2 * 2))

    def draw_icon(self, surface, camera, t):
        """머리 위 ? / ! 와 의심 게이지 (어둠 속에서도 보이는 UI)."""
        if self.ko:
            if self.state_t > 0.6:   # 기절: Zz가 천천히 떠오른다
                k = (self.state_t * 0.8) % 1.0
                zx, zy = camera.world_to_screen(self.pos.x + 20 + k * 14, self.pos.y - 30 - k * 30)
                anim.blit_alpha(surface, text.render("Zz", "b", (200, 210, 255), 2, outline=(0, 0, 20)),
                                (zx, zy), 255 * math.sin(k * math.pi))
            return
        # 머리 꼭대기 기준으로 쌓는다: 이름표(종류) → 그 위에 ? / ! 와 의심 게이지
        head = self.pos.y + 12 - 96 * self.kcfg.get("scale", 1.0)
        lift = 22 if self.kcfg.get("label") else 0
        sx, sy = camera.world_to_screen(self.pos.x, head - 16 - lift)
        st = self.state
        self._draw_status_bar(surface, sx, sy)
        if self.blind > 0:
            for i in range(4):   # 머리 둘레를 도는 먹구름
                a = self.anim_t * 2 + i * math.tau / 4
                pygame.draw.circle(surface, (30, 30, 44), (int(sx + math.cos(a) * 22), int(sy + 50 + math.sin(a) * 8)), 9)
            self._icon(surface, "깜깜…", (sx, sy), "b", (170, 170, 200), 2, (0, 0, 0))
            return
        if self.dozing:                                    # 꾸벅꾸벅: Zz 가 천천히 피어오른다
            for i in range(2):
                k = (self.anim_t * 0.7 + i * 0.5) % 1.0
                zx, zy = sx + 14 + k * 16, sy + 40 - k * 34
                anim.blit_alpha(surface, text.render("Z" if i else "z", "b", (190, 205, 255), 2 + i, outline=(0, 0, 30)),
                                (zx, zy), 255 * math.sin(k * math.pi))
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
            self._draw_meter(surface, sx, sy - 18)
            if st == F.PATROL and self.suspicion > 0.05:   # 아직 '?' 전: 작은 물음표가 점점 커진다
                q = text.render("?", "l", S.UI_GOLD, 2, outline=(30, 20, 0))
                q = anim.scaled(q, 0.6 + 0.6 * self.suspicion)
                surface.blit(q, q.get_rect(center=(sx, sy - 18)))

    def _draw_meter(self, surface, sx, sy):
        """의심 게이지: 머리 위 동그란 눈금이 시계 방향으로 찬다 (노랑 → 빨강)."""
        k = self.suspicion
        col = S.UI_GOLD if k < 0.6 else (255, 140, 50) if k < 0.85 else S.UI_RED
        r = 20
        box = pygame.Rect(sx - r, sy - r, r * 2, r * 2)
        pygame.draw.circle(surface, (10, 10, 16), (sx, sy), r + 3, 7)
        start = math.pi / 2 - math.tau * k                  # 12시 방향부터
        pygame.draw.arc(surface, col, box, start, math.pi / 2, 5)

    def _icon(self, surface, msg, pos, style, color, scale, outline, pop=False, angle=0):
        """머리 위 기호. pop이면 상태가 바뀐 순간 크게 튀어나왔다가 제자리로."""
        img = text.render(msg, style, color, scale, outline=outline)
        if pop:
            img = anim.scaled(img, anim.pop(self.state_t, 0.35, 1.8))
        if angle:
            img = anim.rotated(img, angle)
        surface.blit(img, img.get_rect(midbottom=pos))

    def _draw_status_bar(self, surface, sx, sy):
        """HP 막대(맞았을 때만)·무전기 상태·종류 이름표."""
        label = self.kcfg.get("label")
        if label:                                          # 종류 이름표 (약점·강점이 있는 간수)
            tag = text.render(label, "b", self.kcfg["color"], 2, outline=(8, 8, 12))
            r = tag.get_rect(midbottom=(sx, sy + 22 + 14))
            pygame.draw.rect(surface, (14, 14, 20), r.inflate(10, 4), border_radius=4)
            pygame.draw.rect(surface, self.kcfg["color"], r.inflate(10, 4), 1, border_radius=4)
            surface.blit(tag, r)
        bx, by = sx - 24, sy + 14
        if self.hp < self.max_hp:
            pygame.draw.rect(surface, (10, 10, 16), (bx - 2, by - 2, 52, 8))
            k = self.hp / self.max_hp
            col = (110, 230, 140) if k > 0.5 else ((255, 200, 60) if k > 0.25 else S.UI_RED)
            pygame.draw.rect(surface, col, (bx, by, int(48 * k), 4))
        if not self.kcfg.get("radio", True):
            return                                         # 덩치: 원래 무전기가 없다
        # 무전기: 작은 상자 + 안테나, 뺏기면 빨간 X
        rx, ry = sx + 30 + (16 if label else 0), sy + 6
        pygame.draw.rect(surface, (10, 10, 16), (rx - 1, ry - 1, 12, 10))
        pygame.draw.rect(surface, (90, 96, 120), (rx, ry, 10, 8))
        pygame.draw.line(surface, (180, 184, 200), (rx + 7, ry), (rx + 9, ry - 6), 2)
        if not self.radio:
            pygame.draw.line(surface, S.UI_RED, (rx - 3, ry - 6), (rx + 13, ry + 10), 3)
            pygame.draw.line(surface, S.UI_RED, (rx + 13, ry - 6), (rx - 3, ry + 10), 3)

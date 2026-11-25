"""한 스테이지의 게임 규칙 (플레이어·간수·물체가 서로 어떻게 반응하는지).

화면 그리기와 키 입력은 scenes/play.py, 규칙은 여기.
- 소리 → 간수 귀 (플러드 필)
- 정면 공격 → 무전기로 동료 호출 / 등 뒤 → 무전기 탈취 (우리 게임 독창 규칙 ①, 피그마 설정)
- TV 시청 → 랜덤 밈 능력 / 가짜 TV는 감전·봉인 (독창 규칙 ②)
- 밈 능력 → 간수 HP(200)를 깎거나 FSM에 사건을 보내 잠입을 돕는다 (독창 규칙 ③)
"""
import random

import pygame

from src import settings as S
from src import skills as SK
from src.decor import STAGE_DECOR, streetlamp
from src.cards import CARDS as CARD_NAMES
from src.entities.effects import (Afterimage, Bubble, ClawMarks, Confetti, DarkPulse, DoorOpen, FloatText, FlyToHud,
                                  Footprint, NetThrow, NoiseRipple, Puff, Ring, SoundMark, SoundWord, Sparkle, SpinFly, Stars,
                                  TVOff, Zap,
                                  radio_image)
from src.broadcast import CHANNELS, RERUN
from src.entities.cctv import CCTV
from src.entities.guard import Guard
from src.entities.items import (AlarmPlate, Banana, DoorGroup, HideSpot, Hint, KeyItem, MemeCard, Spikes, TV,
                                tile_center)
from src.entities.girl import Girl
from src.entities.taxi import (BAG_CARRY_MAX, BAG_THROW_BUSY, BAG_THROW_RANGE, CATCH_FROM, CATCH_WINDOW, CHICKEN_DMG, CHICKEN_FIRST_DMG, COUNTER_RANGE,
                               SKILL_WINDOW, Luggage, Taxi, ThrownBag, coin_image)
from src.levels import load_stage
from src.player import Player
from src.props import Torch
from src.systems import guard_fsm as F
from src.systems.noise import noise_reach
from src.systems.sight import bresenham, visible_tiles
from src.tilemap import TileMap
from src.tiles import OPENED, VENT
from src.vision import can_see

T = S.TILE_SIZE
CUTIN_TIME = {"phase": 1.6, "last": 1.8, "counter": 0.7, "parry": 0.9, "chicken": 0.8, "defeated": 2.2, "intro": 1.6}
FINISH_SLOWMO = 1.4          # 마지막 한 대를 친 뒤 슬로우 모션 시간 (실제 초)
NOISE_WORDS = {"door": "덜컹!", "punch": "퍽!", "takedown": "쿵!", "slip": "미끄덩!", "alarm": "삐용삐용!"}


class World:
    def __init__(self, stage_id, assets, audio, save, lighting=True, boss_phase=1):
        self.assets = assets
        self.audio = audio
        self.save = save
        st = load_stage(stage_id)
        self.stage = st
        self.tilemap = TileMap(st.tiles, assets, st.theme, STAGE_DECOR.get(st.id) if st.theme == "prison" else None)
        sx, sy = st.spawn
        self.player = Player(assets.player_frames, (sx + 0.5) * T, (sy + 1) * T - 2)
        self.player.death_frames = getattr(assets, "player_death", None)
        self.guards = [Guard(i, g, assets.guard_frames, getattr(assets, "guard_death", None))
                       for i, g in enumerate(st.guards)]
        self.keys = [KeyItem(k, assets.key) for k in st.keys]
        self.doors = [DoorGroup(g) for g in st.doors]
        self.tvs = [TV((x, y), fake, skill, assets.tv_fake if fake else assets.tv_real,
                       assets.tv_off[1 if fake else 0]) for x, y, fake, skill in st.tvs]
        self.traps = []
        for kind, x, y in st.traps:
            if kind == "spikes":
                self.traps.append(Spikes((x, y), assets.spikes))
            elif kind == "banana":
                self.traps.append(Banana((x, y), assets.banana))
            elif kind == "alarm":
                self.traps.append(AlarmPlate((x, y), assets.alarm_plate))
        self.hints = [Hint((x, y), msg) for x, y, msg in st.hints]
        self.hides = [HideSpot(h, assets.basket) for h in st.hides]
        self.cctvs = [CCTV(c) for c in st.cameras]
        owned_cards = set(save.get("cards", []))
        self.cards = [MemeCard((x, y), cid, assets.card, cid in owned_cards) for x, y, cid in st.cards]
        self.hiding = None               # 들어가 있는 숨는 곳
        self._hide_from = None           # 숨기 전에 서 있던 자리 (나올 때 돌아감)
        self.taxi = Taxi(st.taxi, assets.taxi_right, assets.taxi_left,
                         assets.taxi_window_right, assets.taxi_window_left) if st.taxi else None
        if self.taxi:
            self.taxi.fire_frames = getattr(assets, "fire_frames", None)   # 팀이 그린 불길 (없으면 코드로 그림)
        if self.taxi and boss_phase > 1:
            self.taxi.start_at_phase(boss_phase)
        lamp = st.theme == "outdoor"                  # 밖(택시 승강장)은 횃불 대신 가로등
        self.torches = [Torch(tx, ty, streetlamp() if lamp else assets.torch, st.tiles, bob=not lamp)
                        for tx, ty in st.torches]
        self.effects = []
        self.toasts = []
        self.keys_held = 0
        self.sting = None            # 들킴 연출 [간수, 흐른 시간]
        self.god = False             # 개발자 모드 무적
        self.cheated = False         # 개발자 모드 치트를 썼으면 기록을 저장하지 않는다
        self.time = 0.0
        self.status = "playing"          # playing / cleared / failed
        self.fail_reason = ""
        self.stats = {"spotted": False, "takedowns": 0, "radios": 0, "hits_taken": 0, "skills_gained": [],
                      "tv_watched": 0, "skill_uses": 0, "cards": [], "cctv_alarms": 0}
        self.cooldowns = {}
        self.sealed = set()
        self.attack_cd = 0.0
        self.noise_timer = 0.0
        self.watching = None             # [tv, 남은 시간, 결과]
        self.rescue_timer = None     # 구출 연출 안전 시간 (연출이 어디서 막혀도 이 시간 뒤엔 클리어)
        self.girl = None             # 택시기사를 쓰러뜨리면 나오는 여자친구
        self.bag_stack = []          # ★ 들고 있는 캐리어 (스택: 마지막에 주운 것부터 던진다)
        self.slowmo = 0.0            # 보스 피니시 슬로우 모션 남은 시간 (PlayScene이 실제 시간으로 줄인다)
        self.catch_press = -99.0     # 가방 받기: 마지막으로 Space를 누른 시각
        self.catches = 0             # 가방 받기 성공 횟수 — 통계용
        self.surcharges = 0          # 할증(맞아서 택시 체력이 찬) 횟수 — 통계용
        self.cutin = None            # 보스 컷인 연출 [종류, 흐른 시간, 정보] — PlayScene이 그린다
        self._bag_told = False
        self.shake = 0.0
        self.player_hidden = False
        self.dark = st.theme == "prison" and lighting
        self.visible = set()
        self._vis_tile = None
        self.seen = set()            # 한 번이라도 본 칸 (어둡게 기억된 지도)
        self.vis_version = 0         # 시야가 바뀔 때마다 +1 (조명이 안개 그림을 다시 만들지 판단)
        self.last_noise = None
        self._dummy_toast = 0.0
        self.hitstop = 0.0               # 타격감: 세게 때린 순간 화면을 아주 잠깐 멈춘다 (PlayScene이 사용)
        self._fx_timer = 0.0             # 달리기 먼지·돌진 잔상 간격
        self._update_visible()

    # ── 지도 질문 ──
    def passable(self, x, y):
        """흑곰이 지나갈 수 있는 칸 (환풍구 포함)."""
        return self.tilemap.passable(x, y)

    def guard_passable(self, x, y):
        """간수가 지나갈 수 있는 칸 (환풍구 제외). 간수 BFS는 이 함수로 돌린다."""
        return self.tilemap.guard_passable(x, y)

    def in_vent(self):
        return self.tilemap.get(*self.player.tile) == VENT

    def blocks_sight(self, x, y):
        return self.tilemap.is_opaque(x, y)

    @property
    def equipped(self):
        return self.save.setdefault("equipped", [None, None, None])

    def _update_visible(self):
        tile = self.player.tile
        if tile != self._vis_tile:
            self._vis_tile = tile
            blocks = self.blocks_sight
            if self.tilemap.get(*tile) == VENT:      # 환풍구 속: 환풍구를 따라 앞뒤가 보인다 (벽은 그대로 막음)
                tm = self.tilemap
                blocks = lambda x, y: tm.is_opaque(x, y) and tm.get(x, y) != VENT  # noqa: E731
            self.visible = visible_tiles(tile, S.VISIBLE_RADIUS, blocks,
                                         self.tilemap.width, self.tilemap.height)
            self.seen |= self.visible          # 한 번 본 곳은 지도처럼 기억 (어둡게 남음)
            self.vis_version += 1

    def player_can_see(self, pos):
        """어둠 속 물체가 플레이어 눈에 보이는지 (벽 가림 + 캐릭터 둘레 시야 + 횃불 빛)."""
        if not self.dark:
            return True
        tile = (int(pos.x // T), int(pos.y // T))
        if tile not in self.visible:
            return False
        if can_see(self.player.pos, pos):
            return True
        return any(t.pos.distance_to(pos) < S.TORCH_LIGHT_RADIUS * 0.75 for t in self.torches)

    def current_goal(self):
        """화면 왼쪽 위에 보여 줄 '지금 할 일' 한 줄 (전체 순서 대신 지금 단계만)."""
        if self.taxi is not None:
            if self.girl is not None:
                return "여자친구 구출!"
            return "택시기사를 막아라"
        locked = [d for d in self.doors if not d.opened]
        if locked and self.keys_held == 0:
            return "열쇠를 찾아라" if any(not k.taken for k in self.keys) else "잠긴 문을 열어라"
        if locked:
            return "잠긴 문을 열어라"
        return "출구로 탈출!"

    # ── 알림 ──
    def toast(self, msg, color=S.UI_TEXT, life=2.4):
        self.toasts.append([msg, color, life, life])   # [글자, 색, 남은 시간, 처음 시간]
        self.toasts = self.toasts[-(1 if self.taxi else 4):]   # 보스전은 한 줄만 (화면 위 큰 글자는 한 번에 하나)

    def float_text(self, pos, msg, color=(255, 255, 255)):
        pos = pygame.Vector2(pos)
        # 같은 자리에 글자가 겹치지 않게: 지금 떠 있는 글자와 겹치면 한 줄(34px)씩 위로.
        # 글자는 처음에 1.6배로 톡 커지므로 글자 높이(26px)보다 넉넉하게 띄운다.
        near = [e.pos.y for e in self.effects if isinstance(e, FloatText) and e.alive and abs(e.pos.x - pos.x) < 110]
        for _ in range(6):
            if not any(abs(y - pos.y) < 32 for y in near):
                break
            pos.y -= 34
        self.effects.append(FloatText(pos, msg, color))

    def say(self, who, msg):
        self.effects = [e for e in self.effects if not (isinstance(e, Bubble) and e.target is who)]
        if who is self.taxi:
            who.talk(1.8)          # 운전석 창문이 내려가며 말한다
        self.effects.append(Bubble(who, msg, offset=110))

    # ── 소리·무전 ──
    def emit_noise(self, tile, radius, kind="step"):
        """소리를 퍼뜨린다: BFS 걸음 수 radius 안의 간수가 듣는다."""
        reach = noise_reach(tile, radius, self.passable)
        loud = radius >= 6                                 # 큰 소리: 한 번에 확인하러 온다
        far = {}
        for g in self.guards:
            k = g.hear_k
            if k != 1.0:                                   # 선글라스 간수: 귀가 두 배 밝다 (더 넓게 플러드 필)
                if k not in far:
                    far[k] = noise_reach(tile, int(radius * k), self.passable)
                heard = g.tile in far[k]
            else:
                heard = g.tile in reach
            if heard:
                g.hear(tile, self, loud)
        color = {"alarm": (255, 90, 90), "step": (255, 230, 160)}.get(kind, (255, 230, 160))
        self.effects.append(NoiseRipple(tile_center(tile), radius, color, reach))   # 알고리즘 보기용 기록
        word = NOISE_WORDS.get(kind)
        if word:                                           # 큰 소리는 의성어로
            self.effects.append(SoundWord(tile_center(tile), word, color, 2 if radius < 8 else 3))
        elif kind == "step":                               # 발소리는 발밑에 작은 소리선
            self.effects.append(SoundMark(self.player.feet, 2))
        self.last_noise = (tile, radius)

    def radio(self, caller, everyone=False):
        """무전 → 동료가 달려온다. 돌려주는 값: 달려오는 동료 수.
        everyone=True(정면 공격으로 부른 지원 요청): 무전기니까 스테이지의 모든 동료가 받는다.
        False(수다쟁이가 보자마자 퍼뜨리는 소문): radio_range 안의 동료만."""
        self.say(caller, "지원 요청!")
        n = 0
        for g in self.guards:
            if g is caller or g.ko:
                continue
            if everyone or g.pos.distance_to(caller.pos) <= caller.radio_range * T:
                n += g.radio_call(self.player.tile, self)
        self.effects.append(Ring(caller.pos, 3.0, (255, 90, 80), 0.6, 4))     # 무전 퍼지는 고리
        return n

    def on_spotted(self, guard):
        self.stats["spotted"] = True
        if self.time - getattr(self, "_last_sting", -99) > 4.0 and not guard.dummy:   # 너무 자주는 피곤하니 4초에 한 번
            self._last_sting = self.time
            self.hitstop = max(self.hitstop, 0.12)
            self.shake = max(self.shake, 0.3)
            self.sting = [guard, 0.0]           # PlayScene이 레터박스·집중선·큰 '!'를 0.7초 그린다

    def on_guard_down(self, guard):
        self.stats["takedowns"] += 1
        self.audio.play("takedown")
        self.effects.append(Stars(guard, 1.2))
        self.effects.append(Puff(guard.pos + pygame.Vector2(0, 10), (170, 160, 150), 12, 70, 0.6))
        self.effects.append(Ring(guard.pos, 1.4, (255, 255, 255), 0.3, 4))
        self.hitstop = max(self.hitstop, 0.09)
        self.shake = max(self.shake, 0.25)
        self.float_text(guard.pos + pygame.Vector2(0, -60), "처치!", S.UI_GREEN)

    def on_dummy_spotted(self, guard):
        if self._dummy_toast <= 0:
            self.toast("들켰다! 진짜 간수였다면 쫓아왔을 거야", S.UI_GOLD, 2.2)
            self.audio.play("alert", 0.6)
            self._dummy_toast = 3.0

    def caught_by(self, guard):
        if self.status == "playing":
            self.fail("간수에게 검거됐다!")

    def fail(self, reason):
        if self.status != "playing" or self.god:          # 개발자 모드 무적: 안 잡힘
            return
        self.status = "failed"
        self.fail_reason = reason
        self.audio.play("wasted")

    def damage_player(self, amount, knock=None, power=40):
        if self.god:
            return False
        if self.player.take_damage(amount, knock, self.tilemap, power):
            self.stats["hits_taken"] += 1
            self.audio.play("hurt")
            self.shake = 0.25
            self.hitstop = max(self.hitstop, 0.05)
            self.effects.append(Puff(self.player.pos, (255, 90, 90), 6, 60, 0.35))
            if self.taxi is not None:
                self._surcharge(self.taxi)
            return True
        return False

    def _surcharge(self, taxi):
        """할증 미터기 (2페이즈부터): 흑곰이 맞으면 '요금'이 붙어 택시 체력이 1칸 찬다 (페이즈 시작 체력까지만).
        실수가 두 번 아프다 — 내 발바닥도 깎이고, 쌓아 둔 딜도 한 칸 돌아간다."""
        if not taxi.surcharge():                              # 1페이즈·이미 가득·쓰러짐이면 아무 일 없음
            return
        self.effects.append(SpinFly(coin_image(), pygame.Vector2(self.player.pos), taxi.pos + pygame.Vector2(0, -40),
                                    0.45, 70, 720))           # 동전이 흑곰 → 택시 미터기로 날아간다
        self.float_text(taxi.pos + pygame.Vector2(0, -96), f"할증 +{taxi.surcharge_last}! 택시 HP {taxi.hp}", (255, 120, 90))
        self.audio.play("pickup", 0.5)
        self.surcharges += 1
        if not getattr(self, "_surcharge_told", False):      # 처음 한 번만 규칙 설명
            self._surcharge_told = True
            self.toast("할증! 맞을 때마다 택시 체력이 1칸 찬다 — 욕심내지 말고 확실하게", (255, 120, 90), 2.6)

    def player_hit_by_taxi(self, taxi):
        dmg = taxi.cfg["dmg"] if taxi.state == "charge" else taxi.small_dmg     # 2페이즈부터 돌진·몸통 모두 2칸
        if taxi.chicken and taxi.state == "charge":
            dmg = CHICKEN_DMG if getattr(taxi, "chickens", 0) > 1 else CHICKEN_FIRST_DMG   # 정면 승부: 첫 번째 2칸, 그 뒤 3칸
        if self.damage_player(dmg, self.player.feet - taxi.pos, power=70 if taxi.state == "charge" else 40):
            self.float_text(self.player.pos, f"-{dmg}", S.UI_RED)

    def on_taxi_crash(self, taxi):
        """택시 기절 (방벽·벽·엔진 과열) → 공격 기회."""
        self.audio.play("crash")
        self.shake = 0.4
        self.effects.append(Puff(taxi.pos, (200, 200, 210), 16, 90, 0.8))
        self.effects.append(Ring(taxi.pos, 2.2, (255, 240, 200), 0.35, 8))
        self.effects.append(Stars(taxi, taxi.timer))
        self.hitstop = max(self.hitstop, 0.07)
        if taxi.stun_kind == "overheat":
            self.effects.append(Puff(taxi.pos + pygame.Vector2(0, -40), (235, 235, 235), 20, 70, 1.4))
            self.say(taxi, "엔진이… 과열…")
            self.toast("엔진 과열! 지금이야! (세 대까지 — 지붕 위 점 개수)", S.UI_GOLD, 1.8)
        elif taxi.stun_kind == "barrier" and taxi.phase >= 2:
            self.say(taxi, "엄...")
            self.toast(f"방벽에 박았다! {taxi.hit_limit()}대까지!", S.UI_GOLD, 1.6)
        else:
            self.say(taxi, "엄...")
            self.toast("지금이야! 다가가서 Space!", S.UI_GOLD, 1.6)

    def on_taxi_bump(self, taxi):
        """2페이즈부터: 벽에 박아도 드리프트로 바로 다시 겨눈다."""
        self.audio.play("crash", 0.5)
        self.shake = max(self.shake, 0.2)
        self.effects.append(Puff(taxi.pos + pygame.Vector2(0, 20), (180, 180, 190), 10, 70, 0.5))
        name = {"drift": "드리프트!", "rev_wind": "후진!", "honk": "경적!"}.get(taxi.state, "콤보!")
        self.float_text(taxi.pos + pygame.Vector2(0, -70), f"{name} {taxi.combo}/{taxi.combo_total}", (255, 160, 80))

    def _taxi_hp_text(self, msg):
        """택시 HP 숫자는 하나만 (이전 숫자를 지우고 새로) — 13, 12가 겹쳐 찍히지 않게."""
        self.effects = [e for e in self.effects if not (isinstance(e, FloatText) and "택시 HP" in getattr(e, "msg", ""))]
        self.float_text(self.taxi.pos, msg, S.UI_GOLD)

    def _skill_read(self, taxi):
        """능력 간파: 2페이즈부터 SKILL_WINDOW초 안에 같은 수를 세 번째로 쓰면 안 통한다."""
        self.say(taxi, "또요? 안 속아요~")
        self.toast(f"간파당했다! 능력을 아껴 쓰자 ({SKILL_WINDOW:g}초 안에 세 번째)", S.UI_RED, 1.8)
        self.audio.play("wrong", 0.6)

    def on_barrier_crack(self, taxi, tiles):
        """방벽에 금이 감 (한 번 더 박으면 무너진다)."""
        c = pygame.Vector2(sum((x + 0.5) * T for x, _ in tiles) / len(tiles), sum((y + 0.5) * T for _, y in tiles) / len(tiles))
        self.effects.append(Puff(c, (190, 190, 200), 10, 60, 0.6))
        if not getattr(self, "_crack_told", False):
            self._crack_told = True
            self.toast("방벽에 금이 갔다! 한 번 더 박으면 무너진다", S.UI_GOLD, 2.0)

    def on_barrier_break(self, taxi, tiles):
        """방벽이 와르르 — 유인할 자리가 하나 줄어든다."""
        self.audio.play("crash", 0.8)
        self.shake = max(self.shake, 0.5)
        for x, y in tiles:
            c = pygame.Vector2((x + 0.5) * T, (y + 0.5) * T)
            self.effects.append(Puff(c, (170, 170, 180), 14, 90, 0.9))
        self.effects.append(Confetti(pygame.Vector2((tiles[0][0] + 0.5) * T, (tiles[0][1] + 0.5) * T), 12, 0.6))
        self.toast("방벽이 무너졌다!", S.UI_RED, 1.6)
        self._vis_tile = None                       # 시야 다시 계산 (방벽이 시야를 가리던 자리)

    def on_barrier_rebuilt(self, taxi, tiles):
        """3페이즈: 무너졌던 방벽이 다시 선다."""
        for x, y in tiles:
            self.effects.append(Puff(pygame.Vector2((x + 0.5) * T, (y + 0.5) * T), (200, 200, 210), 8, 50, 0.5))
        if not getattr(self, "_rebuild_told", False):
            self._rebuild_told = True
            self.toast("방벽 재설치! 아껴 쓰자 — 두 번 박으면 무너진다", S.UI_GOLD, 2.2)
        self._vis_tile = None

    def on_taxi_phase(self, taxi):
        """체력이 3분의 1씩 깎일 때: 다음 페이즈 (컷인 연출 + 안내)."""
        self.cutin = ["phase", 0.0, taxi.phase]
        self.shake = 0.5
        self.hitstop = max(self.hitstop, 0.15)
        self.audio.play("alert")
        tips = {2: "2페이즈 '할증'! 콤보 순서가 택시 밑에 뜬다 — 맞으면 2칸 + 택시 체력이 1칸 찬다",
                3: "3페이즈 '총알택시'! 불 타이어 + 정면 승부 — 금테 길은 Space로 막을 수 있다"}
        self.toast(tips[taxi.phase], S.UI_RED, 3.2)

    def on_taxi_last_stand(self, taxi):
        """막차: 마지막 3칸 — 모든 패턴이 빨라진다."""
        self.shake = 0.6
        self.hitstop = max(self.hitstop, 0.18)
        self.audio.play("alarm", 0.8)
        self.effects.append(Ring(taxi.pos, 3.4, (255, 60, 60), 0.6, 10))
        self.cutin = ["last", 0.0, None]      # 안내 글은 컷인 띠 한 줄로 (큰 글자는 한 번에 하나)

    def taxi_door_hit(self, taxi):
        """문짝 치기: 차 옆구리 위·아래에 서 있으면 맞고 바깥으로 튕겨 나간다."""
        self.audio.play("punch", 0.8)
        self.shake = max(self.shake, 0.25)
        for r in taxi.door_rects():
            self.effects.append(Puff(pygame.Vector2(r.center), (230, 220, 200), 6, 60, 0.4))
            if r.colliderect(self.player.hitbox) and not self.player.hidden:
                knock = pygame.Vector2(0, -1 if r.bottom <= taxi.rect.top + 1 else 1)
                if self.damage_player(taxi.small_dmg, knock, power=100):
                    self.float_text(self.player.pos, f"-{taxi.small_dmg} 문짝!", S.UI_RED)

    def taxi_bag_land(self, taxi, bag):
        """여행 가방 착지: 원 안에 있으면 맞는다. 가방이 터지며 옷가지가 흩날린다."""
        self.audio.play("crash", 0.45)
        self.shake = max(self.shake, 0.12)
        self.effects.append(Puff(bag.target, (210, 200, 190), 10, 80, 0.5))
        self.effects.append(Ring(bag.target, bag.radius / T, bag.color, 0.3, 5))
        self.effects.append(Confetti(bag.target, 10, 0.7))
        feet = self.player.feet
        if feet.distance_to(bag.target) <= bag.radius + 10 and not self.player.hidden and not self.in_vent():
            if self._try_catch(taxi, bag):
                return
            if self.damage_player(taxi.small_dmg, feet - bag.target, power=70):
                self.float_text(self.player.pos, f"-{taxi.small_dmg} 캐리어!", S.UI_RED)
                return
        taxi.drop_bag(bag.target, bag.color, self.tilemap)       # 피했으면: 바닥에 남아 주울 수 있다
        if not self._bag_told:
            self._bag_told = True
            self.toast("캐리어를 주워라(지나가기)! 예고 중인 택시에 Space로 던지면 카운터", S.UI_GOLD, 3.0)

    # ── 캐리어 반격 · 가방 받기 · 정면 승부 ──
    def space_action(self):
        """지금 Space가 무슨 뜻인지 (attack()과 같은 우선순위로): (낱말, 지금 누르면 딱 맞는가) 또는 None.
        화면의 Space 단추 안내가 쓴다 — 때리기/던지기/카운터/막기/받기를 글자 하나로 구별."""
        taxi = self.taxi
        if taxi is None or self.status != "playing" or taxi.state in ("defeated", "intro"):
            return None
        feet = self.player.feet
        near = taxi.pos.distance_to(feet) <= BAG_THROW_RANGE * T
        if taxi.chicken and taxi.state in ("windup", "charge"):
            if taxi.state == "windup" and self.bag_stack and near:
                return ("카운터", True) if taxi.counter_ready(feet) else ("던지기", False)
            if taxi.charge_path(self.tilemap).colliderect(self.player.hitbox):
                return ("막기", taxi.parry_window(self))
        bag = self.catch_target()
        if bag is not None:
            return ("받기", bag.delay + bag.flight - bag.t <= CATCH_WINDOW)
        if taxi.vulnerable and taxi.pos.distance_to(feet) < 1.9 * T:
            return ("때리기", True)
        if self.bag_stack and near:
            if taxi.counter_ready(feet):
                return ("카운터", True)
            if taxi.vulnerable:
                return ("던지기", True)
        return None

    def catch_target(self, lead=0.55):
        """받을 수 있는 가방: 2페이즈부터, 흑곰 발이 바닥 원 안이고 lead초 안에 떨어지는 가방 (가장 먼저 떨어질 것)."""
        taxi = self.taxi
        if taxi is None or taxi.phase < CATCH_FROM or self.status != "playing":
            return None
        feet = self.player.feet
        best = None
        for bag in taxi.bags:
            left = bag.delay + bag.flight - bag.t                     # 착지까지 남은 시간
            if not bag.landed and 0 <= left <= lead and feet.distance_to(bag.target) <= bag.radius + 10:
                if best is None or left < best[0]:
                    best = (left, bag)
        return None if best is None else best[1]

    def _try_catch(self, taxi, bag):
        """가방 착지 순간: 착지 CATCH_WINDOW초 안에 Space를 눌렀으면 받아 낸다 (안 맞고 스택에 push, 가득 차면 발밑에)."""
        if self.time - self.catch_press > CATCH_WINDOW or taxi.phase < CATCH_FROM:
            return False
        self.slowmo = 0.0            # 보스 피니시 슬로우 모션 남은 시간 (PlayScene이 실제 시간으로 줄인다)
        self.catch_press = -99.0
        self.catches += 1
        self.audio.play("pickup")
        self.hitstop = max(self.hitstop, 0.08)
        self.effects.append(Ring(bag.target, 1.2, (255, 214, 70), 0.3, 6))
        self.effects.append(Sparkle(self.player.pos, (255, 240, 160), 10, 40, 0.5))
        if len(self.bag_stack) < BAG_CARRY_MAX:
            self.bag_stack.append(bag.color)
            self.float_text(self.player.pos + pygame.Vector2(0, -40), f"받았다! 캐리어 {len(self.bag_stack)}", S.UI_GOLD)
        else:
            taxi.drop_bag(self.player.feet, bag.color, self.tilemap)
            self.float_text(self.player.pos + pygame.Vector2(0, -40), "받았다!", S.UI_GOLD)
        self.say(taxi, "어? 받으셨어요?")
        return True

    def pick_bag(self, bag):
        """바닥 캐리어를 줍는다: 스택에 push."""
        self.bag_stack.append(bag.color)
        self.audio.play("pickup", 0.6)
        self.effects.append(Sparkle(bag.pos, (255, 214, 70), 6, 30, 0.35))
        self.float_text(self.player.pos + pygame.Vector2(0, -40), f"캐리어 {len(self.bag_stack)}", S.UI_GOLD)

    def throw_bag(self):
        """들고 있는 캐리어를 택시에 던진다 (스택 pop). 너무 멀면 안 던지고 False."""
        taxi = self.taxi
        if not self.bag_stack or taxi is None or taxi.state in ("defeated", "intro"):
            return False
        if taxi.pos.distance_to(self.player.feet) > BAG_THROW_RANGE * T:
            self.float_text(self.player.pos + pygame.Vector2(0, -40), "너무 멀다!", S.UI_DIM)
            return False
        color = self.bag_stack.pop()                       # 스택: 마지막에 주운 가방부터
        taxi.thrown.append(ThrownBag(self.player.feet, color))
        self.player.busy = max(self.player.busy, BAG_THROW_BUSY)   # 던지는 동작: 아주 잠깐 못 움직인다 (공짜가 아님)
        self.audio.play("dash", 0.5)
        d = taxi.pos - self.player.feet
        if d.length_squared() > 0:
            self.player.facing = d.normalize()
        return True

    def thrown_bag_arrive(self, taxi, bag):
        """던진 캐리어 도착: 예고 중이면 카운터 기절, 기절 중이면 한 대, 달리는 중이면 튕겨서 바닥에 떨어진다."""
        out = taxi.bag_arrive(self, bag)
        self.effects.append(Puff(taxi.pos, (230, 220, 200), 8, 60, 0.4))
        if out == "counter":
            self.audio.play("crash")
            self.shake = max(self.shake, 0.45)
            self.hitstop = max(self.hitstop, 0.14)
            self.effects.append(Ring(taxi.pos, 2.0, (255, 214, 70), 0.4, 10))
            self.effects.append(Stars(taxi, taxi.timer))
            self.effects.append(Confetti(taxi.pos, 14, 0.7))
            self.say(taxi, "악! 제 캐리어!")
            taxi.line_timer = max(taxi.line_timer, 2.0)      # 반응 대사가 잡담에 덮이지 않게
            self.cutin = ["counter", 0.0, "카운터!"]
        elif out == "hit":
            self.audio.play("punch")
            self.effects.append(Ring(taxi.pos, 1.0, (255, 255, 255), 0.2, 5))
            if taxi.hit(self):
                self._taxi_defeated()
            elif taxi.state not in ("shift", "lastcall"):
                self._taxi_hp_text(f"캐리어 명중! 택시 HP {taxi.hp}")
        elif out == "caught":                       # 경계 중: 받아서 흑곰 발밑으로 되던진다 (바닥 원 예고)
            self.audio.play("door", 0.6)
            self.say(taxi, "또요? 감사히 돌려드릴게요~")
            flight = taxi.cfg["bag_flight"]
            taxi.bags.append(Luggage(taxi.trunk_pos(), pygame.Vector2(self.player.feet), 0.1, flight))
        else:
            self.audio.play("punch", 0.4)
            self.float_text(taxi.pos + pygame.Vector2(0, -60), "멀어서 힘이 없다!" if out == "far" else "팅!", S.UI_DIM)
            if out == "far" and not getattr(self, "_far_told", False):
                self._far_told = True
                self.toast(f"카운터는 가까이서! ({COUNTER_RANGE:g}칸 안에서 던져야 들어간다)", S.UI_GOLD, 2.4)
            back = pygame.Vector2(bag.start) - taxi.pos
            spot = taxi.pos + (back.normalize() * 1.6 * T if back.length_squared() else pygame.Vector2(0, T))
            for p in (spot, taxi.pos.lerp(bag.start, 0.5), bag.start):   # 튕긴 가방은 다시 주울 수 있다 (벽이면 흑곰 쪽으로)
                if taxi.drop_bag(p, bag.color, self.tilemap):
                    break

    def on_taxi_chicken(self, taxi):
        """정면 승부 예고 (3페이즈 새 규칙)."""
        self.shake = max(self.shake, 0.2)
        self.cutin = ["chicken", 0.0, "정면 승부!"]
        if not getattr(self, "_chicken_told", False):
            self._chicken_told = True
            if self.bag_stack:      # 가방을 들고 있으면 Space = 던지기(카운터)가 먼저 — 발밑 안내와 같은 말로
                self.toast("정면 승부! 들고 있는 가방을 지금 던지거나(카운터), 비켜라", S.UI_GOLD, 3.0)
            else:
                self.toast("정면 승부! 비키거나 — 흰 원이 금색 원 안에 들 때 Space로 막아라", S.UI_GOLD, 3.0)

    def _parry(self, taxi):
        """정면 승부 패리 성공: 흑곰이 맨손으로 택시를 막아 뒤집는다 (첫 한 대는 바로 들어간다)."""
        self.audio.play("crash")
        self.audio.play("punch")
        self.shake = 0.6
        self.hitstop = max(self.hitstop, 0.22)
        self.effects.append(Ring(taxi.pos, 2.6, (255, 214, 70), 0.5, 12))
        self.effects.append(Ring(self.player.feet, 1.2, (255, 255, 255), 0.3, 6))
        self.effects.append(Stars(taxi, taxi.timer))
        self.effects.append(Confetti(taxi.pos, 30, 0.8))
        self.say(taxi, "어어어?!")
        taxi.line_timer = max(taxi.line_timer, 2.0)
        self.cutin = ["parry", 0.0, "정면 승부 승리!"]
        if taxi.hit(self):
            self._taxi_defeated()
        elif taxi.state not in ("shift", "lastcall"):
            self._taxi_hp_text(f"택시 HP {taxi.hp}")

    def taxi_fire_hit(self, taxi, fire):
        """불 타이어 자국을 밟음."""
        if self.damage_player(1, self.player.feet - fire.pos, power=60):
            self.float_text(self.player.pos, "-1 앗 뜨거!", S.UI_RED)

    def taxi_honk(self, taxi, radius, dmg, big=False):
        """경적 충격파: 반지름 안에 있으면 맞고 멀리 밀려난다."""
        self.audio.play("honk")
        self.shake = max(self.shake, 0.45 if big else 0.25)
        self.effects.append(Ring(taxi.pos, radius, (255, 120, 60) if big else (255, 190, 80), 0.4, 10))
        self.effects.append(Ring(taxi.pos, radius * 0.6, (255, 240, 200), 0.3, 6))
        feet = self.player.feet
        if feet.distance_to(taxi.pos) <= radius * T and not self.player.hidden and not self.in_vent():
            if self.damage_player(dmg, feet - taxi.pos, power=120):
                self.float_text(self.player.pos, f"-{dmg}", S.UI_RED)

    def taxi_lane_hit(self, taxi, lane):
        knock = pygame.Vector2(0, 1) if lane.axis == "row" else pygame.Vector2(1, 0)
        if (self.player.feet - pygame.Vector2(lane.rect().center)).dot(knock) < 0:
            knock = -knock
        dmg = 2 if taxi.phase >= 2 else 1                     # 할증부터 콜택시도 2칸
        if self.damage_player(dmg, knock, power=80):
            self.float_text(self.player.pos, f"-{dmg} 콜택시!", S.UI_RED)

    # ── 상호작용 (E) ──
    def interact_target(self):
        """E로 쓸 수 있는 가장 가까운 물체 (물체, 안내 문구)."""
        if self.watching or self.status != "playing":
            return None
        if self.hiding is not None:
            return (self.hiding, "나오기")
        feet = self.player.feet
        reach = S.INTERACT_RANGE * T
        best, best_d = None, reach
        for k in self.keys:
            if not k.taken and k.pos.distance_to(feet) < best_d:
                best, best_d = (k, "열쇠 줍기"), k.pos.distance_to(feet)
        for tv in self.tvs:
            if not tv.used and tv.pos.distance_to(feet) < best_d:
                best, best_d = (tv, "TV 시청"), tv.pos.distance_to(feet)
        for d in self.doors:
            if not d.opened and d.distance_to(feet) < reach * 1.1:
                label = "문 열기" if self.keys_held > 0 else "잠겨 있다 (열쇠 필요)"
                if best is None or d.distance_to(feet) < best_d:
                    best, best_d = (d, label), d.distance_to(feet)
        for c in self.cards:
            if not c.taken and c.pos.distance_to(feet) < best_d:
                best, best_d = (c, "짤 카드 줍기"), c.pos.distance_to(feet)
        for h in self.hides:
            if h.pos.distance_to(feet) < min(best_d, reach * 0.8):
                best, best_d = (h, "숨기"), h.pos.distance_to(feet)
        return best

    def interact(self):
        if self.player.stunned:          # 기절 중엔 아무것도 못 한다
            return
        if self.hiding is not None:      # 숨어 있으면 E = 나오기
            self._leave_hide()
            return
        target = self.interact_target()
        if target is None:
            return
        obj = target[0]
        if isinstance(obj, HideSpot):
            self._enter_hide(obj)
        elif isinstance(obj, MemeCard):
            obj.taken = True
            cards = self.save.setdefault("cards", [])
            new = obj.card_id not in cards
            if new:
                cards.append(obj.card_id)
            self.stats["cards"].append(obj.card_id)
            self.audio.play("pickup")
            self.effects.append(Sparkle(obj.pos, (255, 214, 92), 10, 50, 0.6))
            name = CARD_NAMES[obj.card_id][0]
            self.toast(f"밈 짤 카드: '{name}'" + (" (새 카드!)" if new else " (이미 있음)"), S.UI_GOLD, 2.6)
        elif isinstance(obj, KeyItem):
            obj.taken = True
            self.keys_held += 1
            self.audio.play("pickup")
            self.float_text(obj.pos, "열쇠 +1", S.UI_GOLD)
            self.effects.append(Sparkle(obj.pos, (255, 230, 120), 8, 40))
            hud_x = 18 + 30 * (self.keys_held - 1) + self.assets.key_icon.get_width() // 2
            self.effects.append(FlyToHud(self.assets.key, obj.pos, (hud_x, 88 + self.assets.key_icon.get_height() // 2)))
        elif isinstance(obj, DoorGroup):
            if self.keys_held <= 0:
                self.audio.play("wrong")
                self.toast("열쇠가 필요하다", S.UI_RED, 1.4)
                return
            self.keys_held -= 1
            obj.opened = True
            for x, y in obj.tiles:
                self.tilemap.set_tile(x, y, OPENED)
            self.effects.append(DoorOpen(self.assets.door_locked, obj.tiles))
            self.shake = max(self.shake, 0.15)
            self._vis_tile = None
            self.audio.play("door")
            self.emit_noise(obj.tiles[0], S.NOISE_DOOR, "door")
        elif isinstance(obj, TV):
            outcome = self._tv_outcome(obj)        # 무엇이 나올지 먼저 정해야 방송 장면이 그걸 보여 준다
            self.watching = [obj, S.TV_WATCH_TIME, outcome]
            obj.watching = True
            obj.channel_color = (CHANNELS.get(outcome[1], RERUN) if outcome[0] == "skill" else RERUN)[2]
            self.player.busy = S.TV_WATCH_TIME
            self.audio.play("tv")

    # ── 숨는 곳 ──
    def _enter_hide(self, spot):
        p = self.player
        self.hiding = spot
        spot.occupied, spot.t_in = True, 0.0
        self._hide_from = pygame.Vector2(p.hitbox.center)
        p.hitbox.center = (round(spot.pos.x), round(spot.pos.y))
        p._origin = pygame.Vector2(p.hitbox.topleft)
        p.busy = 1e9                      # 숨어 있는 동안은 못 움직임 (E로 나옴)
        p.hidden = True
        self._vis_tile = None
        self.audio.play("door", 0.5)
        self.effects.append(Puff(spot.pos + pygame.Vector2(0, 10), (200, 200, 210), 6, 40, 0.4))

    def _leave_hide(self):
        p = self.player
        spot = self.hiding
        self.hiding = None
        spot.occupied = False
        p.busy = 0.0
        p.hidden = False
        if self._hide_from is not None:
            p.hitbox.center = (round(self._hide_from.x), round(self._hide_from.y))
            p._origin = pygame.Vector2(p.hitbox.topleft)
        self._vis_tile = None
        self.audio.play("door", 0.5)

    # ── CCTV ──
    def on_cctv_alarm(self, cam):
        """CCTV에 찍힘 → 경보, 주변 간수 모두 흑곰 자리로 출동."""
        self.stats["spotted"] = True
        self.stats["cctv_alarms"] += 1
        self.audio.play("alarm")
        self.toast("삐빅! CCTV에 찍혔다 — 간수들이 몰려온다!", S.UI_RED, 2.4)
        self.float_text(cam.pos + pygame.Vector2(0, -30), "찰칵!", S.UI_RED)
        self.effects.append(Ring(cam.pos, 2.0, (255, 60, 60), 0.5, 6))
        for g in self.guards:
            if not g.ko and g.pos.distance_to(cam.pos) <= S.CCTV_ALERT_RANGE * T:
                g.radio_call(self.player.tile, self)

    def _tv_outcome(self, tv):
        """TV를 켜는 순간 결과를 정한다: ("skill", 능력) / ("rerun", None) / ("zap", None) / ("seal", 능력)."""
        if tv.fake:
            equipped_ok = [s for s in self.equipped if s and s not in self.sealed]
            if random.random() < S.FAKE_TV_DAMAGE_CHANCE or not equipped_ok:
                return ("zap", None)
            return ("seal", random.choice(equipped_ok))
        sid = tv.skill or self._random_new_skill()   # 피그마: 랜덤이라 뭐가 나올지 기대하는 맛
        if sid and sid not in self.save.get("skills", []):
            return ("skill", sid)
        return ("rerun", None)

    def _finish_tv(self, tv, outcome=None):
        tv.used = True
        tv.watching = False
        self.stats["tv_watched"] += 1
        self.effects.append(TVOff(tv.pos))
        kind, sid = outcome or self._tv_outcome(tv)
        if kind == "zap":
            self.effects.append(Zap(tv.pos + pygame.Vector2(0, -8), 0.5, 46))
            self.damage_player(1)
            self.effects.append(Zap(self.player.pos, 0.6, 40))
            self.toast("치지직! 가짜 TV에 감전됐다!", S.UI_RED)
            self.float_text(tv.pos, "감전!", S.UI_RED)
            return
        if kind == "seal":
            self.effects.append(Zap(tv.pos + pygame.Vector2(0, -8), 0.5, 46))
            self.sealed.add(sid)
            self.toast(f"가짜 TV! '{SK.SKILLS[sid].name}' 봉인 (이번 스테이지)", S.UI_RED)
            self.audio.play("wrong")
            return
        if kind == "skill" and self.grant_skill(sid):
            return
        if self.player.heal(1):
            self.toast("이미 본 방송이다… HP +1", S.UI_GREEN)
        else:
            self.toast("이미 본 방송이다…", S.UI_DIM)

    def _random_new_skill(self):
        owned = self.save.get("skills", [])
        left = [s for s in SK.SKILL_ORDER if s not in owned]
        return random.choice(left) if left else None

    def grant_skill(self, sid):
        """새 밈 능력을 얻으면 True. 빈 칸이 있으면 바로 장착."""
        owned = self.save.setdefault("skills", [])
        if sid in owned:
            return False
        owned.append(sid)
        self.stats["skills_gained"].append(sid)
        slot = None
        if None in self.equipped:
            slot = self.equipped.index(None)
            self.equipped[slot] = sid
        sk = SK.SKILLS[sid]
        where = f" → {slot + 1}번 키" if slot is not None else " (스테이지 선택에서 장착)"
        self.toast(f"밈 능력 획득: {sk.name}!{where}", S.UI_GOLD, 3.2)
        self.audio.play("skill")
        self.effects.append(Puff(self.player.pos, (255, 220, 120), 14, 80, 0.6))
        self.effects.append(Ring(self.player.feet, 1.6, (255, 214, 92), 0.5, 6))
        self.effects.append(Sparkle(self.player.pos, (255, 240, 160), 10, 56, 0.8))
        return True

    # ── 공격 (Space) ──
    def attack(self):
        if self.attack_cd > 0 or self.status != "playing" or self.player.busy > 0 or self.player.stunned:
            return
        self.attack_cd = S.ATTACK_COOLDOWN
        feet = self.player.feet
        if self.taxi and self.taxi.chicken:                 # 정면 승부 중 Space = 패리 시도
            if self.taxi.state == "windup" and self.bag_stack and self.throw_bag():
                return                                      # 단, 예고 중에 캐리어를 들고 있으면 던지기가 먼저 (예고 중 = 카운터 규칙)
            out = self.taxi.try_parry(self)
            if out == "parry":
                self._parry(self.taxi)
                return
            if out == "whiff":
                self.float_text(self.player.pos + pygame.Vector2(0, -40), "헛손질!", S.UI_RED)
                self.audio.play("step_noise")
                return
        if self.taxi and self.catch_target() is not None:      # 떨어지는 가방 원 안: Space = 받기 (2페이즈 새 몸동작)
            self.catch_press = self.time
            self.player.busy = max(self.player.busy, 0.1)
            return
        if self.taxi and self.taxi.vulnerable and self.taxi.pos.distance_to(feet) < 1.9 * T:
            self.audio.play("punch")
            self.shake = 0.2
            self.hitstop = max(self.hitstop, 0.06)
            self.effects.append(Ring(self.taxi.pos, 1.0, (255, 255, 255), 0.2, 5))
            if self.taxi.hit(self):
                self._taxi_defeated()
            else:
                if self.taxi.state not in ("shift", "lastcall"):          # 페이즈가 바뀌는 순간엔 큰 배너만 (글자 겹침 방지)
                    self._taxi_hp_text(f"택시 HP {self.taxi.hp}")
            return
        if self.taxi and self.bag_stack and self.throw_bag():   # 캐리어를 들고 있으면: 택시에 던진다
            return
        targets = [g for g in self.guards if not g.ko and g.pos.distance_to(feet) < S.ATTACK_RANGE * T]
        if not targets:
            self.audio.play("step_noise")
            return
        g = min(targets, key=lambda g: g.pos.distance_to(feet))
        behind = g.is_back_to(feet)          # 기절은 등 뒤 공격만 (정면은 움찔하고 바로 쫓아온다)
        if behind and g.radio:
            # 피그마: 등 뒤를 잡으면 무전기를 뺏어 부순다 → 이 간수는 동료를 못 부름
            g.radio = False
            self.stats["radios"] += 1
            self.audio.play("radio_break")
            head = g.pos + pygame.Vector2(0, -60)
            side = 1 if feet.x <= g.pos.x else -1      # 플레이어 반대쪽으로 튕겨 나감
            self.effects.append(SpinFly(radio_image(), head, head + pygame.Vector2(70 * side, 70), 0.55, 50, 1080))
            self.effects.append(Sparkle(head, (180, 230, 255), 6, 30, 0.4))
            self.hitstop = max(self.hitstop, 0.05)
            self.float_text(g.pos + pygame.Vector2(0, -60), "무전기 탈취!", S.UI_GREEN)
            self.effects.append(Stars(g, S.GUARD_STUN_TIME))
            if not g.dummy:
                g.event(F.HIT_FRONT, self)   # 놀라서 잠깐 멈췄다가 쫓아온다
                self.toast("무전기를 부쉈다! 이제 밈 능력으로 처치하거나 도망쳐", S.UI_GREEN, 2.4)
            self.emit_noise(g.tile, S.NOISE_TAKEDOWN, "takedown")
            return
        helpless = g.fsm.disabled or g.state == F.CONFUSED
        self.audio.play("punch")
        self.shake = 0.12
        self.hitstop = max(self.hitstop, 0.04)
        self.effects.append(Ring(g.pos + pygame.Vector2(0, -30), 0.6, (255, 255, 255), 0.18, 4))
        if g.damage(S.PUNCH_DAMAGE_HELPLESS if helpless else S.PUNCH_DAMAGE, self):
            return
        self.float_text(g.pos + pygame.Vector2(0, -60), f"-{S.PUNCH_DAMAGE_HELPLESS if helpless else S.PUNCH_DAMAGE}", S.UI_RED)
        if g.dummy:
            return
        if not helpless:
            if behind:
                g.event(F.HIT_FRONT, self)
                self.effects.append(Stars(g, S.GUARD_STUN_TIME))
            else:
                g.flinch = S.GUARD_FLINCH_TIME
                self.float_text(g.pos + pygame.Vector2(0, -88), "안 통한다!", S.UI_GOLD)
                if not g.radio:
                    self.toast("정면 주먹으론 기절시키지 못한다 — 등 뒤를 노려라!", S.UI_GOLD, 2.0)
        if not behind and g.radio:
            # 정면 공격: 무전기로 동료 호출 (스테이지 전체)
            n = self.radio(g, everyone=True)
            self.emit_noise(g.tile, S.NOISE_PUNCH, "punch")
            if n:
                self.toast(f"정면 공격! 무전으로 지원 요청 — 동료 {n}명이 달려온다!", S.UI_RED, 2.4)
            else:
                self.toast("정면 공격! 무전을 쳤지만… 응답 없음 (받을 동료가 없다)", S.UI_GOLD, 2.0)

    def _taxi_defeated(self):
        self.audio.play("crash")
        self.shake = 0.6
        self.say(self.taxi, "아… 예…")
        self.effects.append(Puff(self.taxi.pos, (120, 120, 130), 24, 120, 1.2))
        self.effects.append(Ring(self.taxi.pos, 3.0, (255, 214, 92), 0.6, 10))
        self.effects.append(Confetti(self.taxi.pos, 50))
        self.hitstop = max(self.hitstop, 0.35)      # 피니시: 멈칫 → 슬로우 모션 → '운행 종료!'
        self.slowmo = FINISH_SLOWMO
        self.rescue_timer = 8.0
        self.taxi.lanes.clear()
        self.taxi.fires.clear()
        self.taxi.ground_bags.clear()
        self.taxi.thrown.clear()
        self.cutin = ["defeated", 0.0, "운행 종료!"]
        self.girl = Girl(self.assets.girl_frames, self.taxi)
        self.toast("택시기사를 막았다! 여자친구 구출!", S.UI_GOLD, 3.0)

    # ── 밈 능력 (1·2·3) ──
    def cast_skill(self, slot, aim_world):
        if self.status != "playing" or self.player.busy > 0 or self.player.stunned:
            return
        sid = self.equipped[slot] if slot < len(self.equipped) else None
        if sid is None:
            self.toast(f"{slot + 1}번 칸이 비어 있다", S.UI_DIM, 1.2)
            return
        if sid in self.sealed:
            self.audio.play("wrong")
            self.toast("봉인된 능력이다", S.UI_RED, 1.2)
            return
        if self.cooldowns.get(sid, 0) > 0:
            self.audio.play("wrong")
            return
        used = getattr(self, f"_skill_{sid}")(pygame.Vector2(aim_world))
        if used is False:
            return
        self.cooldowns[sid] = SK.SKILLS[sid].cooldown
        self.stats["skill_uses"] += 1
        self.float_text(self.player.pos + pygame.Vector2(0, -50), SK.SKILLS[sid].name + "!", S.UI_GOLD)

    def _skill_dash(self, aim):
        p = self.player
        d = p.move_dir if p.moving else p.facing
        p.start_forced(d, SK.DASH_TILES, SK.DASH_TIME, "dash")
        self.audio.play("dash")
        self.effects.append(Puff(p.feet, (220, 220, 230), 8, 50, 0.4))
        self.effects.append(Ring(p.feet, 0.8, (120, 180, 255), 0.25, 4))

    def _skill_invis(self, aim):
        self.player.invisible = SK.INVIS_TIME
        self.audio.play("skill")
        self.effects.append(Puff(self.player.pos, (120, 200, 255), 12, 70, 0.5))
        self.effects.append(Sparkle(self.player.pos, (170, 230, 255), 8, 44, 0.6))

    def _skill_freeze(self, aim):
        center = self.player.feet
        n = 0
        for g in self.guards:
            if not g.ko and g.pos.distance_to(center) <= SK.FREEZE_RADIUS * T:
                g.event(F.FREEZE, self)
                n += 1
        if self.taxi and self.taxi.pos.distance_to(center) <= SK.FREEZE_RADIUS * T * 1.25:
            if self.taxi.freeze():
                n += 1
            elif self.taxi.state not in ("defeated", "shift", "lastcall"):
                self._skill_read(self.taxi)
                n += 1
        for cam in self.cctvs:
            if cam.pos.distance_to(center) <= SK.FREEZE_RADIUS * T * 1.25:
                cam.frozen = S.FREEZE_TIME
                n += 1
        self.audio.play("freeze")
        self.effects.append(Ring(center, SK.FREEZE_RADIUS, (150, 220, 255), 0.5, 8))
        self.effects.append(Sparkle(center, (220, 245, 255), 12, SK.FREEZE_RADIUS * T * 0.8, 0.7))
        if n == 0:
            self.toast("얼릴 상대가 없다…", S.UI_DIM, 1.2)

    def _skill_confuse(self, aim):
        feet = self.player.feet
        cands = [g for g in self.guards if not g.ko and g.pos.distance_to(feet) <= SK.CONFUSE_RADIUS * T]
        cams = [c for c in self.cctvs if c.pos.distance_to(feet) <= SK.CONFUSE_RADIUS * T * 1.25]
        for c in cams:
            c.confused = S.CONFUSE_TIME
        if self.taxi and self.taxi.state != "defeated" and self.taxi.pos.distance_to(feet) <= SK.CONFUSE_RADIUS * T * 1.4:
            if self.taxi.confuse():
                self.say(self.taxi, "어… 어디로 가더라?")
            elif self.taxi.state not in ("shift", "lastcall"):
                self._skill_read(self.taxi)
        elif cands:
            g = min(cands, key=lambda g: g.pos.distance_to(feet))
            g.event(F.CONFUSE, self)
            self.say(g, "어쩔티비…?")
        elif cams:
            self.float_text(cams[0].pos + pygame.Vector2(0, -30), "어쩔카메라…?", (200, 140, 255))
        else:
            self.toast("가까이에 상대가 없다", S.UI_DIM, 1.2)
            return False
        self.audio.play("tv", 0.6)
        self.effects.append(Ring(feet, SK.CONFUSE_RADIUS, (200, 140, 255), 0.5, 6))

    def _skill_cat(self, aim):
        """냥냥펀치: 바라보는 쪽 앞의 간수들에게 큰 피해."""
        p = self.player
        d = p.facing if p.facing.length_squared() else pygame.Vector2(0, 1)
        self.effects.append(ClawMarks(p.feet, d))
        self.audio.play("cat")
        hit = False
        for g in self.guards:
            if g.ko:
                continue
            to = g.pos - p.feet
            if to.length() <= SK.CAT_RANGE * T and (to.length() < 20 or to.normalize().dot(d.normalize()) > 0.2):
                hit = True
                self.effects.append(Sparkle(g.pos + pygame.Vector2(0, -40), (255, 150, 180), 6, 34, 0.4))
                if not g.damage(SK.CAT_DAMAGE, self):
                    self.float_text(g.pos + pygame.Vector2(0, -60), f"냥! -{SK.CAT_DAMAGE}", S.UI_GOLD)
        if self.taxi and self.taxi.vulnerable and self.taxi.pos.distance_to(p.feet) < 2.0 * T:
            hit = True
            if self.taxi.hit(self):
                self._taxi_defeated()
            else:
                if self.taxi.state not in ("shift", "lastcall"):
                    self._taxi_hp_text(f"냥! 택시 HP {self.taxi.hp}")
        if hit:
            self.hitstop = max(self.hitstop, 0.07)
            self.shake = max(self.shake, 0.18)
        else:
            self.float_text(p.pos + pygame.Vector2(0, -40), "허공에 냥…", S.UI_DIM)

    def _skill_capture(self, aim):
        """포획 그물: 마우스 쪽으로 던진다. 떨어지면 net_landed에서 판정."""
        p = self.player
        start = p.tile
        goal = (int(aim.x // T), int(aim.y // T))
        landing = start
        for cell in bresenham(start[0], start[1], goal[0], goal[1])[1:]:
            if abs(cell[0] - start[0]) > SK.NET_MAX_TILES or abs(cell[1] - start[1]) > SK.NET_MAX_TILES:
                break
            if not self.passable(*cell):
                break
            landing = cell
        self.effects.append(NetThrow(p.pos, landing))
        self.audio.play("dash", 0.5)

    def net_landed(self, tile, pos):
        cands = [g for g in self.guards if not g.ko and g.pos.distance_to(pos) < 1.2 * T]
        if self.taxi and self.taxi.state != "defeated" and self.taxi.pos.distance_to(pos) < 1.8 * T:
            if not self.taxi.net():
                if self.taxi.state not in ("shift", "lastcall"):
                    self._skill_read(self.taxi)
                return
            self.audio.play("capture")
            self.effects.append(Ring(pos, 1.5, (230, 230, 240), 0.3, 5))
            if self.taxi.stun_kind == "net_big":
                self.toast("헛바퀴! 달리던 택시가 그물에 엉켰다 — 두 대!", S.UI_GOLD, 1.6)
            else:
                self.toast("잠깐 엉켰다! 한 대만! (돌진할 때 맞히면 더 오래)", S.UI_GOLD, 1.6)
            return
        if not cands:
            self.float_text(pos, "놓쳤다…", S.UI_DIM)
            return
        g = min(cands, key=lambda g: g.pos.distance_to(pos))
        if not g.net_immune and (not g.radio or g.hp <= g.max_hp // 2 or g.fsm.disabled):
            self.audio.play("capture")
            self.effects.append(Sparkle(pos, (255, 230, 120), 10, 50, 0.6))
            self.float_text(pos + pygame.Vector2(0, -40), "잡았다!", S.UI_GOLD)
            g.damage(g.hp, self)
        else:
            self.float_text(pos + pygame.Vector2(0, -40), f"그물을 찢었다! -{SK.NET_DAMAGE}", S.UI_RED)
            if not g.damage(SK.NET_DAMAGE, self) and not g.dummy:
                g.event(F.HIT_FRONT, self)

    def _skill_lights(self, aim):
        """불 좀 꺼줄래: 주변 간수가 잠깐 앞을 못 본다 (추격 중이면 놓친다)."""
        center = self.player.feet
        n = 0
        for g in self.guards:
            if not g.ko and g.pos.distance_to(center) <= SK.LIGHTS_RADIUS * T:
                g.blind = S.BLIND_TIME
                n += 1
        if self.taxi and self.taxi.pos.distance_to(center) <= SK.LIGHTS_RADIUS * T * 1.5:
            self.taxi.blind = S.BLIND_TIME
            n += 1
        for cam in self.cctvs:
            if cam.pos.distance_to(center) <= SK.LIGHTS_RADIUS * T:
                cam.blind = S.BLIND_TIME
                n += 1
        self.audio.play("lights")
        self.effects.append(DarkPulse(center, SK.LIGHTS_RADIUS))
        self.say(self.player, "불 좀 꺼줄래?")
        if n == 0:
            self.toast("주변에 간수가 없다", S.UI_DIM, 1.2)

    # ── 매 프레임 ──
    def update(self, dt, aim_world=None, move_override=None):
        for e in self.effects:
            e.update(dt, self)
        self.effects = [e for e in self.effects if e.alive]
        for t in self.toasts:
            t[2] -= dt
        self.toasts = [t for t in self.toasts if t[2] > 0]
        self.shake = max(0.0, self.shake - dt)
        if self.cutin is not None:                   # 보스 컷인 시간 (그리기는 PlayScene)
            self.cutin[1] += dt
            if self.cutin[1] > CUTIN_TIME.get(self.cutin[0], 1.0):
                self.cutin = None
        if self.sting is not None:
            self.sting[1] += dt
            if self.sting[1] > 0.7:
                self.sting = None
        if self.status != "playing":
            if self.status == "failed":          # 슬로우 모션 동안 간수·택시는 천천히 계속 움직인다
                for g in self.guards:
                    g.update(dt, self)
                if self.taxi:
                    self.taxi.update(dt, self)
            return

        self.time += dt
        self.attack_cd = max(0.0, self.attack_cd - dt)
        for k in list(self.cooldowns):
            self.cooldowns[k] = max(0.0, self.cooldowns[k] - dt)

        p = self.player
        p.crawl = self.in_vent()                       # 환풍구: 기어서 천천히, 소리 없음
        if self.girl is not None:                      # 구출 연출 중에는 조작을 잠근다
            move_override = ((0, 0), False)
        p.update(dt, self.tilemap, move_override=move_override)
        if p.just_landed:                        # 맞고 날아갔다가 털썩 — 먼지 풀썩
            self.effects.append(Puff(p.feet, (196, 186, 166), 8 + int(p.just_landed // 20), 70, 0.45))
            self.audio.play("punch", 0.35)
            self.shake = max(self.shake, 0.12)
            p.just_landed = 0.0
        if self.hiding is not None:
            self.hiding.t_in += dt
        self.player_hidden = self.hiding is not None or self.in_vent()
        if aim_world is not None and self.girl is None:     # 구출 연출 중엔 여자친구만 바라본다
            p.aim_light(aim_world, dt)
        self._update_visible()

        if self.watching:
            self.watching[1] -= dt
            if self.watching[1] <= 0:
                tv, _, outcome = self.watching
                self.watching = None
                self._finish_tv(tv, outcome)

        # 달리면 발소리가 퍼진다
        if p.running and p.moving:
            self.noise_timer -= dt
            if self.noise_timer <= 0:
                self.emit_noise(p.tile, S.NOISE_RUN, "step")
                self.noise_timer = S.NOISE_RUN_INTERVAL
        else:
            self.noise_timer = 0.0

        self._motion_fx(dt)
        self._update_traps(dt)
        self._dummy_toast = max(0.0, self._dummy_toast - dt)
        for g in self.guards:
            g.update(dt, self)
        for cam in self.cctvs:
            cam.update(dt, self)
        self._ambient_sounds(dt)
        if self.taxi:
            self.taxi.update(dt, self)

        if p.tile in self.stage.exits and self.status == "playing":
            self.status = "cleared"
            self.audio.play("clear")
            self.effects.append(Confetti(p.pos))
        if p.hp <= 0:
            self.fail("HP가 바닥났다…")
        if self.rescue_timer is not None:
            self.rescue_timer -= dt
            if self.girl is not None:
                self.girl.update(dt, self)
                if self.girl.state in ("run", "hug", "done"):       # 흑곰도 여자친구 쪽을 바라본다
                    d = self.girl.pos - p.feet
                    if d.length() > 1:
                        p.facing = d.normalize()
            if (self.rescue_timer <= 0 or (self.girl and self.girl.done)) and self.status == "playing":
                self.status = "cleared"
                self.audio.play("clear")
                self.effects.append(Confetti(p.pos, 60))

    def _motion_fx(self, dt):
        """움직임 연출: 달리기 먼지, 돌진 잔상, 택시 흙먼지·배기가스·연기. (규칙에는 영향 없음)"""
        p = self.player
        self._fx_timer -= dt
        if self._fx_timer <= 0:
            if p.dashing:
                img = p.image
                self.effects.append(Afterimage(img, (p.hitbox.centerx - img.get_width() / 2,
                                                     p.hitbox.bottom - img.get_height())))
                self._fx_timer = 0.03
            elif p.running and p.moving and not p.crawl:
                back = pygame.Vector2(-p.move_dir.x * 10, 10)
                self.effects.append(Puff(p.feet + back, (150, 140, 128), 3, 25, 0.35))
                self._paw_side = -getattr(self, "_paw_side", 1)        # 왼발 오른발 번갈아
                self.effects.append(Footprint(p.feet, p.move_dir, self._paw_side))
                self._fx_timer = 0.16
            else:
                self._fx_timer = 0.0
        taxi = self.taxi
        if taxi is None:
            return
        taxi.fx_timer = getattr(taxi, "fx_timer", 0.0) - dt
        if taxi.fx_timer > 0:
            return
        rear = taxi.pos - taxi.dir * 60 + pygame.Vector2(0, 24)
        if taxi.state == "charge":
            self.effects.append(Puff(rear, (190, 180, 160), 4, 50, 0.4))
            taxi.fx_timer = 0.04
        elif taxi.state == "windup":
            self.effects.append(Puff(rear, (110, 110, 120), 3, 30, 0.5))   # 부릉부릉 배기가스
            taxi.fx_timer = 0.08
        elif taxi.state == "defeated":
            self.effects.append(Puff(taxi.pos + pygame.Vector2(random.uniform(-30, 30), -20),
                                     (70, 70, 80), 3, 30, 1.0))            # 엔진에서 연기
            taxi.fx_timer = 0.25
        else:
            taxi.fx_timer = 0.1

    def _ambient_sounds(self, dt):
        """피그마: 간수 발소리가 들리고, TV 가까이 갈수록 치지직 소리가 커진다."""
        feet = self.player.feet
        for g in self.guards:
            if g.ko or not g.moving:
                continue
            d = g.pos.distance_to(feet) / T
            if d > S.GUARD_STEP_RANGE:
                continue
            g.step_timer -= dt
            if g.step_timer <= 0:
                self.audio.play("guard_step", 0.9 * (1 - d / S.GUARD_STEP_RANGE))
                g.step_timer = 0.28 if g.state == F.CHASE else 0.45
        near = [tv.pos.distance_to(feet) / T for tv in self.tvs if not tv.used]
        d = min(near) if near else 99
        self.audio.loop("tv_static", max(0.0, 1 - d / S.TV_STATIC_RANGE) * 0.8)

    def stop_audio(self):
        self.audio.stop_loops()

    def _update_traps(self, dt):
        p = self.player
        tile = p.tile
        for trap in self.traps:
            if isinstance(trap, Spikes):
                if trap.tile == tile and trap.state(self.time) == "up" and not p.dashing:
                    if self.damage_player(1):
                        self.float_text(p.pos, "따끔!", S.UI_RED)
            elif isinstance(trap, Banana):
                if trap.active and trap.tile == tile and p.moving and not (p.sliding or p.dashing):
                    trap.active = False
                    self.effects.append(SpinFly(self.assets.banana, trap.pos,
                                                trap.pos + p.move_dir * 90 + pygame.Vector2(0, 10), 0.5, 40, 1200))
                    p.slip()
                    self.audio.play("slip")
                    self.float_text(p.pos, "꽈당!", S.UI_GOLD)          # '미끄덩!'은 소리 글자로 따로 뜬다
                    self.effects.append(Stars(p, S.SLIP_TIME + S.SLIP_STUN_TIME))   # 머리 위에 별이 빙빙
                    self.shake = max(self.shake, 0.2)
                    self.emit_noise(tile, S.NOISE_SLIP, "slip")
            elif isinstance(trap, AlarmPlate):
                trap.cooldown = max(0.0, trap.cooldown - dt)
                if trap.tile == tile and trap.cooldown <= 0:
                    trap.cooldown = 4.0
                    self.audio.play("alarm")
                    self.float_text(trap.pos, "삐용삐용!", S.UI_RED)
                    self.emit_noise(tile, S.NOISE_ALARM_PLATE, "alarm")

    # ── 요약 ──
    def alert_level(self):
        """0 평상시 / 1 의심 / 2 추격"""
        lvl = 0
        for g in self.guards:
            if g.state == F.CHASE:
                return 2
            if g.state in (F.SUSPICIOUS, F.SEARCH):
                lvl = 1
        return lvl

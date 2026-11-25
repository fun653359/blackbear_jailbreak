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
from src.cards import CARDS as CARD_NAMES
from src.entities.effects import (Afterimage, Bubble, ClawMarks, Confetti, DarkPulse, DoorOpen, FloatText, FlyToHud,
                                  NetThrow, NoiseRipple, Puff, Ring, Sparkle, SpinFly, Stars, TVOff, Zap,
                                  radio_image)
from src.broadcast import CHANNELS, RERUN
from src.entities.cctv import CCTV
from src.entities.guard import Guard
from src.entities.items import (AlarmPlate, Banana, DoorGroup, HideSpot, Hint, KeyItem, MemeCard, Spikes, TV,
                                tile_center)
from src.entities.taxi import Taxi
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


class World:
    def __init__(self, stage_id, assets, audio, save, lighting=True):
        self.assets = assets
        self.audio = audio
        self.save = save
        st = load_stage(stage_id)
        self.stage = st
        self.tilemap = TileMap(st.tiles, assets, st.theme)
        sx, sy = st.spawn
        self.player = Player(assets.player_frames, (sx + 0.5) * T, (sy + 1) * T - 2)
        self.guards = [Guard(i, g, assets.guard_frames) for i, g in enumerate(st.guards)]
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
        self.taxi = Taxi(st.taxi, assets.taxi_right, assets.taxi_left) if st.taxi else None
        self.torches = [Torch(tx, ty, assets.torch, st.tiles) for tx, ty in st.torches]
        self.effects = []
        self.toasts = []
        self.keys_held = 0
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
        self.rescue_timer = None
        self.girl_pos = None
        self.shake = 0.0
        self.player_hidden = False
        self.dark = st.theme == "prison" and lighting
        self.visible = set()
        self._vis_tile = None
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

    # ── 알림 ──
    def toast(self, msg, color=S.UI_TEXT, life=2.4):
        self.toasts.append([msg, color, life, life])   # [글자, 색, 남은 시간, 처음 시간]
        self.toasts = self.toasts[-4:]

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
        self.effects.append(Bubble(who, msg, offset=120 if who is self.taxi else 110))

    # ── 소리·무전 ──
    def emit_noise(self, tile, radius, kind="step"):
        """소리를 퍼뜨린다: BFS 걸음 수 radius 안의 간수가 듣는다."""
        reach = noise_reach(tile, radius, self.passable)
        for g in self.guards:
            if g.tile in reach:
                g.hear(tile, self)
        color = {"alarm": (255, 90, 90), "step": (255, 230, 160)}.get(kind, (255, 230, 160))
        self.effects.append(NoiseRipple(tile_center(tile), radius, color, reach))
        self.last_noise = (tile, radius)

    def radio(self, caller):
        """정면 공격을 받은 간수가 무전 → 범위 안 동료가 모두 추격."""
        self.say(caller, "지원 요청!")
        for g in self.guards:
            if g is not caller and g.pos.distance_to(caller.pos) <= S.RADIO_RANGE * T:
                g.radio_call(self.player.tile, self)

    def on_spotted(self, guard):
        self.stats["spotted"] = True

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
            self.toast("들켰다! (연습용 간수라 괜찮다 — 진짜였으면 추격)", S.UI_GOLD, 2.2)
            self.audio.play("alert", 0.6)
            self._dummy_toast = 3.0

    def caught_by(self, guard):
        if self.status == "playing":
            self.fail("간수에게 검거됐다!")

    def fail(self, reason):
        if self.status != "playing":
            return
        self.status = "failed"
        self.fail_reason = reason
        self.audio.play("wasted")

    def damage_player(self, amount, knock=None):
        if self.player.take_damage(amount, knock, self.tilemap):
            self.stats["hits_taken"] += 1
            self.audio.play("hurt")
            self.shake = 0.25
            self.hitstop = max(self.hitstop, 0.05)
            self.effects.append(Puff(self.player.pos, (255, 90, 90), 6, 60, 0.35))
            return True
        return False

    def player_hit_by_taxi(self, taxi):
        if self.damage_player(1, self.player.feet - taxi.pos):
            self.float_text(self.player.pos, "-1", S.UI_RED)

    def on_taxi_crash(self, taxi):
        self.audio.play("crash")
        self.shake = 0.4
        self.effects.append(Puff(taxi.pos, (200, 200, 210), 16, 90, 0.8))
        self.effects.append(Ring(taxi.pos, 2.2, (255, 240, 200), 0.35, 8))
        self.effects.append(Stars(taxi, S.TAXI_CRASH_TIME))
        self.hitstop = max(self.hitstop, 0.07)
        self.say(taxi, "엄...")
        self.toast("지금이야! 다가가서 Space!", S.UI_GOLD, 1.6)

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
            self.emit_noise(obj.tiles[0], S.NOISE_DOOR)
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
        if self.attack_cd > 0 or self.status != "playing" or self.player.busy > 0:
            return
        self.attack_cd = S.ATTACK_COOLDOWN
        feet = self.player.feet
        if self.taxi and self.taxi.vulnerable and self.taxi.pos.distance_to(feet) < 1.9 * T:
            self.audio.play("punch")
            self.shake = 0.2
            self.hitstop = max(self.hitstop, 0.06)
            self.effects.append(Ring(self.taxi.pos, 1.0, (255, 255, 255), 0.2, 5))
            if self.taxi.hit():
                self._taxi_defeated()
            else:
                self.float_text(self.taxi.pos, f"택시 HP {self.taxi.hp}", S.UI_GOLD)
            return
        targets = [g for g in self.guards if not g.ko and g.pos.distance_to(feet) < S.ATTACK_RANGE * T]
        if not targets:
            self.audio.play("step_noise")
            return
        g = min(targets, key=lambda g: g.pos.distance_to(feet))
        behind = g.is_back_to(feet) and g.state != F.CHASE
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
            self.emit_noise(g.tile, S.NOISE_TAKEDOWN)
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
            g.event(F.HIT_FRONT, self)
            self.effects.append(Stars(g, S.GUARD_STUN_TIME))
        if not behind and g.radio:
            # 정면 공격: 무전기로 동료 호출
            self.radio(g)
            self.emit_noise(g.tile, S.NOISE_PUNCH)
            self.toast("정면 공격! 간수가 무전으로 동료를 불렀다", S.UI_RED, 2.0)

    def _taxi_defeated(self):
        self.audio.play("crash")
        self.shake = 0.6
        self.say(self.taxi, "아… 예…")
        self.effects.append(Puff(self.taxi.pos, (120, 120, 130), 24, 120, 1.2))
        self.effects.append(Ring(self.taxi.pos, 3.0, (255, 214, 92), 0.6, 10))
        self.effects.append(Confetti(self.taxi.pos, 50))
        self.hitstop = max(self.hitstop, 0.12)
        self.rescue_timer = 3.0
        self.girl_pos = pygame.Vector2(self.taxi.pos)
        self.toast("택시기사를 막았다! 여자친구 구출!", S.UI_GOLD, 3.0)

    # ── 밈 능력 (1·2·3) ──
    def cast_skill(self, slot, aim_world):
        if self.status != "playing" or self.player.busy > 0:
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
            self.taxi.freeze()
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
            self.taxi.confuse()
            self.say(self.taxi, "어… 어디로 가더라?")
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
            if self.taxi.hit():
                self._taxi_defeated()
            else:
                self.float_text(self.taxi.pos, f"냥! 택시 HP {self.taxi.hp}", S.UI_GOLD)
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
            self.taxi.net()
            self.audio.play("capture")
            self.effects.append(Ring(pos, 1.5, (230, 230, 240), 0.3, 5))
            self.toast("택시가 그물에 걸렸다! 지금 공격!", S.UI_GOLD, 1.6)
            return
        if not cands:
            self.float_text(pos, "놓쳤다…", S.UI_DIM)
            return
        g = min(cands, key=lambda g: g.pos.distance_to(pos))
        if not g.radio or g.hp <= S.GUARD_HP // 2 or g.fsm.disabled:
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
        if self.status != "playing":
            return

        self.time += dt
        self.attack_cd = max(0.0, self.attack_cd - dt)
        for k in list(self.cooldowns):
            self.cooldowns[k] = max(0.0, self.cooldowns[k] - dt)

        p = self.player
        p.crawl = self.in_vent()                       # 환풍구: 기어서 천천히, 소리 없음
        p.update(dt, self.tilemap, move_override=move_override)
        if self.hiding is not None:
            self.hiding.t_in += dt
        self.player_hidden = self.hiding is not None or self.in_vent()
        if aim_world is not None:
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
            if self.girl_pos is not None:
                d = p.pos - self.girl_pos
                if d.length() > 50:
                    self.girl_pos += d.normalize() * 120 * dt
            if self.rescue_timer <= 0 and self.status == "playing":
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
            elif p.running and p.moving:
                back = pygame.Vector2(-p.move_dir.x * 10, 10)
                self.effects.append(Puff(p.feet + back, (150, 140, 128), 3, 25, 0.35))
                self._fx_timer = 0.14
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
                    self.float_text(p.pos, "미끄덩!", S.UI_GOLD)
                    self.emit_noise(tile, S.NOISE_SLIP)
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

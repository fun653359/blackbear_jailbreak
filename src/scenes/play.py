"""게임 플레이 화면: 입력 → World.update → 그리기 (월드 → 조명 → 시야 부채꼴 → UI).

F1 조명 켜기/끄기 · F2 충돌 상자 · F3 알고리즘 보기(시연용: BFS 경로, 시야선, FSM 상태, 소리 범위)
"""
import math

import pygame

from src import anim
from src import settings as S
from src import broadcast
from src import boss_mood
from src.systems.scoring import format_time
from src.camera import Camera
from src.hud import HUD
from src.lighting import Lighting
from src.scenes.base import Scene
from src.systems import guard_fsm as F
from src.systems.sight import view_polygon
from src.ui import text, widgets
from src.world import World

T = S.TILE_SIZE
DEATH_TIME = 2.6       # 쓰러지는 연출 전체 (실제 시간)
FINISH_SLOW = 0.3      # 보스 피니시: 마지막 한 대 뒤 이만큼 느리게 (world.slowmo 동안)
DEATH_SLOW = 0.25      # 그동안 세상이 이만큼 느리게 흐른다 (슬로우 모션)
CLEAR_TIME = 2.4       # 탈출 성공 연출 전체 (실제 시간) — WASTED와 짝
CLEAR_SLOW = 0.35      # 탈출 순간 세상이 느려짐 (간수는 천천히, 꽃가루는 둥실)
CONE_COLORS = {F.PATROL: (255, 226, 130, 46), F.RETURN: (255, 226, 130, 46), F.SUSPICIOUS: (255, 170, 60, 70),
               F.SEARCH: (255, 170, 60, 70), F.CHASE: (255, 60, 60, 80)}
_lighting = None


def _flashlight(layer, pts, color):
    """시야를 손전등 빛줄기처럼: 간수 쪽이 진하고 멀수록 옅은 3단 + 먼 쪽 끝 테두리.
    광선으로 만든 다각형을 원점 쪽으로 줄인 것이라 벽을 뚫지 않는다."""
    if len(pts) < 3:
        return
    r, g, b, a = color
    o = pygame.Vector2(pts[0])
    for k, mul in ((1.0, 0.6), (0.66, 0.9), (0.36, 1.25)):
        band = [o + (pygame.Vector2(p) - o) * k for p in pts]
        pygame.draw.polygon(layer, (r, g, b, min(255, int(a * mul))), band)
    pygame.draw.lines(layer, (r, g, b, min(255, a * 3)), False, pts[1:], 2)


def shared_lighting():
    """조명 그림은 만들 때 시간이 걸려서 한 번만 만든다."""
    global _lighting
    if _lighting is None:
        _lighting = Lighting()
    return _lighting


class PlayScene(Scene):
    def __init__(self, app, stage_id, boss_phase=1):
        self.mood = boss_mood.Mood()          # 보스 무대 분위기 (페이즈마다 색감·비)
        super().__init__(app)
        self.stage_id = stage_id
        settings = app.save["settings"]
        self.world = World(stage_id, app.assets, app.audio, app.save, lighting=settings.get("lighting", True),
                           boss_phase=boss_phase)
        if boss_phase > 1:
            self.world.toast(f"체크포인트: {boss_phase}페이즈부터 다시!", S.UI_GOLD, 2.6)
        w = self.world
        if app.dev:
            if any(s and s not in app.save.get("skills", []) for s in w.equipped):
                w.cheated = True                 # 안 얻은 능력을 장착했으면 기록 저장 안 함
        else:                                    # 개발자 모드를 끈 뒤엔 안 얻은 능력이 장착돼 있지 않게
            eq = w.equipped
            for i, sid in enumerate(eq):
                if sid and sid not in app.save.get("skills", []):
                    eq[i] = None
        self.camera = Camera(S.WINDOW_WIDTH, S.WINDOW_HEIGHT, w.tilemap.world_width, w.tilemap.world_height)
        self.camera.snap(w.player.pos)
        self.lighting = shared_lighting()
        self.hud = HUD()
        self.show_lighting = settings.get("lighting", True)
        self.show_debug = False
        self.clear_t = None        # 탈출(클리어)한 뒤 흐른 시간 (실제 시간)
        self.cone_layer = pygame.Surface((S.WINDOW_WIDTH, S.WINDOW_HEIGHT), pygame.SRCALPHA)
        self.actor_layer = pygame.Surface((S.WINDOW_WIDTH, S.WINDOW_HEIGHT), pygame.SRCALPHA)
        self.stencil = pygame.Surface((S.WINDOW_WIDTH, S.WINDOW_HEIGHT), pygame.SRCALPHA)
        self.intro_timer = 2.2
        self.death_t = None        # 쓰러진 뒤 흐른 시간 (실제 시간)
        ex = w.stage.exits
        self.exit_pos = (pygame.Vector2(sum((x + 0.5) * T for x, _ in ex) / len(ex), min(y for _, y in ex) * T)
                         if ex else None)

    def enter(self):
        self.app.audio.music(self.world.stage.bgm)

    def exit(self):
        self.world.stop_audio()

    # ── 입력 ──
    def handle_event(self, event):
        w = self.world
        if self.app.dev and w.status == "playing" and self.app.devtools.handle(event, self):
            return
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k == pygame.K_ESCAPE:
                self._pause()
            elif k == pygame.K_e:
                w.interact()
            elif k == pygame.K_SPACE:
                w.attack()
            elif k in (pygame.K_1, pygame.K_2, pygame.K_3):
                w.cast_skill(k - pygame.K_1, self._aim())
            elif k == pygame.K_F1:
                self.show_lighting = not self.show_lighting
            elif k == pygame.K_F2:
                self.show_debug = not self.show_debug
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.hud.menu_rect.collidepoint(event.pos):
                self._pause()
        elif event.type == pygame.WINDOWFOCUSLOST:
            if w.status == "playing":
                self._pause()

    def _pause(self):
        if self.world.status == "playing":
            from src.scenes.menus import PauseScene
            self.app.push(PauseScene(self.app, self))

    def _aim(self):
        return self.camera.screen_to_world(*pygame.mouse.get_pos())

    # ── 진행 ──
    def update(self, dt):
        super().update(dt)
        self.intro_timer = max(0.0, self.intro_timer - dt)
        w = self.world
        if self.app.dev:                     # 개발자 모드: 켜 둔 치트 반영, 게임 속도
            self.app.devtools.apply(w)
            dt *= self.app.devtools.speed
        else:
            w.god = False
        if w.status == "failed":    # 쓰러짐: 슬로우 모션 → 흑백 → WASTED → 게임 오버 화면
            self.death_t = 0.0 if self.death_t is None else self.death_t + dt
            w.player.dead_t = self.death_t
            w.update(dt * DEATH_SLOW, None)
            self.camera.follow(w.player.pos, dt)
            if self.death_t >= DEATH_TIME:
                self._finish()
            return
        if w.status == "cleared":   # 탈출: 슬로우 모션 + 출구 빛 + '탈출!' 도장 → 하얗게 → 결과 화면
            self.clear_t = 0.0 if self.clear_t is None else self.clear_t + dt
            w.hitstop = 0.0
            w.update(dt * CLEAR_SLOW, None, move_override=((0, 0), False))   # 조작은 잠금
            # 카메라: 지도 끝에 막히지 않고 흑곰을 화면 가운데로 (출구가 지도 끝이어도 주인공이 가운데)
            want = w.player.pos - pygame.Vector2(S.WINDOW_WIDTH / 2, S.WINDOW_HEIGHT / 2 + 30)
            self.camera.pos += (want - self.camera.pos) * min(1.0, dt * 4)
            if self.clear_t >= CLEAR_TIME:
                self._finish()
            return
        if w.hitstop > 0:          # 타격감: 세게 맞은 순간 아주 잠깐 멈춘다
            w.hitstop = max(0.0, w.hitstop - dt)
            if w.cutin is not None and w.cutin[0] == "defeated":
                w.cutin[1] += dt   # 피니시 연출은 멈춘 동안에도 실제 시간으로 흐른다 (번쩍임이 길게 남지 않게)
            return
        if w.slowmo > 0:           # 피니시: 마지막 한 대 뒤 슬로우 모션 (실제 시간으로 줄어든다)
            w.slowmo = max(0.0, w.slowmo - dt)
            if w.cutin is not None and w.cutin[0] == "defeated":
                w.cutin[1] += dt * (1 - FINISH_SLOW)   # 글자 연출은 실제 시간 속도로
            dt *= FINISH_SLOW
        w.update(dt, self._aim())
        if w.taxi:
            self.mood.update(dt, boss_mood.mood_of(w.taxi))
        self.camera.follow(self._cam_target(), dt)

    def _cam_target(self):
        """보스전: 흑곰과 택시 사이 쪽을 비춘다 (택시가 벽에 박으러 화면 끝으로 가도 예고가 화면 안에 보이게).
        흑곰이 화면 가운데에서 너무 멀어지지 않게 끌려가는 양은 제한."""
        w = self.world
        p = pygame.Vector2(w.player.pos)
        if w.taxi and w.slowmo > 0:           # 피니시: 카메라가 쓰러지는 택시 쪽으로 끌려간다
            return p.lerp(w.taxi.pos, 0.6)
        if not w.taxi or w.taxi.state == "defeated":
            return p
        off = (w.taxi.pos - p) * 0.42
        off.x = max(-300, min(300, off.x))
        off.y = max(-170, min(170, off.y))
        return p + off

    def _finish(self):
        w = self.world
        if w.status == "cleared":
            from src.scenes.result import ResultScene
            self.app.replace(ResultScene(self.app, self.stage_id, w))
        else:
            from src.scenes.result import GameOverScene
            snapshot = self.app.screen.copy()
            phase = w.taxi.phase if w.taxi and w.taxi.state != "defeated" else 1
            self.app.replace(GameOverScene(self.app, self.stage_id, w.fail_reason, snapshot, from_death=True,
                                           boss_phase=phase), transition=False)   # 흑백 화면에서 그대로 이어짐

    # ── 그리기 ──
    def draw(self, surface):
        w = self.world
        cam = self.camera
        saved = pygame.Vector2(cam.pos)
        if w.shake > 0 and self.app.save["settings"].get("shake", True):   # 부드럽게 잦아드는 흔들림 (trauma²)
            tr = min(1.0, w.shake / 0.4)
            amp = 9 * tr * tr
            cam.pos += pygame.Vector2(math.sin(self.t * 31 + 1.3) * 0.6 + math.sin(self.t * 17.7) * 0.4,
                                      math.sin(self.t * 27 + 0.4) * 0.6 + math.sin(self.t * 13.1) * 0.4) * amp
        if w.sting is not None and self.app.save["settings"].get("shake", True):   # 들킨 순간: 간수 쪽으로 툭
            g = w.sting[0]
            d = g.pos - w.player.pos
            if d.length_squared() > 0:
                cam.pos += d.normalize() * 10 * (1 - w.sting[1] / 0.7)
        cam.pos = pygame.Vector2(round(cam.pos.x), round(cam.pos.y))   # 모든 그림이 같은 정수 위치에 (떨림 방지)

        self._draw_world(surface)
        if self.show_lighting:
            ambient = S.STAGE_LIGHT.get(w.stage.theme, (0, 0, 0))
            visible = w.visible if w.dark else None
            fog = (w.visible, w.seen, w.tilemap.width, w.tilemap.height, w.vis_version) if w.dark else None
            lightmap = self.lighting.build(cam, w.torches, w.player, self.t, ambient, visible, T, fog)
            surface.blit(lightmap, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            if w.dark:                    # 진짜 검정 대신 깊은 남색 밤 (UI 패널과 같은 색 계열)
                surface.fill(S.NIGHT_LIFT, special_flags=pygame.BLEND_RGB_MAX)
            grade = S.STAGE_GRADE.get(w.stage.id)
            if grade:
                surface.fill(grade, special_flags=pygame.BLEND_RGB_MULT)
        if w.taxi:                    # 보스 무대 분위기: 페이즈마다 색감·비 (예고 테두리는 이 뒤에 그려서 늘 보인다)
            self.mood.apply_grade(surface)
            self.mood.draw_rain(surface, self.t, cam.pos)
        bounds = self._actor_bounds()
        lit = surface.subsurface(bounds).copy() if bounds else None
        self._draw_tvs(surface)
        self._draw_cones(surface)
        if w.taxi:                    # 보스 예고 테두리는 어둠 위에 한 번 더 (어두워도 꼭 보이게)
            w.taxi.draw_overlay(surface, cam, w.tilemap)
            w.taxi.draw_parry_hint(surface, cam, w)
            w.taxi.draw_combo_preview(surface, cam)       # 콤보 큐 미리보기 (2페이즈 새 규칙)
            boss_mood.draw_taxi_mood(surface, w.taxi, self.t, boss_mood.mood_of(w.taxi))   # 지붕 '할증'/'막차' 표시등
        self._lit_last = (lit, bounds)                    # 탈출 연출이 빛 앞에 흑곰을 다시 세울 때 씀
        if lit is not None:
            self._restore_actors(surface, lit, bounds)    # 사람은 부채꼴·예고보다 앞에
        self._draw_tvs(surface, front_only=True)   # 단, 사람보다 앞(아래)에 놓인 TV는 다시 앞으로
        self._draw_overlays(surface)
        if w.taxi:
            self.mood.draw_edge(surface, self.t, boss_mood.mood_of(w.taxi))   # 막차: 가장자리 붉은 맥박
        if self.app.show_algorithms:
            self._draw_algorithms(surface)
        if self.show_debug:
            w.player.draw_debug(surface, cam)
        cam.pos = saved
        if self.death_t is not None:   # 쓰러짐: GTA처럼 HUD를 치우고 슬로우 모션 화면만
            self._draw_death(surface)
            return
        if self.clear_t is not None:   # 탈출 성공: HUD를 치우고 연출만
            self._draw_escape(surface)
            return
        if w.sting is not None:
            self._draw_sting(surface)
        if w.taxi and w.status == "playing":
            self._draw_bag_stack(surface)
            self._draw_space_hint(surface)
        avoid = []
        for g in w.guards:                     # 간수 머리 위 ?/! 자리 — 알림이 가리지 않게
            if w.player_can_see(g.pos) and not g.ko:
                gx, gy = cam.world_to_screen(g.pos.x, g.pos.y)
                avoid.append(pygame.Rect(gx - 50, gy - 170, 100, 130))
        self.hud.draw(surface, w, self.app.assets, self.t,
                      show_toasts=not w.watching and self.app.top is self and w.cutin is None,   # 컷인 중엔 글을 겹치지 않게 (큰 글자는 하나만)
                      avoid=avoid)
        if w.cutin is not None:      # 보스 컷인은 HUD·알림 위에 (글자가 알림에 가리지 않게)
            self._draw_cutin(surface)
        if w.watching:      # TV 방송 장면 (화면 오른쪽 위에 크게)
            tv, left, outcome = w.watching
            px, _ = self.camera.world_to_screen(w.player.pos.x, w.player.pos.y)
            broadcast.draw(surface, outcome, S.TV_WATCH_TIME - left, S.TV_WATCH_TIME, self.t, self.app.assets, px)
        if self.intro_timer > 0:
            self._draw_stage_intro(surface)
        if self.app.dev:                  # 개발자 모드 단축키 목록 (맨 위에)
            self.app.devtools.draw_help(surface)


    def _draw_world(self, surface):
        w = self.world
        cam = self.camera
        surface.fill((0, 0, 0))
        w.tilemap.draw(surface, cam, self.t)
        for trap in w.traps:
            trap.draw(surface, cam, w.time)
        for k in w.keys:
            if w.player_can_see(k.pos):
                k.draw(surface, cam, self.t)
        for c in w.cards:
            if w.player_can_see(c.pos):
                c.draw(surface, cam, self.t)
        for h in w.hides:
            if w.player_can_see(h.pos) or h.occupied:
                h.draw(surface, cam, self.t)
        for torch in w.torches:
            if w.player_can_see(torch.pos):
                torch.draw(surface, cam)
        for h in w.hints:                  # 바닥의 작은 나무 표지판
            if w.player_can_see(h.pos):
                h.draw(surface, cam)
        for e in w.effects:            # 바닥 효과 (발자국): 캐릭터 밑에
            if e.ground:
                e.draw(surface, cam)
        if w.taxi:                     # 택시 보스 예고 (바닥에 빨간 길·경적 범위·유령 차선)
            w.taxi.draw_ground(surface, cam, w.tilemap)
        self._draw_actors(surface)
        if w.taxi:
            w.taxi.draw_fx(surface, cam)
        for c in w.cctvs:
            if w.player_can_see(c.pos) or c.alarm > 0:
                c.draw(surface, cam, self.t)

    def _draw_actors(self, surface):
        """사람·택시 (아래쪽 = y가 큰 것을 나중에 그려 앞에 보이게)."""
        w = self.world
        cam = self.camera
        drawables = [(w.player.hitbox.bottom, w.player)]
        for g in w.guards:
            if w.player_can_see(g.pos):
                drawables.append((g.pos.y + 12, g))
        if w.taxi:
            drawables.append((w.taxi.rect.bottom, w.taxi))
        if w.girl is not None:
            drawables.append((w.girl.pos.y, w.girl))
        drawables.sort(key=lambda d: d[0])
        for _, obj in drawables:
            obj.draw(surface, cam)

    def _actor_bounds(self):
        """화면에서 사람·택시가 차지하는 영역 (이 안에서만 오려 붙이기를 한다 — 화면 전체는 느리다)."""
        w = self.world
        cam = self.camera
        rects = []
        def add(pos, wdt, up, down):
            sx, sy = cam.world_to_screen(pos[0], pos[1])
            rects.append(pygame.Rect(int(sx - wdt // 2), int(sy - up), wdt, up + down))
        add((w.player.hitbox.centerx, w.player.hitbox.bottom), 120, 150, 20)
        for g in w.guards:
            if w.player_can_see(g.pos):
                add(g.pos, 150, 170, 40)
        if w.taxi:
            r = w.taxi.rect
            add((r.centerx, r.bottom), r.w + 160, r.h + 160, 60)
        if w.girl is not None:
            add(w.girl.pos, 100, 130, 30)
        screen = pygame.Rect(0, 0, S.WINDOW_WIDTH, S.WINDOW_HEIGHT)
        u = rects[0].unionall(rects[1:]).clip(screen)
        return u if u.w > 0 and u.h > 0 else None

    def _restore_actors(self, surface, lit, rect):
        """시야 부채꼴·돌진 예고는 '바닥'이라 사람 밑에 깔려야 한다.
        조명까지 끝난 그림(lit)에서 사람 픽셀만 오려 내 부채꼴 위에 다시 붙인다 (그림자는 반투명이라 빠짐)."""
        layer = self.actor_layer
        layer.fill((0, 0, 0, 0), rect)
        self._draw_actors(layer)
        mask = pygame.mask.from_surface(layer.subsurface(rect), 200)
        if mask.count():                                     # 흰 스텐실(사람 모양)에 lit 색을 곱해 붙임
            stencil = self.stencil.subsurface((0, 0, rect.w, rect.h))
            mask.to_surface(stencil, setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
            stencil.blit(lit, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            surface.blit(stencil, rect.topleft)

    def _draw_tvs(self, surface, front_only=False):
        """TV 화면은 스스로 빛나서, 벽에 가리지 않으면 어둠 속에서도 보인다 (조명 뒤에 그림).
        front_only: 흑곰보다 아래(앞)에 놓인 TV만 — 사람을 다시 붙인 뒤 그 위에 한 번 더."""
        w = self.world
        for tv in w.tvs:
            if front_only and tv.pos.y + 20 <= w.player.hitbox.bottom:
                continue
            if not w.dark or tv.tile in w.visible:
                tv.draw(surface, self.camera, self.t)

    def _draw_cones(self, surface):
        """보이는 간수의 시야 부채꼴 (벽에 잘린 다각형)."""
        w = self.world
        layer = self.cone_layer
        layer.fill((0, 0, 0, 0))
        any_cone = False
        for g in w.guards:
            if g.ko or g.blind > 0 or not g.shows_cone or g.state in (F.FROZEN, F.STUNNED, F.CONFUSED):
                continue
            if not (w.player_can_see(g.pos) or self.app.show_algorithms):
                continue
            pts = view_polygon(g.pos, g.facing, g.fov, g.view_range(), T, w.blocks_sight, rays=24)
            _flashlight(layer, [self.camera.world_to_screen(x, y) for x, y in pts],
                        CONE_COLORS.get(g.state, (255, 226, 130, 46)))
            any_cone = True
        for c in w.cctvs:     # CCTV 시야도 같은 함수(광선 쏘기)로 — 파란색, 찍히는 중 노랑, 경보 빨강
            if c.disabled or not (w.player_can_see(c.pos) or self.app.show_algorithms):
                continue
            pts = view_polygon(c.pos, c.facing, S.CCTV_FOV, c.view_range(), T, w.blocks_sight, rays=20)
            _flashlight(layer, [self.camera.world_to_screen(x, y) for x, y in pts], c.cone_color())
            any_cone = True
        if any_cone:
            surface.blit(layer, (0, 0))

    def _draw_overlays(self, surface):
        w = self.world
        cam = self.camera
        dying = w.status == "failed"
        quiet = dying or w.watching or self.app.top is not self    # 쓰러짐·TV 방송·메뉴가 덮으면 안내를 치운다
        if not quiet:
            self._draw_tutorial(surface)
        if w.status == "playing":                # 쓰러지는 중·탈출 연출 중엔 방향 표시를 치운다
            self._draw_facing(surface)
        for g in w.guards:
            if w.player_can_see(g.pos) or g.state in (F.CHASE, F.SUSPICIOUS, F.SEARCH):
                g.draw_icon(surface, cam, self.t)
        for e in w.effects:
            if not e.ground:
                e.draw(surface, cam)
        self._draw_exit_marker(surface)
        target = w.interact_target()
        if target is not None:
            obj, label = target
            sx, sy = cam.world_to_screen(obj.pos.x, obj.pos.y)
            lab = text.render(label, "b", (255, 240, 200), 2, outline=(10, 10, 16))
            total = 34 + lab.get_width()
            x = sx - total // 2
            widgets.keycap(surface, x, sy - 66, "E")
            surface.blit(lab, (x + 34, sy - 66))
        if w.watching:
            tv, left, _ = w.watching
            k = 1 - left / S.TV_WATCH_TIME
            sx, sy = cam.world_to_screen(w.player.pos.x, w.player.pos.y + 92)   # 발밑 (TV를 가리지 않게)
            pygame.draw.rect(surface, (10, 10, 16), (sx - 42, sy - 4, 84, 12))
            pygame.draw.rect(surface, (110, 200, 255), (sx - 40, sy - 2, int(80 * k), 8))
            text.draw(surface, "시청 중…", (sx, sy - 8), "b", (150, 220, 255), 2, "midbottom", outline=(0, 14, 30))

    def _draw_sting(self, surface):
        """들킨 순간 0.7초: 위아래 레터박스, 간수에게 모이는 집중선, 간수 머리 위 큰 '!'."""
        g, age = self.world.sting
        k = anim.ease_out_cubic(min(1.0, age / 0.15)) * (1 - anim.clamp01((age - 0.45) / 0.25))
        bar = int(28 * k)
        if bar > 0:
            surface.fill((0, 0, 0), (0, 0, S.WINDOW_WIDTH, bar))
            surface.fill((0, 0, 0), (0, S.WINDOW_HEIGHT - bar, S.WINDOW_WIDTH, bar))
        gx, gy = self.camera.world_to_screen(g.pos.x, g.pos.y - 30)
        if age < 0.35:                                   # 집중선 12줄
            layer = pygame.Surface((S.WINDOW_WIDTH, S.WINDOW_HEIGHT), pygame.SRCALPHA)
            a = int(150 * (1 - age / 0.35))
            for n in range(12):
                ang = n * math.tau / 12 + 0.2
                far = pygame.Vector2(math.cos(ang), math.sin(ang)) * 900
                near = pygame.Vector2(math.cos(ang), math.sin(ang)) * (160 - 120 * (1 - age / 0.35))
                side = pygame.Vector2(-math.sin(ang), math.cos(ang)) * 14
                pts = [(gx + far.x + side.x, gy + far.y + side.y), (gx + far.x - side.x, gy + far.y - side.y),
                       (gx + near.x, gy + near.y)]
                pygame.draw.polygon(layer, (255, 255, 255, a), pts)
            surface.blit(layer, (0, 0))
        excl = text.render_display("!", (255, 130, 120), (220, 30, 40), 5, outline=(30, 0, 0))
        excl = anim.scaled(excl, anim.pop(age, 0.25, 2.2))
        anim.blit_alpha(surface, excl, excl.get_rect(midbottom=(gx, gy - 60)), 255 * (1 - anim.clamp01((age - 0.5) / 0.2)))

    # ── 보스 연출 ──
    def _draw_bag_stack(self, surface):
        """들고 있는 캐리어 스택을 흑곰 머리 위에 쌓아 보여 준다. 택시가 카운터 기회(서서 준비)이고
        던질 수 있는 거리면 'Space 카운터!'가 깜빡인다."""
        from src.entities.taxi import _bag_image
        w = self.world
        if not w.bag_stack:
            return
        p = w.player
        sx, sy = self.camera.world_to_screen(p.feet.x, p.feet.y - 118)
        for i, color in enumerate(w.bag_stack):                     # 아래부터 쌓기 (맨 위 = 다음에 던질 가방)
            img = _bag_image(color)
            surface.blit(img, img.get_rect(midbottom=(sx, sy - i * 22)))

    SPACE_COLORS = {"때리기": (255, 120, 100), "던지기": (230, 200, 150), "카운터": (255, 214, 70),
                    "막기": (255, 214, 70), "받기": (130, 230, 255)}

    def _draw_space_hint(self, surface):
        """Space 단추 안내: 흑곰 발밑에 [Space] + 지금 뜻(때리기/던지기/카운터/막기/받기). 지금 누르면 딱 맞는 순간엔
        단추가 밝게 깜빡이고 커진다 (패리·받기 타이밍). 뜻마다 색이 달라 글을 안 읽어도 구별된다."""
        w = self.world
        act = w.space_action()
        if act is None:
            return
        verb, now = act
        color = self.SPACE_COLORS.get(verb, (255, 255, 255))
        p = w.player
        sx, sy = self.camera.world_to_screen(p.feet.x, p.feet.y + 18)
        hot = now and int(self.t * 10) % 2 == 0
        key = text.render("Space", "s", (20, 12, 8), 2)
        lab = text.render(verb, "b", color if not hot else (255, 255, 230), 2, outline=(20, 8, 4))
        box = key.get_rect().inflate(10, 4)
        total = box.w + 6 + lab.get_width()
        box.midleft = (int(sx - total / 2), int(sy + 14))
        if now:
            box = box.inflate(4, 4)
        pygame.draw.rect(surface, (20, 8, 4), box.inflate(4, 4), border_radius=4)
        pygame.draw.rect(surface, color if now else (150, 150, 160), box, border_radius=4)
        surface.blit(key, key.get_rect(center=box.center))
        surface.blit(lab, lab.get_rect(midleft=(box.right + 6, box.centery)))

    def _draw_cutin(self, surface):
        """보스 컷인. 페이즈 전환·막차: 위아래 레터박스 + 위쪽 띠에 택시가 쌩 지나가며 페이즈 이름과 '새 규칙' 한 줄.
        카운터·정면 승부·패리: 화면 위쪽에 도장처럼 쾅 찍히는 큰 글자 + 집중선 (택시 쪽에서 퍼짐).
        충격파 예고(바닥 원)를 가리지 않게 띠는 화면 위쪽에만 그린다."""
        from src.world import CUTIN_TIME
        w = self.world
        kind, age, info = w.cutin
        dur = CUTIN_TIME.get(kind, 1.0)
        W_ = S.WINDOW_WIDTH
        out = anim.clamp01((dur - age) / 0.25)                       # 끝날 때 빠지는 정도
        if kind in ("phase", "last"):
            k = anim.ease_out_cubic(anim.clamp01(age / 0.18)) * out
            bar = int(40 * k)
            if bar > 0:                                              # 레터박스 (위는 얇게 — 발바닥 HP를 가리지 않게)
                surface.fill((0, 0, 0), (0, 0, W_, bar // 4))
                surface.fill((0, 0, 0), (0, S.WINDOW_HEIGHT - bar, W_, bar))
            band_y, band_h = 92, 128         # '지금 할 일' 줄(y 54~86) 바로 아래부터 — 목표 글을 가리지 않게
            slide = (1 - anim.ease_out_back(anim.clamp01(age / 0.35))) * W_
            band = pygame.Surface((W_, band_h), pygame.SRCALPHA)
            red = kind == "last" or info == 3
            band.fill((30, 6, 8, int(215 * out)) if red else (12, 10, 26, int(215 * out)))
            stripe = (255, 60, 50) if red else (255, 200, 60)
            pygame.draw.rect(band, stripe + (int(255 * out),), (0, 0, W_, 5))
            pygame.draw.rect(band, stripe + (int(255 * out),), (0, band_h - 5, W_, 5))
            for n in range(14):                                     # 속도선 (오른쪽 → 왼쪽으로 흐름)
                ly = 14 + (n * 37) % (band_h - 28)
                lx = (W_ - ((age * 2600 + n * 211) % (W_ + 300)))
                pygame.draw.line(band, (255, 255, 255, int(90 * out)), (lx, ly), (lx + 120 + n * 9, ly), 2)
            surface.blit(band, (int(slide), band_y))
            frames = self.app.assets.taxi_left
            car = frames[int(age * 16) % len(frames)]
            car = pygame.transform.scale(car, (car.get_width() * 3 // 4, car.get_height() * 3 // 4))
            cx = W_ - 140 - anim.ease_out_cubic(anim.clamp01(age / 0.5)) * (W_ - 380) + slide
            surface.blit(car, car.get_rect(center=(int(cx), band_y + band_h // 2 + 6)))
            if kind == "last":
                small, big, rule = "마지막 3칸", "막차입니다! 안 내려 드려요!!", "숨 고르고 — 러시아워 + 정면 승부 연발, 내 줄이 마지막에 온다"
            else:
                from src.entities.taxi import PHASES
                small = f"{info}페이즈"
                big = PHASES[info]["name"]
                rule = {2: "새 규칙: 택시 밑 콤보 순서(큐)를 읽어라 · 맞으면 할증(2칸 + 택시 체력 +1)",
                        3: "새 규칙: 정면 승부 — 금테 길이면 피하거나, 원이 겹칠 때 Space로 막는다"}.get(info, "")
            tx = W_ // 2 + 120 + int(slide * 1.3)
            lab = text.render(small, "b", (255, 220, 150), 2, outline=(20, 8, 4))
            anim.blit_alpha(surface, lab, lab.get_rect(midleft=(tx - 250, band_y + 22)), 255 * out)
            title = text.render_display(big, (255, 240, 200), (255, 90, 60) if red else (255, 176, 40), 3,
                                        outline=(30, 6, 4))
            title = anim.scaled(title, anim.pop(age - 0.12, 0.3, 1.5))
            anim.blit_alpha(surface, title, title.get_rect(midleft=(tx - 250, band_y + 62)), 255 * out)
            rl = text.render(rule, "s", (255, 255, 255), 2, outline=(10, 6, 4))
            anim.blit_alpha(surface, rl, rl.get_rect(midleft=(tx - 250, band_y + 106)), 255 * out)
            if age < 0.12:                                          # 들어오는 순간 번쩍
                v = int(120 * (1 - age / 0.12))
                surface.fill((v, v // 2, v // 3), special_flags=pygame.BLEND_RGB_ADD)
            return
        if kind == "defeated":                                       # 피니시: 레터박스 + 흰 번쩍 + 집중선 + '운행 종료!'
            bar = int(56 * anim.ease_out_cubic(anim.clamp01(age / 0.2)) * out)
            if bar > 0:
                surface.fill((0, 0, 0), (0, 0, W_, bar // 4))
                surface.fill((0, 0, 0), (0, S.WINDOW_HEIGHT - bar, W_, bar))
            if age < 0.12:                                              # 마지막 한 대 순간 하얗게 번쩍 (짧게)
                v = int(140 * (1 - age / 0.12))
                surface.fill((v, v, v), special_flags=pygame.BLEND_RGB_ADD)
            if age < 0.9:
                tx, ty = self.camera.world_to_screen(w.taxi.pos.x, w.taxi.pos.y - 30)
                layer = pygame.Surface((W_, S.WINDOW_HEIGHT), pygame.SRCALPHA)
                a = int(160 * (1 - age / 0.9))
                for n in range(18):
                    ang = n * math.tau / 18 + age * 0.6
                    far = pygame.Vector2(math.cos(ang), math.sin(ang)) * 1000
                    near = pygame.Vector2(math.cos(ang), math.sin(ang)) * (80 + 300 * age)
                    side = pygame.Vector2(-math.sin(ang), math.cos(ang)) * 16
                    pygame.draw.polygon(layer, (255, 236, 180, a), [(tx + far.x + side.x, ty + far.y + side.y),
                                                                     (tx + far.x - side.x, ty + far.y - side.y),
                                                                     (tx + near.x, ty + near.y)])
                surface.blit(layer, (0, 0))
            stamp = text.render_display(str(info), (255, 246, 190), (255, 176, 40), 5, outline=(40, 12, 4))
            stamp = anim.scaled(stamp, anim.pop(age - 0.15, 0.35, 2.2))
            anim.blit_alpha(surface, stamp, stamp.get_rect(center=(W_ // 2, 200)), 255 * out)
            sub = text.render("택시기사 제압 — 여자친구 구출!", "b", (255, 255, 255), 2, outline=(20, 8, 4))
            anim.blit_alpha(surface, sub, sub.get_rect(center=(W_ // 2, 262)), 255 * out * anim.clamp01((age - 0.4) / 0.3))
            return
        # 작은 컷인: 도장 글자 + 집중선
        colors = {"counter": ((255, 246, 170), (255, 170, 30)), "parry": ((255, 255, 210), (255, 120, 40)),
                  "chicken": ((255, 210, 190), (230, 60, 40)), "defeated": ((255, 246, 190), (255, 176, 40))}
        top, bottom = colors.get(kind, colors["counter"])
        if kind in ("counter", "parry") and age < 0.3:              # 택시 쪽에서 퍼지는 집중선
            tx, ty = self.camera.world_to_screen(w.taxi.pos.x, w.taxi.pos.y - 30)
            layer = pygame.Surface((W_, S.WINDOW_HEIGHT), pygame.SRCALPHA)
            a = int(140 * (1 - age / 0.3))
            for n in range(14):
                ang = n * math.tau / 14 + 0.1
                far = pygame.Vector2(math.cos(ang), math.sin(ang)) * 900
                near = pygame.Vector2(math.cos(ang), math.sin(ang)) * (90 + 260 * age)
                side = pygame.Vector2(-math.sin(ang), math.cos(ang)) * 12
                pts = [(tx + far.x + side.x, ty + far.y + side.y), (tx + far.x - side.x, ty + far.y - side.y),
                       (tx + near.x, ty + near.y)]
                pygame.draw.polygon(layer, (255, 240, 200, a), pts)
            surface.blit(layer, (0, 0))
        if kind == "parry" and age < 0.1:
            surface.fill((90, 80, 40), special_flags=pygame.BLEND_RGB_ADD)
        stamp = text.render_display(str(info), top, bottom, 4 if kind != "chicken" else 3, outline=(40, 12, 4))
        stamp = anim.scaled(stamp, anim.pop(age, 0.3, 2.0))
        jx = int(math.sin(age * 60) * 3) if kind == "chicken" else 0
        anim.blit_alpha(surface, stamp, stamp.get_rect(center=(W_ // 2 + jx, 222)), 255 * out)   # 알림(위)과 흑곰(가운데) 사이

    def _draw_tutorial(self, surface):
        """가장 가까운 안내판 하나의 글을 '정해진 한 자리'(오른쪽 아래)에 카드로 띄운다.
        예전처럼 안내판 위에 떠서 캐릭터를 가리지 않는다. 캐릭터와 겹치면 위쪽으로 피한다."""
        w = self.world
        if w.taxi and w.taxi.phase >= 2:          # 보스 2페이즈부터는 안내 카드가 바닥 예고를 가리지 않게 치운다
            return
        feet = w.player.pos
        near = [(h.pos.distance_to(feet), h) for h in w.hints]
        near = [nh for nh in near if nh[0] <= T * 3.2]
        if not near:
            self._tut_k = max(0.0, getattr(self, "_tut_k", 0.0) - 0.15)
            return
        d, h = min(near, key=lambda nh: nh[0])
        k = anim.clamp01((T * 3.2 - d) / T)
        label = text.render(h.msg, "m", S.UI_TEXT, 2, shadow=(8, 9, 18))
        sign = widgets.pixel_icon(["OOOOOOO", "O#####O", "O#O#O#O", "O#####O", "OOOOOOO", "...O...", "...O..."],
                                  {"O": (42, 22, 12), "#": (198, 140, 84)}, 3)
        cw = label.get_width() + sign.get_width() + 46
        ch = max(label.get_height(), sign.get_height()) + 22
        right_zone = (410 + S.WINDOW_WIDTH) // 2               # 능력 석판 오른쪽 빈 곳 가운데
        card = pygame.Rect(0, 0, cw, ch)
        card.midbottom = (right_zone, S.WINDOW_HEIGHT - (86 if w.taxi else 20))   # 보스전: 아래 체력 막대 위로
        card.x = max(410, min(S.WINDOW_WIDTH - 16 - cw, card.x))
        px, py = self.camera.world_to_screen(feet.x, feet.y)
        if card.colliderect(pygame.Rect(px - 40, py - 80, 80, 140)):   # 캐릭터를 가리면 위로
            card.midtop = (S.WINDOW_WIDTH // 2, 140)
        slide = int((1 - anim.ease_out_cubic(k)) * 12)
        card = card.move(0, slide)
        widgets.callout(surface, card, int(225 * k))
        anim.blit_alpha(surface, sign, sign.get_rect(midleft=(card.x + 14, card.centery)), 255 * k)
        anim.blit_alpha(surface, label, label.get_rect(midleft=(card.x + 26 + sign.get_width(), card.centery)), 255 * k)

    def _draw_death(self, surface):
        """GTA 느낌: 흑곰 쪽으로 천천히 다가가며(확대) 화면이 흑백으로 바래고, WASTED가 떠오른다."""
        t = self.death_t
        w = self.world
        zoom = 1 + 0.22 * anim.ease_in_out_sine(t / 1.8)
        if zoom > 1.001:
            px, py = self.camera.world_to_screen(w.player.pos.x, w.player.pos.y)
            vw, vh = int(S.WINDOW_WIDTH / zoom), int(S.WINDOW_HEIGHT / zoom)
            x = max(0, min(S.WINDOW_WIDTH - vw, int(px - vw / 2)))
            y = max(0, min(S.WINDOW_HEIGHT - vh, int(py - vh / 2)))
            part = surface.subsurface((x, y, vw, vh)).copy()
            surface.blit(pygame.transform.scale(part, (S.WINDOW_WIDTH, S.WINDOW_HEIGHT)), (0, 0))
        gray_k = anim.clamp01((t - 0.2) / 1.2)
        if gray_k > 0 and hasattr(pygame.transform, "grayscale"):
            gray = pygame.transform.grayscale(surface)
            gray.set_alpha(int(255 * gray_k))
            surface.blit(gray, (0, 0))
        widgets.dim(surface, int(90 * gray_k))
        if t > 1.1:                                   # WASTED: 크게 나타나 제자리로
            k = anim.ease_out_cubic((t - 1.1) / 0.5)
            widgets.soft_band(surface, 124, 202, int(180 * k) // 12 * 12)
            label = anim.scaled(text.render_display("WASTED", (236, 56, 60), (150, 16, 24), 6, outline=(10, 0, 0)),
                                1.25 - 0.25 * k)
            anim.blit_alpha(surface, label, label.get_rect(center=(S.WINDOW_WIDTH // 2, 225)), 255 * k)

    def _draw_escape(self, surface):
        """탈출 성공 (WASTED의 반대): 번쩍 → 출구에서 빛줄기가 쏟아지고 흑곰 쪽으로 살짝 확대 →
        '탈출!' 도장이 쾅 → 기록 한 줄 → 하얗게 바래며 결과 화면으로 (전환 효과가 흰 화면을 흩어 지움)."""
        t = self.clear_t
        w = self.world
        W_, H_ = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
        boss = w.taxi is not None
        # 1) 출구에서 쏟아지는 빛 (보스 스테이지는 출구 대신 흑곰 머리 위에서)
        src = (self.exit_pos + pygame.Vector2(0, T * 0.5)) if (self.exit_pos is not None and not boss) \
            else w.player.pos + pygame.Vector2(0, -60)
        sx, sy = self.camera.world_to_screen(src.x, src.y)
        grow = anim.ease_out_cubic(anim.clamp01(t / 0.6))
        if grow > 0:
            rays = pygame.Surface((W_, H_))
            rays.fill((0, 0, 0))
            for n in range(8):                                  # 천천히 도는 빛줄기 8개 (가까울수록 밝게 3겹)
                a = n * math.tau / 8 + t * 0.4
                half = 0.09 if n % 2 else 0.06
                for reach in (1.0, 0.62, 0.32):
                    far = 640 * grow * reach
                    pts = [(sx, sy),
                           (sx + math.cos(a - half) * far, sy + math.sin(a - half) * far),
                           (sx + math.cos(a + half) * far, sy + math.sin(a + half) * far)]
                    pygame.draw.polygon(rays, (20, 17, 10), pts)
            surface.blit(rays, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
            glow = _escape_glow()
            k = int(255 * grow)
            g2 = glow.copy()
            g2.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
            surface.blit(g2, g2.get_rect(center=(round(sx), round(sy))), special_flags=pygame.BLEND_RGB_ADD)
            lit, bounds = getattr(self, "_lit_last", (None, None))
            if lit is not None:                                 # 흑곰은 빛 앞에 (역광 실루엣처럼 또렷하게)
                self._restore_actors(surface, lit, bounds)
        # 2) 흑곰 쪽으로 천천히 확대 (쓰러질 때와 같은 방식)
        zoom = 1 + 0.16 * anim.ease_in_out_sine(anim.clamp01(t / 1.6))
        px, py = self.camera.world_to_screen(w.player.pos.x, w.player.pos.y - 30)
        top = py > H_ * 0.42                               # 글자는 흑곰이 없는 쪽 절반에 (얼굴 가리지 않게)
        stamp_y, line_y, band_y = (150, 226, 70) if top else (H_ - 210, H_ - 134, H_ - 290)
        if zoom > 1.001:
            vw, vh = int(W_ / zoom), int(H_ / zoom)
            x = max(0, min(W_ - vw, int(px - vw / 2)))
            y = max(0, min(H_ - vh, int(py - vh / 2)))
            part = surface.subsurface((x, y, vw, vh)).copy()
            surface.blit(pygame.transform.scale(part, (W_, H_)), (0, 0))
        # 3) 탈출한 순간 번쩍
        if t < 0.18:
            v = int(200 * (1 - t / 0.18))
            surface.fill((v, v, v), special_flags=pygame.BLEND_RGB_ADD)
        # 4) '탈출!' 도장 쾅 + 기록 한 줄
        if t > 0.3:
            k = anim.clamp01((t - 0.3) / 0.25)
            widgets.soft_band(surface, band_y, 190, int(150 * k) // 10 * 10)
            word = "구출 성공!" if boss else "탈출!"
            stamp = text.render_display(word, (255, 246, 190), (255, 176, 40), 7 if not boss else 6, outline=(48, 24, 6))
            stamp = anim.scaled(stamp, anim.pop(t - 0.3, 0.3, 2.6))     # 기울이면 도트가 깨져서 똑바로
            surface.blit(stamp, stamp.get_rect(center=(W_ // 2, stamp_y)))
            if 0.3 <= t < 0.42:                          # 쾅 하는 순간 도장 테두리 먼지
                for n in range(8):
                    a = n * math.tau / 8
                    d = 140 + (t - 0.3) * 900
                    surface.fill((255, 236, 180), (W_ // 2 + math.cos(a) * d * 1.6 - 4, stamp_y + math.sin(a) * d * 0.5 - 4, 8, 8))
        if t > 0.75:
            k = anim.clamp01((t - 0.75) / 0.3)
            line = f"STAGE {self.stage_id} 클리어  ·  {format_time(w.time)}"
            img = text.render(line, "b", (255, 255, 255), 2, outline=(20, 12, 8))
            anim.blit_alpha(surface, img, img.get_rect(center=(W_ // 2, line_y + int(10 * (1 - k)))), 255 * k)
        # 5) 하얗게 바래며 끝 (다음 장면 전환이 이 흰 화면을 흩어 지운다)
        if t > CLEAR_TIME - 0.45:
            v = int(255 * anim.ease_in_cubic(anim.clamp01((t - (CLEAR_TIME - 0.45)) / 0.45)))
            surface.fill((v, v, v), special_flags=pygame.BLEND_RGB_ADD)

    def _draw_exit_marker(self, surface):
        """출구가 눈에 보이면 위에서 통통 튀는 초록 화살표."""
        w = self.world
        if self.exit_pos is None or w.status != "playing":
            return
        if w.dark and not any(t in w.visible for t in w.stage.exits):
            return
        bounce = abs(math.sin(self.t * 4)) * 12
        sx, sy = self.camera.world_to_screen(self.exit_pos.x, self.exit_pos.y - 18 - bounce)
        text.draw(surface, "출구", (sx, sy - 22), "b", S.UI_GREEN, 2, "midbottom", outline=(0, 20, 0))
        pts = [(sx - 14, sy - 18), (sx + 14, sy - 18), (sx, sy)]
        pygame.draw.polygon(surface, (0, 30, 0), [(x + 2, y + 2) for x, y in pts])
        pygame.draw.polygon(surface, S.UI_GREEN, pts)

    def _draw_facing(self, surface):
        """발밑 작은 화살표 = 몸이 향한 쪽 (냥냥펀치·가즈아 방향). 시야는 360°라 방향 표시가 따로 필요."""
        p = self.world.player
        if p.facing.length_squared() == 0 or p.stunned:     # 엎어져 있을 땐 방향 표시를 숨긴다
            return
        f = p.facing.normalize()
        side = pygame.Vector2(-f.y, f.x)
        c = pygame.Vector2(self.camera.world_to_screen(p.feet.x, p.feet.y)) + f * 38
        pts = [c + f * 9, c - f * 4 + side * 8, c - f * 1, c - f * 4 - side * 8]
        pygame.draw.polygon(surface, (20, 16, 10), [q + f * 2 for q in pts])
        pygame.draw.polygon(surface, (255, 226, 150), pts)

    def _draw_stage_intro(self, surface):
        """스테이지 시작 자막: 띠가 펼쳐지고, 제목은 왼쪽에서·부제는 오른쪽에서 미끄러져 들어온다."""
        st = self.world.stage
        e = 2.2 - self.intro_timer                      # 시작한 지 몇 초
        a = min(1.0, self.intro_timer / 0.5)            # 끝날 때 흐려짐
        cx, cy = S.WINDOW_WIDTH // 2, S.WINDOW_HEIGHT // 2
        band_w = int(S.WINDOW_WIDTH * anim.ease_out_cubic(e / 0.3))
        if band_w > 0:
            band = pygame.Surface((band_w, 150), pygame.SRCALPHA)
            band.fill((8, 10, 22, int(170 * a)))
            surface.blit(band, (cx - band_w // 2, cy - 105))
        label = text.render(f"STAGE {st.id}", "l", S.UI_GOLD, 3, outline=(10, 10, 16))
        name = text.render(f"{st.name} — {st.subtitle}", "b", S.UI_TEXT, 3, outline=(10, 10, 16))
        lx = cx - (1 - anim.ease_out_back(e / 0.45)) * 800
        nx = cx + (1 - anim.ease_out_back((e - 0.12) / 0.45)) * 800
        anim.blit_alpha(surface, label, label.get_rect(center=(lx, cy - 60)), 255 * a)
        anim.blit_alpha(surface, name, name.get_rect(center=(nx, cy)), 255 * a)

    # ── 시연용 알고리즘 보기 (F3) ──
    def _draw_algorithms(self, surface):
        w = self.world
        cam = self.camera
        for e in w.effects:
            if hasattr(e, "draw_reach"):
                e.draw_reach(surface, cam)   # 소리 플러드 필 범위
        for g in w.guards:
            gx, gy = cam.world_to_screen(g.pos.x, g.pos.y)
            for wx, wy in g.route:
                sx, sy = cam.world_to_screen((wx + 0.5) * T, (wy + 0.5) * T)
                pygame.draw.rect(surface, (120, 140, 255), (sx - 5, sy - 5, 10, 10), 2)
            prev = (gx, gy)
            for tx, ty in g.path:          # BFS 경로
                sx, sy = cam.world_to_screen((tx + 0.5) * T, (ty + 0.5) * T)
                pygame.draw.line(surface, (60, 230, 255), prev, (sx, sy), 2)
                pygame.draw.circle(surface, (60, 230, 255), (int(sx), int(sy)), 4)
                prev = (sx, sy)
            if g.ko:
                continue
            pts = view_polygon(g.pos, g.facing, g.fov, g.view_range(), T, w.blocks_sight, rays=20)
            pygame.draw.lines(surface, (255, 255, 255), True,
                              [cam.world_to_screen(x, y) for x, y in pts], 1)
            d = g.pos.distance_to(w.player.feet)
            if d < g.view_range() * 1.3:   # 브레젠험 시야선
                px, py = cam.world_to_screen(w.player.feet.x, w.player.feet.y)
                col = (80, 255, 120) if g.sees_player else (255, 80, 80)
                pygame.draw.line(surface, col, (gx, gy), (px, py), 2)
            text.draw(surface, g.state, (gx, gy + 20), "s", (255, 255, 255), 2, "midtop", outline=(0, 0, 0))
        if w.taxi:
            tx, ty = cam.world_to_screen(w.taxi.pos.x, w.taxi.pos.y)
            text.draw(surface, w.taxi.state.upper(), (tx, ty + 30), "s", (255, 255, 255), 2, "midtop", outline=(0, 0, 0))
        box = pygame.Rect(14, S.WINDOW_HEIGHT - 150, 330, 136)
        shade = pygame.Surface(box.size, pygame.SRCALPHA)
        shade.fill((0, 0, 0, 180))
        surface.blit(shade, box)
        lines = [("F3 알고리즘 보기", S.UI_GOLD), ("── BFS 추격 경로", (60, 230, 255)),
                 ("── 브레젠험 시야선 (초록=보임)", (80, 255, 120)), ("□ 순찰 지점 · 글자 = FSM 상태", (120, 140, 255)),
                 ("▦ 소리 퍼짐 (플러드 필)", (255, 220, 120))]
        for i, (msg, col) in enumerate(lines):
            text.draw(surface, msg, (box.x + 10, box.y + 8 + i * 25), "s", col, 2)


_GLOW = None


def _escape_glow():
    """출구 빛 덩어리 (따뜻한 흰빛, 한 번만 만든다)."""
    global _GLOW
    if _GLOW is None:
        from src.vision import make_soft_light
        _GLOW = make_soft_light(220, (150, 140, 100), 0.15)
    return _GLOW


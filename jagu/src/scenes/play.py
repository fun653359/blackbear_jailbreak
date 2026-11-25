"""게임 플레이 화면: 입력 → World.update → 그리기 (월드 → 조명 → 시야 부채꼴 → UI).

F1 조명 켜기/끄기 · F2 충돌 상자 · F3 알고리즘 보기(시연용: BFS 경로, 시야선, FSM 상태, 소리 범위)
"""
import math
import random

import pygame

from src import anim
from src import settings as S
from src import broadcast
from src.camera import Camera
from src.hud import HUD
from src.lighting import Lighting
from src.scenes.base import Scene
from src.systems import guard_fsm as F
from src.systems.sight import view_polygon
from src.ui import text, widgets
from src.world import World

T = S.TILE_SIZE
CONE_COLORS = {F.PATROL: (255, 226, 130, 46), F.RETURN: (255, 226, 130, 46), F.SUSPICIOUS: (255, 170, 60, 70),
               F.SEARCH: (255, 170, 60, 70), F.CHASE: (255, 60, 60, 80)}
_lighting = None


def shared_lighting():
    """조명 그림은 만들 때 시간이 걸려서 한 번만 만든다."""
    global _lighting
    if _lighting is None:
        _lighting = Lighting()
    return _lighting


class PlayScene(Scene):
    def __init__(self, app, stage_id):
        super().__init__(app)
        self.stage_id = stage_id
        settings = app.save["settings"]
        self.world = World(stage_id, app.assets, app.audio, app.save, lighting=settings.get("lighting", True))
        w = self.world
        self.camera = Camera(S.WINDOW_WIDTH, S.WINDOW_HEIGHT, w.tilemap.world_width, w.tilemap.world_height)
        self.camera.snap(w.player.pos)
        self.lighting = shared_lighting()
        self.hud = HUD()
        self.show_lighting = settings.get("lighting", True)
        self.show_debug = False
        self.end_timer = None
        self.cone_layer = pygame.Surface((S.WINDOW_WIDTH, S.WINDOW_HEIGHT), pygame.SRCALPHA)
        self.intro_timer = 2.2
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
        if w.hitstop > 0:          # 타격감: 세게 맞은 순간 아주 잠깐 멈춘다
            w.hitstop = max(0.0, w.hitstop - dt)
            return
        w.update(dt, self._aim())
        self.camera.follow(w.player.pos, dt)
        if w.status != "playing":
            if self.end_timer is None:
                self.end_timer = 1.3 if w.status == "cleared" else 1.4   # 클리어: 꽃가루 볼 시간
            self.end_timer -= dt
            if self.end_timer <= 0:
                self._finish()

    def _finish(self):
        w = self.world
        if w.status == "cleared":
            from src.scenes.result import ResultScene
            self.app.replace(ResultScene(self.app, self.stage_id, w))
        else:
            from src.scenes.result import GameOverScene
            snapshot = self.app.screen.copy()
            self.app.replace(GameOverScene(self.app, self.stage_id, w.fail_reason, snapshot))

    # ── 그리기 ──
    def draw(self, surface):
        w = self.world
        cam = self.camera
        saved = pygame.Vector2(cam.pos)
        if w.shake > 0 and self.app.save["settings"].get("shake", True):
            cam.pos += pygame.Vector2(random.uniform(-6, 6), random.uniform(-6, 6))

        self._draw_world(surface)
        if self.show_lighting:
            ambient = S.STAGE_LIGHT.get(w.stage.theme, (0, 0, 0))
            visible = w.visible if w.dark else None
            lightmap = self.lighting.build(cam, w.torches, w.player, self.t, ambient, visible, T)
            surface.blit(lightmap, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        self._draw_tvs(surface)
        self._draw_cones(surface)
        self._draw_overlays(surface)
        if self.app.show_algorithms:
            self._draw_algorithms(surface)
        if self.show_debug:
            w.player.draw_debug(surface, cam)
        cam.pos = saved
        self.hud.draw(surface, w, self.app.assets, self.t)
        if w.watching:      # TV 방송 장면 (화면 오른쪽 위에 크게)
            tv, left, outcome = w.watching
            px, _ = self.camera.world_to_screen(w.player.pos.x, w.player.pos.y)
            broadcast.draw(surface, outcome, S.TV_WATCH_TIME - left, S.TV_WATCH_TIME, self.t, self.app.assets, px)
        if self.intro_timer > 0:
            self._draw_stage_intro(surface)
        if w.status == "failed":
            k = 1 - (self.end_timer or 0) / 1.4
            widgets.dim(surface, int(160 * k))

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
        # 아래쪽(y가 큰) 것을 나중에 그려 앞에 보이게
        drawables = [(w.player.hitbox.bottom, w.player)]
        for g in w.guards:
            if w.player_can_see(g.pos):
                drawables.append((g.pos.y + 12, g))
        if w.taxi:
            drawables.append((w.taxi.rect.bottom, w.taxi))
        drawables.sort(key=lambda d: d[0])
        for _, obj in drawables:
            obj.draw(surface, cam)
        for c in w.cctvs:
            if w.player_can_see(c.pos) or c.alarm > 0:
                c.draw(surface, cam, self.t)
        if w.girl_pos is not None:
            frames = self.app.assets.girl_frames
            img = frames[int(self.t * 6) % 4]
            sx, sy = cam.world_to_screen(w.girl_pos.x, w.girl_pos.y)
            surface.blit(img, img.get_rect(midbottom=(sx, sy + 40)))

    def _draw_tvs(self, surface):
        """TV 화면은 스스로 빛나서, 벽에 가리지 않으면 어둠 속에서도 보인다 (조명 뒤에 그림)."""
        w = self.world
        for tv in w.tvs:
            if not w.dark or tv.tile in w.visible:
                tv.draw(surface, self.camera, self.t)

    def _draw_cones(self, surface):
        """보이는 간수의 시야 부채꼴 (벽에 잘린 다각형)."""
        w = self.world
        layer = self.cone_layer
        layer.fill((0, 0, 0, 0))
        any_cone = False
        for g in w.guards:
            if g.ko or g.blind > 0 or g.state in (F.FROZEN, F.STUNNED, F.CONFUSED):
                continue
            if not (w.player_can_see(g.pos) or self.app.show_algorithms):
                continue
            pts = view_polygon(g.pos, g.facing, S.GUARD_FOV, g.view_range(), T, w.blocks_sight, rays=20)
            screen_pts = [self.camera.world_to_screen(x, y) for x, y in pts]
            pygame.draw.polygon(layer, CONE_COLORS.get(g.state, (255, 226, 130, 46)), screen_pts)
            any_cone = True
        for c in w.cctvs:     # CCTV 시야도 같은 함수(광선 쏘기)로 — 파란색, 찍히는 중 노랑, 경보 빨강
            if c.disabled or not (w.player_can_see(c.pos) or self.app.show_algorithms):
                continue
            pts = view_polygon(c.pos, c.facing, S.CCTV_FOV, c.view_range(), T, w.blocks_sight, rays=16)
            pygame.draw.polygon(layer, c.cone_color(), [self.camera.world_to_screen(x, y) for x, y in pts])
            any_cone = True
        if any_cone:
            surface.blit(layer, (0, 0))

    def _draw_overlays(self, surface):
        w = self.world
        cam = self.camera
        for h in w.hints:  # 힌트를 먼저 그려야 피해 숫자·말풍선이 힌트 상자에 가려지지 않는다
            h.draw(surface, cam, w.player.pos)
        self._draw_facing(surface)
        for g in w.guards:
            if w.player_can_see(g.pos) or g.state in (F.CHASE, F.SUSPICIOUS, F.SEARCH):
                g.draw_icon(surface, cam, self.t)
        for e in w.effects:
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
            pygame.draw.rect(surface, (90, 230, 140), (sx - 40, sy - 2, int(80 * k), 8))
            text.draw(surface, "시청 중…", (sx, sy - 8), "b", (150, 255, 190), 2, "midbottom", outline=(0, 20, 10))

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
        if p.facing.length_squared() == 0:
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
            pts = view_polygon(g.pos, g.facing, S.GUARD_FOV, g.view_range(), T, w.blocks_sight, rays=20)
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

"""개발자 모드 — 바로바로 시험해 보기 위한 치트 모음 (테스트·발표 준비용).

켜고 끄기: 아무 화면에서나 F12 / 설정 화면의 '개발자 모드' / `python main.py --dev`
켜 두면 저장된다(settings.dev). 켜져 있는 동안 화면 오른쪽 위에 DEV 표시가 뜬다.

메뉴에서
  · 모든 스테이지 해금, 밈 능력 7개 전부 장착 가능
    (저장 파일의 '해금'·'얻은 능력'은 건드리지 않는다 → 끄면 원래 진행 상황 그대로)
게임 중 단축키 (F4 = 목록 보기)
  F5  무적 (안 다치고 안 잡힘)        F6  투명 (간수·CCTV·택시가 못 봄)
  F7  열쇠 전부                        F8  바로 클리어
  F9  능력 쿨타임 없음                 F10 간수 전부 기절 / 보스는 다음 페이즈
  [ ] 게임 속도 ×0.25 ~ ×4             마우스 가운데 버튼(또는 Ctrl+클릭) 그 칸으로 순간이동
치트를 한 번이라도 쓴 판은 별·최고 기록·랭킹·업적을 저장하지 않는다 (진짜 기록이 더러워지지 않게).
"""
import pygame

from src import settings as S
from src.ui import text

SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0)
HELP = [
    ("F4", "이 목록 열기/닫기"),
    ("F5", "무적 (안 다치고 안 잡힘)"),
    ("F6", "투명 (간수·CCTV가 못 봄)"),
    ("F7", "열쇠 전부"),
    ("F8", "바로 클리어"),
    ("F9", "능력 쿨타임 없음"),
    ("F10", "간수 전부 기절 · 보스 다음 페이즈"),
    ("[  ]", "게임 속도 느리게 · 빠르게"),
    ("휠 클릭", "그 칸으로 순간이동 (Ctrl+클릭)"),
    ("F12", "개발자 모드 끄기"),
]


class DevTools:
    """개발자 모드 상태. 앱에 하나만 있고, 다시 하기를 눌러도 켜 둔 치트가 유지된다."""

    def __init__(self):
        self.god = False
        self.invisible = False
        self.no_cooldown = False
        self.speed_i = SPEEDS.index(1.0)
        self.show_help = False

    @property
    def speed(self):
        return SPEEDS[self.speed_i]

    def active_labels(self):
        out = []
        if self.god:
            out.append("무적")
        if self.invisible:
            out.append("투명")
        if self.no_cooldown:
            out.append("쿨0")
        if self.speed != 1.0:
            out.append(f"×{self.speed:g}")
        return out

    # ── 게임 중 ──
    def handle(self, event, scene):
        """PlayScene의 입력을 먼저 본다. 처리했으면 True."""
        w = scene.world
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k == pygame.K_F4:
                self.show_help = not self.show_help
            elif k == pygame.K_F5:
                self.god = not self.god
                w.toast(f"[DEV] 무적 {'켬' if self.god else '끔'}", S.UI_GOLD, 1.2)
            elif k == pygame.K_F6:
                self.invisible = not self.invisible
                if not self.invisible:
                    w.player.invisible = 0.0
                w.toast(f"[DEV] 투명 {'켬' if self.invisible else '끔'}", S.UI_GOLD, 1.2)
            elif k == pygame.K_F7:
                n = dev_all_keys(w)
                w.toast(f"[DEV] 열쇠 +{n}", S.UI_GOLD, 1.2)
            elif k == pygame.K_F8:
                dev_clear(w)
            elif k == pygame.K_F9:
                self.no_cooldown = not self.no_cooldown
                w.toast(f"[DEV] 쿨타임 없음 {'켬' if self.no_cooldown else '끔'}", S.UI_GOLD, 1.2)
            elif k == pygame.K_F10:
                w.toast("[DEV] " + dev_knockout(w), S.UI_GOLD, 1.4)
            elif k == pygame.K_LEFTBRACKET:
                self.speed_i = max(0, self.speed_i - 1)
                w.toast(f"[DEV] 속도 ×{self.speed:g}", S.UI_GOLD, 1.0)
            elif k == pygame.K_RIGHTBRACKET:
                self.speed_i = min(len(SPEEDS) - 1, self.speed_i + 1)
                w.toast(f"[DEV] 속도 ×{self.speed:g}", S.UI_GOLD, 1.0)
            else:
                return False
            w.cheated = True if k not in (pygame.K_F4,) else w.cheated
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and (
                event.button == 2 or (event.button == 1 and pygame.key.get_mods() & pygame.KMOD_CTRL)):
            if dev_teleport(w, scene.camera.screen_to_world(*event.pos)):
                scene.camera.snap(w.player.pos)
                w.cheated = True
            else:
                w.toast("[DEV] 거기는 못 가요 (벽)", S.UI_DIM, 0.8)
            return True
        return False

    def apply(self, world):
        """매 프레임 켜 둔 치트를 세상에 반영한다."""
        world.god = self.god
        if self.god or self.invisible or self.no_cooldown or self.speed != 1.0:
            world.cheated = True
        if self.invisible:
            world.player.invisible = max(world.player.invisible, 0.5)
        if self.no_cooldown:
            for sid in world.cooldowns:
                world.cooldowns[sid] = 0.0

    def draw_help(self, surface):
        if not self.show_help:
            return
        w, h = 560, 44 + len(HELP) * 30
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((10, 10, 18, 220))
        pygame.draw.rect(panel, S.UI_GOLD, panel.get_rect(), 2, border_radius=6)
        x, y = S.WINDOW_WIDTH - w - 16, 92
        surface.blit(panel, (x, y))
        text.draw(surface, "개발자 모드 단축키", (x + 16, y + 8), "b", S.UI_GOLD, 2)
        for i, (key, desc) in enumerate(HELP):
            text.draw(surface, key, (x + 16, y + 38 + i * 30), "b", (255, 230, 150), 2)
            text.draw(surface, desc, (x + 120, y + 38 + i * 30), "m", S.UI_TEXT, 2)


def draw_badge(surface, devtools, in_play):
    """화면 오른쪽 위 DEV 표시 (켜 둔 치트도 같이)."""
    labels = ["DEV"] + devtools.active_labels()
    if in_play and not devtools.show_help:
        labels.append("F4 도움말")
    img = text.render("  ·  ".join(labels), "b", (20, 14, 0), 2)
    r = img.get_rect(topright=(S.WINDOW_WIDTH - 16, 52 if in_play else 12))
    pygame.draw.rect(surface, S.UI_GOLD, r.inflate(16, 8), border_radius=6)
    pygame.draw.rect(surface, (20, 14, 0), r.inflate(16, 8), 2, border_radius=6)
    surface.blit(img, r)


# ── 세상에 거는 치트 (World를 직접 바꾼다; 테스트에서도 바로 부를 수 있게 함수로) ──
def dev_all_keys(world):
    need = sum(1 for d in world.doors if not d.opened)
    world.keys_held += need
    world.cheated = True
    return need


def dev_clear(world):
    if world.status == "playing":
        world.cheated = True
        world.status = "cleared"
        world.audio.play("clear")
        from src.entities.effects import Confetti
        world.effects.append(Confetti(world.player.pos, 60))


def dev_knockout(world):
    """간수를 전부 기절시키고, 택시가 있으면 다음 페이즈로 넘긴다."""
    world.cheated = True
    taxi = world.taxi
    if taxi and taxi.state != "defeated":
        from src.entities.taxi import PHASE_START_HP
        nxt = taxi.phase + 1
        taxi.hp = PHASE_START_HP[nxt] + 1 if nxt in PHASE_START_HP else 1
        if taxi.hit(world):
            world._taxi_defeated()
            return "택시 쓰러뜨림"
        return f"택시 {taxi.phase}페이즈로"
    n = 0
    for g in world.guards:
        if not g.ko and not g.dummy:
            g.damage(g.hp, world)
            n += 1
    return f"간수 {n}명 기절"


def dev_teleport(world, world_pos):
    T = S.TILE_SIZE
    tx, ty = int(world_pos[0] // T), int(world_pos[1] // T)
    if not world.passable(tx, ty):
        return False
    p = world.player
    p.hitbox.center = (int((tx + 0.5) * T), int((ty + 0.5) * T))
    p._origin = pygame.Vector2(p.hitbox.topleft)
    world._update_visible()
    world.cheated = True
    return True

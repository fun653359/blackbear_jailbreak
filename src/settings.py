from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FPS = 60
WINDOW_TITLE = "흑곰의 감옥탈출"

TILE_SIZE = 64

# 원본 그림이 16×32 픽셀이라 정수 배율(×3)로 키워야 픽셀 크기가 고르다
# (기존 54×108은 ×3.375라 픽셀이 들쭉날쭉했음)
PLAYER_SCALE = 3
PLAYER_WIDTH = 16 * PLAYER_SCALE
PLAYER_HEIGHT = 32 * PLAYER_SCALE
PLAYER_WALK_SPEED = 180   # 예전엔 165였지만 반올림 버그로 실제 180으로 움직였다 → 그 느낌 그대로
PLAYER_RUN_SPEED = 240    # 예전 270 → 실제로는 240 (같은 버그). 간수 추격 190보다 빠름

WALK_ANIM_FPS = 7
RUN_ANIM_FPS = 12
IDLE_ANIM_FPS = 1.6

CAMERA_LERP = 6.8
CAMERA_LOOK_Y = 0.56

AMBIENT_LIGHT = (0, 0, 0)
# 플레이어 시야 = 캐릭터 시점: 캐릭터 둘레 360°를 비추고, 벽에 가린 칸은 완전히 어둡게
VISION_SIGHT_COLOR = (250, 228, 200)
VISION_SIGHT_RADIUS = 430        # 빛이 닿는 끝 (약 6.7칸)
VISION_SIGHT_PLATEAU = 0.5       # 이 비율 안쪽은 밝기 그대로, 바깥은 부드럽게 어두워짐
VISION_SEE_RANGE = 352           # 어둠 속 간수·열쇠가 보이는 거리 (5.5칸 — 간수 시야 5칸보다 조금 멀리)
VISION_TURN_SPEED = 18.0         # 마우스 쪽으로 몸(능력 방향)이 도는 속도

PLAYER_LIGHT_COLOR = (70, 58, 48)
PLAYER_LIGHT_RADIUS = 64
TORCH_LIGHT_COLOR = (255, 176, 96)
TORCH_LIGHT_RADIUS = 168
TORCH_CORE_COLOR = (255, 214, 150)
TORCH_CORE_RADIUS = 58
TORCH_DRAW_SIZE = 52
TORCH_HIDDEN_STRENGTH = 0.28

HITBOX_WIDTH = 20
HITBOX_HEIGHT = 14

PLAYER_SHEET = "player.png"
PLAYER_COLS = 4
PLAYER_ROWS = 4
PLAYER_FRAME_W = 128
PLAYER_FRAME_H = 256

TILE_FLOOR_FILE = "tile2.png"
TILE_WALL_FILE = "tile1.png"
TILE_BARS_FILE = "tile3.png"
TORCH_FILE = "torch.png"

HP_BAR_WIDTH = 430
HP_BAR_HEIGHT = 36

# ───────────────────────── 경로 ─────────────────────────
GEN_DIR = ASSETS_DIR / "gen"
SFX_DIR = ASSETS_DIR / "sfx"
FONT_DIR = ASSETS_DIR / "fonts"
SAVE_PATH = ROOT / "save" / "savegame.json"

# ───────────────────────── 플레이어 ─────────────────────────
PLAYER_MAX_HP = 5
PLAYER_INVULN_TIME = 1.2      # 맞은 뒤 무적 시간(초)
ATTACK_RANGE = 1.25           # 공격·기습 거리 (칸)
ATTACK_COOLDOWN = 0.45
INTERACT_RANGE = 1.45         # E 상호작용 거리 (칸) — 옆 칸 어디에 서 있어도 닿게
TV_WATCH_TIME = 2.2          # 방송 장면을 볼 시간 (그동안 못 움직임 → 간수가 오면 위험)

# ───────────────────────── 간수 ─────────────────────────
GUARD_HP = 200                # 피그마: 간수 체력 200
PUNCH_DAMAGE = 20             # Space 주먹
PUNCH_DAMAGE_HELPLESS = 40    # 얼음·기절·혼란 상태 간수에게
GUARD_STEP_RANGE = 8          # 간수 발소리가 들리는 거리 (칸)
GUARD_PATROL_SPEED = 92
GUARD_SEARCH_SPEED = 120
GUARD_CHASE_SPEED = 252       # 흑곰 달리기(240)보다 살짝(5%) 빠름 → 뛰어서는 못 따돌리고, 시야를 끊고 숨어야 한다
GUARD_FOV = 70                # 시야각 (도)
GUARD_VIEW_RANGE = 5.0        # 시야 거리 (칸)
GUARD_ALERT_VIEW_RANGE = 6.5  # 경계 중 시야 거리
GUARD_NEAR_SENSE = 0.75       # 이 거리 안이면 등 뒤여도 눈치챔 (칸)
GUARD_SUSPICION_RATE = 1.4    # 보일 때 의심 게이지 차는 속도 (가까울수록 빠름)
GUARD_SUSPICION_DECAY = 0.4
GUARD_GLIMPSE_AT = 0.15       # 게이지가 이만큼 차면 '?' (의심)
GUARD_LOSE_TIME = 2.2         # 추격 중 이 시간 동안 못 보면 놓침
GUARD_SEARCH_TIME = 4.0
GUARD_REPATH_TIME = 0.25      # BFS 경로 다시 계산 주기
GUARD_STUN_TIME = 1.6         # 등 뒤 공격일 때만 기절
GUARD_FLINCH_TIME = 0.25      # 정면 주먹: 기절 없이 움찔만
GUARD_CATCH_DIST = 0.55       # 추격 간수가 이 거리면 검거 (칸)
RADIO_RANGE = 9.0             # 무전기 호출 범위 (칸)
FREEZE_TIME = 3.5
CONFUSE_TIME = 5.0
BLIND_TIME = 4.0              # '불 좀 꺼줄래'로 앞을 못 보는 시간
TV_STATIC_RANGE = 5           # TV 치지직 소리가 들리는 거리 (칸)

# ── 새 기믹 (스테이지 3·4) ──
CRAWL_SPEED_K = 0.6          # 환풍구 안에서는 기어서 (걷기의 60%), 달리기 불가 → 소리 안 남
CCTV_FOV = 50                # CCTV 시야각
CCTV_RANGE = 5.0             # CCTV 시야 거리 (칸)
CCTV_SPOT_TIME = 1.0         # 이만큼 계속 찍히면 경보 (QA: 0.8초는 너무 빡빡)
CCTV_ALERT_RANGE = 9         # 경보가 울리면 이 거리 안 간수가 출동 (칸) (QA: 14칸이면 맵 전체 간수가 와서 줄임)
CCTV_ALARM_TIME = 3.0        # 경보 불빛이 번쩍이는 시간
CCTV_COOLDOWN = 5.0          # 경보 뒤 다시 울릴 수 있을 때까지

# ───────────────────────── 소음 (BFS 걸음 수) ─────────────────────────
NOISE_RUN = 5
NOISE_RUN_INTERVAL = 0.35
NOISE_DOOR = 3
NOISE_TAKEDOWN = 2
NOISE_PUNCH = 4
NOISE_SLIP = 6
NOISE_ALARM_PLATE = 10

# ───────────────────────── 함정 ─────────────────────────
SPIKE_UP_TIME = 1.1
SPIKE_DOWN_TIME = 1.7
SPIKE_WARN_TIME = 0.35
SLIP_DISTANCE = 2.6           # 칸
SLIP_TIME = 0.35
SLIP_STUN_TIME = 1.6
KNOCK_TIME = 0.3          # 맞고 날아가는 시간 (거리는 그대로, 순간이동 대신 처음 빠르고 점점 느려지게)
KNOCK_HOP = 0.2           # 날아갈 때 붕 뜨는 높이 = 미는 힘 × 이 값 (px)          # 바나나: 미끄러진 뒤 꽈당! 하고 기절해 있는 시간 (초) — 그동안 못 움직임
FAKE_TV_DAMAGE_CHANCE = 0.5   # 나머지 확률은 능력 봉인

# ───────────────────────── 택시 보스 ─────────────────────────
TAXI_HP = 19                   # 1페이즈 4 + 2페이즈 7 + 3페이즈 8 (카운터·패리로 때리기가 빨라져서 3칸 늘림)
TAXI_ROAM_SPEED = 170
TAXI_CHARGE_SPEED = 560
TAXI_CHARGE_SPEED_RAGE = 700  # HP 2 이하
TAXI_WINDUP_TIME = 0.75
TAXI_CRASH_TIME = 2.6
TAXI_ALIGN_TOLERANCE = 0.55   # 같은 줄로 볼 오차 (칸)
TAXI_CHARGE_RANGE = 11        # 칸
TAXI_HITBOX = (116, 52)     # 바퀴·차체에 맞춤 (지붕은 빼고)
TAXI_DRAW_SCALE = 2         # 팀이 그린 택시 128×64 → ×2
TAXI_LINES = ["아 예?", "엄", "줴줴이야", "티원~", "손님, 어디로 모실까요?", "미터기 켭니다~"]

# ───────────────────────── 화면·UI ─────────────────────────
PIXEL = 2                     # UI 도트 한 칸 = 화면 2픽셀
UI_TEXT = (236, 232, 244)
UI_DIM = (150, 156, 190)
UI_GOLD = (255, 214, 92)
UI_RED = (232, 60, 70)
UI_GREEN = (110, 230, 140)
UI_PANEL = (20, 24, 46)
STAGE_LIGHT = {"prison": (0, 0, 0), "outdoor": (118, 118, 150)}  # 기본 어둠 (곱하기 조명)
FOG_MEMORY_LIGHT = (66, 70, 108)  # 한 번 본 곳: 달빛처럼 어둡게 남는 밝기 (간수·아이템은 안 보임)
FOG_UNSEEN_LIGHT = (26, 28, 48)   # 아직 안 가 본 곳: 벽·바닥 윤곽만 아주 희미하게 (빈 화면처럼 안 보이게)
STAGE_GRADE = {1: (255, 242, 228), 2: (226, 236, 255), 3: (230, 250, 246), 4: (255, 232, 226),
               5: (232, 234, 255)}   # 스테이지마다 살짝 다른 색감 (B동 따뜻·복도 차갑게·세탁실 물빛·감시탑 붉게)
NIGHT_LIFT = (9, 10, 24)          # 가장 어두운 곳도 진짜 검정 대신 깊은 남색 (UI 패널과 같은 계열)
FOG_SCALE = 16                    # 시야 경계 부드럽게: 1칸을 16px로 키워 그라데이션 → 4px 계단으로 다시 키움
VISIBLE_RADIUS = 9            # 플레이어 시야 계산 반경 (칸)

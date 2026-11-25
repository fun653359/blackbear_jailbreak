"""레벨 데이터 로더: 글자 지도(ASCII) → 타일 2차원 배열 + 물체 목록.  — 담당: 김태건

지도를 코드가 아니라 글자 그림으로 적어 두면
기획자가 메모장에서 바로 고칠 수 있고, 한눈에 배치가 보인다.

LEGEND (지도 기호)
  #  벽            t  횃불 달린 벽        B  창살 (못 지나가지만 너머가 보임)
  .  바닥          D  뚫린 출입구          L  잠긴 감옥문 (붙어 있는 L은 한 문)
  X  출구          P  플레이어 시작        k  열쇠
  T  진짜 TV       F  가짜 TV              g  간수 (순서대로 STAGE["guards"]와 짝)
  ^  가시 함정     ~  바나나 껍질          a  경보 발판
  ,  아스팔트      -  주차선               =  콘크리트 방벽        C  택시 보스
  v  환풍구 (흑곰만 지나감)  H  숨는 곳 (빨래 바구니)  c  CCTV (순서대로 STAGE["cameras"]와 짝)
  m  밈 짤 카드 (수집품)
"""
from dataclasses import dataclass, field

from src.tiles import ASPHALT, BARRIER, BARS, DOOR, EXIT, FLOOR, LINE, LOCKED, PROP, VENT, WALL

# 기호 → 바닥 타일
TILE_CHARS = {
    "#": WALL, "t": WALL, ".": FLOOR, "B": BARS, "D": DOOR, "L": LOCKED, "X": EXIT,
    ",": ASPHALT, "-": LINE, "=": BARRIER, "v": VENT,
}
# 물체 기호 → (물체 종류, 그 칸 바닥)
ENTITY_CHARS = {"P": "spawn", "k": "key", "T": "tv", "F": "fake_tv", "g": "guard",
                "^": "spikes", "~": "banana", "a": "alarm", "C": "taxi",
                "H": "hide", "c": "cctv", "m": "card"}


@dataclass
class StageData:
    id: int
    name: str
    subtitle: str
    objective: str
    par_time: float
    bgm: str
    theme: str
    tiles: list
    spawn: tuple
    torches: list = field(default_factory=list)
    keys: list = field(default_factory=list)
    doors: list = field(default_factory=list)       # [[(x, y), ...], ...] 붙은 L 묶음
    tvs: list = field(default_factory=list)         # [(x, y, fake, skill_id or None)]
    exits: list = field(default_factory=list)
    guards: list = field(default_factory=list)      # [{"start":(x,y), "route":[...], ...}]
    traps: list = field(default_factory=list)       # [(kind, x, y)]
    taxi: tuple = None
    hints: list = field(default_factory=list)
    hides: list = field(default_factory=list)       # 숨는 곳 [(x, y)]
    cameras: list = field(default_factory=list)     # [{"tile":(x,y), "dir":"down", ...}]
    cards: list = field(default_factory=list)       # [(x, y, 카드 id)]

    @property
    def width(self):
        return len(self.tiles[0])

    @property
    def height(self):
        return len(self.tiles)


class LevelError(ValueError):
    pass


def _group_doors(locked):
    """상하좌우로 붙어 있는 잠긴 문 칸끼리 한 문으로 묶는다 (플러드 필)."""
    left = set(locked)
    groups = []
    while left:
        start = left.pop()
        group = [start]
        stack = [start]
        while stack:
            x, y = stack.pop()
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n in left:
                    left.remove(n)
                    group.append(n)
                    stack.append(n)
        groups.append(sorted(group))
    groups.sort()
    return groups


def parse(stage):
    """STAGE 딕셔너리를 StageData로 바꾼다. 잘못된 지도는 LevelError."""
    rows = stage["map"]
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise LevelError(f"스테이지 {stage['id']}: 줄 길이가 다름")
    floor = ASPHALT if stage.get("theme") == "outdoor" else FLOOR

    tiles, torches, keys, locked = [], [], [], []
    tvs, exits, guard_starts, traps = [], [], [], []
    hides, camera_tiles, cards = [], [], []
    card_ids = list(stage.get("cards", []))
    spawn = taxi = None
    tv_skills = list(stage.get("tv_skills", []))

    for y, row in enumerate(rows):
        line = []
        for x, ch in enumerate(row):
            if ch in TILE_CHARS:
                tile = TILE_CHARS[ch]
                if ch == "t":
                    torches.append((x, y))
                elif ch == "L":
                    locked.append((x, y))
                elif ch == "X":
                    exits.append((x, y))
                line.append(tile)
            elif ch in ENTITY_CHARS:
                kind = ENTITY_CHARS[ch]
                line.append(PROP if kind in ("tv", "fake_tv") else floor)
                if kind == "spawn":
                    spawn = (x, y)
                elif kind == "key":
                    keys.append((x, y))
                elif kind == "tv":
                    tvs.append((x, y, False, tv_skills.pop(0) if tv_skills else None))  # None = 랜덤 능력
                elif kind == "fake_tv":
                    tvs.append((x, y, True, None))
                elif kind == "guard":
                    guard_starts.append((x, y))
                elif kind == "taxi":
                    taxi = (x, y)
                elif kind == "hide":
                    hides.append((x, y))
                elif kind == "cctv":
                    camera_tiles.append((x, y))
                elif kind == "card":
                    if not card_ids:
                        raise LevelError(f"스테이지 {stage['id']}: 카드 m 이 STAGE['cards']보다 많음")
                    cards.append((x, y, card_ids.pop(0)))
                else:
                    traps.append((kind, x, y))
            else:
                raise LevelError(f"스테이지 {stage['id']}: 모르는 기호 {ch!r} ({x},{y})")
        tiles.append(line)

    if spawn is None:
        raise LevelError(f"스테이지 {stage['id']}: 시작 위치 P 없음")
    guard_defs = stage.get("guards", [])
    if len(guard_defs) != len(guard_starts):
        raise LevelError(f"스테이지 {stage['id']}: 간수 g {len(guard_starts)}명, 설정 {len(guard_defs)}개")

    cam_defs = stage.get("cameras", [])
    if len(cam_defs) != len(camera_tiles):
        raise LevelError(f"스테이지 {stage['id']}: CCTV c {len(camera_tiles)}대, 설정 {len(cam_defs)}개")
    cameras = []
    for tile, cdef in zip(camera_tiles, cam_defs):
        c = dict(cdef)
        c["tile"] = tile
        c.setdefault("dir", "down")
        c.setdefault("sweep", 45)
        c.setdefault("period", 4.0)
        cameras.append(c)

    guards = []
    for start, gdef in zip(guard_starts, guard_defs):
        g = dict(gdef)
        g["start"] = start
        g.setdefault("mode", "loop")
        g.setdefault("wait", 1.0)
        g.setdefault("look", [])
        g.setdefault("dummy", False)
        guards.append(g)

    return StageData(
        id=stage["id"], name=stage["name"], subtitle=stage.get("subtitle", ""),
        objective=stage.get("objective", ""), par_time=stage.get("par_time", 120),
        bgm=stage.get("bgm", "bgm_prison"), theme=stage.get("theme", "prison"),
        tiles=tiles, spawn=spawn, torches=torches, keys=keys, doors=_group_doors(locked),
        tvs=tvs, exits=exits, guards=guards, traps=traps, taxi=taxi,
        hints=list(stage.get("hints", [])), hides=hides, cameras=cameras, cards=cards,
    )


def as_ascii(tiles):
    glyphs = {FLOOR: ".", WALL: "#", BARS: "B", DOOR: "D", LOCKED: "L", EXIT: "X",
              ASPHALT: ",", LINE: "-", BARRIER: "=", PROP: "T", VENT: "v"}
    return "\n".join("".join(glyphs.get(c, "?") for c in row) for row in tiles)

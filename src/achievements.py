"""업적(도전과제) 목록과 달성 검사."""
from src.cards import CARD_ORDER
from src.levels import STAGE_COUNT
from src.skills import SKILL_ORDER

ACHIEVEMENTS = [
    ("first_escape", "첫 탈옥", "스테이지 1 클리어"),
    ("ghost", "그림자", "스테이지 2를 한 번도 들키지 않고 클리어"),
    ("pacifist", "무혈 탈출", "스테이지 2를 아무도 처치하지 않고 클리어"),
    ("radios10", "무전기 수집가", "무전기 누적 10개 탈취"),
    ("collector", "밈 수집가", "밈 능력 7종 모두 획득"),
    ("wasted5", "WASTED 단골", "5번 쓰러지기"),
    ("rescue", "구출 완료", "택시기사에게서 여자친구 구출"),
    ("perfect", "완벽주의자", "모든 스테이지 별 3개"),
    ("blindspot", "CCTV 사각지대", "스테이지 4를 CCTV 경보 없이 클리어"),
    ("cards", "짤 수집가", f"밈 짤 카드 {len(CARD_ORDER)}장 모두 모으기"),
]
NAMES = {a[0]: a[1] for a in ACHIEVEMENTS}


def check(save, stage_id=None, world_stats=None, cleared=False):
    """새로 달성한 업적 id 목록 (save에도 기록)."""
    got = save.setdefault("achievements", [])
    stats = save.get("stats", {})
    new = []

    def give(aid):
        if aid not in got:
            got.append(aid)
            new.append(aid)

    if cleared and stage_id == 1:
        give("first_escape")
    if cleared and world_stats is not None and stage_id == 2 and not world_stats.get("spotted"):
        give("ghost")
    if cleared and stage_id == 2 and world_stats is not None and world_stats.get("takedowns", 0) == 0:
        give("pacifist")
    if cleared and stage_id == 4 and world_stats is not None and world_stats.get("cctv_alarms", 0) == 0:
        give("blindspot")
    if all(c in save.get("cards", []) for c in CARD_ORDER):
        give("cards")
    if cleared and stage_id == STAGE_COUNT:
        give("rescue")
    if stats.get("radios", 0) >= 10:
        give("radios10")
    if all(s in save.get("skills", []) for s in SKILL_ORDER):
        give("collector")
    if stats.get("deaths", 0) >= 5:
        give("wasted5")
    stars = save.get("stars", {})
    if all(stars.get(str(i), 0) >= 3 for i in range(1, STAGE_COUNT + 1)):
        give("perfect")
    return new

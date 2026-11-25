"""밈 능력 7종 정의.  (피그마 능력 칸 1·2·3 + 기획서 '7종 예상'을 채운 것)

피그마 1번 고양이 → 냥냥펀치, 2번 몬스터볼 → 포획 그물, 3번 '불 좀 꺼줄래' → 불 좀 꺼줄래.
(사진·캐릭터 그림은 저작권 문제로 쓰지 않고 아이콘을 새로 그렸다)
TV를 보면 아직 없는 능력 중 하나가 랜덤으로 나온다 — 무엇이 나올지 기대하는 맛.
실제 효과는 src/world.py 의 World._skill_* 에 있다.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    desc: str
    cooldown: float


SKILLS = {
    "cat": Skill("cat", "냥냥펀치", "앞쪽 간수에게 80 피해 (멈춘 택시도 때릴 수 있음)", 4.0),
    "capture": Skill("capture", "포획 그물", "마우스 쪽으로 그물 투척. 무전기 없거나 HP 절반 이하면 바로 포획", 10.0),
    "lights": Skill("lights", "불 좀 꺼줄래", "주변 6칸 간수가 4초 동안 앞을 못 봄", 15.0),
    "dash": Skill("dash", "가즈아", "보는 방향으로 3칸 돌진 (돌진 중 피해 무시)", 5.0),
    "invis": Skill("invis", "아싸 모드", "4초 동안 간수 눈에 안 보임", 14.0),
    "freeze": Skill("freeze", "얼음땡", "주변 4칸 간수·택시를 3.5초 얼림", 16.0),
    "confuse": Skill("confuse", "어쩔티비", "가까운 간수(또는 택시)를 5초 동안 헷갈리게 함", 12.0),
}
SKILL_ORDER = ["cat", "capture", "lights", "dash", "invis", "freeze", "confuse"]

# 효과 수치
CAT_DAMAGE = 80
CAT_RANGE = 1.7
NET_DAMAGE = 40
NET_MAX_TILES = 6
LIGHTS_RADIUS = 6.0
DASH_TILES = 3.0
DASH_TIME = 0.18
INVIS_TIME = 4.0
FREEZE_RADIUS = 4.0
CONFUSE_RADIUS = 4.0

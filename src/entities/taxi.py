"""택시기사 보스 — 3페이즈 + 막차 (다크소울 느낌: 예고를 읽으면 피할 수 있고, 욕심내면 맞는다).

체력 19: 1페이즈 4칸 → 2페이즈 7칸 → 3페이즈 8칸(마지막 3칸은 '막차' — 기절 한 번으로는 안 끝난다). 죽으면 도달한 페이즈부터 다시(체크포인트).

[크리에이터 r1 — '피하기만 하는 보스'를 '받아치는 보스'로]
- 기절 도달 보장 기절하면 흑곰 칸에서 BFS로 택시 옆까지 걸음 수를 재고, 기절 시간이 '달려와서 한 대 칠 시간'보다
             짧으면 늘린다(상한 3.6초). 예전엔 엔진 과열(3대)이 평균 11칸 밖에서 1.4초라 3페이즈에서 한 대도 못 때렸다.
- 캐리어 반격 피한 여행 가방은 바닥에 8초 남는다(덱, 최대 4개). 지나가면 줍고(스택, 최대 2개),
             Space를 누르면 마지막에 주운 가방부터 택시에 던진다(6.5칸 안, 0.3초 비행, 택시를 따라감).
             · 예고 중(빵빵 돌진 예고·후진 예고·트렁크·가짜 예고)에 닿으면 '카운터!' — 그 자리에서 기절(1페이즈 2대, 그 뒤 1대).
             · 기절 중이면 한 대(멀리서도 때릴 수 있다). 달리는 중이면 '팅!' 튕겨서 바닥에 떨어진다(다시 주울 수 있음).
             · 카운터를 맞은 택시는 10초 동안 경계(지붕 위 빗금 가방 + 시간 고리): 던지면 받아서 흑곰 발밑으로 되던진다(바닥 원 예고).
- 정면 승부  3페이즈 새 규칙. 길게(1초) 부릉부릉 예고 — 길 테두리가 금색이고, 가까우면 도움닫기로 뒤로 물러난다.
             비키면 벽에 박고 기절(1대). 버티고 서 있다가 흰 원(택시 앞코까지 거리)이 금색 원(패리 창 130px) 안에
             들 때 Space → '정면 승부 승리!' 택시가 뒤집혀 3대 기절(첫 대는 바로). 너무 일찍 누르면 헛손질(0.35초 굳음),
             그대로 치이면 3칸. 예고와 동시에 '피하는 버릇' 쪽 옆 줄로 콜 택시 협공(반대쪽은 비어 있음) → 막아 내면 안전.
             깜빡이로 줄을 맞추려다 방벽에 가리면 2.5초 뒤 재시도(무한 깜빡이 방지). 막차에선 6초마다.
- 컷인       페이즈 전환·막차: 레터박스 + 위쪽 띠에 택시가 쌩 지나가며 페이즈 이름과 '새 규칙' 한 줄.
             카운터·정면 승부·패리·운행 종료: 도장 글자 + 택시 쪽에서 퍼지는 집중선 (play.py _draw_cutin).

[크리에이터 r2 — 너무 쉬워진 것 되돌리기 + 페이즈마다 새로 배우는 것]
- 할증 미터기 2페이즈부터 흑곰이 맞으면 '요금'이 붙어 택시 체력이 찬다 (2페이즈 1칸, 3페이즈 2칸, 페이즈 시작 체력까지만).
             2페이즈부터는 몸통·가방·경적·문짝·콜 택시도 2칸 ('미터기 두 배요~'). 실수가 두 번 아프다.
- 콤보 미리보기 2페이즈 새 규칙: 콤보는 예고 순간 정하고(plan) 택시 밑에 '다음 > 후진 > 드리프트 > 과열'로 보여 준다
             (큐가 화면에 그대로). 읽으면 쉬워지고, 반응만 하면 어렵다.
- 가방 받기  2페이즈 새 몸동작: 피하는 대신 떨어지는 가방 원 '안으로 들어가' 착지 0.25초 전에 Space → 받아서 스택에.
             너무 일찍 누르면 그대로 맞는다 (2칸). 받은 가방은 카운터 탄약.
- 카운터 거리 카운터는 4칸 안에서 던져야 들어간다 (멀면 '힘이 없다'). 던지는 동작 0.12초 굳음 → 받아치기는 위험을 건 보상.
- 뒤차 콜    기절할 때 가끔(2페이즈 50%, 3페이즈 85%) 0.35초 뒤 택시 줄로 콜 택시가 지나간다 (0.7초 예고).
             기절한 택시는 옆구리(위·아래)에서 때려라 — 앞뒤에 붙는 욕심을 벌한다.
- 계열 섞기  같은 계열 위협(줄·차선·범위)은 3번 연속 나오지 않는다 (최근 계열 덱 2칸). 콤보 걷기·패턴 고르기 모두 적용.
- 정면 승부  첫 번째는 혼자 온다(협공·가방·불 없을 때만, 맞아도 2칸). 두 번째부터 협공 + 3칸. 돌진 속도는 860 고정(패리 창 그대로).
- 막차       마지막 3칸이 되면 2.2초 '숨 돌릴 틈'(lastcall: 위협 모두 거둠) → 큰 충격파 → 러시아워. 화면이 붉어지고 비가 굵어지며
             택시 지붕에 '막차' 표시등 (boss_mood.py). 마지막 한 대 = 피니시(멈칫 → 슬로우 모션 → '운행 종료!').

패턴 (모두 '예고 → 공격 → 빈틈' 순서)
- 돌진       같은 줄에 서면 바닥에 빨간 길 → 돌진. 1페이즈는 어디든 박으면 기절(공격 기회).
- 콤보 큐    2페이즈부터는 돌진할 때 콤보 그래프(가중치 방향 그래프)를 걸어 큐(deque)에 담고,
             벽에 박힐 때마다 앞에서 하나씩 꺼낸다. 가방·콜 택시·경적이 돌진 사이에 끼어든다.
             드리프트(옆으로 미끄러지며 다시 겨눔) / 후진 돌진(삐삐삐 → 뒤로 돌진) / 경적.
             큐가 비면 엔진 과열로 기절. 방벽(=)에 박으면 2페이즈는 콤보 한 칸을 건너뛰고(휘청), 3페이즈는 바로 기절.
- 트렁크 짐  멀리 있으면 트렁크를 열고 여행 가방을 던진다. 바닥 원이 다 차면 떨어진다.
             2페이즈부터는 플레이어가 가는 쪽을 미리 노린다(예측 사격).
- 문짝 치기  택시 옆구리(위·아래)에 붙어 있으면 '문 열립니다~' → 문이 활짝 열리며 옆을 친다.
- 경적       앞뒤로 너무 오래 붙어 있으면 동그란 충격파.
- 콜 택시    2페이즈부터 유령 택시가 차선을 쌩 지나간다(3페이즈는 가로+세로 십자). 예고 색: 보라.
- 불 타이어  3페이즈 돌진·후진은 지나간 자리에 1.8초 불길을 남긴다(한 번에 최대 16개, 오래된 것부터 꺼짐).
- ㄱ자 꺾기  3페이즈에 줄을 피해 서 있으면 내 줄 쪽으로 달려와 모퉁이에서 90° 꺾는다 (두 구간 모두 예고).
- 가짜 예고  2페이즈부터 가끔 '빵빵!' 하고 안 온다("낚였죠?"). 단서: 진짜는 빨간 길이 끝까지 차오르고,
             가짜는 60%에서 멈춰 깜빡인다 → 끝까지 보면 낚이지 않는다. 바로 진짜 예고가 짧게 이어진다.
- 깜빡이     줄을 피해 서 있으면(1페이즈 1.5초, 2페이즈 2.6초) 주황 깜빡이를 켜고 옆으로 미끄러져 내 줄로 온 뒤
             정식 예고. 사이에 방벽이 있으면 박으러 가지 않는다.
- 역주행 협공 2페이즈부터 돌진 예고와 동시에, 내가 자주 피하던 쪽 옆 줄로 보라색 콜 택시가 반대로 온다.
             반대쪽은 꼭 비어 있다.
- 빈틈 등급  택시 지붕 위 금색 점 = 이번 기절에 때릴 수 있는 횟수. 엔진 과열 3 · 벽/방벽 2(3페이즈 방벽 1) ·
             그물 1 · 얼음 1(1페이즈 2). 점을 다 쓰면 경적으로 밀쳐낸다.
- 방벽 균열  2페이즈부터 방벽 덩어리는 두 번 박으면 무너진다(HUD에 남은 방벽). 3페이즈 시작 때 무너진 방벽이
             다시 선다(두 번 박으면 무너짐).
- 능력 간파  2페이즈부터 14초 안에 택시에 두 번째로 쓴 능력은 60%, 세 번째는 안 통한다.
- 딜레이     3페이즈는 예고 시간이 매번 달라서 리듬으로 못 피한다(바닥 길이 다 차오르면 출발).
- 막차       마지막 3칸: 모든 패턴이 빨라지고 콤보가 한 단계 길어진다. 러시아워(차선 5줄이 0.3초 간격, 내 줄이 마지막)
             — 출발 순서는 우선순위 큐(heapq), 줄 조합은 BFS로 '안 건너고 피할 칸'이 있는 것만.
공통: 지붕 위 점을 다 쓰면 '비키세요!' 경적으로 밀쳐낸다(욕심 금지). 페이즈가 바뀔 때 큰 충격파.
      모든 경적은 '반응 0.25초 + 원 밖까지 달리는 시간'보다 예고가 길다(fair_windup, 테스트로 확인).
패턴 고르기: 거리·위치에 맞는 후보 중 가중치 랜덤. 방금 쓴 패턴은 최근 기록(deque)을 보고 확률을 낮춘다.
얼음땡·어쩔티비·포획 그물·불 끄기는 계속 통하지만, 페이즈가 오를수록 짧게 걸린다(저항).
"""
import heapq
import math
import random
from collections import deque

import pygame

from src import anim
from src import settings as S
from src.systems.sight import has_line_of_sight
from src.tiles import ASPHALT, BARRIER

T = S.TILE_SIZE
DIRS = [pygame.Vector2(1, 0), pygame.Vector2(-1, 0), pygame.Vector2(0, 1), pygame.Vector2(0, -1)]


# 팀이 그린 택시(128×64, 앞이 왼쪽) 기준 위치 — tools/make_art.py 와 같은 값
WINDOW_AT = (44, 12)        # 운전석 창문 조각을 붙이는 자리 (원본 좌표)
WHEEL_BOTTOM = 52           # 바퀴 아래 끝 (원본 y)
HEADLIGHT = (27, 40)        # 앞 전조등 (원본 좌표)
TAILLIGHT = (99, 35)        # 뒤 빨간 미등 (원본 좌표)
TRUNK = (84, 27)            # 트렁크 뚜껑이 붙는 자리 (원본 좌표, 뚜껑 길이 18)
DOORS = (40, 86)            # 문짝이 있는 x 범위 (원본 좌표)
# 팀이 Aseprite로 그린 주행 4프레임에서 차체가 움직인 양 (원본 px, 앞=왼쪽 기준). 창문·불빛·트렁크가 따라간다
BODY_OFFSETS = ((0, 0), (-2, -1), (-4, 0), (-3, -1))
REV_STATES = ("windup", "rev_wind", "trunk", "door", "honk", "shift", "call")   # 서 있어도 엔진이 부릉부릉

# 페이즈별 수치 (체력이 줄수록 강해진다). windup = (최소, 최대) → 3페이즈는 매번 다르다(딜레이 공격)
PHASES = {
    1: dict(name="영업 중", roam=170, charge=560, windup=(0.75, 0.75), stun=2.2, overheat=2.2,
            feint=0.0, lanes=0, lane_cd=0.0, honk_r=2.3, resist=1.0, drift=0.0, cd=1.1, dmg=1,
            bags=3, bag_cd=6.5, bag_flight=1.0, reverse=0.55, door=0.5, fire=False, pincer=0.0),
    2: dict(name="할증 붙습니다", roam=205, charge=800, windup=(0.42, 0.58), stun=1.5, overheat=1.7,
            feint=0.25, lanes=1, lane_cd=5.0, honk_r=2.4, resist=0.75, drift=0.40, cd=0.3, dmg=2,
            bags=4, bag_cd=7.0, bag_flight=0.9, reverse=0.45, door=0.42, fire=False, pincer=0.7),
    3: dict(name="총알택시", roam=240, charge=1000, windup=(0.40, 0.75), stun=1.25, overheat=1.4,
            feint=0.35, lanes=2, lane_cd=4.2, honk_r=2.6, resist=0.55, drift=0.34, cd=0.2, dmg=2,
            bags=5, bag_cd=6.0, bag_flight=0.85, reverse=0.38, door=0.36, fire=True, pincer=0.75),
}
# 벽에 박힌 뒤 이어지는 콤보 = 가중치 방향 그래프 위를 걷기 (돌진할 때 한 번 걸어서 큐에 담는다).
# 노드: 동작, 간선: (다음 동작, 가중치). 'end'로 가면 끝. 1페이즈는 콤보 없음 → 박으면 바로 기절.
# 가방(trunk)·콜 택시(call)·경적(honk)이 돌진 사이에 끼어 위험이 겹친다. 마지막은 꼭 벽에 박는 동작 → 엔진 과열.
COMBO_GRAPH = {
    2: {"start": [("drift", 3), ("reverse", 2)],
        "drift": [("reverse", 2), ("trunk", 1.5), ("drift", 1), ("end", 2)],
        "reverse": [("drift", 2), ("call", 1.5), ("end", 2)],
        "trunk": [("drift", 2), ("reverse", 1)],
        "call": [("drift", 2), ("reverse", 1)]},
    3: {"start": [("drift", 3), ("reverse", 2)],
        "drift": [("reverse", 2), ("trunk", 1.5), ("call", 1.5), ("honk", 1), ("drift", 1.5), ("end", 1)],
        "reverse": [("drift", 2.5), ("call", 1.5), ("honk", 1), ("end", 1)],
        "trunk": [("drift", 2), ("reverse", 1)],
        "call": [("drift", 2), ("reverse", 1.5)],
        "honk": [("drift", 2), ("reverse", 1)]},
}
COMBO_LEN = {2: 3, 3: 4}           # 콤보 최대 길이 (막차는 +1)
CRASH_MOVES = ("drift", "reverse")  # 벽에 박으며 끝나는 동작
CRASH_STATES_MOVING = ("charge", "drift", "rev_wind", "reverse", "skid")   # 큐가 비어도 '이번이 마지막 동작'인 상태
PHASE_START_HP = {1: S.TAXI_HP, 2: 15, 3: 8}     # 이 체력이 되면 그 페이즈 시작 (1페이즈 4칸 · 2페이즈 7칸 · 3페이즈 8칸)
LAST_STAND_HP = 3                                # 막차: 마지막 3칸 (기절 한 번에 안 끝난다)
LAST_STAND_K = 1.12                              # 막차 속도 배율
PHASE_LINES = {2: "할증 붙습니다~!", 3: "총알택시 모드 갑니다!"}
LINES = {1: S.TAXI_LINES,
         2: ["할증 붙습니다~", "미터기 두 배요~", "콜 들어왔습니다!", "손님, 내리시면 안 돼요~"],
         3: ["안전벨트 매세요!", "신호? 그게 뭔데요", "총알택시 갑니다!", "줴줴이야!!"]}
BAG_LINES = ["짐 빼 드릴게요~!", "트렁크 열어 드릴게요~", "캐리어 받으세요!"]
HONK_WINDUP = 0.7          # 경적 충격파 예고 (페이즈마다 조금씩 짧아짐)
SHIFT_TIME = 1.6           # 페이즈 전환 충격파 예고
HITS_PER_STUN = 2          # 기절 한 번에 때릴 수 있는 횟수 (넘으면 경적으로 밀쳐냄)
CLOSE_LIMIT = 0.9          # 앞뒤로 이 시간보다 오래 붙어 있으면 경적
DOOR_REACH = 76            # 문짝이 닿는 거리 (px)
BAG_RADIUS = 46            # 가방이 떨어지는 원 반지름 (px)
FIRE_GAP = 46              # 불 타이어 자국 간격 (px)
FIRE_LIFE = 1.8            # 불길이 타는 시간 (비평가: 길면 '피함'보다 '갇힘'처럼 느껴짐 → 1.8초 유지)
FIRE_MAX = 16               # 바닥 불길은 최대 이만큼 — 넘치면 가장 오래된 불부터 꺼진다 (맵을 통째로 막지 않게)
FIRE_RADIUS = 24
STUN_STATES = ("crashed", "frozen")
CONTACT_STATES = ("roam", "charge", "confused", "windup", "drift", "feint", "reverse", "rev_wind", "signal", "skid")
# 빈틈 등급: 어떻게 기절시켰느냐에 따라 때릴 수 있는 횟수가 다르다 (위험을 감수할수록 보상이 크다)
HITS_BY_KIND = {"overheat": 3, "wall": 2, "barrier": 2, "net_big": 1, "net": 1}
MOVING_ATTACK = ("windup", "feint", "charge", "drift", "rev_wind", "reverse", "signal")   # 이때 맞힌 그물 = 헛바퀴
SIGNAL_WAIT = {1: 1.5, 2: 2.0, 3: 1.6}
TURN_SKID = 0.12           # ㄱ자 꺾기: 모퉁이에서 끼익 멈칫하는 시간   # 줄을 피해 이만큼 서 있으면 깜빡이 켜고 차선 변경
SKILL_WINDOW = 14.0        # 능력 간파: 이 시간 안에 쓴 능력을 기억한다 (2페이즈부터)
BARRIER_HP = 2             # 방벽은 두 번 박으면 무너진다 (2페이즈부터)


# ── 지루함 고치기 (크리에이터 r1): 기절 도달 보장 · 캐리어 반격 · 정면 승부 ──
STUN_REACH_SPARE = 0.6     # 기절 도달 보장: 흑곰이 BFS 최단 거리로 달려와도 이만큼(초)은 남아 있다
STUN_REACH_MAX = 3.6       # 기절 도달 보장 상한 (초) — 너무 멀면 다 못 와도 어쩔 수 없다
BAG_PICK_LIFE = 8.0        # 떨어진 캐리어가 바닥에 남아 있는 시간 (초)
BAG_PICK_R = 46            # 이만큼(px) 가까이 지나가면 저절로 줍는다
BAG_CARRY_MAX = 2          # 한 번에 들 수 있는 캐리어 수 (스택 — 마지막에 주운 것부터 던진다)
BAG_GROUND_MAX = 4         # 바닥 캐리어 최대 수 (덱 — 넘치면 가장 오래된 것부터 사라짐)
BAG_THROW_RANGE = 6.5      # 캐리어를 던질 수 있는 거리 (칸)
BAG_THROW_FLIGHT = 0.3     # 던진 캐리어가 택시까지 날아가는 시간 (초)
COUNTER_STUN = 1.5         # 카운터(예고 중에 캐리어 명중) 기절 시간 (도달 보장이 더 늘려 줄 수 있음)
COUNTER_STATES = ("windup", "rev_wind", "trunk", "feint")   # 서서 준비하는 순간 = 카운터 기회 (깜빡이·콜은 아님)
COUNTER_HITS = {1: 2, 2: 1, 3: 1}   # 카운터로 기절시켰을 때 때릴 수 있는 횟수 (1페이즈는 배우라고 2대)
CHICKEN_WIND = 1.0         # 정면 승부 예고 (일반 돌진보다 길다 — 읽고 고를 시간)
CHICKEN_RUNUP = 5.5        # 정면 승부 도움닫기: 흑곰과 이 거리(칸)가 될 때까지 예고 중에 뒤로 물러난다
CHICKEN_BACK = 300         # 도움닫기 후진 속도 (px/초)
COUNTER_WARY = 10.0        # 카운터를 맞은 뒤 이 시간(초) 동안은 경계 — 날아오는 캐리어를 받아서 되던진다
CHICKEN_CD = {False: 9.0, True: 6.0}   # 정면 승부 다시 쓰기까지 (막차면 더 자주)
RUSH_CD = 9.0              # 막차 러시아워 다시 쓰기까지 (예전 11초 — 3페이즈를 짧고 굵게)
CHICKEN_RETRY = 2.5        # 깜빡이로 줄을 맞추려다 방벽에 가려 실패하면 이만큼 뒤에 다시 시도
CHICKEN_SPEED = 860       # 정면 승부 돌진 속도 (px/초, 막차면 ×1.12) — 총알택시가 빨라져도 패리 타이밍(약 0.2초)은 그대로
CHICKEN_DMG = 3            # 정면 승부에 그대로 치이면 3칸 (막거나 비키거나 — 어정쩡하면 크게 아프다)
CHICKEN_FIRST_DMG = 2      # 단, 처음 배우는 첫 정면 승부는 2칸 (첫 실수에 HP 60%는 너무 아프다)
PARRY_REACH = 170          # 정면 승부 패리 창: 택시 앞코와 흑곰 사이가 이 거리(px) 안일 때 Space (돌진 560px/s 기준 약 0.3초)
PARRY_WHIFF = 0.35         # 너무 일찍 누르면 헛손질 — 이만큼 굳는다 (초)
HITS_BY_KIND.update({"counter": 1, "parry": 3})   # 카운터(페이즈별 COUNTER_HITS) · 정면 승부 3대 (패리 순간 1대 포함)


# ── 크리에이터 r2: 너무 쉬워진 것 되돌리기 (실수는 더 아프게 · 욕심은 벌하게) ──
SURCHARGE_FROM = 2         # 할증 미터기: 이 페이즈부터 흑곰이 맞으면 택시 체력이 찬다
SURCHARGE_HEAL = {2: 1, 3: 1}   # 한 번 맞을 때 차는 택시 체력 (페이즈 시작 체력 / 막차 3칸을 넘지 않는다)
#   3페이즈 +2는 '맞으면 내 HP 40% + 보스 회복' 이중 처벌이라 초보일수록 길어졌다(비평가 r3) → +1
SURCHARGE_SIGN_TIME = 2.5  # 할증 직후 지붕 표시등에 '할증 +N'이 떠 있는 시간 (왜 체력이 찼는지 보이게)
COMBO_PINCER = {2: 0.5, 3: 0.6}   # 콤보 중 드리프트·후진에 협공 콜 택시를 붙일 확률 (그 뒤 _pincer 확률을 한 번 더 굴림)
STUN_CALL = {2: 0.5, 3: 0.85}      # 기절 '뒤차 콜': 기절할 때 이 확률로 택시 줄(가로 또는 세로)에 콜 택시가 지나간다
STUN_CALL_DELAY = 0.35     # 기절하고 이만큼 뒤에 예고가 뜬다 (달려오는 중에 보인다)
STUN_CALL_WARN = 0.7       # 뒤차 콜 예고 시간 (반응 0.25 + 택시 옆 줄에서 한 칸 비키기 0.3초보다 넉넉히)
COMBO_NAMES = {"drift": ("드리프트", (255, 120, 100)), "reverse": ("후진", (255, 120, 100)),
               "trunk": ("가방", (240, 200, 150)), "call": ("콜", (170, 180, 255)), "honk": ("경적", (255, 190, 90)),
               "end": ("과열", (255, 214, 70))}   # 콤보 큐 미리보기 글자와 색 (예고 색 규칙과 같은 계열)
COMBO_STATES = ("charge", "drift", "rev_wind", "reverse", "trunk", "trunk_out", "call", "honk", "skid")
# 위협 계열: 줄(돌진·드리프트·후진) / 차선(콜 택시·러시아워) / 범위(가방·경적·문짝). 같은 계열은 3번 연속 나오지 않는다
THREAT_FAMILY = {"windup": "line", "drift": "line", "rev_wind": "line", "call": "lane",
                 "trunk": "area", "honk": "area", "door": "area"}
CHOICE_FAMILY = {"door": "area", "charge": "line", "chicken": "line", "lanes": "lane", "rush": "lane", "bags": "area"}
MOVE_FAMILY = {"drift": "line", "reverse": "line", "trunk": "area", "call": "lane", "honk": "area"}
CATCH_FROM = 2             # 가방 받아치기(2페이즈 새 몸동작): 떨어지는 가방 원 안에 '들어가서' 착지 직전 Space
CATCH_WINDOW = 0.25        # 착지 이 시간(초) 안에 Space를 눌렀으면 받는다 (원이 다 차오르는 순간 — 너무 일찍 누르면 맞는다)
COUNTER_RANGE = 4.0        # 카운터는 이 거리(칸) 안에서 던져야 들어간다 — 멀리서 던지면 힘없이 튕김 (받아치기는 위험을 건 보상)
BAG_THROW_BUSY = 0.12      # 던지는 동작 동안 못 움직이는 시간 (초)
LASTCALL_TIME = 2.2        # 막차 직전 숨 돌릴 틈 (초) — 위협이 하나도 없고, 그동안 화면이 막차 분위기로 바뀐다
SMALL_DMG_FROM = 2         # 이 페이즈부터 자잘한 공격(가방·경적·문짝·몸통)도 BULLET_DMG칸 ('미터기 두 배요~')
BULLET_DMG = 2             # 3페이즈 '총알택시': 가방·경적·문짝 같은 자잘한 공격도 2칸 (불길은 1칸 그대로)

_FX_CACHE = {}
LINE_FAIR = 0.40          # 줄로 오는 공격(돌진·드리프트·후진)의 예고 하한: 반응 0.25초 + 줄 밖으로 비키는 시간
# 예고 색 규칙: 돌진·후진 = 빨강 / 콜 택시(유령 차선) = 보라 / 러시아워 = 자홍 / 문짝 = 노랑 / 경적 = 주황 고리 / 불 = 불꽃
LANE_COLORS = {"call": ((80, 90, 255), (160, 175, 255)), "rush": ((255, 40, 200), (255, 160, 235))}   # 콜 = 파란 보라
FAIR_REACT = 0.25          # 사람 반응 시간 (봇 BOSS_REACT와 같은 값)
FAIR_GAP = 40              # 경적이 터질 때 흑곰이 택시 중심에서 최소 이만큼은 떨어져 있다 (차체 반쪽)


def fair_windup(radius_tiles):
    """공정한 예고 시간 = 반응 시간 + 원 밖까지 달려 나가는 시간. '예고를 읽으면 피할 수 있다'를 숫자로 보장."""
    return FAIR_REACT + max(0.0, radius_tiles * T - FAIR_GAP) / S.PLAYER_RUN_SPEED


class GhostLane:
    """'콜 택시' 유령 차선: 바닥에 빨간 줄로 예고 → 반투명 택시가 끝에서 끝까지 쌩 지나간다."""
    SPEED = 1700

    def __init__(self, axis, index, forward, warn, size, rush=False):
        self.rush = rush            # 막차 러시아워 차선 (자홍색)
        self.axis = axis            # "row"(가로로 달림) / "col"(세로로 달림)
        self.index = index          # 몇 번째 줄/칸
        self.forward = forward      # +1: 오른쪽·아래로, -1: 왼쪽·위로
        self.warn = warn
        self.t = 0.0
        self.length = size[0] * T if axis == "row" else size[1] * T
        self.along = -160.0 if forward > 0 else self.length + 160.0
        self.hit_done = False
        self.done = False

    @property
    def active(self):
        return self.t >= self.warn

    @property
    def center(self):
        return (self.index + 0.5) * T

    def rect(self):
        w, h = S.TAXI_HITBOX
        if self.axis == "col":                 # 세로로 달리는 택시는 판정도 세로로 (옆 칸까지 치지 않게)
            w, h = h, w
        r = pygame.Rect(0, 0, w, h)
        r.center = (self.along, self.center) if self.axis == "row" else (self.center, self.along)
        return r

    def danger_rect(self, width_px, height_px):
        """예고 줄이 덮는 영역 (월드 좌표) — 실제 판정과 같은 폭."""
        _, h = S.TAXI_HITBOX
        if self.axis == "row":
            return pygame.Rect(0, self.center - h // 2, width_px, h)
        return pygame.Rect(self.center - h // 2, 0, h, height_px)

    def update(self, dt):
        self.t += dt
        if self.active:
            self.along += self.forward * self.SPEED * dt
            if self.along < -200 or self.along > self.length + 200:
                self.done = True


class Luggage:
    """트렁크에서 던진 여행 가방: 포물선으로 날아가 바닥 원 한가운데 떨어진다."""

    def __init__(self, start, target, delay, flight):
        self.start = pygame.Vector2(start)
        self.target = pygame.Vector2(target)
        self.delay = delay          # 트렁크에서 차례로 튀어나온다
        self.flight = flight
        self.t = 0.0
        self.radius = BAG_RADIUS
        self.color = random.choice(((214, 92, 80), (90, 150, 220), (120, 190, 110), (230, 170, 60), (170, 110, 200)))
        self.landed = False
        self.done = False

    @property
    def progress(self):
        return anim.clamp01((self.t - self.delay) / self.flight)

    @property
    def warn_k(self):
        """바닥 원이 차오르는 정도 (0 → 1이면 떨어짐)."""
        return anim.clamp01(self.t / (self.delay + self.flight))

    @property
    def flying(self):
        return self.t >= self.delay and not self.landed

    def ground(self):
        return self.start.lerp(self.target, anim.ease_in_out_sine(self.progress))

    def height(self):
        return math.sin(math.pi * self.progress) * 150

    def update(self, dt):
        self.t += dt
        if not self.landed and self.t >= self.delay + self.flight:
            self.landed = True
            return True             # 방금 떨어짐
        return False


class Fire:
    """불 타이어 자국: 잠깐 타오르는 불길."""

    def __init__(self, pos):
        self.pos = pygame.Vector2(pos)
        self.t = 0.0
        self.life = FIRE_LIFE
        self.radius = FIRE_RADIUS
        self.seed = random.random() * 10

    @property
    def done(self):
        return self.t >= self.life

    @property
    def hot(self):
        return 0.12 <= self.t < self.life - 0.2


class DroppedBag:
    """바닥에 떨어진 캐리어 — 흑곰이 지나가면 주워서 택시에 되던질 수 있다."""

    def __init__(self, pos, color):
        """pos: 떨어진 자리(월드 좌표), color: 가방 색 (던진 가방과 같은 색 그대로)."""
        self.pos = pygame.Vector2(pos)
        self.color = color
        self.t = 0.0

    @property
    def done(self):
        """바닥에 너무 오래 있었으면 사라진다."""
        return self.t >= BAG_PICK_LIFE


class ThrownBag:
    """흑곰이 던진 캐리어: 택시를 따라가며(유도) 포물선으로 날아가 BAG_THROW_FLIGHT초 뒤에 닿는다."""

    def __init__(self, start, color):
        """start: 던진 자리(흑곰 발밑), color: 가방 색."""
        self.start = pygame.Vector2(start)
        self.color = color
        self.t = 0.0
        self.done = False

    @property
    def progress(self):
        """0(던짐) → 1(도착)."""
        return anim.clamp01(self.t / BAG_THROW_FLIGHT)

    def ground(self, target):
        """지금 그림자 위치 — 시작점에서 택시 쪽으로 (택시가 움직이면 따라간다)."""
        return self.start.lerp(target, anim.ease_in_out_sine(self.progress))

    def height(self):
        """포물선 높이 (px)."""
        return math.sin(math.pi * self.progress) * 90


_BAG_IMAGES = {}


def coin_image():
    """할증 동전 (코드로 그린 작은 금화) — 흑곰이 맞으면 택시 미터기로 날아간다."""
    img = _FX_CACHE.get("coin")
    if img is None:
        img = pygame.Surface((22, 22), pygame.SRCALPHA)
        pygame.draw.circle(img, (60, 30, 0), (11, 11), 11)            # 테두리
        pygame.draw.circle(img, (255, 200, 40), (11, 11), 9)          # 금화
        pygame.draw.circle(img, (255, 240, 150), (9, 8), 3)           # 반짝
        pygame.draw.line(img, (150, 90, 0), (11, 6), (11, 16), 2)     # ₩ 대신 세로줄 하나 (작아서 글자는 안 보임)
        _FX_CACHE["coin"] = img
    return img


def _bag_image(color):
    """여행 가방 그림 (색마다 한 번만 만든다): 몸통 + 손잡이 + 띠."""
    img = _BAG_IMAGES.get(color)
    if img is None:
        img = pygame.Surface((34, 30), pygame.SRCALPHA)
        dark = tuple(max(0, c - 70) for c in color)
        pygame.draw.rect(img, (20, 16, 14), (2, 7, 30, 21), border_radius=4)
        pygame.draw.rect(img, color, (4, 9, 26, 17), border_radius=3)
        pygame.draw.rect(img, dark, (4, 20, 26, 6), border_radius=3)
        pygame.draw.rect(img, (250, 240, 220), (15, 9, 4, 17))                   # 띠
        pygame.draw.rect(img, (20, 16, 14), (11, 1, 12, 8), 3, border_radius=3)  # 손잡이
        _BAG_IMAGES[color] = img
    return img


class Taxi:
    def __init__(self, tile, frames_right, frames_left, window_right=None, window_left=None):
        self.frames_right = frames_right
        self.frames_left = frames_left
        self.fire_frames = None          # 팀이 그린 불길 3프레임 (World가 넣어 줌)
        self.window_right = window_right or []
        self.window_left = window_left or []
        self.talk_t = 0.0        # 말하는 중 남은 시간 (창문이 내려감)
        self.window = 0.0        # 창문 열린 정도 0~1
        w, h = S.TAXI_HITBOX
        self.rect = pygame.Rect(0, 0, w, h)
        self.rect.center = ((tile[0] + 0.5) * T, (tile[1] + 0.5) * T)
        self._origin = pygame.Vector2(self.rect.topleft)
        self.hp = S.TAXI_HP
        self.state = "intro"
        self.timer = 1.6
        self.total = 1.6         # 지금 상태의 처음 시간 (예고 그림용)
        self.dir = pygame.Vector2(1, 0)
        self.right = True
        self.anim_t = 0.0
        self.line_timer = 1.0
        self.charge_cd = 1.5     # 다음 패턴을 고르기까지 (생각하는 시간)
        self.flash = 0.0
        self.blind = 0.0         # '불 좀 꺼줄래' — 플레이어를 조준하지 못함
        self.phase = 1
        self.last_stand = False  # 막차 (마지막 3칸)
        self.combo = 0           # 이번 콤보에서 벽에 박은 횟수
        self.combo_total = 1
        self.queue = deque()     # ★ 콤보 큐: 벽에 박을 때마다 앞에서 하나씩 꺼낸다
        self.recent = deque(maxlen=3)   # ★ 최근에 쓴 패턴 (같은 패턴만 반복하지 않게)
        self.feint = False       # 이번 예고는 가짜?
        self.stun_kind = None    # "wall" / "barrier" / "overheat" / "net"
        self.stun_hits = 0
        self.close_t = 0.0       # 플레이어가 앞뒤로 바짝 붙어 있던 시간
        self.side_t = 0.0        # 플레이어가 옆구리에 붙어 있던 시간
        self.honk_r = 0.0        # 지금 준비 중인 충격파 반지름 (칸)
        self.honk_dmg = 1
        self.lane_cd = 0.0
        self.bag_cd = 3.0
        self.door_cd = 0.0
        self.lanes = []
        self.bags = []
        self.fires = deque(maxlen=FIRE_MAX)   # ★ 오래된 불이 앞에서 저절로 밀려나는 덱
        self.fire_acc = 0.0
        self.lane_size = (26, 16)
        self.decide = 1.0        # 배회 방향 다시 고르기까지
        self.drift_axis = None           # 드리프트: 시작할 때 고정한 돌진 축과 목표 지점
        self.drift_to = None
        self.anim_t_defeat = 0.0
        self.unaligned_t = 0.0   # 플레이어가 돌진 줄을 피해 서 있던 시간 → 길면 깜빡이 차선 변경
        self.dodges = deque(maxlen=6)    # ★ 최근 돌진을 플레이어가 어느 쪽(+1/-1)으로 피했나 (슬라이딩 윈도)
        self.skill_log = deque()         # ★ 최근 SKILL_WINDOW초 안에 맞은 능력 시각 (오래된 건 앞에서 버림)
        self.barrier_of = None           # 방벽 칸 → 덩어리 번호 (BFS로 처음 박을 때 만든다)
        self.barrier_hp = {}             # 덩어리 번호 → 남은 내구도
        self.broken = []                 # 무너진 방벽 덩어리들 [(번호, [칸...])] — 3페이즈 시작 때 다시 세운다
        self.rebuild = []                # 다시 세우기를 기다리는 덩어리 (그 자리에 누가 서 있으면 비킬 때까지)
        self.punish = False              # 지금 경적이 '비키세요!' 밀쳐내기인가 (능력으로 못 끊음)
        self.turn = None                 # ㄱ자 꺾기 계획 (모퉁이, 꺾은 뒤 방향, 꺾은 뒤 길) — 예고 순간 고정
        self.timeline = []               # ★ 러시아워 출발 시간표: 우선순위 큐(heapq) (출발 시각, 순번, 줄)
        self.rush_seq = 0
        self.rush_cd = 0.0
        self.rush_pending = False        # 막차 충격파가 끝나면 러시아워 시작
        self.rush_count = 0
        self.ground_bags = deque(maxlen=BAG_GROUND_MAX)   # ★ 바닥 캐리어: 넘치면 가장 오래된 것부터 밀려나는 덱
        self.thrown = []                 # 흑곰이 던져서 날아가는 캐리어들
        self.chicken = False             # 지금 예고·돌진이 '정면 승부'인가 (패리 가능)
        self.chicken_cd = 4.0
        self.counters = 0                # 카운터 성공 횟수 (통계·연출용)
        self.wary = 0.0                  # 경계 남은 시간: 0보다 크면 캐리어를 받아 낸다
        self.parries = 0                 # 정면 승부 패리 성공 횟수
        self.surcharge_fx = 0.0          # 할증으로 체력이 찬 직후 번쩍임
        self.surcharge_sign = 0.0        # 지붕 표시등 '할증 +N' 남은 시간
        self.stun_call = None            # 기절 '뒤차 콜' 남은 시간 (None이면 이번 기절엔 없음)
        self.threats = deque(maxlen=2)   # ★ 최근 위협 계열 두 개 (같은 계열 3연속 금지)
        self.plan = None                 # ★ 예고 순간 미리 걸어 둔 콤보 (돌진이 시작되면 큐로 옮긴다 → 예고 때부터 보여 줌)

    # ── 기본 정보 ──
    @property
    def pos(self):
        return pygame.Vector2(self.rect.center)

    @property
    def tile(self):
        return (self.rect.centerx // T, self.rect.centery // T)

    @property
    def vulnerable(self):
        return self.state in STUN_STATES

    @property
    def moving(self):
        return self.state in ("roam", "charge", "confused", "reverse")

    @property
    def rage(self):
        return self.phase >= 3

    @property
    def cfg(self):
        return PHASES[self.phase]

    @property
    def k(self):
        """막차면 모든 게 조금 빨라진다."""
        return LAST_STAND_K if self.last_stand else 1.0

    @property
    def phase_name(self):
        return "막차" if self.last_stand else PHASES[self.phase]["name"]

    @property
    def move_dir(self):
        """지금 실제로 움직이는(또는 움직일) 방향. 후진이면 앞의 반대."""
        return -self.dir if self.state in ("reverse", "rev_wind") else pygame.Vector2(self.dir)

    @staticmethod
    def _phase_for(hp):
        return 3 if hp <= PHASE_START_HP[3] else 2 if hp <= PHASE_START_HP[2] else 1

    def start_at_phase(self, phase):
        """체크포인트: 죽었던 페이즈부터 다시 시작."""
        self.phase = phase
        self.hp = PHASE_START_HP[phase]
        self.lane_cd = 3.0

    def _set(self, state, timer):
        fam = THREAT_FAMILY.get(state)
        if fam is not None and state != self.state and self.state != "feint":   # 가짜 예고 뒤 진짜 예고는 같은 공격
            self._note_threat(fam)
        self.state, self.timer, self.total = state, timer, max(1e-6, timer)

    def _note_threat(self, fam):
        """위협 하나를 기록한다 (최근 계열 2개만 남는 슬라이딩 윈도 덱). 통계 도구가 이 함수를 엿본다."""
        self.threats.append(fam)

    def _trim_queue(self):
        """콤보 큐 앞에서 '같은 계열 3연속'이 될 동작을 빼낸다 (방벽 휘청으로 한 칸 건너뛰면 줄→줄→줄이 될 수 있어서).
        남은 동작이 있으면 True."""
        while self.queue and not self._family_ok(MOVE_FAMILY[self.queue[0]]):
            self.queue.popleft()                         # 큐 앞(다음 동작)을 버린다
        return bool(self.queue)

    def _family_ok(self, fam):
        """같은 계열 위협 3연속 금지: 최근 두 위협이 모두 fam이면 False (줄 → 줄 → 줄 같은 뻔한 반복을 막는다)."""
        return not (len(self.threats) == 2 and all(f == fam for f in self.threats))

    def _move(self, tilemap, dx, dy):
        hit = False                     # 플레이어와 같은 방식: 막혔을 때만 소수점 위치를 맞춘다
        self._origin.x += dx
        self.rect.x = round(self._origin.x)
        if tilemap.collide_x(self.rect, dx):
            hit = True
            self._origin.x = self.rect.x
        self._origin.y += dy
        self.rect.y = round(self._origin.y)
        if tilemap.collide_y(self.rect, dy):
            hit = True
            self._origin.y = self.rect.y
        return hit

    def _set_dir(self, d):
        self.dir = pygame.Vector2(d)
        if d.x > 0:
            self.right = True
        elif d.x < 0:
            self.right = False

    def _hit_barrier(self, tilemap, d=None):
        """방금 박은 곳이 방벽(=)인가? 진행 방향으로 조금 내민 상자에 걸리는 칸을 본다."""
        d = self.move_dir if d is None else d
        probe = self.rect.move(round(d.x * 6), round(d.y * 6))
        for ty in range(probe.top // T, probe.bottom // T + 1):
            for tx in range(probe.left // T, probe.right // T + 1):
                if tilemap.get(tx, ty) == BARRIER and probe.colliderect((tx * T, ty * T, T, T)):
                    return (tx, ty)
        return None

    def _barrier_groups(self, tm):
        """방벽 칸을 BFS(덱)로 묶어 덩어리마다 번호를 붙인다 — 덩어리 단위로 금이 가고 무너진다."""
        self.barrier_of, self.barrier_hp, gid = {}, {}, 0
        for y in range(tm.height):
            for x in range(tm.width):
                if tm.get(x, y) != BARRIER or (x, y) in self.barrier_of:
                    continue
                q = deque([(x, y)])
                self.barrier_of[(x, y)] = gid
                while q:
                    cx, cy = q.popleft()
                    for n in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if tm.get(*n) == BARRIER and n not in self.barrier_of:
                            self.barrier_of[n] = gid
                            q.append(n)
                self.barrier_hp[gid] = BARRIER_HP
                gid += 1

    def _damage_barrier(self, world, tm, tile):
        """2페이즈부터: 박힌 방벽 덩어리에 금이 가고, 두 번째에 무너진다 (유인할 자리가 줄어든다)."""
        if self.barrier_of is None:
            self._barrier_groups(tm)
        gid = self.barrier_of.get(tile)
        if gid is None:
            return
        self.barrier_hp[gid] -= 1
        if self.barrier_hp[gid] > 0:
            world.on_barrier_crack(self, [t for t, g in self.barrier_of.items() if g == gid])
            return
        tiles = [t for t, g in self.barrier_of.items() if g == gid]
        for t in tiles:
            tm.set_tile(t[0], t[1], ASPHALT)
            del self.barrier_of[t]
        self.broken.append((gid, tiles))
        world.on_barrier_break(self, tiles)

    def barrier_status(self):
        """(서 있는 방벽 덩어리 수, 전체 덩어리 수) — HUD에 보여 준다. 아직 안 셌으면 None."""
        if self.barrier_hp is None or not self.barrier_hp:
            return None
        return len(self.barrier_hp) - len(self.broken), len(self.barrier_hp)

    def _try_rebuild(self, world):
        """무너진 방벽 다시 세우기: 흑곰·택시와 겹치지 않는 덩어리만 (안 그러면 벽 속에 갇힌다)."""
        tm = world.tilemap
        keep = []
        for gid, tiles in self.rebuild:
            rects = [pygame.Rect(x * T, y * T, T, T) for x, y in tiles]
            if any(r.colliderect(world.player.hitbox) or r.colliderect(self.rect) for r in rects):
                keep.append((gid, tiles))
                continue
            for x, y in tiles:
                tm.set_tile(x, y, BARRIER)
                self.barrier_of[(x, y)] = gid
            self.barrier_hp[gid] = BARRIER_HP         # 3페이즈: 새 방벽 (두 번 박으면 무너진다)
            world.on_barrier_rebuilt(self, tiles)
        self.rebuild = keep

    def cracked_barriers(self):
        """금이 간(한 번 남은) 방벽 칸들 — 바닥 그림에서 균열을 그린다."""
        if not self.barrier_of:
            return []
        return [t for t, g in self.barrier_of.items() if self.barrier_hp.get(g, BARRIER_HP) < BARRIER_HP]

    def _aligned(self, world):
        """플레이어가 같은 가로줄/세로줄에 있고 사이가 트여 있으면 그쪽 방향."""
        p = world.player.feet
        c = self.pos
        tol = S.TAXI_ALIGN_TOLERANCE * T
        if world.player.invisible > 0 or self.blind > 0:
            return None
        if abs(p.y - c.y) < tol and abs(p.x - c.x) < S.TAXI_CHARGE_RANGE * T:
            d = pygame.Vector2(1 if p.x > c.x else -1, 0)
        elif abs(p.x - c.x) < tol and abs(p.y - c.y) < S.TAXI_CHARGE_RANGE * T:
            d = pygame.Vector2(0, 1 if p.y > c.y else -1)
        else:
            return None
        if not has_line_of_sight(self.tile, world.player.tile, world.blocks_sight):
            return None
        return d

    def _aim_axis(self, world):
        """연속 돌진·페인트 뒤: 플레이어 쪽으로 더 가까운 줄을 골라 그 방향으로 겨눈다."""
        p, c = world.player.feet, self.pos
        if self.blind > 0 or world.player.invisible > 0:
            return random.choice(DIRS)
        horiz = pygame.Vector2(1 if p.x > c.x else -1, 0)
        vert = pygame.Vector2(0, 1 if p.y > c.y else -1)
        first, second = (horiz, vert) if abs(p.y - c.y) <= abs(p.x - c.x) else (vert, horiz)
        for d in (first, second):          # 바로 앞이 막혀 있으면 다른 축
            if not world.tilemap.collide_x(self.rect.move(round(d.x * 8), 0), d.x) and \
               not world.tilemap.collide_y(self.rect.move(0, round(d.y * 8)), d.y):
                return d
        return first

    def charge_path(self, tilemap, d=None, start=None):
        """돌진 예고용: 그 방향으로 벽에 닿을 때까지의 직사각형 (월드 좌표).
        ㄱ자 꺾기 중이면 첫 구간은 모퉁이까지만. start: 그 자리(Rect)에서 출발한다고 치고 계산."""
        if d is None and start is None and self.turn is not None and self.state != "reverse":
            corner = self.rect.copy()
            corner.center = (round(self.turn[0].x), round(self.turn[0].y))
            return self.rect.union(corner)
        d = self.move_dir if d is None else d
        r = (start or self.rect).copy()
        base = r.copy()
        step = pygame.Vector2(d) * 16
        for _ in range(120):
            n = r.move(round(step.x), round(step.y))
            if any(n.colliderect(s) for s in tilemap.solids_near(n)):
                break
            r = n
        return base.union(r)

    def door_rects(self):
        """문짝이 활짝 열리며 치는 곳: 차 옆구리 위·아래."""
        k = S.TAXI_DRAW_SCALE
        w = (DOORS[1] - DOORS[0]) * k
        x = self.rect.centerx - w // 2
        return [pygame.Rect(x, self.rect.top - DOOR_REACH, w, DOOR_REACH),
                pygame.Rect(x, self.rect.bottom, w, DOOR_REACH)]

    def danger_zones(self, tilemap, react=0.0):
        """지금 패턴이 덮는 곳 ([사각형], [(중심, 반지름)]). 예고 그림과 QA 봇이 같이 쓴다.
        react: 예고가 뜬 뒤 이만큼 지나야 '보인' 것으로 친다 (사람 반응 시간)."""
        W, H = tilemap.width * T, tilemap.height * T
        seen = self.total - self.timer >= react
        rects = [lane.danger_rect(W, H) for lane in self.lanes if not lane.done and lane.t >= react]
        circles = [(bag.target, bag.radius) for bag in self.bags if not bag.landed and bag.t >= react]
        circles += [(f.pos, f.radius + 10) for f in self.fires if not f.done]
        st = self.state
        if st in ("charge", "reverse") or (st in ("windup", "drift", "rev_wind") and seen):
            rects.append(self.charge_path(tilemap))
            if self.turn is not None and st in ("windup", "charge"):
                rects.append(self.turn[2])                      # ㄱ자: 꺾은 뒤 길까지
        if st == "skid":
            rects.append(self.charge_path(tilemap))
        if st in ("roam", "signal", "confused"):
            rects.append(self.rect.inflate(12, 12))           # 돌아다니는 몸통 (부딪히면 아프다)
        if st == "door_hit" or (st == "door" and seen):
            rects += self.door_rects()
        if st in ("honk", "shift") and seen:
            circles.append((self.pos, self.honk_r * T))
        return rects, circles

    # ── 외부에서 거는 효과 ──
    def _skill_k(self):
        """능력 간파 (2페이즈부터): 최근 SKILL_WINDOW초 안에 두 번째로 맞은 능력은 효과 60%, 세 번째는 무효.
        덱의 앞(가장 오래된 기록)부터 시간이 지난 것을 버리는 슬라이딩 윈도."""
        while self.skill_log and self.anim_t - self.skill_log[0] > SKILL_WINDOW:
            self.skill_log.popleft()
        k = (1.0, 0.6, 0.0)[min(len(self.skill_log), 2)] if self.phase >= 2 else 1.0
        if k > 0:
            self.skill_log.append(self.anim_t)
        return k

    def _unbreakable(self):
        """'비키세요!' 밀쳐내기 경적·페이즈 전환·막차 준비 중에는 능력이 안 통한다 (욕심 금지를 능력으로 끊지 못하게)."""
        return self.state in ("defeated", "shift", "lastcall") or (self.state == "honk" and self.punish)

    def freeze(self):
        """얼음땡. 통했으면 True (간파당하면 False)."""
        if self._unbreakable():
            return False
        k = self._skill_k()
        if k <= 0:
            return False
        self._set("frozen", S.FREEZE_TIME * self.cfg["resist"] * k)
        self.stun_kind, self.stun_hits = "frozen", 0
        self.queue.clear()
        return True

    def confuse(self):
        if self._unbreakable():
            return False
        k = self._skill_k()
        if k <= 0:
            return False
        self._set("confused", S.CONFUSE_TIME * self.cfg["resist"] * k)
        self._set_dir(random.choice(DIRS))
        self.queue.clear()
        return True

    def net(self):
        """포획 그물. 돌진 예고·돌진 중에 맞히면 헛바퀴(크게 기절, 두 대), 그냥 던지면 0.7초 엉킴(한 대)."""
        if self._unbreakable():
            return False
        k = self._skill_k()
        if k <= 0:
            return False
        big = self.state in MOVING_ATTACK
        self._set("crashed", (1.5 * self.cfg["resist"] + 0.3) * k if big else 0.7)
        self.stun_kind, self.stun_hits = ("net_big" if big else "net"), 0
        self.queue.clear()
        return True

    # ── 기절 도달 보장 ──
    def _reach_time(self, world):
        """흑곰이 택시 옆(주먹이 닿는 곳)까지 달려오는 데 걸리는 시간(초).
        BFS(너비 우선 탐색)로 흑곰 칸에서 모든 칸까지 걸음 수를 구하고, 택시 둘레 칸 중 가장 가까운 걸음 수를 쓴다."""
        from src.systems.pathfinding import bfs_distances
        dist = bfs_distances(world.player.tile, world.passable, max_dist=40)   # {칸: 걸음 수}
        near = [d for (x, y), d in dist.items()                                # 택시 중심에서 1.6칸 안 = 주먹이 닿는 칸
                if pygame.Vector2((x + 0.5) * T, (y + 0.5) * T).distance_to(self.pos) < 1.6 * T]
        if not near:
            return STUN_REACH_MAX                                               # 못 가는 곳이면 상한까지 기다려 준다
        return min(near) * T / S.PLAYER_RUN_SPEED                               # 걸음 수 × 칸 크기 ÷ 달리기 속도

    def _guarantee_reach(self, world):
        """기절 시간이 '흑곰이 달려와서 한 대는 칠 수 있는 시간'보다 짧으면 늘린다 (상한 STUN_REACH_MAX).
        예전엔 엔진 과열(3대)이 평균 11칸 밖에서 1.4초라 한 번도 못 때렸다 → 큰 보상이 진짜 보상이 되게."""
        need = min(STUN_REACH_MAX, self._reach_time(world) + STUN_REACH_SPARE)
        if self.timer < need:
            self.timer = self.total = need

    # ── 캐리어 반격 ──
    def counter_ready(self, player_feet):
        """지금 던지면 카운터가 들어가는가: 서서 준비 중 + 경계 아님 + 가까움(COUNTER_RANGE) + 날아가는 동안 예고가 안 끝남.
        화면의 'Space 카운터!' 안내와 봇이 같이 쓴다 (안내가 떴는데 안 들어가는 일이 없게)."""
        return (self.state in COUNTER_STATES and self.wary <= 0 and self.timer > BAG_THROW_FLIGHT
                and self.pos.distance_to(player_feet) <= COUNTER_RANGE * T)

    def bag_arrive(self, world, bag=None):
        """흑곰이 던진 캐리어가 택시에 닿았다. 돌려주는 값:
        'hit'(기절 중 → 한 대) / 'counter'(예고 중 → 카운터 기절) / 'far'(예고 중이지만 너무 멀리서 던짐 → 튕김)
        / 'bounce'(달리는 중·충격파 중 → 튕겨 나감)."""
        if self.state == "defeated" or self._unbreakable():
            return "bounce"
        if self.vulnerable:
            return "hit"
        if self.wary > 0:                        # 경계 중: 받아서 흑곰 발밑으로 되던진다 (예고 원은 그대로)
            return "caught"
        if self.state in COUNTER_STATES and bag is not None and bag.start.distance_to(self.pos) > COUNTER_RANGE * T:
            return "far"                         # 멀리서 던진 가방은 힘이 없다 — 카운터는 가까이서(위험을 걸고)
        if self.state in COUNTER_STATES:
            self.chicken = False
            self.feint = False
            self.turn = None
            self.queue.clear()
            self._set("crashed", COUNTER_STUN * (1.0 if self.phase == 1 else 0.85))
            self.stun_kind, self.stun_hits = "counter", 0
            self.charge_cd = self.cfg["cd"]
            self.counters += 1
            self.wary = COUNTER_WARY
            self._guarantee_reach(world)
            return "counter"
        return "bounce"

    def _update_ground_bags(self, dt, world):
        """바닥 캐리어: 시간이 지나면 사라지고, 흑곰이 가까이 지나가면 스택에 쌓는다 (최대 BAG_CARRY_MAX개)."""
        p = world.player
        keep = deque(maxlen=BAG_GROUND_MAX)
        for bag in self.ground_bags:
            bag.t += dt
            if bag.done:
                continue
            can_pick = (world.status == "playing" and len(world.bag_stack) < BAG_CARRY_MAX
                        and not p.stunned and bag.t > 0.25 and p.feet.distance_to(bag.pos) < BAG_PICK_R)
            if can_pick:
                world.pick_bag(bag)          # 스택에 push
                continue
            keep.append(bag)
        self.ground_bags = keep

    def _update_thrown(self, dt, world):
        """흑곰이 던진 캐리어: 날아가다 도착하면 world.thrown_bag_arrive 가 결과를 처리한다."""
        for bag in self.thrown:
            bag.t += dt
            if bag.t >= BAG_THROW_FLIGHT and not bag.done:
                bag.done = True
                world.thrown_bag_arrive(self, bag)
        self.thrown = [b for b in self.thrown if not b.done]

    def drop_bag(self, pos, color, tilemap):
        """캐리어를 바닥에 내려놓는다 (지나갈 수 있는 칸일 때만 — 놓았으면 True). 덱이 꽉 차면 가장 오래된 것이 밀려난다."""
        tx, ty = int(pos[0] // T), int(pos[1] // T)
        if tilemap.passable(tx, ty):
            self.ground_bags.append(DroppedBag(pos, color))
            return True
        return False

    # ── 정면 승부 (3페이즈 새 규칙) ──
    def _front_gap(self, player):
        """택시 앞코와 흑곰 몸 사이 거리(px). 택시가 흑곰 쪽으로 오고 있지 않으면 None."""
        off = player.feet - self.pos
        if off.dot(self.dir) <= 0:
            return None
        if self.dir.x:
            return abs(off.x) - self.rect.w / 2 - S.HITBOX_WIDTH / 2
        return abs(off.y) - self.rect.h / 2 - S.HITBOX_HEIGHT / 2

    def parry_window(self, world):
        """지금 Space를 누르면 정면 승부 패리가 성공하는가 (예고 원 그림과 봇이 같이 쓴다)."""
        if not (self.chicken and self.state == "charge"):
            return False
        gap = self._front_gap(world.player)
        return (gap is not None and -14 <= gap <= PARRY_REACH
                and self.charge_path(world.tilemap).colliderect(world.player.hitbox))

    def try_parry(self, world):
        """정면 승부 중 Space: 'parry'(성공 — 택시가 뒤집혀 3대 기절, 그중 1대는 바로) / 'whiff'(헛손질) / None."""
        if not (self.chicken and self.state in ("windup", "charge")):
            return None
        if not self.parry_window(world):
            world.player.busy = max(world.player.busy, PARRY_WHIFF)   # 너무 일찍 누름: 굳어서 피하기 어렵다
            return "whiff"
        self.chicken = False
        self._move(world.tilemap, -self.dir.x * 24, -self.dir.y * 24)  # 흑곰 손에 막혀 살짝 튕겨 나감
        self._set("crashed", self.cfg["overheat"] + 0.4)
        self.stun_kind, self.stun_hits = "parry", 0
        self.queue.clear()
        self.charge_cd = self.cfg["cd"]
        self.parries += 1
        return "parry"

    def _chicken_ready(self, world):
        """첫 정면 승부는 혼자 온다: 콜 택시·가방이 남아 있으면 기다린다 (처음 배우는 순간엔 다른 위협이 없게)."""
        if getattr(self, "chickens", 0) > 0:
            return True
        return not self.lanes and not self.bags and not self.timeline and not any(f.hot for f in self.fires)

    def _start_chicken(self, world, d):
        """정면 승부 예고: 길게(CHICKEN_WIND) 부릉부릉 — 비킬지, 버티고 Space로 막을지 고르는 시간."""
        self._set_dir(d)
        self.feint = False
        self.turn = None
        self.chicken = True
        self.plan = None
        self._set("windup", max(LINE_FAIR, CHICKEN_WIND / self.k))
        self.chicken_cd = CHICKEN_CD[self.last_stand]
        self.chickens = getattr(self, "chickens", 0) + 1
        world.audio.play("honk")
        world.say(self, "정면 승부 갑니다!!")
        if self.chickens > 1:      # 첫 정면 승부는 협공 없이 혼자 (배우는 순간)
            self._pincer(world)    # 피하는 버릇 쪽 옆 줄로 콜 택시 협공 (반대쪽은 비어 있다) → 막아 내면 안전
        world.on_taxi_chicken(self)

    def surcharge(self):
        """할증 미터기: 흑곰이 맞았을 때 택시 체력을 SURCHARGE_HEAL만큼 채운다. 찼으면 True.
        상한 = 지금 페이즈의 시작 체력 (막차면 막차 체력) → 할증으로 페이즈가 되돌아가지는 않는다."""
        if self.phase < SURCHARGE_FROM or self.state in ("defeated", "shift", "intro", "lastcall"):
            return False
        cap = LAST_STAND_HP if self.last_stand else PHASE_START_HP[self.phase]   # 페이즈 경계는 넘지 않는다
        if self.hp >= cap:
            return False
        before = self.hp
        self.hp = min(cap, self.hp + SURCHARGE_HEAL[self.phase])
        self.surcharge_last = self.hp - before                                   # 실제로 찬 칸 수 (글자용)
        self.surcharge_fx = 0.6                                                  # 택시 위 미터기가 번쩍
        self.surcharge_sign = SURCHARGE_SIGN_TIME
        return True

    @property
    def small_dmg(self):
        """가방·경적·문짝 피해: 3페이즈 총알택시부터 BULLET_DMG칸."""
        return BULLET_DMG if self.phase >= SMALL_DMG_FROM else 1

    def charge_speed(self, state=None):
        """지금(또는 state일 때) 달리는 속도 px/초. 정면 승부는 페이즈 돌진 속도와 따로 고정 — 패리 창이 좁아지지 않게."""
        state = state or self.state
        if self.chicken:
            return CHICKEN_SPEED * self.k
        return self.cfg["charge"] * self.k * (0.85 if state == "reverse" else 1.0)

    def hit_limit(self):
        """이번 기절에 때릴 수 있는 횟수 (택시 위에 점으로 보인다)."""
        if self.state == "frozen":
            return 2 if self.phase == 1 else 1
        if self.stun_kind == "counter":
            return COUNTER_HITS[self.phase]
        if self.stun_kind in ("barrier", "wall") and self.phase >= 3:
            return 1                               # 3페이즈 방벽·벽은 1대 — 크게 때리려면 정면 승부를 막거나(3대) 엔진 과열(3대)
        return HITS_BY_KIND.get(self.stun_kind, HITS_PER_STUN)

    def hit(self, world=None):
        """플레이어에게 맞음. 쓰러졌으면 True."""
        self.hp -= 1
        self.flash = 0.25
        if self.hp <= 0:
            self._set("defeated", 0)
            self.lanes.clear()
            self.bags.clear()
            self.queue.clear()
            self.timeline.clear()
            return True
        new_phase = self._phase_for(self.hp)
        if new_phase != self.phase:         # 페이즈 전환: 무적 + 큰 충격파 예고
            self.phase = new_phase
            if new_phase == 3 and self.barrier_of is not None:   # 3페이즈: 무너진 방벽을 다시 세우고 금도 메운다
                self.rebuild += self.broken
                self.broken = []
                for gid in self.barrier_hp:
                    self.barrier_hp[gid] = BARRIER_HP
            self.combo = 0
            self.queue.clear()
            self.lane_cd = 3.0
            self.chicken_cd = 0.0               # 3페이즈 새 규칙: 전환 직후 첫 정면 승부
            self._start_honk("shift", SHIFT_TIME, 3.2)
            if world is not None:
                world.say(self, PHASE_LINES[new_phase])
                world.on_taxi_phase(self)
            return False
        if self.phase == 3 and self.hp <= LAST_STAND_HP and not self.last_stand:
            self.last_stand = True          # 막차: 숨 돌릴 틈(LASTCALL_TIME) → 큰 충격파 → 러시아워
            self.queue.clear()
            self.plan = None
            self.chicken_cd = 2.5               # 러시아워 다음엔 정면 승부
            self.lanes.clear()                  # 숨 돌릴 틈: 남은 위협을 모두 거둔다 (예고 없는 위험이 남지 않게)
            self.bags.clear()
            self.timeline.clear()
            self.fires.clear()
            self.stun_call = None
            self._set("lastcall", LASTCALL_TIME)
            self.rush_pending = True
            if world is not None:
                world.say(self, "끝까지 모십니다, 손님!!")
                world.on_taxi_last_stand(self)
            return False
        self.stun_hits += 1
        if self.stun_hits >= self.hit_limit():   # 욕심 금지: 정해진 횟수를 다 때리면 바로 밀쳐낸다
            self._start_honk("honk", 0.45, 2.2)
            self.punish = True
            if world is not None:
                world.say(self, "비키세요!")
        elif self.stun_kind in ("overheat", "parry"):
            self.timer = max(0.6, min(self.timer, 1.2))   # 과열: 세 대가 들어갈 시간은 남겨 준다
        else:
            self.timer = min(self.timer, 0.9)   # 맞으면 정신이 번쩍 든다 → 남은 기절 시간이 줄어듦
        return False

    def talk(self, seconds):
        """대사를 칠 때: 운전석 창문이 내려가고 기사가 얼굴을 내민다."""
        self.talk_t = max(self.talk_t, seconds)

    @property
    def talk_anchor(self):
        """말풍선이 나오는 자리 = 운전석 창문 위."""
        k = S.TAXI_DRAW_SCALE
        ox, oy = BODY_OFFSETS[getattr(self, "_frame", 0)]
        dx = (WINDOW_AT[0] + ox + 10 - 64) * k * (-1 if self.right else 1)
        return pygame.Vector2(self.rect.centerx + dx, self.rect.bottom - (WHEEL_BOTTOM - WINDOW_AT[1] - oy) * k)

    def trunk_pos(self):
        """트렁크(차 뒤쪽 위) 월드 좌표 — 가방이 여기서 튀어나온다."""
        k = S.TAXI_DRAW_SCALE
        dx = (TRUNK[0] + 8 - 64) * k * (-1 if self.right else 1)
        return pygame.Vector2(self.rect.centerx + dx, self.rect.bottom - (WHEEL_BOTTOM - TRUNK[1]) * k)

    # ── 패턴 시작 ──
    def _start_honk(self, state, windup, radius):
        self.punish = False
        self._set(state, max(windup, fair_windup(radius)))     # 아무리 빨라도 '보고 달리면 피할 수 있는' 시간은 준다
        self.honk_r = radius
        self.honk_dmg = 1 if state == "shift" else self.small_dmg   # 페이즈 전환 충격파는 1칸, 3페이즈 경적은 2칸

    def _windup_time(self):
        lo, hi = self.cfg["windup"]
        return random.uniform(lo, hi) / self.k

    def _start_windup(self, world, d, feint_ok=True):
        self._set_dir(d)
        cfg = self.cfg
        self.feint = feint_ok and random.random() < cfg["feint"]
        self._set("windup", max(LINE_FAIR, self._windup_time() * (1.25 if self.feint else 1.0)))
        self.plan = self._walk_combo()           # 콤보는 예고 순간 정한다 → 택시 밑에 순서가 미리 보인다
        if self.plan and not getattr(world, "_combo_told", False):
            world._combo_told = True
            world.toast("택시 밑 '다음 >' = 콤보 순서(큐) — 맨 앞이 다음 동작, 끝은 엔진 과열", (255, 200, 150), 3.0)
        world.audio.play("honk")
        world.say(self, "빵빵!")
        if not self.feint:
            self._pincer(world)

    def _plan_turn(self, world):
        """ㄱ자 꺾기 (3페이즈): 줄을 피해 선 플레이어에게, 한 축으로 달려가 모퉁이에서 90° 꺾어 들어간다.
        두 구간 다 예고에 그려지고, 모퉁이는 예고 순간 고정 (예고를 읽으면 피할 수 있게). 첫 방향을 돌려준다."""
        p, c, tm = world.player.feet, self.pos, world.tilemap
        best = None
        for first in (pygame.Vector2(1 if p.x > c.x else -1, 0), pygame.Vector2(0, 1 if p.y > c.y else -1)):
            if first.x:
                corner, second = pygame.Vector2(p.x, c.y), pygame.Vector2(0, 1 if p.y > c.y else -1)
            else:
                corner, second = pygame.Vector2(c.x, p.y), pygame.Vector2(1 if p.x > c.x else -1, 0)
            leg1, leg2 = (corner - c).length(), (p - corner).length()
            if leg1 < 1.5 * T or leg2 < 2.0 * T:
                continue
            at = self.rect.copy()
            at.center = (round(corner.x), round(corner.y))
            if any(at.colliderect(sol) for sol in tm.solids_near(at)):
                continue
            if not self.charge_path(tm, first).contains(at):      # 모퉁이 전에 막혀 있으면 안 됨
                continue
            path2 = self.charge_path(tm, second, at)
            if not path2.inflate(20, 20).collidepoint(p):
                continue
            if best is None or leg1 + leg2 < best[0]:
                best = (leg1 + leg2, first, corner, second, path2)
        if best is None:
            return None
        _, first, corner, second, path2 = best
        self.turn = (corner, second, path2)
        return first

    def _record_dodge(self, world):
        """돌진이 출발하는 순간 플레이어가 돌진 줄의 어느 쪽에 있었나 (+1 아래·오른쪽 / -1 위·왼쪽)."""
        off = world.player.feet - self.pos
        side = off.y if self.dir.x != 0 else off.x
        if abs(side) > 8:
            self.dodges.append(1 if side > 0 else -1)

    def _pincer(self, world):
        """역주행 협공 (2페이즈부터): 돌진 예고와 동시에, 플레이어가 자주 피하던 쪽 옆 줄로 콜 택시를 보낸다.
        반대쪽은 꼭 비워 둔다 (반대쪽이 벽이면 막는 쪽을 뒤집음) → 예고를 읽으면 반드시 피할 수 있다."""
        if self.phase < 2 or self.lanes or random.random() > PHASES[self.phase]["pincer"]:
            return
        habit = sum(self.dodges)
        side = (1 if habit > 0 else -1) if habit else random.choice((1, -1))
        horiz = self.dir.x != 0
        base = self.tile[1] if horiz else self.tile[0]
        pt = world.player.tile
        safe = (pt[0], base - side) if horiz else (base - side, pt[1])
        if not world.passable(*safe):
            side = -side
        idx = base + side
        limit = self.lane_size[1] if horiz else self.lane_size[0]
        if not 1 <= idx < limit - 1:
            return
        forward = -int(self.dir.x or self.dir.y)                  # 택시와 반대 방향으로 달려온다
        self.lanes.append(GhostLane("row" if horiz else "col", idx, forward, self.timer + 0.15, self.lane_size))

    def _combo_pincer(self, world, axis):
        """콤보 협공 (크리에이터 r2): 드리프트·후진 예고에도 '피하는 버릇' 쪽 옆 줄로 콜 택시를 붙인다.
        _pincer와 같은 규칙(반대쪽은 꼭 비어 있음)이라 예고를 읽으면 피할 수 있다. 축만 잠깐 바꿔 끼워 계산한다."""
        if random.random() > COMBO_PINCER.get(self.phase, 0.0):
            return
        saved = self.dir
        self.dir = pygame.Vector2(axis)          # _pincer는 self.dir 축의 옆 줄을 고른다
        self._pincer(world)
        self.dir = saved

    def _plan_stun_call(self):
        """기절 '뒤차 콜'을 걸지 정한다 (욕심 벌주기): 기절한 택시를 때리러 붙을 때, 택시와 같은 줄(앞뒤)에 서면
        뒤따라오던 콜 택시가 지나간다. 위·아래(옆구리)에서 때리면 안전 → '어디서 때릴지'를 읽게 만든다."""
        self.stun_call = None
        if self.phase >= 2 and random.random() < STUN_CALL.get(self.phase, 0.0) and not self.last_stand:
            self.stun_call = STUN_CALL_DELAY                      # 남은 시간 (0이 되면 예고 시작)

    def _launch_stun_call(self, world):
        """뒤차 콜 출발: 택시가 마지막으로 달리던 축(가로면 그 가로줄)으로 유령 택시 한 대. 택시 옆구리 칸은 늘 안전."""
        horiz = self.dir.x != 0
        idx = self.tile[1] if horiz else self.tile[0]
        limit = self.lane_size[1] if horiz else self.lane_size[0]
        if not 1 <= idx < limit - 1 or self.lanes or not self._family_ok("lane"):
            return
        self._note_threat("lane")                        # 기절 중 콜도 '차선' 계열 위협으로 센다
        self.lanes.append(GhostLane("row" if horiz else "col", idx, random.choice((1, -1)),
                                    STUN_CALL_WARN / self.k, self.lane_size))
        world.say(self, "뒤차 콜 들어옵니다~!")
        world.audio.play("alert", 0.4)
        if not getattr(world, "_stun_call_told", False):
            world._stun_call_told = True
            world.toast("뒤차 콜! 기절한 택시는 위·아래(옆구리)에서 때려라", (170, 180, 255), 2.4)

    def _walk_combo(self):
        """콤보 그래프 위를 가중치 랜덤으로 걸어 이번 콤보를 정한다 (가방·콜·경적은 한 콤보에 한 번씩만).
        같은 계열 3연속 금지: 돌진(줄) 뒤에 줄 동작이 두 번 이어지지 않게, 최근 계열을 흉내 내며 간선을 거른다."""
        g = COMBO_GRAPH.get(self.phase)
        if not g:
            return []
        out, node = [], "start"
        hist = deque(list(getattr(self, "threats", ()))[-1:] + ["line"], maxlen=2)       # 지금 돌진(줄)까지 포함한 최근 계열
        limit = COMBO_LEN[self.phase] + (1 if self.last_stand else 0)   # 막차: 한 단계 더
        while True:
            edges = [(n, w) for n, w in g[node] if not (n in ("trunk", "call", "honk") and n in out)]
            if len(out) >= limit:
                if node in CRASH_MOVES:
                    break                              # 마지막은 벽에 박는 동작 → 엔진 과열
                edges = [(n, w) for n, w in edges if n in CRASH_MOVES]
            blocked = hist[0] if len(hist) == 2 and hist[0] == hist[1] else None
            ok = [(n, w) for n, w in edges if n == "end" or MOVE_FAMILY[n] != blocked]   # 3연속이 되는 간선 빼기
            if not ok and node == "start":                 # 돌진 앞이 이미 줄이었다 → 콤보를 가방·콜로 시작
                ok = [(n, w) for n, w in (("trunk", 1.5), ("call", 1.0)) if n in g]
            if ok:
                edges = ok
            elif node in CRASH_MOVES:
                break                                  # 갈 곳이 없으면 여기서 끝 (엔진 과열)
            nxt = random.choices([n for n, _ in edges], [w for _, w in edges])[0]
            if nxt == "end":
                break
            out.append(nxt)
            hist.append(MOVE_FAMILY[nxt])
            node = nxt
        return out

    def _start_charge(self, world=None):
        """진짜 돌진 시작: 콤보 그래프를 걸어 이번 콤보 큐를 채운다."""
        if world is not None:
            self._record_dodge(world)
        if self.chicken:
            combo = []                                         # 정면 승부는 콤보 없이 한 방
        else:
            combo = self.plan if self.plan is not None else self._walk_combo()   # 예고 때 보여 준 그대로
        self.plan = None
        self.queue = deque(combo)
        self.combo = 0
        self.combo_total = len(combo) + 1
        self.fire_acc = 0.0
        self._set("charge", 99)

    def _start_lanes(self, world):
        n = self.cfg["lanes"]
        p = world.player.tile
        warn = (1.0 if self.phase == 2 else 0.85) / self.k     # 크리에이터 r2: 1.15/1.0 → 1.0/0.85 (반응 0.25 + 한 줄 비키기 0.3초보다 넉넉)
        if self.blind > 0 or world.player.invisible > 0:   # 못 보면 아무 데나
            p = (random.randrange(2, self.lane_size[0] - 2), random.randrange(2, self.lane_size[1] - 2))
        self.lanes.append(GhostLane("row", p[1], random.choice((1, -1)), warn, self.lane_size))
        if n >= 2:
            self.lanes.append(GhostLane("col", p[0], random.choice((1, -1)), warn + 0.4, self.lane_size))
        self.lane_cd = self.cfg["lane_cd"] / self.k
        self._set("call", 0.7)
        world.say(self, "콜 들어왔습니다~!")
        world.audio.play("alert", 0.5)

    def _rush_hour(self, world):
        """막차 러시아워: 가로 차선 5줄이 0.3초 간격으로 쏟아진다. 먼 줄부터, 플레이어 줄이 마지막.
        공정성: '다른 차선을 건너지 않고' 닿는 안전한 칸이 있는 조합만 고른다 (BFS로 검사)."""
        from src.systems.pathfinding import bfs_distances
        h = self.lane_size[1]
        pt = world.player.tile
        rows = list(range(1, h - 1))
        reach = int(S.PLAYER_RUN_SPEED * 0.9 / T)          # 첫 차선 예고 안에 달릴 수 있는 칸 수
        for _ in range(30):
            others = random.sample([r for r in rows if r != pt[1]], 4)
            picked = set(others) | {pt[1]}                 # 내 줄은 꼭 포함: 가만히 있으면 맞는다
            ok = lambda x, y, picked=picked: world.passable(x, y) and (y not in picked or y == pt[1])
            if any(t[1] not in picked for t in bfs_distances(pt, ok, max_dist=reach)):
                break
        else:
            return False
        for i, r in enumerate(sorted(picked, key=lambda r: -abs(r - pt[1]))):
            heapq.heappush(self.timeline, (self.anim_t + 0.3 * i, self.rush_seq, r))
            self.rush_seq += 1
        self.rush_cd = RUSH_CD
        self._set("call", 0.7)
        world.say(self, "러시아워입니다~!!")
        world.audio.play("alert", 0.7)
        world.toast("러시아워! 자홍 차선 5줄 — 내 줄이 마지막에 온다", (255, 120, 220), 2.4)
        world.shake = max(world.shake, 0.3)
        self.rush_count += 1
        return True

    def _start_trunk(self, world):
        self._set("trunk", (0.6 if self.phase == 1 else 0.48) / self.k)
        self.bag_cd = self.cfg["bag_cd"] / self.k
        world.say(self, random.choice(BAG_LINES))
        world.audio.play("door", 0.7)

    def _bag_targets(self, world):
        """가방이 떨어질 곳: 플레이어 발밑 + (2페이즈부터) 가는 쪽 앞 + 주변."""
        p = world.player
        feet = pygame.Vector2(p.feet)
        n = self.cfg["bags"] + (1 if self.last_stand else 0)
        targets = [feet]
        if self.phase >= 2 and p.moving:             # 예측 사격: 0.7초 뒤 있을 곳
            targets.append(feet + p.move_dir * 170)
        tries = 0
        while len(targets) < n and tries < 40:
            tries += 1
            a = random.uniform(0, math.tau)
            r = random.uniform(1.3, 2.6) * T
            c = feet + pygame.Vector2(math.cos(a), math.sin(a)) * r
            if all(c.distance_to(o) > BAG_RADIUS * 1.6 for o in targets):
                targets.append(c)
        tm = world.tilemap
        ok = []
        for c in targets:
            tx, ty = int(c.x // T), int(c.y // T)
            if 0 < tx < tm.width - 1 and 0 < ty < tm.height - 1 and world.passable(tx, ty):
                ok.append(c)
        return ok or [feet]

    def _launch_bags(self, world):
        start = self.trunk_pos()
        flight = self.cfg["bag_flight"] / self.k
        for i, target in enumerate(self._bag_targets(world)):
            self.bags.append(Luggage(start, target, i * 0.15, flight))
        world.audio.play("dash", 0.6)

    def _start_door(self, world):
        self._set("door", self.cfg["door"] / self.k)
        self.door_cd = 2.6
        self.side_t = 0.0
        world.say(self, "문 열립니다~")

    def _beside(self, world):
        """플레이어가 차 옆구리(문짝 닿는 곳)에 있나?"""
        hb = world.player.hitbox
        return any(r.colliderect(hb) for r in self.door_rects())

    # ── 매 프레임 ──
    def update(self, dt, world):
        self.anim_t += dt
        if self.state == "defeated":
            self.anim_t_defeat += dt
        self.talk_t = max(0.0, self.talk_t - dt)
        target = 1.0 if self.talk_t > 0 else 0.0
        step = dt * 5
        self.window = min(target, self.window + step) if target > self.window else max(target, self.window - step)
        self.flash = max(0.0, self.flash - dt)
        self.surcharge_fx = max(0.0, self.surcharge_fx - dt)
        self.surcharge_sign = max(0.0, self.surcharge_sign - dt)
        self.blind = max(0.0, self.blind - dt)
        if self.state not in STUN_STATES:          # 경계는 기절 중엔 줄지 않는다 (깨어난 뒤에 경계)
            self.wary = max(0.0, self.wary - dt)
        self.lane_size = (world.tilemap.width, world.tilemap.height)
        if self.barrier_of is None:               # 방벽 덩어리는 처음 한 번만 BFS로 센다 (HUD에 남은 수 표시)
            self._barrier_groups(world.tilemap)
        self.timer -= dt
        self.charge_cd -= dt
        tm = world.tilemap
        st = self.state
        cfg = self.cfg

        self._update_lanes(dt, world)
        self._update_bags(dt, world)
        self._update_fires(dt, world)
        self._update_ground_bags(dt, world)
        self._update_thrown(dt, world)
        if st == "defeated" or self.state == "defeated":   # 던진 캐리어가 방금 쓰러뜨렸을 수도 있다 (st는 그 전 상태)
            return
        if self.state != st:                                # 캐리어 카운터·명중으로 방금 상태가 바뀌었으면 새 상태로
            st = self.state
        if world.status != "playing":
            return

        if self.rebuild:
            self._try_rebuild(world)
        while self.timeline and self.timeline[0][0] <= self.anim_t:     # 러시아워: 시각이 된 차선부터 출발
            _, _, row = heapq.heappop(self.timeline)
            self.lanes.append(GhostLane("row", row, random.choice((1, -1)), 1.0 / self.k, self.lane_size, rush=True))
        if st not in ("crashed", "frozen", "shift", "lastcall"):     # 기절 중이 아니면 패턴 쿨타임이 흐른다
            self.rush_cd -= dt
            self.lane_cd -= dt
            self.bag_cd -= dt
            self.door_cd -= dt
            self.chicken_cd -= dt
        self.line_timer -= dt
        if self.line_timer <= 0 and st in ("roam", "crashed", "frozen", "confused"):
            world.say(self, random.choice(LINES[self.phase]))
            self.line_timer = random.uniform(4.5, 7.5)

        beside = st == "roam" and self._beside(world)
        close = self.pos.distance_to(world.player.feet) < 2.0 * T
        self.close_t = self.close_t + dt if close and st == "roam" and not beside else max(0.0, self.close_t - dt)
        self.side_t = self.side_t + dt if beside else max(0.0, self.side_t - dt * 2)

        if self.turn is not None and st not in ("windup", "charge", "skid"):
            self.turn = None                     # 얼음·그물·페이즈 전환 등으로 끊겼으면 꺾기 계획도 버린다
        if self.chicken and st not in ("windup", "charge"):
            self.chicken = False                 # 정면 승부도 끊기면 끝
        if self.plan is not None and st not in ("windup", "feint"):
            self.plan = None                     # 예고가 끊겼으면(카운터·얼음…) 미리 정한 콤보도 버린다
        if st == "intro":
            if self.timer <= 0:
                self._set("roam", 1.0)
                world.audio.play("honk")
        elif st == "roam":
            self._roam(dt, world, cfg)
        elif st == "windup":
            if self.chicken and self.pos.distance_to(world.player.feet) < CHICKEN_RUNUP * T:
                back = -self.dir * CHICKEN_BACK * dt        # 도움닫기: 예고 중에 뒤로 물러나 거리를 벌린다
                self._move(tm, back.x, back.y)
            if self.timer <= 0:
                if self.feint:            # 가짜였다! 잠깐 멈칫하고 진짜로 다시 겨눈다
                    self.feint = False
                    self._set("feint", 0.28)
                    world.say(self, "낚였죠?")
                else:
                    self._start_charge(world)
        elif st == "signal":           # 깜빡이: 옆으로 미끄러져 플레이어 줄로 들어온 뒤 정식 예고
            p, slide = world.player.feet, 260 * self.k * dt
            if self.dir.x != 0:
                self._move(tm, 0, max(-slide, min(slide, p.y - self.pos.y)))
            else:
                self._move(tm, max(-slide, min(slide, p.x - self.pos.x)), 0)
            if self.timer <= 0:
                if has_line_of_sight(self.tile, world.player.tile, world.blocks_sight):
                    if self.phase >= 3 and self.chicken_cd <= 0 and self._aligned(world) is not None \
                            and self._chicken_ready(world):
                        self._start_chicken(world, self._aligned(world))   # 3페이즈: 줄을 맞추고 정면 승부
                    else:
                        self._start_windup(world, self._aim_axis(world), feint_ok=False)
                else:                            # 사이에 방벽이 있으면 박으러 가지 않는다 (유인은 플레이어 몫)
                    self._set("roam", 0.4)
                    self.charge_cd = 0.5
                    if self.phase >= 3:
                        self.chicken_cd = max(self.chicken_cd, CHICKEN_RETRY)   # 정면 승부 재시도는 조금 뒤에 (무한 깜빡이 방지)
        elif st == "feint":
            if self.timer <= 0:
                self._set_dir(self._aim_axis(world))
                self._set("windup", max(LINE_FAIR, 0.34 / self.k))
                world.audio.play("honk")
                world.say(self, "이번엔 진짜!")       # '낚였죠?'가 진짜 돌진 중에 남아 있지 않게
        elif st == "skid":             # ㄱ자 모퉁이에서 끼익 — 바로 꺾은 방향으로 돌진
            if self.timer <= 0:
                self._set("charge", 99)
        elif st in ("charge", "reverse"):
            speed = self.charge_speed(st)
            d = self.move_dir
            if st == "charge" and self.turn is not None and (self.turn[0] - self.pos).dot(d) <= speed * dt:
                corner, second, _ = self.turn            # 모퉁이 도착: 정확히 모퉁이에 서서 꺾는다
                self.rect.center = (round(corner.x), round(corner.y))
                self._origin.update(self.rect.topleft)
                self._set_dir(second)
                self.turn = None
                self._set("skid", TURN_SKID)
                world.audio.play("slip", 0.6)
                return
            before = self.pos
            if self._move(tm, d.x * speed * dt, d.y * speed * dt):
                self._crash(world, tm)
            elif cfg["fire"]:                 # 불 타이어: 지나간 자리에 불길
                self.fire_acc += self.pos.distance_to(before)
                if self.fire_acc >= FIRE_GAP:
                    self.fire_acc = 0.0
                    self.fires.append(Fire(self.pos))
        elif st == "drift":            # 미끄러지며 (시작할 때 정한) 줄에 맞춘 뒤 다시 돌진
            want = self.drift_axis or self._aim_axis(world)
            self._set_dir(want)
            p = self.drift_to or world.player.feet
            slide = 320 * self.k * dt
            if want.x != 0:            # 가로로 돌진할 거면 세로로 미끄러져 줄을 맞춘다
                dy = max(-slide, min(slide, p.y - self.pos.y))
                self._move(tm, 0, dy)
            else:
                dx = max(-slide, min(slide, p.x - self.pos.x))
                self._move(tm, dx, 0)
            if self.timer <= 0:
                self._set("charge", 99)
                world.audio.play("honk", 0.6)
        elif st == "rev_wind":         # 삐- 삐- 후진 예고 (뒤쪽 길이 빨개진다)
            if self.timer <= 0:
                self._set("reverse", 99)
                world.audio.play("dash", 0.7)
        elif st == "trunk":            # 트렁크가 열리고 가방이 날아간다
            if self.timer <= 0:
                self._launch_bags(world)
                self._set("trunk_out", 0.55)
        elif st == "trunk_out":
            if self.timer <= 0:
                if self._trim_queue():           # 콤보 중이었다면 다음 동작으로
                    self._next_in_combo(world, bump=False)
                else:
                    self._set("roam", 0.6)
                    self.charge_cd = cfg["cd"] * 0.6
        elif st == "door":             # 문짝 치기 예고 → 쾅
            if self.timer <= 0:
                self._set("door_hit", 0.3)
                world.taxi_door_hit(self)
        elif st == "door_hit":
            if self.timer <= 0:
                self._set("roam", 0.5)
                self.charge_cd = cfg["cd"] * 0.7
        elif st == "lastcall":         # 막차 준비: 아무 공격도 없는 숨 돌릴 틈 → 큰 충격파(예고 있음) → 러시아워
            if self.timer <= 0:
                self._start_honk("shift", SHIFT_TIME * 0.8, 3.0)
        elif st == "crashed":
            if self.stun_call is not None:
                self.stun_call -= dt
                if self.stun_call <= 0:
                    self.stun_call = None
                    self._launch_stun_call(world)
            if self.timer <= 0:
                area_ok = self._family_ok("area")
                if self._beside(world) and self.stun_kind not in ("net", "net_big") and area_ok:   # 깨어나며 옆구리에 붙은 플레이어는 문짝으로
                    self._start_door(world)
                elif close and self.stun_kind not in ("net", "net_big") and area_ok:   # 앞뒤에 붙어 있으면 경적으로 밀쳐냄
                    self._start_honk("honk", 0.35, 2.0)
                else:
                    self._set("roam", 0.6)
                    self._set_dir(-self.dir)
                self.charge_cd = cfg["cd"]
        elif st in ("honk", "shift"):
            if self.timer <= 0:
                world.taxi_honk(self, self.honk_r, self.honk_dmg, big=(st == "shift"))
                if st == "shift" and self.rush_pending:  # 막차 시작: 충격파 직후 러시아워
                    self.rush_pending = False
                    if self._rush_hour(world):
                        self.close_t = 0.0
                        return
                if st == "honk" and self._trim_queue():    # 콤보 중 경적이었다면 다음 동작으로
                    self._next_in_combo(world, bump=False)
                else:
                    self._set("roam", 0.5)
                    self.charge_cd = min(self.charge_cd, 0.4)
                self.close_t = 0.0
        elif st == "call":
            if self.timer <= 0:
                if self._trim_queue():
                    self._next_in_combo(world, bump=False)
                else:
                    self._set("roam", 0.6)
        elif st == "frozen":
            if self.timer <= 0:
                self._set("roam", 0.5)
        elif st == "confused":
            if self._move(tm, self.dir.x * 110 * dt, self.dir.y * 110 * dt) or random.random() < dt * 1.5:
                self._set_dir(random.choice(DIRS))
            if self.timer <= 0:
                self._set("roam", 0.5)

        # 플레이어와 부딪힘
        if self.state in CONTACT_STATES:
            if self.rect.inflate(-10, -6).colliderect(world.player.hitbox):
                world.player_hit_by_taxi(self)

    def _choose(self, world, aligned):
        """다음 패턴 고르기: 쓸 수 있는 후보 중 가중치 랜덤 (방금 쓴 패턴은 덜 고른다).
        같은 계열 위협이 3번 연속이 될 후보는 뺀다. 그러면 후보가 없을 때는 다른 계열(가방·콜)을 쿨타임 무시하고 꺼낸다
        → '기다리는 시간' 없이 계열이 섞인다."""
        cfg = self.cfg
        dist = self.pos.distance_to(world.player.feet) / T
        cands = []
        if self.side_t > 0.25 and self.door_cd <= 0:
            cands.append(("door", 7.0))
        if aligned is not None:
            cands.append(("charge", 5.0))
            if self.phase >= 3 and self.chicken_cd <= 0 and self._chicken_ready(world):   # 3페이즈 새 규칙: 정면 승부
                cands.append(("chicken", 9.0 if self.last_stand else 6.0))
        if cfg["lanes"] and self.lane_cd <= 0 and not self.lanes:
            cands.append(("lanes", 3.0))
        if self.last_stand and self.rush_cd <= 0 and not self.lanes and not self.timeline:
            cands.append(("rush", 3.0))
        if dist > 3.5 and self.bag_cd <= 0 and not self.bags and self.blind <= 0:
            cands.append(("bags", 2.0 if aligned is not None else 4.0))
        cands = [c for c in cands if self._family_ok(CHOICE_FAMILY[c[0]])]
        if not cands and not self._family_ok("line"):      # 줄만 두 번 → 쿨타임과 상관없이 다른 계열로 숨통을 바꾼다
            if cfg["lanes"] and not self.lanes:
                cands.append(("lanes", 1.0))
            elif not self.bags and dist > 2.0 and self.blind <= 0:
                cands.append(("bags", 1.0))
        if not cands:
            return None
        last = self.recent[-1] if self.recent else None
        weights = [w * (0.35 if name == last else 1.0) for name, w in cands]
        name = random.choices([c[0] for c in cands], weights)[0]
        self.recent.append(name)
        return name

    def _roam(self, dt, world, cfg):
        tm = world.tilemap
        speed = cfg["roam"] * self.k
        hit = self._move(tm, self.dir.x * speed * dt, self.dir.y * speed * dt)
        self.decide -= dt
        if hit or self.decide <= 0:
            hunt = True                      # 늘 플레이어를 노린다 (멀찍이 서 있으면 깜빡이로 끼어든다)
            if hunt and self.blind <= 0:     # 사냥: 플레이어와 줄을 맞추러 간다
                p, c = world.player.feet, self.pos
                if abs(p.y - c.y) < abs(p.x - c.x):
                    d = pygame.Vector2(0, 1 if p.y > c.y else -1)
                else:
                    d = pygame.Vector2(1 if p.x > c.x else -1, 0)
                if hit and d == self.dir:
                    d = random.choice([v for v in DIRS if v != self.dir])
            else:
                d = random.choice([v for v in DIRS if v != self.dir] or DIRS)
            self._set_dir(d)
            self.decide = random.uniform(0.5, 1.0) if hunt else random.uniform(1.0, 2.4)
        if self.close_t > CLOSE_LIMIT and self._family_ok("area"):      # 앞뒤로 너무 오래 붙어 있으면 경적 충격파
            self._start_honk("honk", HONK_WINDUP - 0.1 * (self.phase - 1), cfg["honk_r"])
            world.say(self, "빠아앙—!")
            return
        aligned = self._aligned(world)
        self.unaligned_t = 0.0 if aligned is not None else self.unaligned_t + dt
        dist = self.pos.distance_to(world.player.feet) / T
        if (self.phase >= 3 and self.chicken_cd <= 0 and self.charge_cd <= 0 and self.blind <= 0
                and world.player.invisible <= 0 and dist >= 1.5 and self._family_ok("line") and self._chicken_ready(world)):
            if aligned is not None:                  # 3페이즈 새 규칙: 쿨이 돌면 반드시 정면 승부를 건다
                self._start_chicken(world, aligned)
                return
            self.unaligned_t = 0.0                   # 줄이 안 맞으면 깜빡이로 내 줄에 들어온 뒤 정면 승부
            self._set_dir(self._aim_axis(world))
            self._set("signal", 0.8 / self.k)
            world.say(self, "깜빡깜빡~ 정면으로 갑니다!")
            return
        if (self.charge_cd <= 0 and aligned is None and self.blind <= 0 and world.player.invisible <= 0
                and self.unaligned_t > SIGNAL_WAIT[self.phase] / self.k and self._family_ok("line")):
            self.unaligned_t = 0.0                   # 줄을 피해 서 있으면: 깜빡이 켜고 차선 변경
            if self.phase >= 3 and random.random() < 0.7:
                first = self._plan_turn(world)       # 3페이즈: ㄱ자로 꺾어 들어온다
                if first is not None:
                    self._start_windup(world, first, feint_ok=False)
                    world.say(self, "ㄱ자로 꺾습니다~!")
                    return
            self._set_dir(self._aim_axis(world))
            self._set("signal", 0.8 / self.k)
            world.say(self, "깜빡깜빡~ 차선 변경!")
            return
        if self.charge_cd > 0:
            return
        choice = self._choose(world, aligned)
        if choice == "charge":
            self._start_windup(world, aligned)
        elif choice == "chicken":
            self._start_chicken(world, aligned)
        elif choice == "door":
            self._start_door(world)
        elif choice == "lanes":
            self._start_lanes(world)
        elif choice == "bags":
            self._start_trunk(world)
        elif choice == "rush":
            self._rush_hour(world)

    def _next_in_combo(self, world, bump=True):
        """콤보 큐에서 다음 동작을 하나 꺼낸다. bump: 벽에 박아서 이어지는 것인가 (가방·콜 뒤엔 False)."""
        nxt = self.queue.popleft()
        if nxt == "drift":
            self._set("drift", max(LINE_FAIR, self.cfg["drift"] / self.k))
            self.drift_axis = self._aim_axis(world)          # 5) 축과 목표 줄은 시작할 때 고정 (빨간 길이 따라오지 않게)
            self.drift_to = pygame.Vector2(world.player.feet)
            self._combo_pincer(world, self.drift_axis)
        elif nxt == "reverse":
            self._set("rev_wind", max(LINE_FAIR, self.cfg["reverse"] / self.k))
            world.say(self, "삐- 삐- 후진합니다!")
            self._combo_pincer(world, self.dir)
        elif nxt == "honk":
            self._start_honk("honk", 0.5 / self.k, self.cfg["honk_r"])
            world.say(self, "빠아앙—!")
        elif nxt == "trunk":                     # 급정거하고 트렁크에서 가방 (돌진 사이에 끼어듦)
            self._set("trunk", 0.45 / self.k)
            world.say(self, random.choice(BAG_LINES))
            world.audio.play("door", 0.7)
        elif nxt == "call":                      # 콜 택시 부르고 바로 다시 겨눔
            self._start_lanes(world)
        if bump:
            world.on_taxi_bump(self)

    def _crash(self, world, tm):
        cfg = self.cfg
        self.turn = None
        chicken, self.chicken = self.chicken, False
        barrier = self._hit_barrier(tm)
        if barrier and self.phase >= 2:
            self._damage_barrier(world, tm, barrier)
            if self.queue and self.phase == 2:  # 2페이즈 콤보 중 방벽: 바로 기절이 아니라 휘청 — 한 칸 건너뛰고 이어 간다
                self.queue.popleft()
                if self._trim_queue():
                    world.say(self, "어이쿠! 아직이요~")
                    barrier = None             # 아래에서 '콤보 계속'으로 처리
        self.combo += 1
        if self.phase == 1 or barrier or chicken:      # 정면 승부를 피하면: 콤보 없이 벽에 박고 기절
            self._set("crashed", cfg["stun"])
            self.stun_kind = "barrier" if barrier else "wall"
            self.queue.clear()
        elif self._trim_queue():             # 2페이즈부터: 콤보 큐에 남은 동작을 이어 간다
            self._next_in_combo(world)
            return
        else:
            self._set("crashed", cfg["overheat"])
            self.stun_kind = "overheat"
        self.stun_hits = 0
        self.charge_cd = cfg["cd"]
        self._guarantee_reach(world)         # 기절 도달 보장 (BFS 거리)
        self._plan_stun_call()
        world.on_taxi_crash(self)

    def _update_lanes(self, dt, world):
        for lane in self.lanes:
            lane.update(dt)
            if lane.active and not lane.hit_done and world.status == "playing":
                if lane.rect().colliderect(world.player.hitbox):
                    lane.hit_done = True
                    world.taxi_lane_hit(self, lane)
        self.lanes = [ln for ln in self.lanes if not ln.done]

    def _update_bags(self, dt, world):
        for bag in self.bags:
            if bag.update(dt) and world.status == "playing":
                world.taxi_bag_land(self, bag)
        self.bags = [b for b in self.bags if not b.landed]

    def _update_fires(self, dt, world):
        feet = world.player.feet
        for f in self.fires:
            f.t += dt
            if f.hot and world.status == "playing" and feet.distance_to(f.pos) < f.radius:
                world.taxi_fire_hit(self, f)
        self.fires = deque((f for f in self.fires if not f.done), maxlen=FIRE_MAX)

    # ── 그리기 ──
    def draw_ground(self, surface, camera, tilemap):
        """바닥에 깔리는 예고: 돌진 길, 경적 범위, 유령 차선, 문짝, 가방 낙하 원, 불길."""
        t = self.anim_t
        for (bx, by) in self.cracked_barriers():          # 금 간 방벽: 지그재그 균열 (한 번 더 박으면 무너짐)
            sx, sy = camera.world_to_screen(bx * T, by * T)
            pts = [(sx + 6, sy + 10), (sx + 22, sy + 26), (sx + 16, sy + 34), (sx + 34, sy + 46), (sx + 30, sy + 56)]
            pygame.draw.lines(surface, (30, 30, 36), False, pts, 4)
            pygame.draw.lines(surface, (30, 30, 36), False, [(sx + 40, sy + 8), (sx + 48, sy + 24), (sx + 58, sy + 30)], 3)
        for f in self.fires:
            self._draw_fire(surface, camera, f)
        for bag in self.ground_bags:                       # 주울 수 있는 캐리어 (바닥)
            self._draw_ground_bag(surface, camera, bag)
        if self.state in ("windup", "drift", "rev_wind"):
            r = self.charge_path(tilemap)
            k = 1 - self.timer / self.total if self.total else 1
            if self.state == "windup" and self.feint:     # 가짜 예고의 단서: 빨간 길이 60%에서 멈춰 깜빡인다
                k = min(k, 0.6) * (1.0 if int(t * 8) % 2 else 0.7)
            a = int(50 + 90 * k) if int(t * 14) % 2 else int(30 + 60 * k)
            edge = (255, 214, 70, 230) if self.chicken else (255, 120, 120, 200)   # 정면 승부: 금테 = 막을 수 있다
            self._rect_fx(surface, camera, r, (255, 40, 40, a // 2), edge)
            self._fill_bar(surface, camera, r, self.move_dir, k)
            self._path_arrows(surface, camera, r, self.move_dir, k)
        if self.turn is not None and self.state in ("windup", "charge"):     # ㄱ자: 꺾은 뒤 길도 똑같이 예고
            r2 = self.turn[2]
            a = int(50 + 90 * 0.6) if int(t * 14) % 2 else int(30 + 60 * 0.6)
            self._rect_fx(surface, camera, r2, (255, 40, 40, a // 2), (255, 120, 120, 200))
            self._path_arrows(surface, camera, r2, self.turn[1], 0.6)
        for lane in self.lanes:
            if lane.active:
                continue
            k = lane.t / lane.warn
            r = lane.danger_rect(tilemap.width * T, tilemap.height * T)
            a = int(40 + 110 * k) if int(t * 12) % 2 else int(25 + 70 * k)
            fill, edge = LANE_COLORS["rush" if lane.rush else "call"]           # 콜 택시 = 보라, 러시아워 = 자홍
            self._rect_fx(surface, camera, r, fill + (a,), edge)
        if self.state == "door":
            k = 1 - self.timer / self.total
            for r in self.door_rects():
                a = int(60 + 120 * k) if int(t * 16) % 2 else int(40 + 80 * k)
                self._rect_fx(surface, camera, r, (255, 170, 30, a), (255, 230, 120, 230))
        for bag in self.bags:                       # 가방 낙하 원: 바깥 테두리 + 안쪽이 차오름
            sx, sy = camera.world_to_screen(bag.target.x, bag.target.y)
            R = bag.radius
            big = int(R * 1.8)
            layer = pygame.Surface((big * 2 + 8, big * 2 + 8), pygame.SRCALPHA)
            c = pygame.Vector2(big + 4, big + 4)
            pygame.draw.circle(layer, (255, 60, 40, 50 + int(70 * bag.warn_k)), c, R)
            pygame.draw.circle(layer, (255, 120, 90, 230), c, R, 3)
            ring = R + (big - R) * (1 - bag.warn_k)                  # 바깥에서 조여드는 점선 고리
            for n in range(12):
                a0 = n * math.tau / 12 + self.anim_t * 1.5
                p1 = c + pygame.Vector2(math.cos(a0), math.sin(a0)) * ring
                p2 = c + pygame.Vector2(math.cos(a0 + 0.3), math.sin(a0 + 0.3)) * ring
                pygame.draw.line(layer, (255, 230, 160, 240), p1, p2, 4)
            surface.blit(layer, (sx - big - 4, sy - big - 4))
            if bag.flying:                          # 가방 그림자 (높을수록 작다)
                g = bag.ground()
                gx, gy = camera.world_to_screen(g.x, g.y)
                s = 1 - bag.height() / 300
                sh = pygame.Surface((int(34 * s) + 2, int(12 * s) + 2), pygame.SRCALPHA)
                pygame.draw.ellipse(sh, (0, 0, 0, 110), sh.get_rect())
                surface.blit(sh, sh.get_rect(center=(gx, gy)))
        if self.state in ("honk", "shift"):
            k = 1 - self.timer / self.total
            sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
            R = int(self.honk_r * T)
            layer = pygame.Surface((R * 2 + 8, R * 2 + 8), pygame.SRCALPHA)
            c = (R + 4, R + 4)
            col = (255, 170, 40) if self.state == "honk" else (255, 60, 60)
            pygame.draw.circle(layer, col + (int(40 + 40 * k),), c, max(4, int(R * k)))
            pygame.draw.circle(layer, col + (230 if int(t * 12) % 2 else 140,), c, R, 4)
            surface.blit(layer, (sx - R - 4, sy - R - 4))

    def _path_arrows(self, surface, camera, r, d, k):
        """돌진 길 안에서 택시가 갈 쪽으로 흘러가는 ▶▶▶ (예고가 '디버그 상자'가 아니라 연출로 읽히게)."""
        gap = 72
        horiz = d.x != 0
        length = r.w if horiz else r.h
        sign = 1 if (d.x > 0 or d.y > 0) else -1
        off = (self.anim_t * (260 + 300 * k)) % gap
        col = (255, 255, 255) if int(self.anim_t * 10) % 2 else (255, 190, 190)
        for n in range(int(length // gap) + 2):
            s = n * gap + off if sign > 0 else length - (n * gap + off)
            if not 8 < s < length - 8:
                continue
            if horiz:
                cx, cy = r.x + s, r.centery
                pts = [(cx - 12 * sign, cy - 16), (cx + 10 * sign, cy), (cx - 12 * sign, cy + 16)]
            else:
                cx, cy = r.centerx, r.y + s
                pts = [(cx - 16, cy - 12 * sign), (cx, cy + 10 * sign), (cx + 16, cy - 12 * sign)]
            pts = [camera.world_to_screen(px, py) for px, py in pts]
            pygame.draw.lines(surface, (60, 0, 0), False, [(x + 2, y + 2) for x, y in pts], 6)
            pygame.draw.lines(surface, col, False, pts, 6)

    def _fill_bar(self, surface, camera, r, d, k):
        """돌진 예고 길이 택시 쪽에서부터 차오른다 → 끝까지 차면 출발 (딜레이 공격도 이걸 보면 읽힌다)."""
        fill = r.copy()
        if d.x > 0:
            fill.w = int(r.w * k)
        elif d.x < 0:
            fill.w = int(r.w * k)
            fill.right = r.right
        elif d.y > 0:
            fill.h = int(r.h * k)
        else:
            fill.h = int(r.h * k)
            fill.bottom = r.bottom
        if fill.w > 0 and fill.h > 0:
            sx, sy = camera.world_to_screen(fill.x, fill.y)
            layer = pygame.Surface(fill.size, pygame.SRCALPHA)
            layer.fill((255, 30, 30, 70))
            surface.blit(layer, (sx, sy))

    def _draw_fire(self, surface, camera, f):
        """그을음 (바닥, 조명 아래)."""
        sx, sy = camera.world_to_screen(f.pos.x, f.pos.y)
        life_k = max(0.0, min(1.0, f.t / 0.12, (f.life - f.t) / 0.4))
        scorch = pygame.Surface((56, 26), pygame.SRCALPHA)
        pygame.draw.ellipse(scorch, (30, 20, 16, int(140 * life_k)), scorch.get_rect())
        surface.blit(scorch, scorch.get_rect(center=(sx, sy + 6)))

    def _draw_flames(self, surface, camera, f):
        """불꽃 (조명 위 — 어둠 속에서 스스로 빛난다). 팀 그림이 있으면: 깔릴 때 확(0) → 타는 동안 0·1 번갈아 →
        꺼지기 직전 사그라듦(2). 불마다 시작 박자를 달리해 줄지어 있어도 똑같이 깜빡이지 않게."""
        sx, sy = camera.world_to_screen(f.pos.x, f.pos.y)
        life_k = max(0.0, min(1.0, f.t / 0.12, (f.life - f.t) / 0.4))
        if self.fire_frames:
            if f.t < 0.2:
                i = 0
            elif f.life - f.t < 0.35:
                i = 2
            else:
                i = int(f.t * 10 + f.seed) % 2
            img = self.fire_frames[i]
            if life_k < 1:
                img = img.copy()
                img.set_alpha(int(255 * life_k))
            surface.blit(img, img.get_rect(midbottom=(round(sx), round(sy) + 14)))
            return
        glow = pygame.Surface((80, 50), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (255, 110, 30, int(40 * life_k)), glow.get_rect())
        surface.blit(glow, glow.get_rect(center=(sx, sy)), special_flags=pygame.BLEND_RGBA_ADD)
        for i in range(4):                       # 일렁이는 불꽃 4개
            ph = self.anim_t * 9 + f.seed + i * 1.7
            h = (11 + 6 * math.sin(ph)) * life_k      # 낮게 깔린 불 (세운 예고를 가리지 않게)
            x = sx - 15 + i * 10 + math.sin(ph * 0.7) * 2
            pts = [(x - 6, sy + 6), (x, sy + 6 - h), (x + 6, sy + 6)]
            pygame.draw.polygon(surface, (196, 92, 34), pts)                 # 탁한 주황 (빨간 돌진 예고와 구별)
            pygame.draw.polygon(surface, (232, 168, 80), [(x - 3, sy + 6), (x, sy + 6 - h * 0.55), (x + 3, sy + 6)])

    def draw_overlay(self, surface, camera, tilemap):
        """조명 위에 덧그리는 예고 테두리·화살표 (어두운 곳에서도 패턴이 꼭 보이게).
        불꽃을 맨 먼저 그려서, 돌진·차선 예고 테두리가 늘 불꽃 위에 보이게 한다."""
        t = self.anim_t
        for f in self.fires:                      # 불꽃: 조명 위지만 예고보다 아래, 낮고 탁하게
            self._draw_flames(surface, camera, f)
        if self.state in ("windup", "drift", "rev_wind"):
            r = self.charge_path(tilemap)
            sx, sy = camera.world_to_screen(r.x, r.y)
            col = (255, 90, 90) if int(t * 14) % 2 else (200, 40, 40)
            if self.chicken:
                col = (255, 226, 90) if int(t * 14) % 2 else (255, 140, 40)       # 정면 승부: 금색 테두리
            if self.state == "rev_wind":
                col = (255, 255, 255) if int(t * 10) % 2 else (255, 90, 90)    # 후진: 흰 불빛 깜빡
            pygame.draw.rect(surface, col, (sx, sy, r.w, r.h), 2)
        if self.turn is not None and self.state in ("windup", "charge"):
            r2 = self.turn[2]
            sx, sy = camera.world_to_screen(r2.x, r2.y)
            pygame.draw.rect(surface, (255, 90, 90) if int(t * 14) % 2 else (200, 40, 40), (sx, sy, r2.w, r2.h), 2)
        for lane in self.lanes:
            if not lane.active:
                r = lane.danger_rect(tilemap.width * T, tilemap.height * T)
                sx, sy = camera.world_to_screen(r.x, r.y)
                pygame.draw.rect(surface, LANE_COLORS["rush" if lane.rush else "call"][1], (sx, sy, r.w, r.h), 2)
                self._chevrons(surface, camera, lane, r)
        if self.state == "door":
            for r in self.door_rects():
                sx, sy = camera.world_to_screen(r.x, r.y)
                pygame.draw.rect(surface, (255, 220, 90), (sx, sy, r.w, r.h), 2)
        for bag in self.bags:
            sx, sy = camera.world_to_screen(bag.target.x, bag.target.y)
            pygame.draw.circle(surface, (255, 200, 120), (int(sx), int(sy)), bag.radius, 2)
        if self.state in ("honk", "shift"):
            sx, sy = camera.world_to_screen(self.pos.x, self.pos.y)
            col = (255, 170, 40) if self.state == "honk" else (255, 60, 60)
            pygame.draw.circle(surface, col, (int(sx), int(sy)), int(self.honk_r * T), 2)

    @staticmethod
    def _rect_fx(surface, camera, r, fill, edge):
        """반투명 예고 상자. 화면에 보이는 부분만, 같은 크기·색은 만들어 둔 걸 다시 쓴다 (차선 여러 줄도 가볍게)."""
        sx, sy = camera.world_to_screen(r.x, r.y)
        full = pygame.Rect(round(sx), round(sy), max(1, r.w), max(1, r.h))
        vis = full.clip(surface.get_rect())
        if vis.w <= 0 or vis.h <= 0:
            return
        fill = fill[:3] + (fill[3] // 8 * 8,)              # 알파를 8단계로 묶어 캐시가 커지지 않게
        key = (vis.w, vis.h, fill)
        layer = _FX_CACHE.get(key)
        if layer is None:
            if len(_FX_CACHE) > 160:
                _FX_CACHE.clear()
            layer = pygame.Surface((vis.w, vis.h), pygame.SRCALPHA)
            layer.fill(fill)
            _FX_CACHE[key] = layer
        surface.blit(layer, vis.topleft)
        pygame.draw.rect(surface, edge[:3], full, 3)

    def _chevrons(self, surface, camera, lane, r):
        """진행 방향을 알려 주는 >>> 화살표가 흘러간다."""
        gap = 96
        off = (self.anim_t * 260) % gap
        n = (r.w if lane.axis == "row" else r.h) // gap + 2
        for i in range(n):
            s = i * gap + off if lane.forward > 0 else (n - i) * gap - off
            if lane.axis == "row":
                x, y = r.x + s, r.centery
                pts = [(x - 10 * lane.forward, y - 14), (x + 8 * lane.forward, y), (x - 10 * lane.forward, y + 14)]
            else:
                x, y = r.centerx, r.y + s
                pts = [(x - 14, y - 10 * lane.forward), (x, y + 8 * lane.forward), (x + 14, y - 10 * lane.forward)]
            pts = [camera.world_to_screen(px, py) for px, py in pts]
            pygame.draw.lines(surface, (255, 220, 255) if lane.rush else (225, 210, 255), False, pts, 4)

    def draw_fx(self, surface, camera):
        """유령 택시와 날아가는 가방 (캐릭터들 위에 그린다)."""
        for lane in self.lanes:
            if not lane.active:
                continue
            frames = self.frames_right if lane.forward > 0 or lane.axis == "col" else self.frames_left
            img = anim.tinted(frames[int(self.anim_t * 16) % 4], (70, 60, 20))
            r = lane.rect()
            back = pygame.Vector2(-lane.forward, 0) if lane.axis == "row" else pygame.Vector2(0, -lane.forward)
            for j, alpha in ((3, 40), (2, 70), (1, 110), (0, 190)):     # 잔상 → 본체
                p = pygame.Vector2(r.midbottom) + back * j * 46
                sx, sy = camera.world_to_screen(p.x, p.y)
                below = (64 - WHEEL_BOTTOM) * img.get_height() // 64
                anim.blit_alpha(surface, img, img.get_rect(midbottom=(sx, sy + below)), alpha)
        for bag in self.bags:
            if bag.flying:
                g = bag.ground()
                sx, sy = camera.world_to_screen(g.x, g.y - bag.height())
                self._draw_bag(surface, (sx, sy), bag.color, bag.progress * 720)
        self.draw_thrown(surface, camera)

    @staticmethod
    def _draw_bag(surface, center, color, spin):
        """여행 가방: 몸통 + 손잡이 + 띠. 날아가며 빙글빙글 돈다."""
        img = anim.rotated(_bag_image(color), spin)
        surface.blit(img, img.get_rect(center=(int(center[0]), int(center[1]))))

    def _draw_ground_bag(self, surface, camera, bag):
        """바닥 캐리어: 금빛 고리가 숨 쉬듯 커졌다 작아지고(주울 수 있음), 사라지기 1.5초 전부터 깜빡인다."""
        left = BAG_PICK_LIFE - bag.t
        if left < 1.5 and int(self.anim_t * 10) % 2:
            return
        sx, sy = camera.world_to_screen(bag.pos.x, bag.pos.y)
        pulse = 0.5 + 0.5 * math.sin(self.anim_t * 6 + bag.pos.x)
        R = int(24 + 6 * pulse)
        ring = pygame.Surface((R * 2 + 4, R * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(ring, (255, 214, 70, 60 + int(60 * pulse)), (R + 2, R + 2), R)
        pygame.draw.circle(ring, (255, 236, 150, 220), (R + 2, R + 2), R, 2)
        surface.blit(ring, (sx - R - 2, sy - R - 2))
        self._draw_bag(surface, (sx, sy - 10 - 3 * pulse), bag.color, 0)

    def combo_preview(self):
        """택시 밑에 보여 줄 콤보 순서 (2페이즈부터). 예고 중이면 미리 정한 콤보, 콤보 중이면 큐에 남은 동작.
        맨 끝은 늘 'end'(엔진 과열 = 3대 기회). 콤보가 아니면 빈 리스트."""
        if self.phase < 2 or self.chicken:
            return []
        if self.state in ("windup", "feint") and self.plan is not None:
            return list(self.plan) + ["end"]
        if self.state in COMBO_STATES and self.combo_total > 1 and (self.queue or self.state in CRASH_STATES_MOVING):
            return list(self.queue) + ["end"]          # 큐 앞(왼쪽)이 다음 동작
        return []

    def draw_combo_preview(self, surface, camera):
        """콤보 큐 미리보기: 택시 밑에 '다음 > 후진 > 드리프트 > 과열' 칩을 줄지어 그린다 (맨 앞이 크게).
        조명 위에 그려서 어두워도 보인다. 큐(deque)가 화면에 그대로 보이는 자리."""
        items = self.combo_preview()
        if not items:
            return
        from src.ui import text
        chips = []
        for i, name in enumerate(items):
            label, color = COMBO_NAMES[name]
            chips.append(text.render(label, "b" if i == 0 else "s", color, 2, outline=(20, 8, 6)))
        arrow = text.render(">", "s", (200, 200, 210), 2, outline=(20, 8, 6))
        head = text.render("다음", "s", (230, 230, 240), 2, outline=(20, 8, 6))
        width = head.get_width() + 6 + sum(c.get_width() for c in chips) + (arrow.get_width() + 8) * len(chips)
        sx, sy = camera.world_to_screen(self.rect.centerx, self.rect.bottom + 12)
        x = int(sx - width / 2)
        h = max(c.get_height() for c in chips) + 6
        panel = pygame.Surface((width + 12, h), pygame.SRCALPHA)
        panel.fill((10, 8, 20, 170))
        surface.blit(panel, (x - 6, int(sy)))
        cy = int(sy) + h // 2
        surface.blit(head, head.get_rect(midleft=(x, cy)))
        x += head.get_width() + 6
        for c in chips:
            surface.blit(arrow, arrow.get_rect(midleft=(x, cy)))
            x += arrow.get_width() + 4
            surface.blit(c, c.get_rect(midleft=(x, cy)))
            x += c.get_width() + 4

    def draw_parry_hint(self, surface, camera, world):
        """정면 승부 타이밍 원 (흑곰 둘레): 금색 원 = 패리 창, 흰 원 = 택시 앞코까지 거리.
        흰 원이 금색 원 안으로 들어오면 'Space!' (원은 조명 위에 그려서 어두워도 보인다)."""
        if not (self.chicken and self.state in ("windup", "charge")):
            return
        p = world.player
        if not self.charge_path(world.tilemap).colliderect(p.hitbox):
            return
        gap = self._front_gap(p)
        if gap is None:
            return
        sx, sy = camera.world_to_screen(p.feet.x, p.feet.y - 30)
        base = 22
        gold = base + PARRY_REACH * 0.5
        now = base + max(0.0, gap) * 0.5
        hot = self.parry_window(world)
        pygame.draw.circle(surface, (40, 24, 0), (int(sx), int(sy)), int(gold) + 2, 6)
        pygame.draw.circle(surface, (255, 214, 70) if not hot else (255, 255, 160), (int(sx), int(sy)), int(gold), 4)
        if now < gold * 3:
            pygame.draw.circle(surface, (255, 255, 255), (int(sx), int(sy)), int(now), 3)
        # 'Space 막기' 글자는 발밑 Space 단추 안내(play.py)가 맡는다 — 창 안이면 단추가 밝게 깜빡인다

    def draw_thrown(self, surface, camera):
        """흑곰이 던진 캐리어 (택시 쪽으로 포물선, 빙글빙글)."""
        for bag in self.thrown:
            g = bag.ground(self.pos)
            sx, sy = camera.world_to_screen(g.x, g.y - 30 - bag.height())
            self._draw_bag(surface, (sx, sy), bag.color, bag.progress * 900)

    def _local(self, img, rect, x, y):
        """원본(128×64) 좌표 → 지금 그리는 이미지 위 화면 좌표 (좌우 뒤집힘·차체 들썩임 반영)."""
        sx = rect.w / 128
        sy = rect.h / 64
        ox, oy = BODY_OFFSETS[getattr(self, "_frame", 0)]
        x, y = x + ox, y + oy
        if self.right:
            x = 128 - x
        return rect.x + x * sx, rect.y + y * sy

    def draw(self, surface, camera):
        frames = self.frames_right if self.right else self.frames_left
        moving = self.state in ("roam", "charge", "confused", "reverse")
        if moving:
            i = int(self.anim_t * (14 if self.state in ("charge", "reverse") else 8)) % 4
        elif self.state in REV_STATES:           # 제자리 공회전: 차체가 들썩이고 배기가스가 뿜어 나온다
            i = int(self.anim_t * 18) % 4
        else:
            i = 0
        if self.state == "reverse":
            i = (3 - i) % 4                     # 후진: 바퀴가 거꾸로 돈다
        self._frame = i
        img = frames[i]
        k = S.TAXI_DRAW_SCALE
        wins = self.window_right if self.right else self.window_left
        if wins and self.window > 0 and self.state != "defeated":
            # 운전석 창문 조각을 덮어 그린다: 열린 정도 0~4단계, 다 열리면 말할 때 입이 벙긋
            step = min(4, int(self.window * 4 + 0.5))
            if step == 4 and self.talk_t > 0 and int(self.anim_t * 8) % 2:
                step = 5
            img = img.copy()
            ox, oy = BODY_OFFSETS[i]                   # 차체가 들썩인 만큼 창문도 같이
            wx = (WINDOW_AT[0] + ox) * k if not self.right else img.get_width() - (WINDOW_AT[0] + ox + 24) * k
            img.blit(wins[step], (wx, (WINDOW_AT[1] + oy) * k))
        sx, sy = camera.world_to_screen(self.rect.centerx, self.rect.bottom)
        shake, bob = 0, 0
        if self.state in ("windup", "honk", "shift", "rev_wind", "trunk", "door"):
            shake = 2 if int(self.anim_t * 30) % 2 else -2
            if self.state == "shift":
                shake *= 3
            img = pygame.transform.scale(img, (img.get_width(), int(img.get_height() * (0.95 if int(self.anim_t * 15) % 2 else 1.0))))
        elif self.state == "drift":          # 드리프트: 차가 기울며 미끄러진다
            img = pygame.transform.rotate(img, 6 * (1 if self.right else -1) * (1 if int(self.anim_t * 20) % 2 else 0.5))
        elif self.state == "feint":
            shake = 4 if self.right else -4
        elif self.state == "crashed" and self.stun_kind == "parry":    # 정면 승부에 진 택시: 옆으로 벌러덩
            age = self.total - self.timer
            ang = 18 * (1 if self.right else -1) * (1 - anim.clamp01(age / 0.25) * 0.4)
            img = pygame.transform.rotate(img, ang)
        elif self.state == "crashed":
            age = self.total - self.timer
            if age < 0.3:                      # 쾅! 납작해졌다가 돌아옴
                q = 1 - age / 0.3
                img = pygame.transform.scale(img, (int(img.get_width() * (1 + 0.18 * q)), int(img.get_height() * (1 - 0.18 * q))))
        elif moving:
            bob = -2 if int(self.anim_t * 10) % 2 else 0
        # 바퀴 아래 끝이 충돌 상자 바닥에 오게
        below = (64 - WHEEL_BOTTOM) * img.get_height() // 64
        rect = img.get_rect(midbottom=(sx + shake, sy + below + bob))
        self._screen_rect = rect                     # 무대 분위기(boss_mood)가 지붕 표시등을 붙일 화면 위치
        shadow = pygame.Surface((int(rect.w * 0.7), 16), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 100), shadow.get_rect())
        surface.blit(shadow, shadow.get_rect(center=(sx, sy - 2)))
        if self.state in ("door", "door_hit"):
            self._draw_doors(surface, camera, back=True)
        if self.state == "frozen":
            img = img.copy()
            img.fill((150, 210, 255), special_flags=pygame.BLEND_RGB_MULT)
        elif self.flash > 0 and int(self.flash * 30) % 2 == 0:
            img = img.copy()
            img.fill((255, 255, 255), special_flags=pygame.BLEND_RGB_ADD)
        elif self.state == "defeated":
            img = img.copy()
            img.fill((120, 110, 100), special_flags=pygame.BLEND_RGB_MULT)
        elif self.state == "crashed" and self.stun_kind == "overheat" and int(self.anim_t * 6) % 2:
            img = img.copy()
            img.fill((60, 20, 0), special_flags=pygame.BLEND_RGB_ADD)      # 엔진 과열: 벌겋게
        elif self.last_stand and int(self.anim_t * 4) % 2:
            img = img.copy()
            img.fill((40, 0, 0), special_flags=pygame.BLEND_RGB_ADD)       # 막차: 차가 벌겋게 달아오른다
        surface.blit(img, rect)
        if self.state in ("trunk", "trunk_out"):
            self._draw_trunk(surface, img, rect)
        if self.state in ("door", "door_hit"):
            self._draw_doors(surface, camera, back=False)
        elif self.state == "defeated":               # 쓰러진 뒤: 앞쪽 문이 천천히 열리고 여자친구가 내린다
            self._draw_doors(surface, camera, back=False, k=anim.ease_out_back(anim.clamp01(self.anim_t_defeat / 0.5)))
        if self.state in ("windup", "drift") and int(self.anim_t * 10) % 2 == 0:   # 돌진 예고: 전조등 번쩍
            self._glow(surface, self._local(img, rect, *HEADLIGHT), (255, 250, 200))
        if self.state in ("rev_wind", "reverse") and int(self.anim_t * 8) % 2 == 0:  # 후진등: 하얗게 깜빡
            self._glow(surface, self._local(img, rect, *TAILLIGHT), (255, 255, 255))
        if self.state == "signal" and int(self.anim_t * 6) % 2 == 0:               # 깜빡이: 주황 앞뒤로
            self._glow(surface, self._local(img, rect, *HEADLIGHT), (255, 170, 40))
            self._glow(surface, self._local(img, rect, *TAILLIGHT), (255, 170, 40))
        if self.wary > 0 and not self.vulnerable:            # 경계 중: 지붕 위에 빗금 친 캐리어 + 남은 시간 고리
            c = (rect.centerx, rect.top - 30)
            frac = self.wary / COUNTER_WARY
            pygame.draw.circle(surface, (30, 20, 4), c, 22)
            pygame.draw.arc(surface, (255, 140, 40), pygame.Rect(c[0] - 20, c[1] - 20, 40, 40),
                            math.pi / 2, math.pi / 2 + math.tau * frac, 4)
            bag = _bag_image((150, 150, 160))
            surface.blit(bag, bag.get_rect(center=c))
            pygame.draw.line(surface, (255, 70, 50), (c[0] - 13, c[1] + 13), (c[0] + 13, c[1] - 13), 4)
        if self.vulnerable:                                  # 남은 타수: 지붕 위 금색 점 (때릴 때마다 하나씩 꺼짐)
            left = max(0, self.hit_limit() - self.stun_hits)
            n = self.hit_limit()
            x0 = rect.centerx - (n * 18 - 6) // 2
            for i in range(n):
                on = i < left
                r = pygame.Rect(x0 + i * 18, rect.top - 30, 12, 12)
                pygame.draw.rect(surface, (30, 20, 4), r.inflate(4, 4))
                pygame.draw.rect(surface, (255, 214, 70) if on else (70, 60, 40), r)

    @staticmethod
    def _glow(surface, pos, color):
        glow = pygame.Surface((60, 60), pygame.SRCALPHA)
        pygame.draw.circle(glow, color + (160,), (30, 30), 28)
        pygame.draw.circle(glow, (255, 255, 240, 255), (30, 30), 10)
        surface.blit(glow, (pos[0] - 30, pos[1] - 30))

    def _draw_trunk(self, surface, img, rect):
        """트렁크 뚜껑이 벌떡 열린다 (경첩은 뒷유리 쪽)."""
        age = self.total - self.timer if self.state == "trunk" else 1.0
        open_k = anim.ease_out_back(anim.clamp01(age / 0.25)) if self.state == "trunk" else 1.0
        if self.state == "trunk_out":
            open_k = 1 - anim.clamp01((self.total - self.timer - 0.3) / 0.25)
        hinge = pygame.Vector2(self._local(img, rect, TRUNK[0], TRUNK[1]))
        length = 18 * rect.w / 128
        side = 1 if not self.right else -1                # 뚜껑은 차 뒤쪽으로 뻗는다
        ang = math.radians(-70 * open_k)
        tip = hinge + pygame.Vector2(math.cos(ang) * side, math.sin(ang)) * length
        pygame.draw.line(surface, (20, 16, 10), hinge, tip, 9)
        pygame.draw.line(surface, (250, 200, 40), hinge, tip, 5)

    def _draw_doors(self, surface, camera, back, k=None):
        """문짝: 위쪽 문은 차 뒤(back)에, 아래쪽 문은 차 앞에 그려서 겹침이 자연스럽게."""
        if k is not None:
            pass
        elif self.state == "door":
            k = 0.12 * anim.clamp01((self.total - self.timer) / self.total)       # 살짝 들썩
        else:
            k = anim.ease_out_back(anim.clamp01((self.total - self.timer) / 0.12))
        top, bottom = self.door_rects()
        r = top if back else bottom
        h = max(4, int(DOOR_REACH * k))
        door = pygame.Rect(r.x + 6, 0, r.w - 12, h)
        if back:                                   # 먼 쪽 문은 지붕 위로 삐죽 보인다
            door.bottom = self.rect.bottom - (WHEEL_BOTTOM - 22) * S.TAXI_DRAW_SCALE
        else:
            door.top = self.rect.bottom - 6
        sx, sy = camera.world_to_screen(door.x, door.y)
        pygame.draw.rect(surface, (20, 16, 10), (sx - 2, sy - 2, door.w + 4, door.h + 4), border_radius=3)
        pygame.draw.rect(surface, (250, 200, 40), (sx, sy, door.w, door.h), border_radius=3)
        if h > 20:
            pygame.draw.rect(surface, (200, 220, 235), (sx + 8, sy + (6 if back else h - 18), door.w - 16, 12))

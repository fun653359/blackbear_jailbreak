"""간수 상태 기계 (FSM, Finite State Machine).  — 담당: 서혜인

간수는 항상 '상태' 하나에 있고, '사건(event)'이 생기면 표에 적힌 다음 상태로 바뀐다.
if문을 여기저기 흩어 놓는 대신 전이표(딕셔너리) 하나에 규칙을 모아서
어떤 상태에서 무슨 일이 생기면 어디로 가는지 한눈에 보이게 했다.

상태
- PATROL     순찰: 정해진 경로를 돈다
- SUSPICIOUS 의심: 소리를 들었거나 뭔가 봤다 → 그 위치로 확인하러 간다
- CHASE      추격: 플레이어를 확실히 봤다 → BFS로 쫓아간다 (닿으면 검거)
- SEARCH     수색: 놓쳤다 → 마지막 목격 위치에서 두리번거린다
- RETURN     복귀: 포기하고 순찰 경로로 돌아간다
- STUNNED    기절: 정면 공격을 맞음 (잠깐)
- FROZEN     얼음: 밈 스킬 '얼음땡'
- CONFUSED   혼란: 밈 스킬 '어쩔티비'
- KO         제압: 등 뒤 기습을 당함 (스테이지 끝까지 쓰러져 있음)
"""

PATROL = "PATROL"
SUSPICIOUS = "SUSPICIOUS"
CHASE = "CHASE"
SEARCH = "SEARCH"
RETURN = "RETURN"
STUNNED = "STUNNED"
FROZEN = "FROZEN"
CONFUSED = "CONFUSED"
KO = "KO"

# 사건
SAW_PLAYER = "SAW_PLAYER"        # 의심 게이지가 가득 참
GLIMPSE = "GLIMPSE"              # 플레이어를 살짝 봄 (게이지가 차기 시작)
HEARD_NOISE = "HEARD_NOISE"      # 발소리·알람
RADIO_CALL = "RADIO_CALL"        # 동료 무전 → 바로 추격
LOST_PLAYER = "LOST_PLAYER"      # 시야에서 사라짐
ARRIVED = "ARRIVED"              # 목표 칸 도착
SEARCH_DONE = "SEARCH_DONE"      # 수색 시간 끝
BACK_ON_ROUTE = "BACK_ON_ROUTE"  # 순찰 경로 복귀 완료
HIT_FRONT = "HIT_FRONT"          # 정면 공격 맞음
TAKEDOWN = "TAKEDOWN"            # 등 뒤 기습
FREEZE = "FREEZE"                # 얼음땡
CONFUSE = "CONFUSE"              # 어쩔티비
TIMER_DONE = "TIMER_DONE"        # 기절·얼음·혼란 시간 끝

# 어느 상태에서든 같은 결과가 나는 사건
_ANY = {
    TAKEDOWN: KO,
    FREEZE: FROZEN,
}

# 전이표: (현재 상태, 사건) -> 다음 상태
TRANSITIONS = {
    (PATROL, GLIMPSE): SUSPICIOUS,
    (PATROL, HEARD_NOISE): SUSPICIOUS,
    (PATROL, SAW_PLAYER): CHASE,
    (PATROL, RADIO_CALL): CHASE,
    (PATROL, HIT_FRONT): STUNNED,
    (PATROL, CONFUSE): CONFUSED,

    (SUSPICIOUS, SAW_PLAYER): CHASE,
    (SUSPICIOUS, RADIO_CALL): CHASE,
    (SUSPICIOUS, HEARD_NOISE): SUSPICIOUS,  # 새 소리 쪽으로 목표만 갱신
    (SUSPICIOUS, ARRIVED): SEARCH,
    (SUSPICIOUS, HIT_FRONT): STUNNED,
    (SUSPICIOUS, CONFUSE): CONFUSED,

    (CHASE, LOST_PLAYER): SEARCH,
    (CHASE, HIT_FRONT): STUNNED,
    (CHASE, CONFUSE): CONFUSED,

    (SEARCH, SAW_PLAYER): CHASE,
    (SEARCH, GLIMPSE): CHASE,  # 이미 경계 중이라 살짝만 봐도 추격
    (SEARCH, HEARD_NOISE): SUSPICIOUS,
    (SEARCH, RADIO_CALL): CHASE,
    (SEARCH, SEARCH_DONE): RETURN,
    (SEARCH, HIT_FRONT): STUNNED,
    (SEARCH, CONFUSE): CONFUSED,

    (RETURN, GLIMPSE): SUSPICIOUS,
    (RETURN, SAW_PLAYER): CHASE,
    (RETURN, HEARD_NOISE): SUSPICIOUS,
    (RETURN, RADIO_CALL): CHASE,
    (RETURN, BACK_ON_ROUTE): PATROL,
    (RETURN, HIT_FRONT): STUNNED,
    (RETURN, CONFUSE): CONFUSED,

    (STUNNED, TIMER_DONE): CHASE,     # 맞고 일어나면 화나서 추격
    (FROZEN, TIMER_DONE): SEARCH,     # 녹으면 주변부터 수색
    (CONFUSED, TIMER_DONE): RETURN,   # 정신 차리면 순찰로
}

# 경계 상태: 이 상태의 간수가 하나라도 있으면 HUD에 '경계' 표시
ALERT_STATES = frozenset({CHASE, SEARCH, SUSPICIOUS})
# 움직이지 못하는 상태
DISABLED_STATES = frozenset({STUNNED, FROZEN, KO})


class GuardFSM:
    """간수 한 명의 상태를 들고 있는 작은 객체."""

    def __init__(self, state=PATROL):
        self.state = state
        self.history = [state]  # 디버그·테스트용 기록

    def handle(self, event):
        """사건을 처리하고 (바뀌었는지, 새 상태)를 돌려준다. 표에 없으면 그대로."""
        if self.state == KO:  # 제압된 간수는 아무것도 안 함
            return False, self.state
        nxt = _ANY.get(event) or TRANSITIONS.get((self.state, event))
        if nxt is None:
            return False, self.state
        changed = nxt != self.state
        self.state = nxt
        if changed:
            self.history.append(nxt)
        return changed, nxt

    @property
    def alert(self):
        return self.state in ALERT_STATES

    @property
    def disabled(self):
        return self.state in DISABLED_STATES

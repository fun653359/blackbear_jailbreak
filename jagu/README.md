# 흑곰의 감옥탈출 (jagu)

억울한 누명으로 16년 형을 받은 흑곰이 간수의 눈과 귀를 피해 감옥을 빠져나가고,
여자친구를 납치한 택시기사를 막는 **격자 기반 잠입 퍼즐 게임**. (pygame-ce)

**스테이지 5개** — 1 감옥 B동(튜토리얼) · 2 감시 복도 · 3 세탁실(숨는 곳·환풍구) · 4 감시탑(CCTV) · 5 택시 승강장(보스).
TV를 보면 능력마다 다른 방송이 나오며 랜덤 밈 능력을 얻고, 스테이지 곳곳의 **밈 짤 카드**를 모아 짤 도감을 채운다.

## 실행

```bash
pip install -r requirements.txt
python main.py
```

## 조작
| 키 | 기능 |
|---|---|
| W A S D / 방향키 | 이동 |
| Shift | 달리기 (발소리가 퍼져 간수가 들음) |
| 마우스 | 몸이 향하는 방향 (냥냥펀치·가즈아) · 포획 그물 조준 — 시야는 캐릭터 둘레 360° |
| E | 열쇠 줍기 · 문 열기 · TV 시청 · 빨래 바구니에 숨기/나오기 · 짤 카드 줍기 |
| Space | 주먹 (간수 **등 뒤 = 무전기 탈취**, 정면 = 20 피해 + 무전으로 동료 호출) |
| 1 2 3 | 밈 능력 |
| ESC | 일시정지 메뉴 |
| F3 | **알고리즘 보기** (BFS 경로, 시야선, FSM 상태, 소리 범위) — 발표 시연용 |
| F1 / F2 | 조명 켜기·끄기 / 충돌 상자 |

## 폴더 구조
```
main.py                 실행
src/
  game.py               앱 본체 (장면 스택, 저장, 소리)
  world.py              한 스테이지의 게임 규칙
  settings.py           모든 수치·상수
  systems/              ★ 알고리즘 (pygame 없이 테스트됨)
    pathfinding.py        BFS 추격            — 양다니엘
    guard_fsm.py          간수 FSM            — 서혜인
    sight.py              브레젠험 시야·기습   — 김태건
    noise.py              소리 플러드 필       — 김태건
    save_load.py          JSON 저장           — 이예나
    ranking.py            병합 정렬 랭킹       — 이예나
    level_check.py        레벨 클리어 가능 검사
  entities/             간수, 택시 보스, 열쇠·문·TV·함정, 연출
  levels/               스테이지 1~5 글자 지도 + 로더 (1·2·5 피그마 기준, 3·4 추가)
  scenes/               타이틀, 플레이, 일시정지·설정·저장·기록, 결과·WASTED·엔딩
  ui/ hud.py            글꼴·버튼·패널, 게임 중 정보
assets/                 팀 그림 + gen/(생성 그림) + sfx/ + fonts/
tools/                  그림·소리 생성기, QA 봇 (개발용)
tests/                  자동 테스트
docs/                   알고리즘 설명서, 기획 수치표
```

## 테스트

```bash
pip install -r requirements-dev.txt
python -m pytest
```
알고리즘 단위 테스트, 지도 클리어 가능 검사, 자동 플레이 봇, 간수 AI·능력·함정, 무작위 입력(게임 5스테이지 + 메뉴) 테스트 102개가 들어 있다 (QA 봇·연출 효과·새 기믹 테스트 포함).

### QA 봇 (자동으로 여러 판 플레이하고 보고서 만들기)
```bash
python tools/qa_bot.py --runs 10        # 2~3분 → qa_report/QA_REPORT.md
```
간수가 켜진 채로 1→2→3 스테이지를 이어서 플레이하고, 클리어율·시간·남은 HP·잡힌 위치(지도 그림)·프레임 시간·메뉴 무작위 입력 오류를 정리한다.
지도나 수치를 고친 뒤 돌려서 **난이도가 어떻게 바뀌었는지 숫자로 비교**하는 용도. 최근 결과: `docs/QA_REPORT.md`

### 애니메이션 시연 영상 (발표용)
```bash
python tools/record_demo.py              # 1~2분 → demo/animation_demo.mp4 (ffmpeg 필요)
python tools/record_demo.py --preview    # 영상 대신 중요한 장면 사진 몇 장
```
게임을 대본대로 자동 연출해서 전환·타격감·능력 효과·택시전·결과 화면을 약 40초로 찍는다. 연출 목록은 `CHANGES.md` G.

## 웹 (HTML 한 파일)

```bash
cd web
pip install pygbag
python build_static.py
python -m http.server 8000      # → http://localhost:8000/jagu.html
```

## 문서
- `docs/ALGORITHMS.md` — 알고리즘 5종: 선택 이유, 동작 원리, 시연 방법, 예상 질문
- `docs/design.md` — 밈 능력·간수 HP·함정·보스·별 기준 등 기획 수치 (피그마 반영)
- `docs/QA_REPORT.md` — QA 봇 결과와 그걸 보고 고친 점
- `CHANGES.md` — 원본에서 고친 점, 기획서와 달라진 점
- `CREDITS.md` — 리소스 출처 · `AI_LOG.md` — AI 활용 내역과 담당자별 설명 포인트

# 리소스 출처 (기획서 9번 표에 옮겨 적기)

| 구분 | 리소스 | 출처 · 제작 도구 | 라이선스 · 비고 |
|---|---|---|---|
| 이미지 | `assets/tile1~3.png`, `torch.png`, `player.png` | 팀 자체 제작 | 팀 소유 |
| 이미지 | `assets/taxi_drive.png` (택시 주행 4프레임: 차체 들썩임·배기가스, 원본 `assets/source/taxi_drive.aseprite`) | 팀 자체 제작 (김태건, Aseprite) | 팀 소유 |
| 이미지 | `assets/guard.png` (간수 4방향×4프레임), `assets/taxi.png` (택시), `assets/player_death.png` (흑곰 쓰러지는 4프레임), `assets/guard_death.png` (간수 쓰러지는 4프레임) | 팀 자체 제작 (김태건) | 팀 소유 |
| 이미지 | `assets/source/fire.aseprite` (불 타이어 불길 3프레임) → `assets/gen/fire_frames.png` | 팀 자체 제작 (Aseprite, 김태건 제공 — 그린 사람 확인 후 적기) | 팀 소유 |
| 이미지 | `assets/source/girl_original.png` (여자친구 원본 도트 20×30), `assets/girl_base.png` (같은 디자인의 이전 버전, 지금은 안 씀) | 팀 자체 제작 (이예나) | 팀 소유 |
| 이미지 | `assets/girl_sheet.png` (여자친구: 정면 2 + 옆걸음 2, 1536×1024) | 생성형 AI(ChatGPT, OpenAI)로 제작 — 이예나 원본 도트(`assets/source/girl_original.png`)를 바탕으로 거의 새로 그림 | AI 생성 그림 (원본 아이디어·디자인은 팀) |
| 이미지 | `assets/gen/girl.png` | `girl_sheet.png`를 128×80 도트로 복원 → 검은 배경 투명 → 흑곰과 같은 키(30px)로 다수결 축소 → 16×32 칸 4개 (`tools/make_art.py make_girl`) | 그림은 원본 그대로, 변환은 생성형 AI(Claude)로 만든 코드 |
| 이미지 | `assets/gen/taxi_frames.png`, `taxi_window.png`, `player_death.png`, `guard_death.png` | 팀 주행 4프레임에 바퀴살 점만 더함, 팀 택시 그림에서 운전석 창문이 내려가는 6프레임(기사 얼굴, 입 벙긋)을 만듦, 쓰러지는 그림은 잘라서 4칸으로 | 원본은 팀 그림 |
| 이미지 | `assets/gen/` 열쇠·문·TV·출구·함정·아스팔트·방벽·밈 아이콘 7종·환풍구·빨래 바구니·짤 카드 | `tools/make_art.py` (Pillow로 도트 직접 찍기) | 생성형 AI(Claude)로 제작. 냥냥펀치·포획 그물 아이콘은 피그마의 참고 사진(고양이 사진, 몬스터볼)을 쓰지 않고 새로 그림 |
| 글꼴 | `assets/fonts/Galmuri*.ttf` | 갈무리, quiple — https://github.com/quiple/galmuri | SIL Open Font License 1.1 (`assets/fonts/ofl.md` 동봉) |
| 효과음 | `assets/sfx/*.ogg` (27개: 간수 발소리, TV 지지직, 무전기 부서짐, 냥냥펀치, 그물, 불 끄기 포함) | `tools/make_sounds.py` (사각파·삼각파·잡음 합성, jsfxr 방식) | 생성형 AI(Claude)로 제작 |
| 배경음 | `bgm_title`, `bgm_prison`, `bgm_boss` | `tools/make_sounds.py` | 생성형 AI(Claude)로 제작. 피그마에 적힌 GTA 음악은 저작권 때문에 쓰지 않음 |
| 밈 소재 | 능력 이름(냥냥펀치, 포획 그물, 불 좀 꺼줄래, 가즈아, 아싸 모드, 얼음땡, 어쩔티비), 택시 대사, TV 채널 이름(냥냥 TV, 얼음땡 기상청, 어쩔 홈쇼핑 등), 짤 카드 6장 문구 | 일반 유행어를 **글자로만** 사용 | 피그마에 붙어 있던 실존 인물 사진은 사용하지 않음 (사진·영상·음성 없음) |
| 외부 코드 | 없음 | — | pygame-ce (LGPL) 라이브러리만 사용 |
| 그림(코드) | 여행 가방·불길·하트·흑곰 발자국·소리선, 간수 선글라스, 택시 트렁크·문짝 | 게임 안에서 pygame 도형으로 그림 (`taxi.py`, `effects.py`, `guard.py`) | 생성형 AI(Claude)로 제작 |
| 그림(코드) | 스테이지 가구(간수 책상·서류함·드럼 세탁기·감시 모니터 콘솔), 택시 승강장 가로등 | `src/decor.py` (32px에 도트를 찍고 2배 — 팀 타일과 같은 크기) | 생성형 AI(Claude)로 제작 |
| 그림(코드) | 타이틀 밤 풍경(달·별·감옥 담장·철조망·감시탑·탐조등), 발바닥·초시계·별·메달 아이콘 | `src/scenes/title.py`, `src/ui/widgets.py` (`pixel_icon`) | 생성형 AI(Claude)로 제작 |

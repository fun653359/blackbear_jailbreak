# 리소스 출처 (기획서 9번 표에 옮겨 적기)

| 구분 | 리소스 | 출처 · 제작 도구 | 라이선스 · 비고 |
|---|---|---|---|
| 이미지 | `assets/tile1~3.png`, `torch.png`, `player.png` | 팀 자체 제작 | 팀 소유 |
| 이미지 | `assets/gen/guard.png`, `girl.png` | `player.png`를 다시 칠하고 모자·머리카락 추가 (`tools/make_art.py`) | 생성형 AI(Claude)로 만든 코드로 생성, 원본은 팀 그림 |
| 이미지 | `assets/gen/` 열쇠·문·TV·출구·함정·아스팔트·방벽·택시·밈 아이콘 7종·환풍구·빨래 바구니·짤 카드 | `tools/make_art.py` (Pillow로 도트 직접 찍기) | 생성형 AI(Claude)로 제작. 냥냥펀치·포획 그물 아이콘은 피그마의 참고 사진(고양이 사진, 몬스터볼)을 쓰지 않고 새로 그림 |
| 글꼴 | `assets/fonts/Galmuri*.ttf` | 갈무리, quiple — https://github.com/quiple/galmuri | SIL Open Font License 1.1 (`assets/fonts/ofl.md` 동봉) |
| 효과음 | `assets/sfx/*.ogg` (27개: 간수 발소리, TV 지지직, 무전기 부서짐, 냥냥펀치, 그물, 불 끄기 포함) | `tools/make_sounds.py` (사각파·삼각파·잡음 합성, jsfxr 방식) | 생성형 AI(Claude)로 제작 |
| 배경음 | `bgm_title`, `bgm_prison`, `bgm_boss` | `tools/make_sounds.py` | 생성형 AI(Claude)로 제작. 피그마에 적힌 GTA 음악은 저작권 때문에 쓰지 않음 |
| 밈 소재 | 능력 이름(냥냥펀치, 포획 그물, 불 좀 꺼줄래, 가즈아, 아싸 모드, 얼음땡, 어쩔티비), 택시 대사, TV 채널 이름(냥냥 TV, 얼음땡 기상청, 어쩔 홈쇼핑 등), 짤 카드 6장 문구 | 일반 유행어를 **글자로만** 사용 | 피그마에 붙어 있던 실존 인물 사진은 사용하지 않음 (사진·영상·음성 없음) |
| 외부 코드 | 없음 | — | pygame-ce (LGPL) 라이브러리만 사용 |

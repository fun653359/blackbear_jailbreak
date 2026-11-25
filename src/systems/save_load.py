"""저장·불러오기 (JSON 파일 입출력).  — 담당: 이예나

저장하는 것: 해금된 스테이지, 스테이지별 최고 별·최단 시간, 얻은 밈 능력,
스테이지별 랭킹, 업적, 설정, 누적 통계.

안전장치
- 파일이 없거나 깨져 있으면 기본값으로 시작한다 (게임이 꺼지지 않게).
- 저장할 때는 임시 파일에 먼저 쓰고 이름을 바꾼다 → 쓰다가 꺼져도 원본이 안 깨짐.
- 예전 버전 저장 파일에 없는 항목은 기본값으로 채운다.
"""
import copy
import json
import os

SAVE_VERSION = 1

DEFAULT_SAVE = {
    "version": SAVE_VERSION,
    "unlocked": 1,               # 열린 스테이지 수
    "stars": {},                 # {"1": 3, ...}
    "best_time": {},             # {"1": 83.2, ...}
    "skills": [],                # 얻은 밈 능력 id (얻은 순서)
    "equipped": [None, None, None],  # 1·2·3번 키에 장착한 능력
    "name": "TKG",               # 랭킹에 쓸 이니셜
    "rankings": {},              # {"1": [{"name": "TKG", "time": 80.1, "hp": 3}, ...], "total": [...]}
    "achievements": [],          # 달성한 업적 id
    "stats": {"deaths": 0, "takedowns": 0, "radios": 0, "tv_watched": 0, "clears": 0},
    "settings": {"sfx": 0.7, "bgm": 0.5, "shake": True, "lighting": True},
}


def default_save():
    return copy.deepcopy(DEFAULT_SAVE)


def _merge_defaults(data, default):
    """data에 빠진 키를 default 값으로 채운다 (중첩 딕셔너리까지)."""
    for k, v in default.items():
        if k not in data:
            data[k] = copy.deepcopy(v)
        elif isinstance(v, dict) and isinstance(data[k], dict):
            _merge_defaults(data[k], v)
    return data


def load(path):
    """저장 파일을 읽는다. 없거나 깨졌으면 기본값."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("저장 파일 형식이 아님")
    except (OSError, ValueError):
        return default_save()
    return _merge_defaults(data, DEFAULT_SAVE)


def save(path, data):
    """임시 파일에 쓰고 바꿔치기 (원자적 저장). 실패하면 False."""
    try:
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        return False

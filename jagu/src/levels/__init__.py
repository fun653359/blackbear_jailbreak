"""스테이지 목록. 새 스테이지는 stageN.py를 만들고 여기 STAGE_DEFS에 추가."""
from src.levels import stage1, stage2, stage3, stage4, stage5
from src.levels.loader import parse

# 피그마 3스테이지(1·2·택시) 사이에 3·4를 추가 — 레벨마다 새 요소 하나씩, 마지막이 택시 보스
STAGE_DEFS = [stage1.STAGE, stage2.STAGE, stage3.STAGE, stage4.STAGE, stage5.STAGE]
STAGE_COUNT = len(STAGE_DEFS)


def load_stage(stage_id):
    """1부터 시작하는 번호로 스테이지를 읽는다."""
    return parse(STAGE_DEFS[stage_id - 1])


def stage_info(stage_id):
    d = STAGE_DEFS[stage_id - 1]
    return {"id": d["id"], "name": d["name"], "subtitle": d.get("subtitle", ""), "par_time": d.get("par_time", 120)}

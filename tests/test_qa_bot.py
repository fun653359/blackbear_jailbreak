"""QA 봇 자체가 고장 나지 않았는지 확인 (간수가 켜진 스테이지 1·3을 한 판씩)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import qa_bot  # noqa: E402
from src.levels import STAGE_COUNT  # noqa: E402
from src.systems.save_load import default_save  # noqa: E402


@pytest.mark.parametrize("stage_id", [1, STAGE_COUNT])
def test_qa_bot_clears_with_guards_on(assets, stage_id):
    if stage_id != STAGE_COUNT:
        r = qa_bot.play_stage(stage_id, default_save(), assets, seed=1, max_time=240)
        assert r["result"] == "cleared", r
        return
    # 보스는 일부러 어렵게 만들었다 (다크소울식) → '반드시 깬다'가 아니라 '깰 수 있다'를 확인: 6판 중 2판 이상 (봇 측정 클리어율 약 75%)
    # (문자열 해시 순서가 실행마다 달라 같은 시드도 조금씩 달라진다 → 판 수를 늘려 우연한 실패를 줄임)
    rs = [qa_bot.play_stage(stage_id, default_save(), assets, seed=s, max_time=300) for s in range(1, 7)]
    assert sum(r["result"] == "cleared" for r in rs) >= 2, rs

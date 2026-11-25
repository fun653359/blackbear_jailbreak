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
    r = qa_bot.play_stage(stage_id, default_save(), assets, seed=1, max_time=240)
    assert r["result"] == "cleared", r

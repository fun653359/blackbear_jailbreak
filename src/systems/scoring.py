"""별점 계산 (결과 화면).

별 1개: 클리어
별 2개: 기준 시간(par) 안에 클리어  또는  HP를 하나도 안 잃음
별 3개: 기준 시간 안 + HP를 하나도 안 잃음
"""


def stars_for(clear_time, hp_left, max_hp, par_time):
    fast = clear_time <= par_time
    perfect = hp_left >= max_hp
    if fast and perfect:
        return 3
    if fast or perfect:
        return 2
    return 1


def format_time(seconds):
    """83.4 -> '01:23.4'"""
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m:02d}:{s:04.1f}"

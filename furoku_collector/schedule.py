"""発売頻度テキストを解析し、次回発売日・近日発売を算出する.

Fujisan カタログ（magazines.csv）の「発売頻度」列の例:
  毎月12日 / 毎偶月28日 / 毎奇月23日 / 3,6,9,12月の7日 / 不定期 ...
これを解析して各誌の「次回発売日」を求め、付録記事の事前準備リストを作る。
"""

from __future__ import annotations

import calendar
import re
from datetime import date

EVEN_MONTHS = [2, 4, 6, 8, 10, 12]
ODD_MONTHS = [1, 3, 5, 7, 9, 11]
ALL_MONTHS = list(range(1, 13))


def parse_cadence(text: str) -> tuple[list[int], int] | None:
    """発売頻度テキスト →（対象月リスト, 日）。解析不能なら None.

    >>> parse_cadence("毎月12日")
    ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], 12)
    >>> parse_cadence("3,6,9,12月の7日")
    ([3, 6, 9, 12], 7)
    >>> parse_cadence("不定期") is None
    True
    """
    if not text:
        return None
    t = text.replace("　", " ")

    # 「M,M,M月の D日」形式（先に判定）
    m = re.search(r"((?:\d{1,2}\s*[,、]\s*)+\d{1,2})\s*月の\s*(\d{1,2})\s*日", t)
    if m:
        months = sorted({int(x) for x in re.findall(r"\d{1,2}", m.group(1))})
        return months, int(m.group(2))

    m = re.search(r"毎偶月\s*(\d{1,2})\s*日", t)
    if m:
        return EVEN_MONTHS, int(m.group(1))

    m = re.search(r"毎奇月\s*(\d{1,2})\s*日", t)
    if m:
        return ODD_MONTHS, int(m.group(1))

    m = re.search(r"毎月\s*(\d{1,2})\s*日", t)
    if m:
        return ALL_MONTHS, int(m.group(1))

    return None


def next_release(months: list[int], day: int, today: date | None = None) -> date | None:
    """today 以降で最も近い発売日を返す（最大15ヶ月先まで探索）."""
    today = today or date.today()
    y, mo = today.year, today.month
    for _ in range(15):
        if mo in months:
            last = calendar.monthrange(y, mo)[1]
            d = min(day, last)  # 存在しない日付はその月末に丸める
            cand = date(y, mo, d)
            if cand >= today:
                return cand
        mo += 1
        if mo > 12:
            mo = 1
            y += 1
    return None


def compute_next(cadence_text: str, today: date | None = None) -> date | None:
    parsed = parse_cadence(cadence_text)
    if not parsed:
        return None
    return next_release(parsed[0], parsed[1], today)

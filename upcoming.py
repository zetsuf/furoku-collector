#!/usr/bin/env python3
"""近日発売の女性誌をリストアップ（付録記事の事前準備用）.

magazines.csv の発売頻度から各誌の次回発売日を算出し、
今日から N 日以内に発売される号を data/upcoming.csv に出力する。

使い方:
  python upcoming.py            # 既定 30日以内
  python upcoming.py 14         # 14日以内
"""

from __future__ import annotations

import csv
import os
import sys
from datetime import date, timedelta

import yaml

from furoku_collector.schedule import compute_next


def load_master(path: str) -> list[dict]:
    if not os.path.exists(path):
        print(f"{path} がありません。先に python main.py を実行してください。")
        sys.exit(1)
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    within = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    with open("config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    master_path = cfg.get("fujisan", {}).get("master_csv_path", "data/magazines.csv")
    out_path = "data/upcoming.csv"

    rows = load_master(master_path)
    today = date.today()
    horizon = today + timedelta(days=within)

    upcoming = []
    for r in rows:
        cadence = r.get("issue", "")  # カタログの発売頻度は issue 列に格納
        nd = compute_next(cadence, today)
        if nd and today <= nd <= horizon:
            upcoming.append({
                "release_date": nd.isoformat(),
                "days_left": (nd - today).days,
                "magazine_name": r.get("magazine_name", ""),
                "publisher": r.get("publisher", ""),
                "cadence": cadence,
                "product_url": r.get("product_url", ""),
            })

    upcoming.sort(key=lambda x: x["release_date"])

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "release_date", "days_left", "magazine_name", "publisher", "cadence", "product_url"])
        w.writeheader()
        w.writerows(upcoming)

    print(f"今日 {today} から {within}日以内に発売: {len(upcoming)}誌 → {out_path}")
    for u in upcoming:
        print(f"  {u['release_date']} (あと{u['days_left']:>2}日) {u['magazine_name']}（{u['publisher']}）")


if __name__ == "__main__":
    main()

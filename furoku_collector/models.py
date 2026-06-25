"""データモデルとCSV入出力（重複排除つき）."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass, asdict, fields
from datetime import datetime, timezone, timedelta

# 日本時間
JST = timezone(timedelta(hours=9))


@dataclass
class FurokuItem:
    """付録付き雑誌1号ぶんの情報."""

    magazine_name: str = ""    # 雑誌名（例: sweet）
    issue: str = ""            # 号（例: 2026年7月号）— タイトルから抽出/原文
    title: str = ""            # 商品タイトル原文（付録名を含むことがある）
    has_furoku: str = ""       # 付録キーワードを検出したら "1"、なければ ""
    furoku: str = ""           # 付録内容/ブランド（検出時のみ）
    release_date: str = ""     # 発売日 YYYY-MM-DD
    price: str = ""            # 価格（円）
    publisher: str = ""        # 出版社
    image_url: str = ""        # 商品画像URL
    product_url: str = ""      # 商品/アフィリエイトURL
    source: str = ""           # データ源（rakuten / scraper名 など）
    fetched_at: str = ""       # 取得日時(JST)

    def key(self) -> str:
        """重複判定キー：雑誌名＋号（発売日でフォールバック）."""
        return f"{self.magazine_name}|{self.issue or self.release_date}".strip().lower()


def _csv_fieldnames() -> list[str]:
    return [f.name for f in fields(FurokuItem)]


def load_existing_keys(csv_path: str) -> set[str]:
    """既存CSVから重複判定キーの集合を読み込む."""
    keys: set[str] = set()
    if not os.path.exists(csv_path):
        return keys
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            item = FurokuItem(**{k: row.get(k, "") for k in _csv_fieldnames()})
            keys.add(item.key())
    return keys


def append_items(csv_path: str, items: list[FurokuItem]) -> int:
    """新規アイテムのみCSVに追記。書き込んだ件数を返す."""
    os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
    seen = load_existing_keys(csv_path)  # 既存ファイル＋同一バッチ内の重複を排除
    new_items: list[FurokuItem] = []
    for it in items:
        k = it.key()
        if k in seen:
            continue
        seen.add(k)
        new_items.append(it)

    write_header = not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0
    with open(csv_path, "a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=_csv_fieldnames())
        if write_header:
            writer.writeheader()
        for it in new_items:
            writer.writerow(asdict(it))
    return len(new_items)


def now_jst() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S")

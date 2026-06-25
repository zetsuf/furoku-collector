#!/usr/bin/env python3
"""付録収集ボット エントリポイント.

使い方:
  1) pip install -r requirements.txt
  2) cp config.example.yaml config.yaml して楽天APIキー等を設定
  3) python main.py

出力: config の output.csv_path（既定 data/furoku.csv）に新規分だけ追記。
"""

from __future__ import annotations

import os
import sys
import yaml

from furoku_collector import rakuten, fujisan, scraper
from furoku_collector.models import append_items


def load_config(path: str = "config.yaml") -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
    except FileNotFoundError:
        print(f"設定ファイル {path} がありません。config.example.yaml をコピーしてください。")
        sys.exit(1)

    # 環境変数があれば秘密情報を上書き（GitHub Actions等でconfigを公開せず運用するため）
    rk = cfg.setdefault("rakuten", {})
    for env_key, cfg_key in [
        ("RAKUTEN_APP_ID", "application_id"),
        ("RAKUTEN_ACCESS_KEY", "access_key"),
        ("RAKUTEN_AFFILIATE_ID", "affiliate_id"),
        ("RAKUTEN_REFERER", "referer"),
    ]:
        if os.environ.get(env_key):
            rk[cfg_key] = os.environ[env_key]
    return cfg


def main() -> None:
    cfg = load_config()
    keywords = cfg.get("furoku_keywords", [])
    all_items = []

    print("=== 楽天ブックス雑誌APIから収集（発売日・価格・購入リンク）===")
    all_items += rakuten.collect(
        cfg.get("rakuten", {}),
        cfg.get("target_magazines", []),
        keywords,
    )

    fcfg = cfg.get("fujisan", {})
    block_keywords = cfg.get("womens_block_keywords") or None
    if fcfg.get("enabled"):
        print("=== Fujisan 付録ページから収集（付録内容の発見）===")
        try:
            all_items += fujisan.collect(block_keywords=block_keywords)
        except Exception as e:  # noqa: BLE001
            print(f"  [fujisan] 取得失敗 ({e})")

    print("=== 出版社サイトスクレイパー（任意）===")
    all_items += scraper.collect(cfg.get("scrapers", []))

    csv_path = cfg.get("output", {}).get("csv_path", "data/furoku.csv")
    written = append_items(csv_path, all_items)
    print(f"\n付録: 取得 {len(all_items)}件 / 新規追記 {written}件 → {csv_path}")

    # 女性誌カタログ（マスター/スケジュール）を別CSVに出力
    if fcfg.get("enabled") and fcfg.get("onsale_enabled"):
        print("=== Fujisan 発売日一覧から女性誌カタログを収集 ===")
        cats = fcfg.get("onsale_categories", ["cat1211"])
        master = fujisan.collect_onsale(cats, block_keywords=block_keywords)
        master_path = fcfg.get("master_csv_path", "data/magazines.csv")
        m_written = append_items(master_path, master)
        print(f"カタログ: 取得 {len(master)}誌 / 新規追記 {m_written}誌 → {master_path}")


if __name__ == "__main__":
    main()

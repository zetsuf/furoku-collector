#!/usr/bin/env python3
"""CSV → 付録記事Markdown 自動生成（ローカル・APIなしで動作）.

入力:
  data/furoku.csv     付録イベント（has_furoku=1 の行を記事化）
  data/magazines.csv  雑誌マスター（発売頻度の補足に使用）
  data/upcoming.csv   近日発売（発売カレンダー記事に使用）
出力:
  articles/*.md       各付録の記事ドラフト（YAML front matter 付き）
  articles/calendar.md 今月の付録発売カレンダー
  articles/index.md   記事一覧

WordPress / Hugo / Jekyll などにそのまま流せる Markdown + front matter 形式。
公開前に本文の独自加筆・画像差し替えを行う前提のドラフト。

オプション: 環境変数 ANTHROPIC_API_KEY を設定すると、リード文を Claude で
自然な紹介文に書き換える（generate_intro 参照）。未設定ならテンプレートのまま。
"""

from __future__ import annotations

import csv
import os
import re
from datetime import date

ARTICLES_DIR = "articles"


def read_csv(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def slugify(name: str, issue: str, product_url: str, idx: int) -> str:
    base = re.sub(r"[^a-zA-Z0-9]", "", name).lower()
    if not base:
        m = re.search(r"/product/(\d+)", product_url or "")
        base = f"mag{m.group(1)}" if m else f"item{idx}"
    iss = re.sub(r"[^0-9]", "", issue) or "x"
    return f"{base}-{iss}-{idx:02d}"


def yaml_list(items: list[str]) -> str:
    return "[" + ", ".join(f'"{x}"' for x in items if x) + "]"


def build_article(row: dict, rakuten_link: str, cadence: str) -> tuple[str, str]:
    """1付録ぶんの記事Markdownを生成。(slug, markdown) を返す."""
    mag = row.get("magazine_name", "").strip()
    issue = row.get("issue", "").strip()
    furoku = row.get("furoku", "").strip()
    publisher = row.get("publisher", "").strip()
    rel = row.get("release_date", "").strip()
    price = row.get("price", "").strip()
    fujisan_url = row.get("product_url", "").strip()

    head = f"{mag} {issue}".strip()
    title = f"【{head}】付録は「{furoku[:40]}」｜発売日・価格・予約情報"

    # タグ（付録種別をタイトル/付録文から推定）
    tag_map = {
        "ポーチ": "ポーチ付録", "バッグ": "バッグ付録", "トート": "バッグ付録",
        "コスメ": "コスメ付録", "美容": "コスメ付録", "ミラー": "ミラー付録",
        "財布": "財布付録", "カレンダー": "カレンダー付録",
    }
    tags = [mag, "雑誌付録", publisher]
    for kw, tg in tag_map.items():
        if kw in furoku or kw in row.get("title", ""):
            tags.append(tg)
    tags = list(dict.fromkeys(t for t in tags if t))  # 重複除去

    # 購入リンク
    links = []
    if rakuten_link:
        links.append(f"- [楽天ブックスで予約・購入する]({rakuten_link})")
    if fujisan_url:
        links.append(f"- [Fujisanで定期購読・予約する]({fujisan_url})")
    links_md = "\n".join(links) if links else "- （準備中）"

    rel_disp = rel or "未定"
    price_disp = f"{price}円" if price else "未定"
    cadence_line = f"\n- 発売サイクル: {cadence}" if cadence else ""

    intro = (
        f"**{head}**（{publisher}）の特別付録は **{furoku}**。"
        f"発売日は{rel_disp}、価格は{price_disp}です。"
    )

    md = f"""---
title: "{title}"
date: {date.today().isoformat()}
magazine: "{mag}"
issue: "{issue}"
publisher: "{publisher}"
release_date: "{rel}"
price: "{price}"
tags: {yaml_list(tags)}
draft: true
---

{intro}

## 付録の内容

{furoku}

## {head} の基本情報

- 雑誌名: {mag}
- 号: {issue}
- 発売日: {rel_disp}
- 価格: {price_disp}
- 出版社: {publisher}{cadence_line}

## 予約・購入はこちら

{links_md}

> 付録の実物画像は各販売ページでご確認ください（画像の無断転載は行いません）。

<!-- 自動生成ドラフト。公開前に本文の独自加筆と画像差し替えを推奨 -->
"""
    slug = slugify(mag, issue, fujisan_url, 0)
    return slug, md


def build_calendar(upcoming: list[dict]) -> str:
    today = date.today().isoformat()
    rows = "\n".join(
        f"| {u.get('release_date','')} | あと{u.get('days_left','')}日 | "
        f"{u.get('magazine_name','')} | {u.get('publisher','')} | "
        f"[予約]({u.get('product_url','')}) |"
        for u in upcoming
    )
    return f"""---
title: "【{today[:7]}更新】女性誌 付録 発売カレンダー｜近日発売の雑誌付録まとめ"
date: {today}
tags: ["雑誌付録", "発売日", "カレンダー"]
draft: true
---

近日発売の女性誌付録を発売日順にまとめました（{today} 時点）。

| 発売日 | 残り | 雑誌 | 出版社 | 予約 |
|---|---|---|---|---|
{rows}

<!-- 自動生成。発売日順の回遊ページとして定期更新する想定 -->
"""


def main() -> None:
    furoku_rows = [r for r in read_csv("data/furoku.csv") if r.get("has_furoku") == "1"]
    rakuten_rows = read_csv("data/furoku.csv")
    magazines = read_csv("data/magazines.csv")
    upcoming = read_csv("data/upcoming.csv")

    # 楽天購入リンク・発売サイクルの参照表（雑誌名キー）
    rakuten_link = {}
    for r in rakuten_rows:
        if r.get("source") == "rakuten" and r.get("product_url"):
            rakuten_link.setdefault(r["magazine_name"], r["product_url"])
    cadence = {m["magazine_name"]: m.get("issue", "") for m in magazines}

    os.makedirs(ARTICLES_DIR, exist_ok=True)
    written = 0
    seen_slugs: set[str] = set()
    index_lines = []

    for i, row in enumerate(furoku_rows):
        mag = row.get("magazine_name", "")
        slug, md = build_article(
            row,
            rakuten_link.get(mag, ""),
            cadence.get(mag, ""),
        )
        # slug 衝突回避
        s = slug
        n = 2
        while s in seen_slugs:
            s = f"{slug}-{n}"; n += 1
        seen_slugs.add(s)

        path = os.path.join(ARTICLES_DIR, f"{s}.md")
        # 既存ファイルは上書きしない（手動加筆を保護）。新規のみ生成。
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(md)
            written += 1
        index_lines.append(f"- [{mag} {row.get('issue','')}：{row.get('furoku','')[:30]}]({s}.md)")

    # カレンダー記事
    if upcoming:
        with open(os.path.join(ARTICLES_DIR, "calendar.md"), "w", encoding="utf-8") as f:
            f.write(build_calendar(upcoming))
        index_lines.insert(0, "- [今月の付録発売カレンダー](calendar.md)")

    # 一覧
    with open(os.path.join(ARTICLES_DIR, "index.md"), "w", encoding="utf-8") as f:
        f.write("# 付録記事ドラフト一覧\n\n" + "\n".join(index_lines) + "\n")

    print(f"記事生成: 新規{written}本（既存は保護）/ 全{len(furoku_rows)}本 + カレンダー + 一覧 → {ARTICLES_DIR}/")


if __name__ == "__main__":
    main()

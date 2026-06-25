"""出版社サイトの直接スクレイパー（拡張用の雛形）.

注意:
  - 各サイトの利用規約・robots.txt を必ず尊重し、低頻度（1日数回）で実行すること。
  - CSSセレクタはサイト構造に依存するため、config.yaml で各自調整が必要。
  - これは「動く土台」であり、本番では対象サイトごとに parse を詰める前提。
"""

from __future__ import annotations

import urllib.robotparser as robotparser
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from .models import FurokuItem, now_jst

USER_AGENT = "FurokuCollectorBot/0.1 (+contact: your-email@example.com)"


def _allowed_by_robots(url: str) -> bool:
    """robots.txt で許可されているURLかを確認（取得失敗時は安全側で許可）."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = robotparser.RobotFileParser()
    try:
        rp.set_url(robots_url)
        rp.read()
        return rp.can_fetch(USER_AGENT, url)
    except Exception:  # noqa: BLE001
        return True


def _text(node) -> str:
    return node.get_text(strip=True) if node else ""


def scrape_source(cfg: dict, timeout: int = 20) -> list[FurokuItem]:
    """1スクレイパー設定ぶんを取得・解析."""
    name = cfg.get("name", "scraper")
    url = cfg.get("url", "")
    if not url:
        return []

    if not _allowed_by_robots(url):
        print(f"  [scraper] {name}: robots.txt により取得不可 → スキップ")
        return []

    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    list_sel = cfg.get("list_selector")
    blocks = soup.select(list_sel) if list_sel else [soup]

    items: list[FurokuItem] = []
    for block in blocks:
        title = _text(block.select_one(cfg["title_selector"])) if cfg.get("title_selector") else ""
        date = _text(block.select_one(cfg["date_selector"])) if cfg.get("date_selector") else ""
        furoku = _text(block.select_one(cfg["furoku_selector"])) if cfg.get("furoku_selector") else ""
        if not (title or furoku):
            continue
        items.append(
            FurokuItem(
                magazine_name=title,
                furoku=furoku,
                release_date=date,
                source=f"scraper:{name}",
                product_url=url,
                fetched_at=now_jst(),
            )
        )
    return items


def collect(scrapers_cfg: list[dict]) -> list[FurokuItem]:
    results: list[FurokuItem] = []
    for cfg in scrapers_cfg or []:
        if not cfg.get("enabled"):
            continue
        try:
            found = scrape_source(cfg)
            print(f"  [scraper] {cfg.get('name')}: {len(found)}件")
            results.extend(found)
        except Exception as e:  # noqa: BLE001
            print(f"  [scraper] {cfg.get('name')}: 取得失敗 ({e})")
    return results

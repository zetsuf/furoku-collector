"""Fujisan.co.jp の付録情報スクレイパー（付録「発見」の本命ソース）.

https://www.fujisan.co.jp/issue_appendix/ は全雑誌横断で
「雑誌名・付録内容・タグ・発売日・出版社・商品URL・付録画像」を静的HTMLで提供。
楽天ブックスAPIで取れない宝島社系（sweet/リンネル等）の付録もここで拾える。

注意:
  - robots.txt で /issue_appendix/ は許可（2026-06時点で確認）。低頻度で利用すること。
  - 画像は Fujisan のものなので、サイトへの直接転載は避ける（著作権配慮）。
  - 商品URL（/product/{id}/）は Fujisan アフィリエイト（バリューコマース/A8経由）の
    リンク化対象。アフィリ反映は各ASPの方法に従う。
"""

from __future__ import annotations

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from .models import FurokuItem, now_jst

BASE = "https://www.fujisan.co.jp"
APPENDIX_URL = BASE + "/issue_appendix/"
ONSALE_TMPL = BASE + "/{cat}/onsale/"
USER_AGENT = "Mozilla/5.0 (compatible; FurokuCollectorBot/0.1; +contact: your-email@example.com)"

# 女性誌ブログ対象外（子供・幼児・学習誌など）を除外するための既定キーワード。
# 美容・ライフスタイル誌は残す安全側の設計。config で上書き可。
DEFAULT_BLOCK_KEYWORDS = [
    # 子供・学習誌
    "ベビー", "kodomoe", "コドモエ", "めばえ", "幼児", "幼稚園",
    "小学", "中学", "学習", "ひよこクラブ", "たまごクラブ", "おともだち",
    # ヘアカタログ・業界誌・男性誌など（付録のない美容カテゴリのノイズ）
    "ヘアカタログ", "ヘアアレンジ", "ヘアメイク", "別冊家庭画報",
    "Tarzan", "メンズ", "エステティック", "セラピスト",
    "ネイル", "NAIL", "IZANAGI",
]

_DATE_RE = re.compile(r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日")
_ISSUE_RE = re.compile(r"(\d{4}年\s*\d{1,2}月号|\d{1,2}月号|増刊号?|合併号)")


def _text(el) -> str:
    return el.get_text(" ", strip=True) if el else ""


def _clean_name(s: str) -> str:
    """『MAQUIA（マキア）』→『MAQUIA』のように、かっこ内のかな表記を除去."""
    return re.sub(r"[（(].*?[)）]", "", s).strip()


def _parse_date(s: str) -> str:
    """『2025年10月22日発売』→『2025-10-22』."""
    m = _DATE_RE.search(s or "")
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""


def _abs(href: str | None) -> str:
    return urljoin(BASE, href) if href else ""


def _is_blocked(name: str, publisher: str, block_keywords: list[str]) -> bool:
    """女性誌対象外（子供誌など）を判定."""
    hay = f"{name} {publisher}"
    return any(kw and kw in hay for kw in block_keywords)


def parse(html: str, block_keywords: list[str] | None = None) -> list[FurokuItem]:
    """issue_appendix ページのHTMLから付録アイテムを抽出（女性誌フィルタ適用）."""
    block_keywords = DEFAULT_BLOCK_KEYWORDS if block_keywords is None else block_keywords
    soup = BeautifulSoup(html, "lxml")
    items: list[FurokuItem] = []

    for el in soup.select(".issue-appendix"):
        name = _clean_name(_text(el.select_one(".card-book-name")))
        # 付録名は『[A][B][C]』形式 → 『A / B / C』に整形
        furoku = _text(el.select_one(".issue-appendix-title"))
        furoku = furoku.replace("][", " / ").strip("[]　 ")
        contents = _text(el.select_one(".issue-appendix-contents"))
        date = _parse_date(_text(el.select_one(".publish-date")))

        # 号（2026年1月号 等）を説明文・付録名から抽出
        mi = _ISSUE_RE.search(contents) or _ISSUE_RE.search(furoku)
        issue = mi.group(0).replace(" ", "") if mi else ""

        # タグ（#コスメ #美容 …）
        tags = " ".join(
            a.get_text(strip=True) for a in el.select(".issue-appendix-tags a")
        )

        # 出版社（出版社: 集英社）
        publisher = ""
        pub_a = el.select_one("a[href^='/pub/']")
        if pub_a:
            publisher = re.sub(r"出版社[:：]\s*", "", pub_a.get_text(strip=True)).strip()

        # 商品URL（雑誌名リンクの親アンカー → /product/{id}/）
        product_url = ""
        name_el = el.select_one(".card-book-name")
        if name_el is not None:
            a = name_el.find_parent("a")
            if a and a.get("href"):
                product_url = _abs(a["href"])

        # 画像：付録画像を優先、無ければ表紙
        image_url = ""
        fi = el.select_one("img[src*='furoku']")
        if fi and fi.get("src"):
            image_url = fi["src"]
        else:
            ci = el.select_one("img[data-original]")
            if ci:
                image_url = ci.get("data-original", "")

        if not (name or furoku):
            continue
        if _is_blocked(name, publisher, block_keywords):  # 子供誌など除外
            continue

        items.append(
            FurokuItem(
                magazine_name=name,
                issue=issue,
                title=(furoku + (f"  {tags}" if tags else ""))[:200],
                has_furoku="1",
                furoku=furoku[:200],
                release_date=date,
                publisher=publisher,
                image_url=image_url,
                product_url=product_url,
                source="fujisan",
                fetched_at=now_jst(),
            )
        )
    return items


def collect(block_keywords: list[str] | None = None, timeout: int = 25) -> list[FurokuItem]:
    """Fujisan 付録ページを取得して付録アイテムを返す（女性誌フィルタ適用）."""
    resp = requests.get(APPENDIX_URL, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    found = parse(resp.text, block_keywords)
    print(f"  [fujisan] issue_appendix: {len(found)}件（女性誌フィルタ後）")
    return found


# ---------------------------------------------------------------------------
# 発売日一覧（女性誌カタログ／スケジュール・マスター）
# ---------------------------------------------------------------------------

def parse_onsale(html: str, block_keywords: list[str] | None = None) -> list[FurokuItem]:
    """/{cat}/onsale/ ページから雑誌カタログ（誌名・発売頻度・出版社・価格・URL）を抽出."""
    block_keywords = DEFAULT_BLOCK_KEYWORDS if block_keywords is None else block_keywords
    soup = BeautifulSoup(html, "lxml")
    rows: list[FurokuItem] = []

    for el in soup.select(".card-book"):
        name = _clean_name(_text(el.select_one(".card-book-name")))
        if not name:
            continue

        # more-detail のタイトル/値ペアから出版社・価格を取得
        titles = [x.get_text(strip=True) for x in el.select(".more-detail-title")]
        values = [x.get_text(strip=True) for x in el.select(".more-detail-value")]
        detail = dict(zip(titles, values))
        publisher = (detail.get("出版社：") or detail.get("出版社:") or "").strip()
        price = (detail.get("参考価格:") or detail.get("参考価格：") or "").strip()
        cadence = _text(el.select_one(".sale-frequency")).strip("【】 　")

        if _is_blocked(name, publisher, block_keywords):
            continue

        name_el = el.select_one(".card-book-name")
        product_url = ""
        if name_el is not None:
            a = name_el.find_parent("a")
            if a and a.get("href"):
                product_url = _abs(a["href"])

        rows.append(
            FurokuItem(
                magazine_name=name,
                issue=cadence,          # 発売頻度（例: 毎月28日）
                title=f"{cadence} {price}".strip(),
                has_furoku="",
                furoku="",
                release_date="",
                price=price,
                publisher=publisher,
                product_url=product_url,
                source="fujisan_onsale",
                fetched_at=now_jst(),
            )
        )
    return rows


def collect_onsale(category_paths: list[str], block_keywords: list[str] | None = None,
                   timeout: int = 25) -> list[FurokuItem]:
    """指定カテゴリの発売日一覧から女性誌カタログを取得."""
    rows: list[FurokuItem] = []
    for cat in category_paths:
        url = ONSALE_TMPL.format(cat=cat)
        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
            resp.raise_for_status()
            found = parse_onsale(resp.text, block_keywords)
            print(f"  [fujisan] {cat}/onsale: {len(found)}誌")
            rows.extend(found)
        except Exception as e:  # noqa: BLE001
            print(f"  [fujisan] {cat}/onsale: 取得失敗 ({e})")
    return rows

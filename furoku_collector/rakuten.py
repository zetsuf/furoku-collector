"""楽天ブックス雑誌検索APIによる付録情報の収集（主軸・合法）.

APIドキュメント:
  https://webservice.rakuten.co.jp/documentation/books-magazine-search

2026年のAPI刷新後の仕様:
  - エンドポイントは openapi.rakuten.co.jp（旧 app.rakuten.co.jp は2026/5/13停止）
  - applicationId（UUID形式）に加え accessKey（pk_ で始まる）が必須
  - Referer ヘッダーが必須（無いと403）
  - affiliateId を渡すと itemUrl が自動でアフィリンクになる
"""

from __future__ import annotations

import re
import time
from urllib.parse import urlparse

import requests

from .models import FurokuItem, now_jst


def _origin_of(url: str) -> str:
    """URL から Origin（scheme://host）を作る."""
    p = urlparse(url)
    if p.scheme and p.netloc:
        return f"{p.scheme}://{p.netloc}"
    return url.rstrip("/")

API_URL = "https://openapi.rakuten.co.jp/services/api/BooksMagazine/Search/20170404"

# タイトルから「YYYY年M月号 / M月号 / 増刊」等を抜き出す簡易パターン
_ISSUE_RE = re.compile(r"(\d{4}年\s*\d{1,2}月号|\d{1,2}月号|増刊号?|臨時増刊)")


def _extract_issue(title: str) -> str:
    m = _ISSUE_RE.search(title)
    return m.group(1).replace(" ", "") if m else ""


def _extract_furoku(title: str, keywords: list[str]) -> str:
    """タイトル中の付録キーワード周辺を抜き出す。検出できなければ空文字."""
    for kw in keywords:
        idx = title.find(kw)
        if idx != -1:
            # キーワード以降を付録説明とみなす（付録：◯◯ ... の形に強い）
            tail = title[idx:].strip("【】 　")
            return tail[:120]
    return ""


def _norm(s: str) -> str:
    """空白除去＋小文字化で比較用に正規化."""
    return re.sub(r"\s+", "", s).lower()


def _is_relevant(title: str, query: str) -> bool:
    """タイトルが対象誌のものか判定。
    楽天のタイトル検索は部分一致でノイズが多い（美的→審美的、VOCE→Voice 等）ため、
    「タイトル先頭が雑誌名に一致」する号だけ採用してノイズを除去する。
    """
    return _norm(title).startswith(_norm(query))


def fetch_magazine(
    app_id: str,
    access_key: str,
    title_query: str,
    publisher: str,
    *,
    affiliate_id: str = "",
    referer: str = "http://localhost/",
    hits: int = 5,
    furoku_keywords: list[str] | None = None,
    timeout: int = 15,
) -> list[FurokuItem]:
    """1雑誌タイトルぶんの直近号を取得し、付録ありの号だけ返す."""
    furoku_keywords = furoku_keywords or []
    params = {
        "applicationId": app_id,
        "accessKey": access_key,
        "title": title_query,
        "sort": "-releaseDate",  # 発売日の新しい順
        "hits": max(1, min(hits, 30)),
        "formatVersion": 2,
    }
    if affiliate_id:
        params["affiliateId"] = affiliate_id

    # 新APIは Origin / Referer ヘッダーが必須（無いと 403 REFERRER_MISSING）。
    # エラー名は Referer だが、実際に効くのは Origin。両方付けるのが確実。
    headers = {"Referer": referer, "Origin": _origin_of(referer)}
    resp = requests.get(API_URL, params=params, headers=headers, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    items: list[FurokuItem] = []
    for it in data.get("Items", []):
        title = it.get("title", "")
        if not _is_relevant(title, title_query):  # 部分一致のノイズを除去
            continue
        furoku = _extract_furoku(title, furoku_keywords)
        items.append(
            FurokuItem(
                magazine_name=title_query,
                issue=_extract_issue(title),
                title=title,
                has_furoku="1" if furoku else "",
                furoku=furoku,
                release_date=it.get("salesDate", "") or it.get("releaseDate", ""),
                price=str(it.get("itemPrice", "")),
                publisher=publisher or it.get("publisherName", ""),
                image_url=it.get("largeImageUrl", "") or it.get("mediumImageUrl", ""),
                product_url=it.get("itemUrl", ""),
                source="rakuten",
                fetched_at=now_jst(),
            )
        )
    return items


def collect(rakuten_cfg: dict, target_magazines: list[dict],
            furoku_keywords: list[str], rate_limit_sec: float = 1.0) -> list[FurokuItem]:
    """設定に基づき全対象誌を巡回。楽天APIの負荷配慮で1秒待機を挟む."""
    app_id = rakuten_cfg.get("application_id", "")
    if not app_id or app_id.startswith("YOUR_"):
        raise ValueError("config.yaml の rakuten.application_id を設定してください")

    access_key = rakuten_cfg.get("access_key", "")
    if not access_key or access_key.startswith("YOUR_"):
        raise ValueError("config.yaml の rakuten.access_key（pk_で始まる）を設定してください")

    affiliate_id = rakuten_cfg.get("affiliate_id", "")
    referer = rakuten_cfg.get("referer", "http://localhost/")
    hits = int(rakuten_cfg.get("hits_per_magazine", 5))

    results: list[FurokuItem] = []
    for mag in target_magazines:
        title = mag.get("title", "")
        publisher = mag.get("publisher", "")
        try:
            found = fetch_magazine(
                app_id, access_key, title, publisher,
                affiliate_id=affiliate_id, referer=referer,
                hits=hits, furoku_keywords=furoku_keywords,
            )
            print(f"  [楽天] {title}: {len(found)}件")
            results.extend(found)
        except Exception as e:  # noqa: BLE001 1誌の失敗で全体を止めない
            print(f"  [楽天] {title}: 取得失敗 ({e})")
        time.sleep(rate_limit_sec)
    return results

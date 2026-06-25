#!/usr/bin/env python3
"""articles/*.md → docs/ 静的HTMLサイト生成（GitHub Pages 公開用）.

外部SSG（Hugo/Jekyll）不要。Python + markdown だけで完結。
GitHub Pages は「Settings → Pages → Source: main /docs」で docs/ を公開できる。

出力:
  docs/index.html        トップ（記事カード一覧＋カレンダーへの導線）
  docs/calendar.html     付録発売カレンダー
  docs/<slug>.html       各付録記事
  docs/.nojekyll         GitHub Pages の Jekyll 処理を無効化
"""

from __future__ import annotations

import glob
import html
import os
import re

import markdown
import yaml

SRC_DIR = "articles"
OUT_DIR = "docs"
SITE_NAME = "女性誌付録なび"
SITE_DESC = "女性誌の付録・次号予告をいち早くまとめる情報サイト"

PAGE = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="article">
<style>
:root{{--accent:#e96a8b;--bg:#fff7f9;--ink:#33292c;--mut:#8a7a80;--line:#f0d9e0}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:-apple-system,"Hiragino Kaku Gothic ProN","Yu Gothic",sans-serif;
color:var(--ink);background:var(--bg);line-height:1.8}}
header{{background:var(--accent);color:#fff;padding:14px 16px}}
header a{{color:#fff;text-decoration:none;font-weight:700;font-size:18px}}
nav{{max-width:760px;margin:0 auto;display:flex;gap:16px;align-items:center}}
nav .home{{margin-right:auto}}
nav .link{{color:#fff;text-decoration:none;font-size:14px;opacity:.95}}
main{{max-width:760px;margin:0 auto;padding:20px 16px 60px}}
h1{{font-size:22px;line-height:1.5;margin:.2em 0 .6em}}
h2{{font-size:18px;border-left:5px solid var(--accent);padding-left:10px;margin-top:1.8em}}
table{{width:100%;border-collapse:collapse;font-size:14px;margin:1em 0}}
th,td{{border:1px solid var(--line);padding:8px 10px;text-align:left}}
th{{background:#fceef2}}
.card{{display:block;background:#fff;border:1px solid var(--line);border-radius:12px;
padding:14px 16px;margin:12px 0;text-decoration:none;color:inherit;box-shadow:0 1px 4px rgba(0,0,0,.04)}}
.card:hover{{border-color:var(--accent)}}
.card .mag{{color:var(--accent);font-weight:700;font-size:15px}}
.card .fk{{font-size:14px;margin-top:4px}}
.card .meta{{color:var(--mut);font-size:12px;margin-top:6px}}
.buy a{{display:inline-block;background:var(--accent);color:#fff;text-decoration:none;
padding:10px 16px;border-radius:8px;margin:6px 8px 6px 0;font-size:14px;font-weight:700}}
.note{{color:var(--mut);font-size:13px;background:#fff;border:1px dashed var(--line);
border-radius:8px;padding:10px 12px}}
footer{{border-top:1px solid var(--line);margin-top:40px;padding:20px 16px;
color:var(--mut);font-size:12px;text-align:center}}
.lead{{font-size:15px}}
</style>
</head>
<body>
<header><nav>
<a class="home" href="index.html">{site}</a>
<a class="link" href="calendar.html">発売カレンダー</a>
</nav></header>
<main>
{body}
</main>
<footer>
※当サイトはアフィリエイト広告（楽天アフィリエイト等）を利用しています。<br>
掲載情報は各公式サイト・販売ページの情報に基づきます。最新情報は各ページでご確認ください。<br>
&copy; {site}
</footer>
</body>
</html>
"""

MD = markdown.Markdown(extensions=["tables", "fenced_code"])


def parse_md(path: str) -> tuple[dict, str]:
    """front matter と本文を分離."""
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if m:
        fm = yaml.safe_load(m.group(1)) or {}
        return fm, m.group(2)
    return {}, text


def md_to_html(body: str) -> str:
    MD.reset()
    return MD.convert(body)


def render_page(title: str, desc: str, body_html: str) -> str:
    return PAGE.format(
        title=html.escape(title), desc=html.escape(desc),
        site=html.escape(SITE_NAME), body=body_html,
    )


def slug_of(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    open(os.path.join(OUT_DIR, ".nojekyll"), "w").close()

    article_paths = [
        p for p in sorted(glob.glob(os.path.join(SRC_DIR, "*.md")))
        if slug_of(p) not in ("index", "calendar")
    ]

    cards = []
    for path in article_paths:
        fm, body = parse_md(path)
        slug = slug_of(path)
        title = fm.get("title", slug)
        # リード文（最初の段落）を説明文に
        first_para = next((ln for ln in body.splitlines() if ln.strip()), "")
        desc = re.sub(r"[*_#>\[\]()]", "", first_para)[:110]

        body_html = md_to_html(body)
        with open(os.path.join(OUT_DIR, f"{slug}.html"), "w", encoding="utf-8") as f:
            f.write(render_page(title, desc, body_html))

        cards.append({
            "slug": slug,
            "mag": f"{fm.get('magazine','')} {fm.get('issue','')}".strip(),
            "fk": re.sub(r"付録は「|」.*$", "", title).strip() or title,
            "rel": str(fm.get("release_date", "") or ""),
            "title": title,
        })

    # 新しい発売日順
    cards.sort(key=lambda c: c["rel"], reverse=True)

    # トップページ
    items = "\n".join(
        f'<a class="card" href="{c["slug"]}.html">'
        f'<div class="mag">{html.escape(c["mag"])}</div>'
        f'<div class="fk">{html.escape(c["title"])}</div>'
        f'<div class="meta">発売日: {html.escape(c["rel"]) or "未定"}</div></a>'
        for c in cards
    )
    index_body = (
        f'<h1>{html.escape(SITE_NAME)}</h1>'
        f'<p class="lead">{html.escape(SITE_DESC)}</p>'
        f'<p><a class="card" href="calendar.html">📅 今月の付録発売カレンダーを見る</a></p>'
        f'<h2>付録記事一覧</h2>{items}'
    )
    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_page(SITE_NAME, SITE_DESC, index_body))

    # カレンダー
    cal_path = os.path.join(SRC_DIR, "calendar.md")
    if os.path.exists(cal_path):
        fm, body = parse_md(cal_path)
        with open(os.path.join(OUT_DIR, "calendar.html"), "w", encoding="utf-8") as f:
            f.write(render_page(fm.get("title", "発売カレンダー"),
                                "女性誌付録の発売カレンダー", md_to_html(body)))

    print(f"サイト生成: 記事{len(cards)}本 + index + calendar → {OUT_DIR}/")


if __name__ == "__main__":
    main()

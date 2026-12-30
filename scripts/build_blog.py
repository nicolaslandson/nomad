#!/usr/bin/env python3
"""Build the static Будни номада blog from Telegram publications."""

from __future__ import annotations

import html
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import telegram_parse as tp

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "telegram"
YOUTUBE_DIR = ROOT / "data" / "youtube"
PUBLICATIONS_PATH = DATA_DIR / "publications.json"
ARTICLES_PATH = DATA_DIR / "articles.json"
MEDIA_DIR = ROOT / "media"
SITE_URL = "https://nicolaslandson.github.io/nomad"
SITE_NAME = "Будни номада"
SITE_TAGLINE = "Испанские будни: поездки, города, кафе, цены и жизнь после переезда"
CHANNEL = "rutinanomad"
CHANNEL_URL = f"https://t.me/{CHANNEL}"
POSTS_PER_PAGE = 9
AUTHOR = "Николай Мальчиков"
SKIP_IDS = {3, 1317}

CATEGORIES = {
    "travel": "Путешествия",
    "explorer": "Исследования",
    "concerts": "Концерты",
    "weather": "Погода",
    "walk": "Прогулки",
    "coffee": "Кофе",
    "prices": "Цены",
    "exhibition": "Выставки",
    "restaurants": "Рестораны",
    "food": "Еда",
    "fiestas": "Праздники",
    "apartment": "Квартира",
    "fitness": "Фитнес",
    "spanish": "Испанский",
    "info": "Полезное",
    "valladolid": "Вальядолид",
    "bike": "Велосипед",
    "notes": "Заметки",
    "articles": "Статьи",
}
MENU = [
    ("Главная", "index.html"),
    ("Путешествия", "category/travel/index.html"),
    ("Еда", "category/food/index.html"),
    ("Вальядолид", "category/valladolid/index.html"),
    ("Статьи", "category/articles/index.html"),
    ("Обо мне", "about/index.html"),
]
HASHTAG_RE = re.compile(r"#([A-Za-zА-Яа-яЁё0-9_]+)")


def rel(page: str, target: str) -> str:
    page_dir = str(Path(page).parent).replace("\\", "/")
    if page_dir == ".":
        page_dir = ""
    return os.path.relpath(target, page_dir or ".").replace("\\", "/")


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def extract_categories(text: str) -> list[str]:
    found: list[str] = []
    for raw in HASHTAG_RE.findall(text or ""):
        tag = raw.lower()
        if tag.endswith("_rutinanomad"):
            tag = tag[: -len("_rutinanomad")]
        if tag in CATEGORIES and tag not in found:
            found.append(tag)
    if "restaurants" in found and "food" not in found:
        found.append("food")
    return found or ["notes"]


def clean_title(title: str) -> str:
    title = HASHTAG_RE.sub("", title)
    title = re.sub(r"@rutinanomad\w*", "", title, flags=re.I)
    title = re.sub(r"https?://\S+", "", title)
    title = re.sub(r"\s+", " ", title).strip(" -•\t:@")
    return title


def article_title(text: str, post_id: int) -> tuple[str, str]:
    raw_title = tp.make_title(text or "", post_id)
    lines = [re.sub(r"\s+", " ", line).strip() for line in (text or "").splitlines()]
    lines = [line for line in lines if line]
    for line in lines:
        candidate = clean_title(tp.display_title(line, post_id))
        if len(candidate) >= 3 and candidate.lower() not in CATEGORIES:
            return candidate, raw_title
    return f"Заметка {post_id}", raw_title


def page_href(page_num: int, base: str) -> str:
    if page_num <= 1:
        return f"{base}index.html" if base else "index.html"
    prefix = base if base else ""
    return f"{prefix}page/{page_num}/index.html"


def nav_html(page: str, current: str) -> str:
    items = []
    for label, target in MENU:
        cls = ' class="current"' if current == target else ""
        items.append(f'<li{cls}><a href="{rel(page, target)}">{html.escape(label)}</a></li>')
    return "\n".join(items)


def mobile_nav_html(page: str, category_counts: dict[str, int]) -> str:
    items = [f'<li><a href="{rel(page, target)}">{html.escape(label)}</a></li>' for label, target in MENU]
    items.append(f'<li><a href="{rel(page, "search/index.html")}">Поиск</a></li>')
    for slug, label in CATEGORIES.items():
        if not category_counts.get(slug):
            continue
        items.append(
            f'<li><a href="{rel(page, f"category/{slug}/index.html")}">{html.escape(label)}</a></li>'
        )
    return "\n".join(items)


def sidebar_html(page: str, articles: list[dict], category_counts: dict[str, int]) -> str:
    recent = []
    for article in articles[:7]:
        recent.append(
            f'<li><a href="{rel(page, "blog/" + article["slug"] + ".html")}">{html.escape(article["title"])}</a></li>'
        )
    cats = []
    for slug, label in CATEGORIES.items():
        count = category_counts.get(slug, 0)
        if not count:
            continue
        cats.append(
            f'<li><a href="{rel(page, f"category/{slug}/index.html")}">{html.escape(label)}</a> ({count})</li>'
        )
    return f"""
<aside id="secondary" class="widget-area">
  <section class="widget">
    <h2 class="widget-title">Поиск</h2>
    <form class="search-form" action="{rel(page, "search/index.html")}" method="get">
      <input type="search" name="q" placeholder="Поиск..." aria-label="Поиск по блогу">
      <button type="submit">Найти</button>
    </form>
  </section>
  <section class="widget">
    <h2 class="widget-title">Свежие записи</h2>
    <ul>{''.join(recent)}</ul>
  </section>
  <section class="widget">
    <h2 class="widget-title">Рубрики</h2>
    <ul>{''.join(cats)}</ul>
  </section>
  <section class="widget">
    <h2 class="widget-title">Telegram</h2>
    <p>Канал <a href="{CHANNEL_URL}" target="_blank" rel="noopener noreferrer">@rutinanomad</a></p>
    <p>Консультации по переезду: <a href="https://t.me/rutinanomada" target="_blank" rel="noopener noreferrer">@rutinanomada</a></p>
  </section>
</aside>
"""


def layout(
    page: str,
    title: str,
    description: str,
    body: str,
    articles: list[dict],
    category_counts: dict[str, int],
    current: str = "",
    canonical: str = "",
    og_image: str = "",
    extra_head: str = "",
) -> str:
    canonical = canonical or SITE_URL + "/"
    og_image = og_image or f"{SITE_URL}/media/og.webp"
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}">
  <link rel="canonical" href="{html.escape(canonical)}">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(description)}">
  <meta property="og:url" content="{html.escape(canonical)}">
  <meta property="og:image" content="{html.escape(og_image)}">
  <meta property="og:type" content="website">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Lato:wght@400;700&family=Roboto+Slab:wght@600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{rel(page, "css/style.css")}?v=11">
  {extra_head}
</head>
<body>
  <a class="skip-link" href="#content">Перейти к содержимому</a>
  <div id="page" class="site">
    <div class="top-bar">
      <div class="baby-container">
        <div>Блог о жизни в Испании</div>
        <div class="topbar-menu">
          <a href="{CHANNEL_URL}" target="_blank" rel="noopener noreferrer">Telegram</a>
          <a href="{rel(page, "about/index.html")}">Обо мне</a>
        </div>
      </div>
    </div>
    <div class="mobile-menu-bar" id="wsm-menu">
      <div class="mobile-topbar">
        <a class="mobile-site-title" href="{rel(page, "index.html")}">{SITE_NAME}</a>
        <button class="menu-btn" id="mmenu-btn" type="button" aria-expanded="false" aria-controls="mobile-menu-panel" aria-label="Открыть меню">☰</button>
      </div>
    </div>
    <div class="mobile-menu-overlay" id="mobile-menu-overlay"></div>
    <div class="mobile-menu-panel" id="mobile-menu-panel" aria-hidden="true">
      <div class="mobile-panel-header">
        <span>{SITE_NAME}</span>
        <button class="menu-close-btn" id="mmenu-close-btn" type="button" aria-label="Закрыть меню">×</button>
      </div>
      <nav class="mobile-navigation" aria-label="Мобильное меню">
        <ul>{mobile_nav_html(page, category_counts)}</ul>
      </nav>
    </div>
    <header class="site-header">
      <div class="site-branding">
        <h1 class="site-title"><a href="{rel(page, "index.html")}">{SITE_NAME}</a></h1>
        <p class="site-description">{html.escape(SITE_TAGLINE)}</p>
      </div>
      <div class="menu-bar">
        <div class="baby-container">
          <nav class="main-navigation" aria-label="Основное меню">
            <ul>{nav_html(page, current)}</ul>
          </nav>
        </div>
      </div>
    </header>
    <div id="content" class="baby-container site-content">
      <div class="content-row">
        <div id="primary" class="content-area">
          {body}
        </div>
        {sidebar_html(page, articles, category_counts)}
      </div>
    </div>
    <footer class="site-footer">
      <div class="baby-container">© {datetime.now().year} {SITE_NAME} · <a href="{CHANNEL_URL}" target="_blank" rel="noopener noreferrer">@rutinanomad</a></div>
    </footer>
  </div>
  <script src="{rel(page, "js/site.js")}?v=6" defer></script>
</body>
</html>
"""


def card_html(page: str, article: dict) -> str:
    href = rel(page, f"blog/{article['slug']}.html")
    cat = article["categories"][0]
    cat_label = CATEGORIES.get(cat, cat)
    cat_href = rel(page, f"category/{cat}/index.html")
    if article.get("thumb"):
        media = (
            f'<div class="baby-feature-image"><a href="{href}">'
            f'<img src="{rel(page, article["thumb"])}" alt="{html.escape(article["title"])}" width="640" height="400" loading="lazy">'
            f"</a></div>"
        )
    else:
        media = '<div class="no-img"></div>'
    date_ru = tp.format_date_ru(article["datetime"]) if article.get("datetime") else ""
    iso = tp.iso_date(article["datetime"]) if article.get("datetime") else ""
    return f"""
<article class="xgrid-item hentry">
  {media}
  <div class="grid-cat"><a href="{cat_href}">{html.escape(cat_label)}</a></div>
  <header class="entry-header">
    <h2 class="entry-title"><a href="{href}">{html.escape(article["title"])}</a></h2>
    <div class="entry-meta grid-meta"><time datetime="{iso}">{date_ru}</time></div>
  </header>
  <div class="entry-content">
    <p>{html.escape(article["excerpt"])}</p>
    <div class="redmore-btn"><a class="more-link" href="{href}">Читать далее</a></div>
  </div>
</article>
"""


def pagination_html(page: str, page_num: int, total_pages: int, base: str) -> str:
    if total_pages <= 1:
        return ""
    links = []
    if page_num > 1:
        links.append(f'<a href="{rel(page, page_href(page_num - 1, base))}">← Назад</a>')
    for num in range(1, total_pages + 1):
        if num == page_num:
            links.append(f'<span class="current">{num}</span>')
        elif num == 1 or num == total_pages or abs(num - page_num) <= 2:
            links.append(f'<a href="{rel(page, page_href(num, base))}">{num}</a>')
        elif links and links[-1] != "<span>…</span>":
            links.append("<span>…</span>")
    if page_num < total_pages:
        links.append(f'<a href="{rel(page, page_href(page_num + 1, base))}">Вперёд →</a>')
    return f'<nav class="pagination" aria-label="Страницы"><div class="nav-links">{"".join(links)}</div></nav>'


def render_videos(article: dict) -> str:
    blocks = []
    videos = article.get("videos") or []
    for index, video in enumerate(videos, start=1):
        thumb_name = f"{article['id']}-video-{index}.webp"
        thumb_path = MEDIA_DIR / thumb_name
        img = ""
        if thumb_path.exists():
            img = f'<img src="../media/{thumb_name}" alt="Видео из публикации" width="1200" height="800" loading="lazy">'
        href = html.escape(video.get("href") or article["url"], quote=True)
        blocks.append(
            f'<figure class="blog-video blog-video--link">'
            f'<a href="{href}" target="_blank" rel="noopener noreferrer">{img}'
            f"<span>Смотреть видео в Telegram</span></a></figure>"
        )
    return "\n".join(blocks)


def prepare_articles() -> list[dict]:
    publications = [
        item
        for item in json.loads(PUBLICATIONS_PATH.read_text(encoding="utf-8"))
        if item.get("id") not in SKIP_IDS
    ]
    old_slugs = {}
    if ARTICLES_PATH.exists():
        for item in json.loads(ARTICLES_PATH.read_text(encoding="utf-8")):
            if item.get("id") and item.get("slug"):
                old_slugs[item["id"]] = item["slug"]

    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    articles = []
    for pub in publications:
        title, raw_title = article_title(pub.get("text") or "", pub["id"])
        slug = old_slugs.get(pub["id"]) or tp.slugify(title, pub["id"])
        categories = extract_categories(pub.get("text") or "")
        images: list[str] = []
        sources = list(pub.get("photos") or [])
        if not sources and pub.get("preview_image"):
            sources = [{"post_id": pub["id"], "url": pub["preview_image"]}]
        videos = tp.collect_article_videos(pub)
        for video_i, video in enumerate(videos, start=1):
            thumb_name = f"{pub['id']}-video-{video_i}.webp"
            if video.get("thumb"):
                tp.download_image(video["thumb"], MEDIA_DIR / thumb_name)
        if not sources and not videos and pub.get("video_thumb"):
            sources = [{"post_id": pub["id"], "url": pub["video_thumb"]}]
        for index, photo in enumerate(sources, start=1):
            filename = f"{pub['id']}-{index}.webp"
            dest = MEDIA_DIR / filename
            if tp.download_image(photo["url"], dest):
                images.append(f"media/{filename}")
        thumb = images[0] if images else ""
        video_thumb = MEDIA_DIR / f"{pub['id']}-video-1.webp"
        if not thumb and video_thumb.exists():
            thumb = f"media/{pub['id']}-video-1.webp"
        excerpt = clean_title(tp.make_description(pub.get("text") or "", title))
        if len(excerpt) < 8:
            excerpt = title
        body = tp.article_body_html(pub, "")
        if pub.get("is_poll") and pub.get("poll_question"):
            body = f"<p><strong>Опрос:</strong> {html.escape(pub['poll_question'])}</p>\n" + body
        articles.append(
            {
                **pub,
                "title": title,
                "raw_title": raw_title,
                "slug": slug,
                "categories": categories,
                "images": images,
                "videos": videos,
                "thumb": thumb,
                "excerpt": excerpt,
                "body": body,
            }
        )
        if len(articles) % 25 == 0:
            print(f"prepared {len(articles)}/{len(publications)}")
    articles.extend(load_youtube_articles())
    articles.sort(key=lambda item: item.get("datetime") or "", reverse=True)
    ARTICLES_PATH.write_text(json.dumps(articles, ensure_ascii=False, indent=2), encoding="utf-8")
    return articles


def load_youtube_articles() -> list[dict]:
    if not YOUTUBE_DIR.exists():
        return []
    articles = []
    for path in sorted(YOUTUBE_DIR.glob("*.json")):
        item = json.loads(path.read_text(encoding="utf-8"))
        if not item.get("title") or not item.get("body"):
            continue
        video_id = item.get("video_id") or path.stem
        thumb_name = f"yt-{video_id}.webp"
        thumb_path = MEDIA_DIR / thumb_name
        cover = item.get("cover") or ""
        cover_path = ROOT / cover if cover else None
        if cover_path and cover_path.exists():
            thumb = cover.replace("\\", "/")
        else:
            thumb_url = item.get("thumb_url") or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
            tp.download_image(thumb_url, thumb_path)
            thumb = f"media/{thumb_name}" if thumb_path.exists() else ""
        body = item.get("body") or ""
        body = re.sub(
            r'<figure class="blog-video blog-video--youtube"[^>]*>.*?</figure>\s*',
            "",
            body,
            flags=re.S,
        )
        articles.append(
            {
                "id": item.get("id") or f"yt-{video_id}",
                "url": item.get("url") or f"https://youtu.be/{video_id}",
                "datetime": item.get("datetime") or "",
                "text": item.get("text") or item.get("excerpt") or "",
                "title": item["title"],
                "slug": item.get("slug") or f"yt-{video_id}",
                "categories": item.get("categories") or ["articles"],
                "images": [thumb] if cover_path and cover_path.exists() else [],
                "videos": [],
                "thumb": thumb,
                "excerpt": item.get("excerpt") or item["title"],
                "body": body,
                "source_label": item.get("source_label") or "ролик на YouTube",
                "youtube_id": video_id,
            }
        )
    return articles


def listing_pages(
    articles: list[dict],
    all_articles: list[dict],
    category_counts: dict[str, int],
    base: str,
    heading: str,
    current: str,
    canonical_base: str,
) -> None:
    total_pages = max(1, (len(articles) + POSTS_PER_PAGE - 1) // POSTS_PER_PAGE)
    for page_num in range(1, total_pages + 1):
        chunk = articles[(page_num - 1) * POSTS_PER_PAGE : page_num * POSTS_PER_PAGE]
        page = page_href(page_num, base)
        cards = "".join(card_html(page, article) for article in chunk) or "<p>Пока нет записей.</p>"
        body = f"""
<main id="main" class="site-main">
  <header class="page-header"><h1 class="page-title">{html.escape(heading)}</h1></header>
  {cards}
  {pagination_html(page, page_num, total_pages, base)}
</main>
"""
        canonical = canonical_base if page_num == 1 else f"{canonical_base}page/{page_num}/"
        write(
            ROOT / page,
            layout(
                page,
                f"{heading} | {SITE_NAME}" if page_num == 1 else f"{heading} — страница {page_num} | {SITE_NAME}",
                SITE_TAGLINE,
                body,
                all_articles,
                category_counts,
                current=current,
                canonical=canonical,
            ),
        )
    page_root = ROOT / base / "page" if base else ROOT / "page"
    if page_root.exists():
        for child in page_root.iterdir():
            if child.is_dir() and child.name.isdigit() and int(child.name) > total_pages:
                shutil.rmtree(child)


def build_posts(articles: list[dict], category_counts: dict[str, int]) -> None:
    blog_dir = ROOT / "blog"
    if blog_dir.exists():
        shutil.rmtree(blog_dir)
    blog_dir.mkdir(parents=True, exist_ok=True)
    for index, article in enumerate(articles):
        page = f"blog/{article['slug']}.html"
        date_ru = tp.format_date_ru(article["datetime"]) if article.get("datetime") else ""
        iso = article.get("datetime") or ""
        gallery = []
        for img_i, src in enumerate(article.get("images") or [], start=1):
            gallery.append(
                f'<img src="{rel(page, src)}" alt="{html.escape(article["title"])} — фото {img_i}" width="1200" height="800" loading="{"eager" if img_i == 1 else "lazy"}">'
            )
        gallery_html = f'<div class="gallery">{"".join(gallery)}</div>' if gallery else ""
        cats = " / ".join(
            f'<a href="{rel(page, f"category/{slug}/index.html")}">{html.escape(CATEGORIES.get(slug, slug))}</a>'
            for slug in article["categories"]
        )
        prev_link = next_link = ""
        if index + 1 < len(articles):
            older = articles[index + 1]
            prev_link = f'<a href="{rel(page, "blog/" + older["slug"] + ".html")}">← {html.escape(older["title"])}</a>'
        if index > 0:
            newer = articles[index - 1]
            next_link = f'<a href="{rel(page, "blog/" + newer["slug"] + ".html")}">{html.escape(newer["title"])} →</a>'
        og_image = f"{SITE_URL}/{article['thumb']}" if article.get("thumb") else f"{SITE_URL}/media/og.webp"
        canonical = f"{SITE_URL}/blog/{article['slug']}.html"
        ld = {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": article["title"],
            "datePublished": iso,
            "inLanguage": "ru",
            "author": {"@type": "Person", "name": AUTHOR},
            "mainEntityOfPage": canonical,
            "isBasedOn": article["url"],
        }
        body = f"""
<main id="main" class="site-main">
  <article class="single-post hentry">
    <header class="entry-header">
      <div class="grid-cat">{cats}</div>
      <h1 class="entry-title">{html.escape(article["title"])}</h1>
      <div class="entry-meta grid-meta"><time datetime="{html.escape(iso)}">{date_ru}</time></div>
    </header>
    <div class="entry-content">
      {gallery_html}
      {render_videos(article)}
      {article.get("body") or ""}
      {tp.youtube_embed(article["youtube_id"], article["title"], rel(page, article["thumb"]) if article.get("thumb") else "") if article.get("youtube_id") else ""}
      <p class="post-source">Источник: <a href="{html.escape(article["url"])}" target="_blank" rel="noopener noreferrer">{html.escape(article.get("source_label") or f"публикация в Telegram от {date_ru}")}</a></p>
    </div>
  </article>
  <nav class="post-navigation"><div class="nav-links">{prev_link}{next_link}</div></nav>
</main>
"""
        write(
            ROOT / page,
            layout(
                page,
                f"{article['title']} | {SITE_NAME}",
                article["excerpt"],
                body,
                articles,
                category_counts,
                canonical=canonical,
                og_image=og_image,
                extra_head=f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>',
            ),
        )


def build_about(articles: list[dict], category_counts: dict[str, int]) -> None:
    page = "about/index.html"
    body = f"""
<main id="main" class="site-main">
  <article class="single-post hentry">
    <header class="entry-header">
      <h1 class="entry-title">Обо мне</h1>
    </header>
    <div class="entry-content">
      <p>Меня зовут Николай. Осенью 2024 года мы с женой переехали в Испанию, почти два года прожили в Севилье, летом 2026 переехали в Вальядолид.</p>
      <p>Здесь собраны записи канала «Будни номада»: поездки, маршруты, города, кафе, цены, прогулки и наблюдения о жизни в Испании. Даты публикаций сохранены такими же, как в Telegram.</p>
      <p>Канал: <a href="{CHANNEL_URL}" target="_blank" rel="noopener noreferrer">t.me/rutinanomad</a></p>
      <p>Консультации по переезду: <a href="https://t.me/rutinanomada" target="_blank" rel="noopener noreferrer">t.me/rutinanomada</a></p>
      <div class="gallery about-photo"><img src="{rel(page, "media/aboutme.webp")}" alt="Николай" width="960" height="1280" loading="lazy"></div>
    </div>
  </article>
</main>
"""
    write(
        ROOT / page,
        layout(
            page,
            f"Обо мне | {SITE_NAME}",
            SITE_TAGLINE,
            body,
            articles,
            category_counts,
            current="about/index.html",
            canonical=f"{SITE_URL}/about/",
        ),
    )


def build_search(articles: list[dict], category_counts: dict[str, int]) -> None:
    payload = [
        {
            "title": article["title"],
            "url": f"blog/{article['slug']}.html",
            "excerpt": article["excerpt"],
            "text": article.get("text") or "",
            "date": tp.format_date_ru(article["datetime"]) if article.get("datetime") else "",
            "category": CATEGORIES.get(article["categories"][0], "Заметки"),
        }
        for article in articles
    ]
    write(ROOT / "search.json", json.dumps(payload, ensure_ascii=False))
    page = "search/index.html"
    body = """
<main id="main" class="site-main">
  <header class="page-header"><h1 class="page-title">Поиск</h1></header>
  <div id="search-app" data-root="../">
    <form class="search-form" action="index.html" method="get">
      <input id="search-input" type="search" name="q" placeholder="Поиск..." aria-label="Поиск по блогу">
      <button type="submit">Найти</button>
    </form>
    <div id="search-results" class="search-results"></div>
  </div>
</main>
"""
    write(
        ROOT / page,
        layout(
            page,
            f"Поиск | {SITE_NAME}",
            "Поиск по записям блога Будни номада",
            body,
            articles,
            category_counts,
            canonical=f"{SITE_URL}/search/",
        ),
    )


def build_sitemap(articles: list[dict], category_counts: dict[str, int]) -> None:
    today = datetime.now(timezone.utc).date().isoformat()
    urls = [
        (f"{SITE_URL}/", today),
        (f"{SITE_URL}/about/", today),
        (f"{SITE_URL}/search/", today),
    ]
    home_pages = max(1, (len(articles) + POSTS_PER_PAGE - 1) // POSTS_PER_PAGE)
    for num in range(2, home_pages + 1):
        urls.append((f"{SITE_URL}/page/{num}/", today))
    for slug, count in category_counts.items():
        if not count:
            continue
        urls.append((f"{SITE_URL}/category/{slug}/", today))
        cat_pages = max(1, (count + POSTS_PER_PAGE - 1) // POSTS_PER_PAGE)
        for num in range(2, cat_pages + 1):
            urls.append((f"{SITE_URL}/category/{slug}/page/{num}/", today))
    for article in articles:
        lastmod = tp.iso_date(article["datetime"]) if article.get("datetime") else today
        urls.append((f"{SITE_URL}/blog/{article['slug']}.html", lastmod))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod in urls:
        lines.extend(["  <url>", f"    <loc>{loc}</loc>", f"    <lastmod>{lastmod}</lastmod>", "  </url>"])
    lines.append("</urlset>")
    write(ROOT / "sitemap.xml", "\n".join(lines) + "\n")
    write(ROOT / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    write(ROOT / ".nojekyll", "")


def make_og_image(articles: list[dict]) -> None:
    dest = MEDIA_DIR / "og.webp"
    if dest.exists():
        return
    for article in articles:
        if article.get("thumb"):
            src = ROOT / article["thumb"]
            if src.exists():
                shutil.copyfile(src, dest)
                return


def main() -> None:
    tp.configure(CHANNEL)
    tp.MEDIA_DIR = MEDIA_DIR
    if not PUBLICATIONS_PATH.exists():
        raise SystemExit("Сначала выполните: python scripts/telegram_parse.py fetch")
    articles = prepare_articles()
    category_counts = {slug: 0 for slug in CATEGORIES}
    for article in articles:
        for slug in article["categories"]:
            category_counts[slug] = category_counts.get(slug, 0) + 1
    make_og_image(articles)
    listing_pages(articles, articles, category_counts, "", "Записи", "index.html", f"{SITE_URL}/")
    for slug, label in CATEGORIES.items():
        grouped = [article for article in articles if slug in article["categories"]]
        if not grouped:
            cat_dir = ROOT / "category" / slug
            if cat_dir.exists():
                shutil.rmtree(cat_dir)
            continue
        listing_pages(
            grouped,
            articles,
            category_counts,
            f"category/{slug}/",
            label,
            f"category/{slug}/index.html",
            f"{SITE_URL}/category/{slug}/",
        )
    build_posts(articles, category_counts)
    build_about(articles, category_counts)
    build_search(articles, category_counts)
    build_sitemap(articles, category_counts)
    print(f"built {len(articles)} articles")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fetch and parse a public Telegram channel: posts, albums, media, article HTML."""

from __future__ import annotations

import argparse
import html
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "telegram"
EMBED_DIR = DATA_DIR / "embeds"
MEDIA_DIR = DATA_DIR / "media"
POSTS_PATH = DATA_DIR / "posts.json"
PUBLICATIONS_PATH = DATA_DIR / "publications.json"
CHANNEL = "rutinanomad"
CHANNEL_URL = f"https://t.me/{CHANNEL}"
START_ID = 1
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; nomada telegram parser)"}
MONTHS_RU = {
    1: "января",
    2: "февраля",
    3: "марта",
    4: "апреля",
    5: "мая",
    6: "июня",
    7: "июля",
    8: "августа",
    9: "сентября",
    10: "октября",
    11: "ноября",
    12: "декабря",
}


def configure(channel: str) -> None:
    global CHANNEL, CHANNEL_URL
    CHANNEL = channel.lstrip("@").strip()
    CHANNEL_URL = f"https://t.me/{CHANNEL}"
    if not CHANNEL:
        raise SystemExit("Укажите канал: --channel username")


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_d = dict(attrs)
        if tag == "br":
            self.parts.append("\n")
        elif tag == "a":
            self._href = attrs_d.get("href")
        elif tag in {"p", "div"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href:
            href = self._href
            if href.startswith("//"):
                href = "https:" + href
            visible = "".join(self.parts[-4:])
            if href not in visible:
                self.parts.append(f" ({href})")
            self._href = None
        elif tag in {"p", "div"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def text(self) -> str:
        raw = html.unescape("".join(self.parts))
        raw = raw.replace("\xa0", " ")
        raw = re.sub(r"[ \t]+\n", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def fetch_url(url: str, retries: int = 3) -> bytes:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=40) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            time.sleep(0.6 * (attempt + 1))
    assert last_error is not None
    raise last_error


def fetch_embed(post_id: int, use_cache: bool = True) -> str | None:
    EMBED_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = EMBED_DIR / f"{post_id}.html"
    if use_cache and cache_path.exists():
        return cache_path.read_text(encoding="utf-8")
    url = f"https://t.me/{CHANNEL}/{post_id}?embed=1&mode=tme"
    try:
        html_text = fetch_url(url).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        if exc.code in {429, 500, 502, 503, 504}:
            time.sleep(1.5)
            try:
                html_text = fetch_url(url).decode("utf-8", "replace")
            except Exception:
                return None
        else:
            return None
    except Exception:
        return None
    if "tgme_widget_message_error" in html_text or f'data-post="{CHANNEL}/{post_id}"' not in html_text:
        return None
    cache_path.write_text(html_text, encoding="utf-8")
    time.sleep(0.12)
    return html_text


def extract_text(embed_html: str) -> str:
    match = re.search(
        r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        embed_html,
        re.S,
    )
    if not match:
        return ""
    parser = TextExtractor()
    parser.feed(match.group(1))
    return parser.text()


def extract_photos(embed_html: str) -> list[dict]:
    photos = []
    seen = set()
    for match in re.finditer(
        r'<a class="tgme_widget_message_photo_wrap[^"]*"([^>]*)>',
        embed_html,
    ):
        attrs = match.group(1)
        url_m = re.search(r"background-image:url\('([^']+)'\)", attrs)
        if not url_m:
            continue
        url = url_m.group(1)
        pid_m = re.search(rf"https://t.me/{CHANNEL}/(\d+)", attrs)
        pid = int(pid_m.group(1)) if pid_m else None
        key = pid if pid is not None else url
        if key in seen:
            continue
        seen.add(key)
        photos.append({"post_id": pid, "url": url})
    return photos


def extract_album_ids(embed_html: str, post_id: int) -> list[int]:
    ids = []
    for tag in re.findall(
        r"<(?:a|div)[^>]*class=\"[^\"]*tgme_widget_message_(?:photo_wrap|video_player)[^\"]*\"[^>]*>",
        embed_html,
    ):
        href = re.search(rf"https://t.me/{CHANNEL}/(\d+)\?single", tag)
        if href:
            ids.append(int(href.group(1)))
    if not ids:
        return [post_id]
    return sorted(set(ids))


VIDEO_PLAYER_RE = re.compile(
    r'<a class="[^"]*tgme_widget_message_video_player[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    re.S,
)


def extract_videos(embed_html: str) -> list[dict]:
    videos = []
    seen = set()
    for href, inner in VIDEO_PLAYER_RE.findall(embed_html):
        src = re.search(r'<video[^>]+src="([^"]+)"', inner)
        thumb = re.search(r"background-image:url\('([^']+)'\)", inner)
        key = href.split("?")[0]
        if key in seen:
            continue
        seen.add(key)
        videos.append(
            {
                "href": href,
                "url": html.unescape(src.group(1)) if src else None,
                "thumb": thumb.group(1) if thumb else None,
                "too_big": (not src) and ("not_supported" in inner or "Media is too big" in inner),
            }
        )
    return videos


def merge_videos(members: list[dict]) -> list[dict]:
    videos = []
    seen = set()
    for member in members:
        for video in member.get("videos") or []:
            key = (video.get("href") or "").split("?")[0]
            if not key or key in seen:
                continue
            seen.add(key)
            videos.append(video)
    return videos


def parse_embed(post_id: int, embed_html: str) -> dict:
    dt = re.search(r'datetime="([^"]+)"', embed_html)
    poll_q = re.search(r'class="tgme_widget_message_poll_question">(.*?)</div>', embed_html, re.S)
    video_thumb = re.search(
        r'tgme_widget_message_(?:video_thumb|roundvideo_thumb)[^>]*background-image:url\(\'([^\']+)\'\)',
        embed_html,
    )
    link_preview = re.search(r'class="tgme_widget_message_link_preview"[^>]*href="([^"]+)"', embed_html)
    preview_image = re.search(
        r'link_preview_right_image[^>]*background-image:url\(\'([^\']+)\'\)',
        embed_html,
    )
    photos = extract_photos(embed_html)
    album_ids = extract_album_ids(embed_html, post_id)
    text = extract_text(embed_html)
    videos = extract_videos(embed_html)
    is_poll = "tgme_widget_message_poll" in embed_html
    is_video = "tgme_widget_message_video" in embed_html or "roundvideo" in embed_html
    preview_url = link_preview.group(1) if link_preview else None
    is_service = not any([text, photos, videos, is_poll, is_video, preview_url, video_thumb])
    return {
        "id": post_id,
        "url": f"https://t.me/{CHANNEL}/{post_id}",
        "datetime": dt.group(1) if dt else None,
        "text": text,
        "photos": photos,
        "album_ids": album_ids,
        "is_poll": is_poll,
        "poll_question": html.unescape(re.sub("<[^>]+>", "", poll_q.group(1))).strip() if poll_q else None,
        "is_video": is_video,
        "video_thumb": video_thumb.group(1) if video_thumb else None,
        "videos": videos,
        "preview_url": preview_url,
        "preview_image": preview_image.group(1) if preview_image else None,
        "is_service": is_service,
        "missing": False,
    }


def find_latest_id(start_id: int) -> int:
    latest = start_id
    miss = 0
    probe = start_id
    # Channels can have deleted IDs; require a long empty stretch before stopping.
    while miss < 40:
        html_text = fetch_embed(probe, use_cache=False)
        if html_text:
            latest = probe
            miss = 0
        else:
            miss += 1
        probe += 1
    return latest


def cmd_fetch(start_id: int, end_id: int | None) -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    latest = end_id or find_latest_id(start_id)
    posts = []
    for post_id in range(start_id, latest + 1):
        embed_html = fetch_embed(post_id)
        if not embed_html:
            posts.append({"id": post_id, "missing": True})
            continue
        posts.append(parse_embed(post_id, embed_html))
        if post_id % 25 == 0 or post_id == latest:
            print(f"parsed {post_id}/{latest}")
    payload = {
        "channel": CHANNEL,
        "start_id": start_id,
        "end_id": latest,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "posts": posts,
    }
    POSTS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    publications = group_publications(posts)
    PUBLICATIONS_PATH.write_text(json.dumps(publications, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved {len(posts)} posts, {len(publications)} publications, latest={latest}")
    return payload


def group_publications(posts: list[dict]) -> list[dict]:
    by_id = {p["id"]: p for p in posts if not p.get("missing") and not p.get("is_service")}
    used: set[int] = set()
    publications = []
    for post in posts:
        post_id = post["id"]
        if post.get("missing") or post.get("is_service") or post_id in used:
            continue
        album_ids = [i for i in post.get("album_ids") or [post_id] if i in by_id and i not in used]
        if post_id not in album_ids:
            album_ids.append(post_id)
        # Consecutive IDs with the same timestamp belong to one publication.
        stamp = post.get("datetime")
        expanded = {i for i in album_ids if i not in used}
        changed = True
        while changed:
            changed = False
            for other_id, other in by_id.items():
                if other_id in expanded or other_id in used:
                    continue
                if stamp and other.get("datetime") == stamp and min(expanded) - 1 <= other_id <= max(expanded) + 1:
                    expanded.add(other_id)
                    changed = True
        album_ids = sorted(expanded)
        used.update(album_ids)
        members = [by_id[i] for i in album_ids if i in by_id]
        text = next((m["text"] for m in members if m.get("text")), "")
        photos = []
        seen_keys = set()
        photo_source = next((m for m in members if m.get("photos")), members[0])
        for photo in photo_source.get("photos") or []:
            key = photo.get("post_id") or photo["url"]
            if key in seen_keys:
                continue
            seen_keys.add(key)
            photos.append(photo)
        first = members[0]
        publications.append(
            {
                "id": first["id"],
                "ids": album_ids,
                "url": first["url"],
                "datetime": first.get("datetime"),
                "text": text,
                "photos": photos,
                "is_poll": any(m.get("is_poll") for m in members),
                "poll_question": next((m.get("poll_question") for m in members if m.get("poll_question")), None),
                "is_video": any(m.get("is_video") for m in members),
                "video_thumb": next((m.get("video_thumb") for m in members if m.get("video_thumb")), None),
                "videos": merge_videos(members),
                "preview_url": next((m.get("preview_url") for m in members if m.get("preview_url")), None),
                "preview_image": next((m.get("preview_image") for m in members if m.get("preview_image")), None),
            }
        )
    return publications


def slugify(text: str, post_id: int) -> str:
    mapping = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
        "з": "z", "и": "i", "й": "j", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
        "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "c",
        "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu",
        "я": "ya",
        "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n",
        "Á": "a", "É": "e", "Í": "i", "Ó": "o", "Ú": "u", "Ü": "u", "Ñ": "n",
    }
    raw = text.lower()
    raw = "".join(mapping.get(ch, ch) for ch in raw)
    raw = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")
    raw = raw[:48].strip("-") or "zametka"
    return f"{post_id}-{raw}"


EMOJI_RE = re.compile(
    "["
    "\U0001F100-\U0001F1FF"
    "\U0001F300-\U0001FAFF"
    "\U00002300-\U000023FF"
    "\U00002700-\U000027BF"
    "\U00002600-\U000026FF"
    "\U0000FE0F"
    "\U0000200D"
    "\U000020E3"
    "]+"
)


def strip_emoji(text: str) -> str:
    return re.sub(r"\s+", " ", EMOJI_RE.sub(" ", text)).strip()


def make_title(text: str, post_id: int) -> str:
    lines = [re.sub(r"\s+", " ", line).strip(" -•\t") for line in text.splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return f"Заметка {post_id}"
    title = lines[0]
    title = re.sub(r"^[^\wА-Яа-яЁёA-Za-z¿¡]+", "", title).strip()
    if title.endswith(":") and len(lines) > 1:
        title = re.sub(r"^[^\wА-Яа-яЁёA-Za-z¿¡]+", "", lines[1]).strip()
    if len(title) > 90:
        cut = title[:87].rsplit(" ", 1)[0]
        title = (cut or title[:87]).rstrip(".,;:") + "…"
    return title or f"Заметка {post_id}"


def display_title(text: str, post_id: int) -> str:
    title = strip_emoji(make_title(text, post_id))
    title = re.sub(r"^(hola|привет)[!¡,.\s]*", "", title, flags=re.I).strip()
    title = re.sub(r"^[^\wА-Яа-яЁёA-Za-z¿¡]+", "", title).strip()
    return title or make_title(text, post_id)


def make_description(text: str, title: str) -> str:
    lines = [strip_emoji(re.sub(r"\s+", " ", line)).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    if lines:
        first = re.sub(r"^(hola|привет)[!¡,.\s]*", "", lines[0], flags=re.I).strip()
        if first.lower().startswith(title[:32].lower()) or title.lower().startswith(first[:32].lower()):
            lines = lines[1:] or lines
    plain = " ".join(lines) or title
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) > 158:
        plain = plain[:155].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    return plain


def format_date_ru(iso_dt: str) -> str:
    dt = datetime.fromisoformat(iso_dt.replace("Z", "+00:00"))
    return f"{dt.day} {MONTHS_RU[dt.month]} {dt.year}"


def iso_date(iso_dt: str) -> str:
    return iso_dt[:10]


def download_image(url: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return True
    try:
        data = fetch_url(url)
        image = Image.open(BytesIO(data)).convert("RGB")
        image.thumbnail((1400, 1400))
        image.save(dest, "WEBP", quality=82, method=6)
        time.sleep(0.05)
        return True
    except Exception as exc:
        print("image failed", url, exc)
        return False


def download_video(url: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return True
    try:
        data = fetch_url(url)
        if len(data) > 95 * 1024 * 1024:
            print("video too large", dest.name, len(data))
            return False
        dest.write_bytes(data)
        time.sleep(0.08)
        return True
    except Exception as exc:
        print("video failed", dest.name, exc)
        return False


YOUTUBE_ID_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:youtube\.com/(?:watch\?v=|embed/|shorts/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)
URL_RE = re.compile(r"https?://[^\s<>\"']+")
LIST_ITEM_RE = re.compile(
    r"^(?:[-•*]\s+|\d+[.)]\s+|[0-9]\uFE0F?\u20E3\s*)"
)
ORDERED_ITEM_RE = re.compile(r"^(?:\d+[.)]\s+|[0-9]\uFE0F?\u20E3\s*)")


class TelegramMarkupParser(HTMLParser):
    """Turn Telegram widget markup into clean article HTML fragments."""

    TAG_MAP = {
        "b": "strong",
        "strong": "strong",
        "i": "em",
        "em": "em",
        "u": "u",
        "s": "s",
        "code": "code",
        "pre": "pre",
        "blockquote": "blockquote",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[str] = []
        self.skip_emoji = 0
        self.link_href: str | None = None
        self.link_parts: list[str] = []

    def _emit(self, value: str) -> None:
        if self.link_href is not None:
            self.link_parts.append(value)
        else:
            self.parts.append(value)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_d = dict(attrs)
        classes = attrs_d.get("class") or ""
        if tag == "tg-emoji":
            return
        if tag == "i" and "emoji" in classes:
            self.skip_emoji += 1
            return
        if self.skip_emoji:
            return
        if tag == "br":
            self._emit("<br>")
            return
        if tag == "a":
            href = html.unescape(attrs_d.get("href") or "")
            href = html.unescape(href)
            if href.startswith("//"):
                href = "https:" + href
            self.link_href = href
            self.link_parts = []
            return
        mapped = self.TAG_MAP.get(tag)
        if mapped:
            self._emit(f"<{mapped}>")
            self.stack.append(mapped)
        elif tag in {"p", "div"}:
            self._emit("<br>")

    def handle_endtag(self, tag: str) -> None:
        if tag == "tg-emoji":
            return
        if tag == "i" and self.skip_emoji:
            self.skip_emoji -= 1
            return
        if self.skip_emoji:
            return
        if tag == "a" and self.link_href is not None:
            href = self.link_href
            label = "".join(self.link_parts).strip() or href
            visible = html.unescape(re.sub(r"<[^>]+>", "", label)).strip()
            if visible == href or visible.startswith("http"):
                label = html.escape(link_label(href))
            self.link_href = None
            self.link_parts = []
            safe_href = html.escape(href, quote=True)
            self.parts.append(
                f'<a href="{safe_href}" target="_blank" rel="noopener noreferrer">{label}</a>'
            )
            return
        mapped = self.TAG_MAP.get(tag)
        if mapped and self.stack and self.stack[-1] == mapped:
            self.stack.pop()
            self._emit(f"</{mapped}>")
        elif tag in {"p", "div"}:
            self._emit("<br>")

    def handle_data(self, data: str) -> None:
        self._emit(html.escape(data))

    def html(self) -> str:
        while self.stack:
            self.parts.append(f"</{self.stack.pop()}>")
        raw = "".join(self.parts)
        raw = raw.replace("\xa0", " ")
        raw = re.sub(r"<(strong|em|u|s|code)>\s*</\1>", "", raw)
        raw = re.sub(r"(?:<br>\s*){3,}", "<br><br>", raw)
        return raw.strip()


INLINE_TAGS = ("strong", "em", "u", "s", "code")
INLINE_TOKEN_RE = re.compile(r"</?(?:strong|em|u|s|code)>")


def balance_inline_lines(markup: str) -> list[str]:
    open_tags: list[str] = []
    lines: list[str] = []
    for raw_line in re.split(r"<br>", markup):
        prefix = "".join(f"<{tag}>" for tag in open_tags)
        line = prefix + raw_line
        for token in INLINE_TOKEN_RE.findall(raw_line):
            name = token.strip("</>")
            if token.startswith("</"):
                if open_tags and open_tags[-1] == name:
                    open_tags.pop()
                elif name in open_tags:
                    open_tags.remove(name)
            else:
                open_tags.append(name)
        if open_tags:
            line += "".join(f"</{tag}>" for tag in reversed(open_tags))
        lines.append(line)
    return lines


def extract_message_html(embed_html: str) -> str:
    matches = re.findall(
        r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        embed_html,
        re.S,
    )
    if not matches:
        return ""
    return max(matches, key=len)


YOUTUBE_AVAILABILITY: dict[str, bool] = {}


def youtube_available(video_id: str) -> bool:
    if video_id in YOUTUBE_AVAILABILITY:
        return YOUTUBE_AVAILABILITY[video_id]
    url = f"https://www.youtube.com/oembed?url=https://youtu.be/{video_id}&format=json"
    try:
        fetch_url(url)
        available = True
    except Exception:
        available = False
    YOUTUBE_AVAILABILITY[video_id] = available
    return available


def youtube_embed(video_id: str, title: str, poster: str = "") -> str:
    watch_url = f"https://youtu.be/{video_id}"
    if not youtube_available(video_id):
        return (
            f'<p><a href="{watch_url}" target="_blank" rel="noopener noreferrer">'
            f"Смотреть на YouTube</a></p>"
        )
    safe_title = html.escape(title or "Видео YouTube")
    if poster:
        player = (
            f'<button type="button" class="youtube-poster" data-title="{safe_title}" '
            f'aria-label="Смотреть видео">'
            f'<img src="{html.escape(poster)}" alt="{safe_title}" width="1280" height="720" loading="lazy">'
            f'<span class="youtube-poster-play" aria-hidden="true"></span>'
            f"</button>"
        )
    else:
        player = (
            f'<iframe src="https://www.youtube.com/embed/{video_id}" title="{safe_title}" '
            f'loading="lazy" referrerpolicy="strict-origin-when-cross-origin" '
            f'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
            f"allowfullscreen></iframe>"
        )
    return (
        f'<figure class="blog-video blog-video--youtube" data-youtube="{video_id}">'
        f"{player}"
        f'<p class="youtube-fallback"><a href="{watch_url}" target="_blank" rel="noopener noreferrer">'
        f"Смотреть на YouTube</a></p>"
        f"</figure>"
    )


def link_label(url: str) -> str:
    host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    if "youtu" in host:
        return "Смотреть на YouTube"
    if "spotify.com" in host:
        return "Слушать на Spotify"
    if host.endswith("ok.ru"):
        return "Смотреть видео"
    if host.endswith("t.me"):
        return "Открыть в Telegram"
    if "instagram.com" in host:
        return "Смотреть в Instagram"
    return host


def autolink_text(fragment: str) -> str:
    pieces = re.split(r"(<a\b[^>]*>.*?</a>)", fragment, flags=re.S)
    out = []
    for piece in pieces:
        if piece.startswith("<a"):
            out.append(piece)
            continue

        def replace_url(match: re.Match[str]) -> str:
            url = match.group(0).rstrip(").,;]")
            trailing = match.group(0)[len(url) :]
            href = html.escape(url, quote=True)
            return (
                f'<a href="{href}" target="_blank" rel="noopener noreferrer">{html.escape(link_label(url))}</a>'
                f"{trailing}"
            )

        out.append(URL_RE.sub(replace_url, piece))
    return "".join(out)


def strip_tags(fragment: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", fragment)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def youtube_ids_in(fragment: str) -> list[str]:
    ids = YOUTUBE_ID_RE.findall(html.unescape(fragment))
    hrefs = re.findall(r'href="([^"]+)"', fragment)
    for href in hrefs:
        ids.extend(YOUTUBE_ID_RE.findall(html.unescape(href)))
    return list(dict.fromkeys(ids))


def is_media_only(fragment: str) -> bool:
    plain = strip_tags(fragment)
    leftover = YOUTUBE_ID_RE.sub("", plain)
    leftover = URL_RE.sub("", leftover)
    leftover = re.sub(r"Смотреть на YouTube", "", leftover)
    return bool(youtube_ids_in(fragment)) and not leftover.strip(" \n-–—:()[]")


def render_lines(lines: list[str], title: str) -> str:
    html_blocks: list[str] = []
    list_items: list[str] = []
    list_ordered = False

    def flush_list() -> None:
        nonlocal list_items, list_ordered
        if not list_items:
            return
        tag = "ol" if list_ordered else "ul"
        html_blocks.append(f"<{tag}>\n" + "\n".join(list_items) + f"\n</{tag}>")
        list_items = []
        list_ordered = False

    for line in lines:
        line = line.strip()
        if not strip_tags(line):
            continue
        if is_media_only(line):
            flush_list()
            html_blocks.extend(youtube_embed(video_id, title) for video_id in youtube_ids_in(line))
            continue
        visible = strip_tags(line)
        if LIST_ITEM_RE.match(visible):
            ordered = bool(ORDERED_ITEM_RE.match(visible))
            if list_items and ordered != list_ordered:
                flush_list()
            list_ordered = ordered
            item_html = LIST_ITEM_RE.sub("", line, count=1).strip()
            if item_html == line:
                item_html = html.escape(LIST_ITEM_RE.sub("", visible, count=1).strip())
            list_items.append(f"<li>{autolink_text(item_html)}</li>")
            continue
        flush_list()
        youtube_ids = youtube_ids_in(line)
        cleaned = re.sub(
            r'<a href="[^"]*(?:youtu\.be|youtube\.com)[^"]*"[^>]*>.*?</a>',
            "",
            line,
            flags=re.S,
        )
        cleaned = YOUTUBE_ID_RE.sub("", cleaned)
        cleaned = re.sub(r"(?:<br>\s*)+$", "", cleaned).strip()
        if strip_tags(cleaned):
            html_blocks.append(f"<p>{autolink_text(cleaned)}</p>")
        html_blocks.extend(youtube_embed(video_id, title) for video_id in youtube_ids)
    flush_list()
    return "\n".join(html_blocks)


def telegram_html_to_article(raw_html: str, title: str = "") -> str:
    if not raw_html:
        return ""
    parser = TelegramMarkupParser()
    parser.feed(raw_html)
    markup = parser.html()
    chunks = re.split(r"(<blockquote>.*?</blockquote>)", markup, flags=re.S)
    html_blocks: list[str] = []
    title_norm = re.sub(r"\s+", " ", title).strip().lower()
    first_text = True
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.startswith("<blockquote>"):
            inner = re.sub(r"^<blockquote>|</blockquote>$", "", chunk).strip()
            inner = re.sub(r"(?:<br>\s*)+", "<br>", inner).strip()
            if strip_tags(inner):
                html_blocks.append(f"<blockquote>{autolink_text(inner)}</blockquote>")
            first_text = False
            continue
        lines = [line.strip() for line in balance_inline_lines(chunk) if strip_tags(line)]
        if first_text and lines and title_norm:
            first_plain = re.sub(r"\s+", " ", strip_tags(lines[0])).strip()
            first_cmp = re.sub(r"^[^\wА-Яа-яЁёA-Za-z¿¡]+", "", first_plain).strip().lower()
            if first_cmp == title_norm or title_norm.startswith(first_cmp[:48]) or first_cmp.startswith(title_norm[:48]):
                lines = lines[1:]
            first_text = False
        rendered = render_lines(lines, title)
        if rendered:
            html_blocks.append(rendered)
    return "\n".join(html_blocks)


def text_to_html(text: str, title: str = "") -> str:
    escaped = html.escape(text).replace("\n", "<br>")
    return telegram_html_to_article(escaped, title)


def article_body_html(article: dict, title: str) -> str:
    embed_html = fetch_embed(article["id"])
    raw_html = extract_message_html(embed_html or "")
    if raw_html:
        return telegram_html_to_article(raw_html, title)
    return text_to_html(article.get("text") or "", title)


def collect_article_videos(article: dict) -> list[dict]:
    videos = []
    seen = set()
    for post_id in article.get("ids") or [article["id"]]:
        embed_html = fetch_embed(post_id) or ""
        for video in extract_videos(embed_html):
            key = (video.get("href") or "").split("?")[0]
            if not key or key in seen:
                continue
            seen.add(key)
            videos.append(video)
    return videos


def render_article_videos(article: dict, videos: list[dict]) -> str:
    blocks = []
    for index, video in enumerate(videos, start=1):
        poster = ""
        thumb_name = f"{article['id']}-video-{index}.webp"
        thumb_path = MEDIA_DIR / thumb_name
        if video.get("thumb") and download_image(video["thumb"], thumb_path):
            poster = f' poster="media/{thumb_name}"'
        dest = MEDIA_DIR / f"{article['id']}-video-{index}.mp4"
        downloaded = False
        if video.get("url"):
            downloaded = download_video(video["url"], dest)
            if not downloaded:
                fresh = fetch_embed(article["id"], use_cache=False) or ""
                for fresh_video in extract_videos(fresh):
                    if (fresh_video.get("href") or "").split("?")[0] == (video.get("href") or "").split("?")[0] and fresh_video.get("url"):
                        downloaded = download_video(fresh_video["url"], dest)
                        break
        if downloaded:
            blocks.append(
                f'<figure class="blog-video blog-video--file">'
                f'<video controls playsinline preload="metadata"{poster} src="media/{dest.name}">'
                f"Ваш браузер не показывает это видео."
                f"</video></figure>"
            )
            continue
        href = html.escape(video.get("href") or article["url"], quote=True)
        img = (
            f'<img src="media/{thumb_name}" alt="Видео из публикации" width="1200" height="800" loading="lazy">'
            if poster
            else ""
        )
        blocks.append(
            f'<figure class="blog-video blog-video--link">'
            f'<a href="{href}" target="_blank" rel="noopener noreferrer">{img}'
            f"<span>Смотреть видео в Telegram</span></a></figure>"
        )
    return "\n".join(blocks)



def main() -> None:
    parser = argparse.ArgumentParser(description="Parse a public Telegram channel")
    parser.add_argument("command", choices=["fetch"])
    parser.add_argument("--channel", default="rutinanomad", help="Channel username without @")
    parser.add_argument("--start", type=int, default=START_ID)
    parser.add_argument("--end", type=int, default=None)
    args = parser.parse_args()
    configure(args.channel)
    if args.command == "fetch":
        cmd_fetch(args.start, args.end)


if __name__ == "__main__":
    main()

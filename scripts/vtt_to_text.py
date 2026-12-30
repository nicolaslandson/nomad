#!/usr/bin/env python3
"""Convert a YouTube VTT caption file into plain transcript text."""

from __future__ import annotations

import re
import sys
from pathlib import Path

TAG_RE = re.compile(r"<[^>]+>")
TIME_RE = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->")


def vtt_to_text(raw: str) -> str:
    lines: list[str] = []
    seen: set[str] = set()
    for line in raw.splitlines():
        line = line.strip()
        if not line or line == "WEBVTT" or line.startswith(("Kind:", "Language:", "NOTE")):
            continue
        if TIME_RE.match(line) or line.isdigit():
            continue
        text = TAG_RE.sub("", line).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        lines.append(text)
    text = " ".join(lines)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def main() -> None:
    src = Path(sys.argv[1])
    dest = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".txt")
    dest.write_text(vtt_to_text(src.read_text(encoding="utf-8")) + "\n", encoding="utf-8")
    print(dest)


if __name__ == "__main__":
    main()

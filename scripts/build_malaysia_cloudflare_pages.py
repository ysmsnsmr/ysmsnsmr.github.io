#!/usr/bin/env python3
"""Build a public Cloudflare Pages mirror of Malaysia News."""

import argparse
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "news" / "malaysia"
OUTPUT = ROOT / "cloudflare-malaysia-news-dist"
ANALYTICS = ROOT / "scripts" / "malaysia-news-consent.js"
DAILY_FILE = re.compile(r"\d{4}-\d{2}-\d{2}\.(?:html|md)\Z")
ICON_FILES = (
    "site.webmanifest", "icon-v1.svg", "favicon-32-v1.png",
    "apple-touch-icon-152-v1.png", "apple-touch-icon-167-v1.png", "apple-touch-icon-180-v1.png",
    "icon-192-v1.png", "icon-512-v1.png",
)
REQUIRED_FILES = (
    "index.html", "archive.html", "location-map.js", "daily-page.js",
    "edition-reader.css", "edition-reader.js", *ICON_FILES,
)


def build(source: Path, output: Path) -> int:
    if source.is_symlink() or not source.is_dir():
        raise ValueError("News directory is missing or a symbolic link")
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise ValueError("Output directory must be empty")
    names = list(REQUIRED_FILES)
    names.extend(sorted(path.name for path in source.iterdir() if DAILY_FILE.fullmatch(path.name)))
    if not any(name.endswith(".html") and DAILY_FILE.fullmatch(name) for name in names):
        raise ValueError("No daily news pages found")
    for name in names:
        path = source / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Public file missing or symbolic link: {name}")
    if ANALYTICS.is_symlink() or not ANALYTICS.is_file():
        raise ValueError("Missing news consent script")
    target = output / "news" / "malaysia"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ANALYTICS, target / ANALYTICS.name)
    loader = f'<script defer src="./{ANALYTICS.name}"></script>'
    for name in names:
        if name.endswith(".html") and name != "archive.html":
            page = (source / name).read_text(encoding="utf-8")
            # Register article categories before the reader moves their DOM nodes.
            page = page.replace("</head>", loader + "</head>", 1)
            (target / name).write_text(page, encoding="utf-8")
        else:
            shutil.copyfile(source / name, target / name)
    home = (target / "index.html").read_text(encoding="utf-8")
    home = home.replace('href="./', 'href="/news/malaysia/').replace('src="./', 'src="/news/malaysia/')
    (output / "index.html").write_text(home, encoding="utf-8")
    print(f"Built {len(names) + 1} Malaysia News public files in {output}")
    return len(names) + 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        build(SOURCE, args.output)
    except ValueError as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()

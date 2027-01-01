"""Isolated follow-up for the one official item uncovered by hiding SDK releases."""

import json
import os
from pathlib import Path

import meta_ads_headline_translations as tr


def main():
    if (os.getenv("GITHUB_REF"), os.getenv("GITHUB_EVENT_NAME"), os.getenv("GITHUB_RUN_ATTEMPT")) != (
        "refs/heads/codex/feed-200-backfill-20270101", "workflow_dispatch", "1",
    ):
        raise SystemExit("Only an explicit first-attempt dispatch on the isolated branch is allowed")
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise SystemExit("No translation key configured")
    fingerprint = "d2dc0dc1c4efc057c1c0"
    source = "meta-business-news-discovered"
    state = json.loads(Path("data/meta_ads_personal_feed_state.json").read_text(encoding="utf-8"))
    titles = [r["title"] for r in state["sources"][source]["items"].values()
              if r["fingerprint"].startswith(fingerprint) and r["publicationStatus"] == "included"]
    if len(titles) != 1:
        raise SystemExit("Expected exactly one approved headline")
    title = titles[0]
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    locales = {}
    for locale in tr.LOCALES:
        try:
            value = tr.translate_headline(api_key=key, title=title, locale=locale, timeout=30, max_attempts=1)
        except tr.presentation.PresentationError as error:
            raise SystemExit(f"Translation failed: {error.code}") from None
        locales[locale] = {"status": "machine", "value": value, "inputHash": tr.input_hash(locale, title),
                           "generatedAt": stamp, "error": None}
    tr.save_state(Path(os.environ["RUNNER_TEMP"]) / "headline-translations.json",
                  {"schemaVersion": "meta-ads-headline-translations/v1", "items": {f"{source}-{fingerprint}": locales}})
    print("Translated one approved title into three languages")


if __name__ == "__main__":
    main()

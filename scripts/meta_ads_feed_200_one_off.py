"""One-time repair on the isolated feed-200 branch; never publish from Actions."""

import json
import os
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import meta_ads_headline_translations as translations


def main():
    if (os.getenv("GITHUB_REF"), os.getenv("GITHUB_EVENT_NAME"), os.getenv("GITHUB_RUN_ATTEMPT")) != (
        "refs/heads/codex/feed-200-backfill-20270101", "workflow_dispatch", "1",
    ):
        raise SystemExit("Not the authorized one-off branch and attempt")
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise SystemExit("No translation key is configured")
    directory = Path("meta-ads-updates")
    feed = json.loads((directory / "personal-feed.json").read_text(encoding="utf-8"))
    previous = json.loads((directory / "headline-translations.json").read_text(encoding="utf-8"))
    translations.validate_state(previous)
    translations._validate(feed, translations.FEED_SCHEMA)
    if len(feed["items"]) != 200 or len(previous["items"]) != 100:
        raise SystemExit("Unexpected feed/cache size")
    if {x["id"] for x in feed["items"][:100]} != set(previous["items"]):
        raise SystemExit("Baseline cache no longer matches the first 100 articles")
    if set(previous["items"]) & {x["id"] for x in feed["items"][100:]}:
        raise SystemExit("Unexpected overlap")
    stop = threading.Event()
    errors = Counter()

    def generate(title, locale):
        if stop.is_set():
            raise translations.presentation.PresentationError("rate_limited_429")
        try:
            return translations.translate_headline(api_key=key, title=title, locale=locale, timeout=30, max_attempts=1)
        except translations.presentation.PresentationError as error:
            if error.code in {"auth_401", "permission_403", "rate_limited_429"}:
                stop.set()
            raise

    def process(item):
        return translations.build_state({**feed, "items": [item]}, None, generate=generate)["items"]

    replacement = feed["items"][199:]
    if [item["id"] for item in replacement] != ["jon-loomer-meta-ads-4bda6e29ffa378f20da5"]:
        raise SystemExit("Unexpected replacement candidate")
    complete = 0
    with ThreadPoolExecutor(max_workers=1) as pool:
        for result in pool.map(process, replacement):
            previous["items"].update(result)
            for record in next(iter(result.values())).values():
                if record["status"] == "machine":
                    complete += 1
                else:
                    errors[record["error"]] += 1
    translations.save_state(Path(os.environ["RUNNER_TEMP"]) / "headline-translations.json", previous)
    print(f"TRANSLATION_RESULT: {complete}/3 complete; errors={dict(errors)}", flush=True)
    return 0 if complete == 3 else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Build the public official archive from validated, retained feed records."""

import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

from meta_ads_personal_feed import (
    DEFAULT_MANUAL_EXCLUSIONS, DEFAULT_STATE, DEFAULT_OUTPUT, PUBLICATION_INCLUDED,
    _all_sources, _canonical_url, load_config, load_manual_exclusions,
    official_archive_date, validate_state, write_json,
)

OUTPUT = DEFAULT_OUTPUT.with_name("official-archive.json")


def build_archive(state, config, manual_exclusions, as_of):
    dated, help_material, seen = [], [], set()
    for source in _all_sources(config):
        if source["classification"] != "official" or not source.get("publishEnabled", True):
            continue
        for record in state["sources"].get(source["id"], {"items": {}})["items"].values():
            if record.get("publicationStatus") != PUBLICATION_INCLUDED:
                continue
            url = record["url"]
            parsed = urlsplit(url)
            key = _canonical_url(url)
            if parsed.scheme != "https" or parsed.username is not None or key in manual_exclusions or key in seen:
                continue
            verified = official_archive_date(record, as_of)
            undated_help = (source["id"] == "meta-business-help-discovered"
                            and record["publishedDate"] is None and record["updatedDate"] is None)
            if not (verified or undated_help):
                continue
            locales = (record.get("presentation") or {}).get("locales", {})
            item = {
                "url": url, "source": source["name"],
                **{locale: (locales.get(locale) or {}).get("shortHeadline") or record["title"]
                   for locale in ("en", "ja")},
            }
            if verified:
                value, kind = verified
                dated.append({**item, "date": value.isoformat(), "kind": kind})
            else:
                help_material.append(item)
            seen.add(key)
    dated.sort(key=lambda item: (item["date"], item["url"]), reverse=True)
    help_material.sort(key=lambda item: (item["en"].casefold(), item["url"]))
    return {"dated": dated, "undatedHelp": help_material}


def main():
    config = load_config()
    state = validate_state(json.loads(DEFAULT_STATE.read_text(encoding="utf-8")), config)
    exclusions = load_manual_exclusions(DEFAULT_MANUAL_EXCLUSIONS, config)
    archive = build_archive(state, config, exclusions, datetime.now(timezone.utc).date())
    write_json(OUTPUT, archive)
    print(f"Official archive: {len(archive['dated'])} dated / {len(archive['undatedHelp'])} undated help")


if __name__ == "__main__":
    main()

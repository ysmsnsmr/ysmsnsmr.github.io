"""One branch, one dispatch; write only a diagnostic artifact."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

from meta_ads_engineering_queue import run_engineering_queue
from meta_ads_engineering_relevance import SOURCE_ID, classify_engineering_relevance
from meta_ads_personal_feed import (
    DEFAULT_MANUAL_EXCLUSIONS, DEFAULT_STATE, _engineering_ref,
    _jev_publication_from_environment, _now, load_config, load_manual_exclusions, validate_state,
)
from meta_ads_tracker_collect import _request
from meta_ads_tracker_contract import ContractError

if (os.environ.get("GITHUB_REF"), os.environ.get("GITHUB_EVENT_NAME"), os.environ.get("GITHUB_RUN_ATTEMPT")) != (
    "refs/heads/codex/engineering-manual-20270101", "workflow_dispatch", "1"
):
    raise SystemExit("Not the one-time manual Engineering branch")

config = load_config()
state = validate_state(json.loads(DEFAULT_STATE.read_text()), config)
source = next(source for source in config["discoveredSources"] if source["id"] == SOURCE_ID)
known = state.get("engineeringDiscovery", {"entries": {}, "citations": {}})
excluded = {url for value in load_manual_exclusions(DEFAULT_MANUAL_EXCLUSIONS, config) if (url := _engineering_ref(value))}
os.environ["META_ADS_JEV_ROUTING_ENABLED"] = "true"
diagnostics = {}
classify = _jev_publication_from_environment(12, diagnostics)

def fetch(url, xml, timeout):
    expected = ["text/xml", "application/xml"] if xml else ["text/html"]
    body, mime = _request({**source, "fetchUrl": url, "expectedContentTypes": expected}, timeout)
    if mime not in expected:
        raise ContractError("Unexpected response type")
    return body

now = datetime.now(timezone.utc)
start = monotonic()
entries, news, _, counters = run_engineering_queue(
    known["entries"], known["citations"], fetch, lambda article: classify_engineering_relevance(article, classify),
    as_of=now.date(), generated_at=_now(now), excluded=excluded,
)
report = {
    "engineering": counters,
    "elapsed_ms": round((monotonic() - start) * 1000),
    "news": [{"url": a.url, "date": str(a.published_date), "decision": r.reason} for a, r in news],
    "jev_classified": sum(row["outcome"] == "classified" for row in diagnostics["results"]),
    "jev_errors": sum(row["outcome"] == "error" for row in diagnostics["results"]),
    "references": len({url for rows in known["citations"].values() for urls in rows.values() for url in urls
                       if entries.get(url, {}).get("state") == "candidate"}),
}
with (Path(os.environ["RUNNER_TEMP"]) / "meta-ads-jev-production-shadow.json").open("x", encoding="utf-8") as artifact:
    json.dump(report, artifact, ensure_ascii=False, indent=2)
print("ENGINEERING_MANUAL_RESULT " + json.dumps(report))

"""Branch-only Engineering fixture for the existing manual Jev shadow workflow."""
import argparse
import json
import os
import subprocess
from datetime import date
from pathlib import Path
from time import perf_counter

from meta_ads_engineering_article import validate_engineering_article
from meta_ads_engineering_relevance import classify_engineering_relevance
from meta_ads_engineering_routing import route_engineering_citations
from experiment_meta_ads_jev_ads_relevance_shadow import build_request, extract_answer
from jev_shadow_transport import JevRequestError, post_jev_request

BASE = "https://engineering.fb.com/"
CASES = [
    ("旧Andromeda", "2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/", "reference-only"),
    ("GEM", "2025/11/10/ml-applications/metas-generative-ads-model-gem-the-central-brain-accelerating-ads-recommendation-ai-innovation/", "reference-only"),
    ("次世代Andromeda", "2026/10/28/ml-applications/meta-andromeda-next-gen-ads-retrieval-gpu-co-design/", "news-and-reference"),
    ("MLow", "2024/06/13/web/mlow-metas-low-bitrate-audio-codec/", "excluded"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--feed")  # Workflow compatibility; never read.
    parser.add_argument("--limit", type=int)
    parser.add_argument("--artifact-directory", type=Path)
    parser.add_argument("--output-name")
    args = parser.parse_args()
    key = os.environ.pop("TYPESAFE_API_KEY", "").strip()
    if args.live and (
        os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REF") != "refs/heads/codex/jev-engineering-once-20270101"
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
        or args.limit != 4
        or args.artifact_directory != Path(os.environ.get("RUNNER_TEMP", ""))
        or args.output_name != "meta-ads-jev-production-shadow.json"
        or not key
    ):
        parser.error("Live mode needs the isolated manual branch, limit=4, and its configured secret")
    as_of = date(2026, 12, 31)
    start = perf_counter()
    articles = []
    for label, slug, expected in CASES:
        url = BASE + slug
        body = subprocess.check_output(["curl", "--proto", "=https", "-fsS", "--max-time", "10", "--max-filesize", "1048576", "-w", "\\n%{http_code}", url], text=True)
        html, code = body.rsplit("\n", 1)
        if code != "200":
            raise SystemExit(f"{label}: unexpected HTTP status; no Jev requests sent")
        articles.append((label, expected, validate_engineering_article(url, url, html, as_of=as_of)))
    preparation_ms = round((perf_counter() - start) * 1000)
    if not args.live:
        print(json.dumps({"mode": "preflight", "as_of": str(as_of), "validated": len(articles), "live_jev_requests": 0, "preparation_ms": preparation_ms}))
        return 0

    rows = []
    call_count = 0
    failed = False
    for label, expected, article in articles:
        call_count += 1
        t = perf_counter()
        try:
            # Measure all four, including MLow as a negative control. The
            # normal routing prefilter still excludes MLow without a call.
            payload = build_request({"title": article.title, "sourceContext": article.description})
            answer, _ = extract_answer(post_jev_request(payload, key, 12))
            choice = answer["choice"]
            raw_jev = ("drop" if choice == "unrelated" else "included", ["jev:" + choice])
        except JevRequestError as exc:
            code = "_".join(exc.code.split("_")[:3]) if exc.code.startswith("http_status_") else exc.code
            rows.append({"article": label, "error_code": code, "elapsed_ms": round((perf_counter() - t) * 1000)})
            failed = True
            break
        model_ms = round((perf_counter() - t) * 1000)
        routing = route_engineering_citations(
            [article.url], {article.url: article},
            lambda item: classify_engineering_relevance(item, lambda *_: raw_jev), as_of=as_of,
        )
        choice_class = "ads-related" if choice in {"direct_impact", "strategic_signal"} else choice
        outcome = "news-and-reference" if routing.news_candidates else "reference-only" if routing.official_references else "excluded"
        policy = classify_engineering_relevance(article, lambda *_: raw_jev)
        if policy.decision == "hold":
            outcome = "hold"
        rows.append({"article": label, "publication_date": str(article.published_date), "jev_choice": choice,
                     "expected_jev_class": "unrelated" if expected == "excluded" else "ads-related",
                     "jev_matches_expected": choice_class == ("unrelated" if expected == "excluded" else "ads-related"),
                     "policy_reason": policy.reason, "expected_route": expected, "route": outcome,
                     "route_matches_expected": expected == outcome, "elapsed_ms": model_ms})
    report = {"mode":"live", "as_of":str(as_of), "preparation_ms":preparation_ms,
              "total_ms":round((perf_counter()-start)*1000), "live_jev_attempts":call_count, "results":rows}
    with (args.artifact_directory / args.output_name).open("x", encoding="utf-8") as artifact:
        json.dump(report, artifact, ensure_ascii=False, indent=2)
    print("ENGINEERING_JEV_RESULT " + json.dumps(report, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

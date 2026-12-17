"""Build a non-publishing topic view alongside unchanged source articles."""

import re


CALENDAR_TEXT = re.compile(
    r"\d\s*[年月日]|\d{4}[-/]\d|\d{1,2}/\d{1,2}|"
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\b",
    re.IGNORECASE,
)


def build_preview(articles, topics, verified_dates=None, *, allow_unverified_model_dates=False):
    by_id = {article["id"]: article["url"] for article in articles}
    if len(by_id) != len(articles):
        raise ValueError("Duplicate source IDs")
    covered = set()
    view = []
    for index, topic in enumerate(topics, 1):
        ids = topic["sources"]
        if not ids or set(ids) - by_id.keys() or len(ids) != len(set(ids)):
            raise ValueError("Invalid topic source IDs")
        if not allow_unverified_model_dates and CALENDAR_TEXT.search(topic["claim"]):
            raise ValueError("Calendar expression in unverified model claim")
        covered.update(ids)
        item = {"claim": topic["claim"], "urls": [by_id[i] for i in ids]}
        if verified_dates and index in verified_dates:
            item["verified_dates"] = verified_dates[index]
        view.append(item)
    if covered != by_id.keys():
        raise ValueError("At least one source article is unrepresented")
    return {"topics": view, "original_urls": list(by_id.values())}

# News Display Groups

This is a presentation layer, not a selector, deduplicator, safety validator or
live warning feed. All selected articles, summaries, sources and article anchors
remain available. Publication budgets and Jev routing do not change.

## Related Articles

The display process makes one additional Luna request to suggest groups of
articles about the same specific event. Each group is rendered as a disclosure
containing the unchanged articles, article IDs and source links. Related groups
take precedence over disaster and political groups to avoid duplicate articles.
Invalid, missing, stale or failed grouping metadata leaves articles in the
existing layout. Model output is untrusted; structural validation cannot prove
semantic correctness. Check upcoming artifacts for inappropriate grouping.
Coverage observation no longer suppresses or reprioritizes selected candidates;
the existing 50-item editorial budget still applies and may exclude articles.

## Political And Administrative Statements

The same classification request can also return `political_statement` (policy
version 2 onwards). The existing script, sidecar and artifact filenames are retained for
compatibility; there is no second model call or higher token/time limit.

Group articles whose main news is a politician/public official's opinion,
support, criticism, exhortation, general pledge or unformed intention. Concrete
decisions, service changes, funded projects, benefits, fees and practical proposals
with concrete amounts, terms or dates stay in regular news. Factual administrative,
enforcement/court explanations and private-company/expert opinions are not grouped
just because someone speaks. Disaster impacts retain their disaster kind.

The section `政治・行政の発言` follows regular news. It shows up to three headlines
in existing editorial order, never speaker-rank order; the rest are collapsed.
An empty group is omitted. The shared disclosure renderer and deep-link behavior
keep the full article, source, map links and original anchors accessible.
Old version-1 sidecars remain valid without any new label and need no migration.

## Disaster And Fire Impacts

- Group actual natural-disaster damage, specific warnings and concrete effects
  such as road closures, transport disruption, school closures and evacuation.
- Policy version 3 also covers natural or human-caused fires with explicitly
  stated public effects: evacuation, road closures, power/public-service
  interruption (`disruption`), or harmful smoke affecting residents (`damage`).
  Isolated fires reporting only casualties or property damage remain regular
  news if already selected; do not infer wider effects from severity or location.
  The visible section and navigation are named `災害・火災関連`.
- Leave policy, budgets, long-term mitigation, preparedness, equipment checks,
  historical statistics and drills in their existing categories.
- Show up to three headlines. Prefer explicitly affected Klang Valley places,
  then concrete disruption, warnings and damage. Other reports are collapsed.
  Selangor alone, datelines and officials' offices do not establish local impact.
- Each headline opens its unchanged article. Map and direct article links open
  all enclosing disclosures automatically, including on initial page load.

One optional Luna request classifies the already-published text per run using the
existing model profile and transport. No additional summary regeneration occurs.
The `YYYY-MM-DD.display.json` sidecar is bound to the Markdown SHA-256 and each
article's headline, summary and URL. Missing, invalid, failed or stale metadata
retains regular rendering; historical pages without metadata remain unchanged.
Deleting a sidecar and rebuilding restores the regular layout for that date.
The initial November 16 sidecar is explicitly marked `human_review`; subsequent
workflow labels are marked `model`. Human labels are not reported as API results.

Scheduled and explicit recovery runs classify the guarded publication output. Ordinary manual runs classify the
Luna candidate and produce `disaster_display.json` and
`disaster_display_preview.html` in the artifact; they never commit or publish.

## Recover A Missing Daily Issue

In Actions, open Malaysia RSS Summary, choose Run workflow on `main`, and enter
today's Malaysia date (`YYYY-MM-DD`) in `recovery_publish_date`. Leave review
and APIMS preview inputs unset. The run uses the scheduled production settings
and validation, including the existing RSS fallback. Leaving the date blank
keeps manual runs artifact-only.

Both production routes check the current main branch before generation and
before publishing. An existing daily Markdown or HTML file blocks publication.
A run that crosses midnight also refuses to publish, and a concurrent change to
main rejects the non-force push. If that happens, check the live issue and
rerun from main only if today's issue is still missing. Recovery does not backfill
past dates or change the schedule.
Diagnostics retain labels, token usage and bounded transport status, not prompts,
response bodies, provider error messages or keys. The existing article date and
warning-expiry protections remain authoritative.

`Malaysia disaster display review` is a manual-only, read-permission workflow for
replaying just the classification. Its optional `source_run_id` reuses a previous
RSS artifact; otherwise it reads the latest saved Markdown. It generates only a
review artifact and never regenerates summaries or publishes. Local validation
failures have a separate `validation_reason`, even when the API request succeeded.
The main RSS workflow can invoke this same review via `disaster_display_review_run`;
when provided, the normal collection, summary and publication job is skipped.
If a region excerpt cannot be matched to the article text, that article loses
geographic priority and its region label; other valid labels remain usable. The
warning records only the article ID and failure code, not the unsupported excerpt.

Inspect model grouping and geographic prioritization in real artifacts. These
semantic choices are not guaranteed by the structural validator. If ambiguous,
the prompt asks for regular display or no Klang Valley preference. Classification
does not assert that a published warning remains currently valid.

The shared synthetic fixture `scripts/fixtures/malaysia_public_impact_fires.json`
records expected selection/display outcomes, not observed model judgments. Tests
check prompt contracts, routing, one display call, locality priority and intact
article links. Confirm semantic behavior in subsequent production artifacts.

# Idea Gate Ledger

Append-only decisions produced by the `idea-gate` skill. A later evaluation
must use `supersedes` instead of editing an earlier entry.

<!-- idea-gate:20260903t103138-malaysia-news-headline-roles -->
## 短見出し・通常見出し・補足の3層分離

- Record ID: `20260903t103138-malaysia-news-headline-roles`
- Evaluated: 2026-09-03T10:31:38+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.0.0
- Decision: **GO**
- Score: 80/100
- Confidence: high - 実画面、複数日のartifact、validator診断、現行コードが一致して問題を示している

### Problem Card

- Who: Malaysia Newsを日常的に確認する個人読者
- When: 一覧から記事を選ぶときと日別詳細ページを読むとき
- Problem: 15文字以内の見出しで主体・対象・方向が欠落し、本文と意味が食い違う
- Current behavior: 短見出しと概要を見比べ、曖昧な場合は出典を確認している

### Evidence

- Tier: 3
- 2026-08-26の画面で短見出しと記事内容のずれを確認
- 複数のscheduled artifactで見出し契約失敗とfallbackを観測
- 直近artifactでリンギット下落記事が米ドル安と読める見出しになった
- origin/mainでは同じheadline_jaを一覧と詳細ページで使用している

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 16/20 |
| `current_workaround_gap` | 15/20 |
| `evidence_strength` | 18/20 |
| `behavior_outcome_impact` | 13/15 |
| `strategic_fit_reuse` | 8/10 |
| `ui_operational_lightness` | 10/15 |
| **Total** | **80/100** |

### Alternatives

- **SHRINK - 詳細用見出しだけを追加:** EXPERIMENT_ONLY (74/100). 一覧の15文字見出しを維持し、日別詳細ページ用の見出しだけを追加する
- **INTEGRATE - 2見出しと既存概要を統合:** GO (83/100). 通常見出しと短見出しを生成し、既存entry_jaを補足表示として再利用する
- **NO_FEATURE - 単一見出しの上限だけを緩和:** EXPERIMENT_ONLY (67/100). JSON構造は変えず、文字数上限とpromptだけを調整する

### Next Step

- Allowed action: INTEGRATE案を既存のEditorial Entry経路とsingle renderer内で実装する
- Revisit when: v3導入後にJSON契約失敗率が増加する; 通常見出しと短見出しの意味不一致が再発する; トップの概要表示が一覧性を悪化させる
- Override: not applied

<!-- idea-gate:20260904t194217-malaysia-hide-fallback -->
## fallback記事をサイトから完全に非表示にする

- Record ID: `20260904t194217-malaysia-hide-fallback`
- Evaluated: 2026-09-04T19:42:17+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 71/100
- Confidence: medium - fallback表示の問題は反復観測されているが、完全非表示後のニュース欠落の影響は未検証

### Problem Card

- Who: Malaysia Newsを日常的に読む個人読者
- When: 日別ページや一覧から読む記事を選ぶとき
- Problem: 汎用fallbackカードが記事内容の判断に役立たず一覧を薄める
- Current behavior: 原題の手掛かりなしにリンクを開くか記事を読み飛ばす

### Evidence

- Tier: 2
- 2026-09-04 artifactで10件中1件がhard safety fallback
- 当該Bursa記事は通信成功かつJSON契約validで、数値安全検査によりfallback
- 過去のartifactでも「記事詳細は出典へ」の表示を複数回観察
- 利用者本人が出典確認だけの表示では次の行動に進みにくいと報告

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 13/20 |
| `current_workaround_gap` | 14/20 |
| `evidence_strength` | 15/20 |
| `behavior_outcome_impact` | 8/15 |
| `strategic_fit_reuse` | 8/10 |
| `ui_operational_lightness` | 13/15 |
| **Total** | **71/100** |

### Alternatives

- **SHRINK - 主要一覧だけから除外:** EXPERIMENT_ONLY (72/100). fallbackをトップと最近一覧から除外し、日別ページには残す
- **INTEGRATE - 原文のみ一覧へ降格:** GO (80/100). fallbackを通常カードから外し、日別ページ末尾に原題・出典・URLだけ表示する
- **NO_FEATURE - 観察を継続:** EXPERIMENT_ONLY (61/100). 現行表示を維持しfallbackの頻度と内容を記録する

### Next Step

- Allowed action: 原文のみ一覧へ降格するINTEGRATE案を既存のsingle renderer内で実装する
- Revisit when: 14回程度のscheduled runでfallback内容を観察できた; fallback記事に重要ニュースが含まれないことを確認できた; 原文のみ一覧自体が継続的なノイズになる
- Override: not applied

<!-- idea-gate:20260905-meta-ads-jon-loomer-relevance -->
## Jon Loomerの関連性判定を強化

- Record ID: `20260905-meta-ads-jon-loomer-relevance`
- Evaluated: 2026-09-05T10:25:00+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **GO**
- Score: 80/100
- Confidence: medium - カテゴリのみの契約と複数回のartifact観察は確認できているが、誤採用率と除外語の最適値はまだ測定されていない

### Problem Card

- Who: Meta Ads Personal Feedを読む個人運用者と保守する個人運用者
- When: Jon Loomer RSSのMeta Advertisingカテゴリ記事をdaily収集するとき
- Problem: カテゴリ一致だけではMeta Adsの実務更新と周辺記事を十分に区別できず、非公式ソースの件数と重要度が実際の価値以上に見える可能性がある
- Current behavior: Meta Advertisingカテゴリを機械的に採用し、公開後に利用者がタイトルと本文を個別判断する。必要なら別ソースや公式リンクを手動で確認する

### Evidence

- Tier: 2
- 現在のconfig/meta_ads_personal_feed_sources.jsonはJon Loomerにrss_category=Meta Advertisingだけを指定している
- artifact観察と利用者の報告で、更新が少ない週にJon Loomerの件数が相対的に多くなり、フィードがJon Loomerまとめサイトに偏る懸念が確認された
- 現行の関連性判定コードはカテゴリ以外のタイトル語、Meta Ads対象語、除外語の契約をJon Loomer向けには持っていない

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 15/20 |
| `current_workaround_gap` | 15/20 |
| `evidence_strength` | 15/20 |
| `behavior_outcome_impact` | 12/15 |
| `strategic_fit_reuse` | 9/10 |
| `ui_operational_lightness` | 14/15 |
| **Total** | **80/100** |

### Alternatives

- **SHRINK - Jon Loomerのタイトル語と除外語だけを追加する:** EXPERIMENT_ONLY (78/100). 既存RSSと既存判定器を維持し、Meta Ads対象語と明らかな周辺語のfixture契約だけを追加する
- **INTEGRATE - 既存のsource relevance契約にJon Loomer専用の二群判定を統合する:** GO (81/100). RSSカテゴリ一致に加えて、タイトル・説明のMeta Ads語、対象プラットフォーム語、公式リンク発見を既存のsource-local relevanceRevisionで管理する
- **NO_FEATURE - カテゴリ判定を維持し、利用者が個別に判断する:** STOP (52/100). 取得経路と契約は変更せず、非公式ラベルと注意書きだけで誤採用リスクを利用者に委ねる

### Next Step

- Allowed action: 既存source-local契約に限定し、Jon Loomerのタイトル・説明・カテゴリを使う関連性fixture、除外fixture、relevanceRevision更新、source-local reseedを追加する実装
- Revisit when: 新契約でMeta Adsと無関係な記事が除外され、関連する記事が残ることをfixtureとartifactで確認する; Jon Loomerの件数がゼロ固定にならず、公式発見リンクの候補も失われないことを確認する; 変更後7日間のsource pipelineでmatched、relevance_excluded、retainedの推移を確認する
- Override: not applied

<!-- idea-gate:20260905t183947-malaysia-recent-compact-day-rows -->
## 直近7日を3見出し付きのコンパクトな日次行へ再設計する

- Record ID: `20260905t183947-malaysia-recent-compact-day-rows`
- Evaluated: 2026-09-05T18:39:47+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.0.0
- Decision: **GO**
- Score: 80/100
- Confidence: medium - 複数日の本番データと実利用の観察がある一方、コンパクト行でのクリック行動はまだ未検証

### Problem Card

- Who: Malaysia Newsを日常的に確認する個人読者
- When: トップページで直近の日付と記事を短時間で見比べるとき
- Problem: 長くなった短見出しを最大5件ずつ3列カードへ詰めるため、横幅が狭く情報密度も高い
- Current behavior: 各日カードの見出しを縦に読み、関心のある日を日別ページで開く

### Evidence

- Tier: 3
- 最新生成ページでは直近6日中5日が最大5見出しまで埋まっている
- PCでは3日カードが横並びになり、最大15見出しが同じ行に入る
- Editorial Entry v3で短見出しを18〜22文字目安、最大26文字へ拡張した
- 利用者本人がv3反映後の実画面で密度上昇を観察した
- 既存の月別アーカイブには1日1行で日付を比較する表示パターンがある

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 14/20 |
| `current_workaround_gap` | 12/20 |
| `evidence_strength` | 18/20 |
| `behavior_outcome_impact` | 13/15 |
| `strategic_fit_reuse` | 10/10 |
| `ui_operational_lightness` | 13/15 |
| **Total** | **80/100** |

### Alternatives

- **SHRINK - 現行カードを3見出しへ縮小:** EXPERIMENT_ONLY (78/100). 3列カードは維持し、各日の表示だけを最大3見出しへ減らす
- **INTEGRATE - アーカイブ型の日次行へ統合:** GO (82/100). 1日を1本の横長行にし、日付・カテゴリ件数・短見出し3件・日別リンクを同じ行へ収める
- **NO_FEATURE - 表示を変えず観察を続ける:** EXPERIMENT_ONLY (66/100). 5見出し・3列カードを維持し、v3反映後の閲覧をさらに観察する

### Next Step

- Allowed action: INTEGRATE案について、既存データだけを使うPC・モバイルの静的比較を作り、行高と読みやすさを確認する
- Revisit when: コンパクト行で6日分が現在より短い縦幅に収まる; 26文字の短見出し3件が主体・方向を読み取れる状態で折り返す; 日付から日別ページを開く操作が現行カードより分かりにくくならない
- Supersedes: `20260905t183134-malaysia-recent-summary-density`
- Override: not applied

<!-- idea-gate:20260916t105009-meta-ads-category-simplification -->
## Replace ACTION/WATCH reader-facing lanes with official news, unofficial media, and SDK releases; keep binary relevance exclusion internally.

- Record ID: `20260916t105009-meta-ads-category-simplification`
- Evaluated: 2026-09-16T10:50:09+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 63/100
- Confidence: medium - The owner has observed the live workflow across several days, but no reader study or measured abandonment has been recorded.

### Problem Card

- Who: The owner and colleagues reading the Meta Ads Personal Feed.
- When: When scanning newly collected feed items after several days of real operation.
- Problem: The ACTION/WATCH labels are subjective and make the feed harder to interpret, while their rule maintenance creates avoidable operational work.
- Current behavior: Readers must infer the meaning of the two lanes and source provenance separately; the owner maintains lane rules, golden cases, and reseed checks.

### Evidence

- Tier: 1
- 2026-09-16 owner observation after several days of operating the Personal Feed: ACTION/WATCH appears subjective to readers and adds ongoing classification work.
- 2026-09-15 production artifact: 50 public items are already separated by source provenance and lane, showing the current feed has both concepts.

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 11/20 |
| `current_workaround_gap` | 10/20 |
| `evidence_strength` | 10/20 |
| `behavior_outcome_impact` | 10/15 |
| `strategic_fit_reuse` | 9/10 |
| `ui_operational_lightness` | 13/15 |
| **Total** | **63/100** |

### Alternatives

- **SHRINK - Hide ACTION/WATCH, retain their current internal values:** EXPERIMENT_ONLY (60/100). Remove lane labels and grouping from the public UI while preserving the existing lane model and keeping DROP non-public.
- **INTEGRATE - Map existing provenance and SDK type into three existing-page sections:** EXPERIMENT_ONLY (65/100). Use official/unofficial source classification plus sdk_release type to render the three requested groups without adding a page or control.
- **NO_FEATURE - Keep ACTION/WATCH and only document their meaning:** STOP (30/100). Retain lane labels and rule maintenance, adding explanatory text for readers.

### Next Step

- Allowed action: Run a bounded evidence probe or obtain an explicit owner override before changing production UI or classification behavior.
- Revisit when: At least one documented reader observation or a measured comparison shows that the three groups improve scanning or reduce confusion.; The owner explicitly overrides the Experiment Only decision with a reason and constraints.
- Override: not applied

<!-- idea-gate:20260916t113900-meta-ads-category-simplification-override -->
## Replace ACTION/WATCH reader-facing lanes with official news, unofficial media, and SDK releases; keep binary relevance exclusion internally.

- Record ID: `20260916t113900-meta-ads-category-simplification-override`
- Evaluated: 2026-09-16T11:39:00+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 63/100
- Confidence: medium - The owner has observed the live workflow across several days, but no reader study or measured abandonment has been recorded.

### Problem Card

- Who: The owner and colleagues reading the Meta Ads Personal Feed.
- When: When scanning newly collected feed items after several days of real operation.
- Problem: The ACTION/WATCH labels are subjective and make the feed harder to interpret, while their rule maintenance creates avoidable operational work.
- Current behavior: Readers must infer the meaning of the two lanes and source provenance separately; the owner maintains lane rules, golden cases, and reseed checks.

### Evidence

- Tier: 1
- 2026-09-16 owner observation after several days of operating the Personal Feed: ACTION/WATCH appears subjective to readers and adds ongoing classification work.
- 2026-09-15 production artifact: 50 public items are already separated by source provenance and lane, showing the current feed has both concepts.

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 11/20 |
| `current_workaround_gap` | 10/20 |
| `evidence_strength` | 10/20 |
| `behavior_outcome_impact` | 10/15 |
| `strategic_fit_reuse` | 9/10 |
| `ui_operational_lightness` | 13/15 |
| **Total** | **63/100** |

### Alternatives

- **SHRINK - Hide ACTION/WATCH, retain their current internal values:** EXPERIMENT_ONLY (60/100). Remove lane labels and grouping from the public UI while preserving the existing lane model and keeping DROP non-public.
- **INTEGRATE - Map existing provenance and SDK type into three existing-page sections:** EXPERIMENT_ONLY (65/100). Use official/unofficial source classification plus sdk_release type to render the three requested groups without adding a page or control.
- **NO_FEATURE - Keep ACTION/WATCH and only document their meaning:** STOP (30/100). Retain lane labels and rule maintenance, adding explanatory text for readers.

### Next Step

- Allowed action: Implement the existing-page integration under the recorded override, then verify source filters, classification mapping, sorting, detail views, and accessibility.
- Revisit when: A reader reports that the three groups still obscure source provenance or scanning order.; A new source type cannot be represented by the separate classification and content-type fields.
- Supersedes: `20260916t105009-meta-ads-category-simplification`
- Override: applied by yas at 2026-09-16T11:39:00+08:00
- Override reason: 個人・同僚向けで、主観的分類と維持負担を今すぐ減らすことを優先する
- Override constraints: No new screen, external source, or recurring workflow.; Keep source provenance, existing source/classification/keyword filters, and detailed-page unofficial-information notice.; Keep binary relevance exclusion so DROP items remain non-public.

<!-- idea-gate:20260916t192716-meta-ads-sdk-update-log -->
## Meta Business SDK Releasesを通常ニュースカードから独立した更新ログへ移す

- Record ID: `20260916t192716-meta-ads-sdk-update-log`
- Evaluated: 2026-09-16T19:27:16+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **STOP**
- Score: 43/100
- Confidence: low - 個人運用者の具体的な観察はあるが、SDKカードが閲覧を妨げた回数、SDK利用者の需要、代替表示の行動変化は未測定

### Problem Card

- Who: Meta Ads Personal Feedを利用する個人運用者と職場の同僚
- When: TOPページで公式・非公式の広告運用ニュースを確認するとき
- Problem: SDK releaseが通常ニュースカードに混在し、広告運用ニュースを素早く読む画面でSDK更新を同じ重みで読む必要があるように見える
- Current behavior: SDK releaseも通常ニュースと同じカードとして表示し、利用者がカードを見てSDK情報かどうかを判断する

### Evidence

- Tier: 1
- 2026-09-16に個人運用者がMeta Business SDK ReleasesはTOPページのカード形式でなくてもよいと観察した
- 現行Personal FeedはSDK Releasesを通常ニュースとは別カテゴリとして収集しているが、TOP表示での閲覧・クリック・混乱の件数は未計測

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 6/20 |
| `current_workaround_gap` | 5/20 |
| `evidence_strength` | 10/20 |
| `behavior_outcome_impact` | 5/15 |
| `strategic_fit_reuse` | 7/10 |
| `ui_operational_lightness` | 10/15 |
| **Total** | **43/100** |

### Alternatives

- **SHRINK - SDKを通常カードから除外し、既存のsource filterでのみ見つけられるようにする:** STOP (45/100). 新しい更新ログを作らず、SDK itemは保持するが通常のカード一覧には表示しない。
- **INTEGRATE - 既存TOPの末尾にSDKのコンパクトな更新ログを置く:** STOP (43/100). カードではなく、バージョン・日付・原典リンクだけの小さな一覧にする。
- **NO_FEATURE - 現行カード表示を維持する:** STOP (46/100). SDKカードの閲覧・クリック・不要感を短期間記録してから表示変更を判断する。

### Next Step

- Allowed action: SDK itemのcard表示回数、SDK原典リンクの利用、通常ニュースの閲覧阻害を7日間読み取り専用で記録する。
- Revisit when: SDKカードが通常ニュースの閲覧を妨げた具体例を3件以上確認する; SDK利用者がSDK原典リンクまたはcompact logを必要とした事例を確認する; SDKを通常カードから除外しても見逃しがないことを短期観察で確認する
- Override: not applied

<!-- idea-gate:20260916t194914-meta-ads-sdk-update-log-override -->
## Meta Business SDK Releasesを通常ニュースカードから独立した更新ログへ移す（個人運用override）

- Record ID: `20260916t194914-meta-ads-sdk-update-log-override`
- Evaluated: 2026-09-16T19:49:14+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **STOP**
- Score: 43/100
- Confidence: low - 継続した個人観察と明確なトレードオフ選択はあるが、他利用者の需要と効果測定は未実施

### Problem Card

- Who: Meta Ads Personal Feedを利用する個人運用者と職場の同僚
- When: TOPページで公式・非公式の広告運用ニュースを確認するとき
- Problem: SDK releaseが通常ニュースカードに混在し、広告運用ニュースを素早く読む画面でSDK更新を同じ重みで読む必要があるように見える
- Current behavior: SDK releaseも通常ニュースと同じカードとして表示し、利用者がカードを見てSDK情報かどうかを判断する

### Evidence

- Tier: 1
- 2026-09-16に個人運用者が、カード形式へ変更してからSDKカードへの不要感を継続して持っていると明示した
- SDKを既存filterだけに隠すと更新を見逃すリスクがあるため、TOP末尾のコンパクトな更新ログを選択した
- TOP表示での閲覧・クリック・混乱の件数は未計測

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 6/20 |
| `current_workaround_gap` | 5/20 |
| `evidence_strength` | 10/20 |
| `behavior_outcome_impact` | 5/15 |
| `strategic_fit_reuse` | 7/10 |
| `ui_operational_lightness` | 10/15 |
| **Total** | **43/100** |

### Alternatives

- **SHRINK - SDKを通常カードから除外し、既存のsource filterでのみ見つけられるようにする:** STOP (45/100). 新しい更新ログを作らず、SDK itemは保持するが通常のカード一覧には表示しない。
- **INTEGRATE - 既存TOPの末尾にSDKのコンパクトな更新ログを置く:** STOP (43/100). カードではなく、バージョン・日付・原典リンクだけの小さな一覧にする。
- **NO_FEATURE - 現行カード表示を維持する:** STOP (46/100). SDKカードの閲覧・クリック・不要感を短期間記録してから表示変更を判断する。

### Next Step

- Allowed action: overrideの制約内で、SDK itemを通常カードから除外し、既存TOP末尾に版・日付・原典リンクだけのコンパクトな更新ログを実装する。
- Revisit when: SDK原典リンクの利用またはSDK更新の見逃しを7日間観察する; SDK利用者が追加の詳細表示を要望する; 通常ニュースの閲覧性が改善しない
- Supersedes: `20260916t192716-meta-ads-sdk-update-log`
- Override: applied by yas at 2026-09-16T19:49:14+08:00
- Override reason: カード形式へ変更してからSDKカードへの不要感が継続しており、SDKをfilterだけに隠すと更新を見逃すリスクがあるため、個人・同僚向けの認知負荷を下げつつ更新を残す。
- Override constraints: SDKの取得、state、公開JSON、source filter、原典URLは維持する。; 通常ニュースカードからのみ除外し、既存TOP末尾のコンパクトな更新ログに限定する。; ログは版、日付、原典リンクのみとし、Groq生成・新規詳細ページ・新規workflowは追加しない。

<!-- idea-gate:20260916t205514-meta-ads-official-discovery-multi-origin -->
## Social Media Todayを含む複数の非公式sourceからMeta公式Business Newsを発見・昇格する

- Record ID: `20260916t205514-meta-ads-official-discovery-multi-origin`
- Evaluated: 2026-09-16T20:55:14+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 62/100
- Confidence: medium - 既存のJon Loomer昇格経路は検証済みだが、Social Media Todayでの有効リンク件数と利用効果は未測定

### Problem Card

- Who: Meta Ads Personal Feedを使う個人運用者と同僚
- When: 非公式RSS記事の中でMeta公式Business Newsへのリンクが示されたとき
- Problem: 現在はJon Loomer Digitalだけが公式リンクの抽出・検証・昇格対象であり、Social Media Today経由で見つかる同種の公式発表は公式として独立表示されない
- Current behavior: 利用者は非公式記事を読み、公式リンクがあれば手動で開く。Jon Loomer由来だけは既存の昇格機能により公式記事として表示される

### Evidence

- Tier: 1
- 既存mainにはJon Loomer DigitalをfromSourceIdとしてMeta for Business Newsを検証・公式昇格する実装と固定テストがある
- 2026-08の運用で、非公式記事から見つかるMeta for Business News原本は価値が高いと利用者が確認した
- Social Media TodayのRSS本文に同じ形式の有効リンクが含まれる頻度は未観測

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 10/20 |
| `current_workaround_gap` | 8/20 |
| `evidence_strength` | 10/20 |
| `behavior_outcome_impact` | 9/15 |
| `strategic_fit_reuse` | 10/10 |
| `ui_operational_lightness` | 15/15 |
| **Total** | **62/100** |

### Alternatives

- **SHRINK - Social Media TodayだけをJon Loomerと同じ単一発見元として追加する:** STOP (56/100). 複数sourceの汎用契約にはせず、Social Media Today向けの専用発見元を追加する。
- **INTEGRATE - 複数originを宣言できる既存の公式発見経路へ統合する:** EXPERIMENT_ONLY (62/100). 発見元を配列で宣言し、同一公式URLを一度だけ取得・表示し、すべての発見元を証跡として保持する。
- **NO_FEATURE - Social Media Todayの公式リンクを手動確認する:** STOP (49/100). RSS記事からの公式リンク昇格は増やさず、利用者が非公式記事を開いて必要時だけ原本を確認する。

### Next Step

- Allowed action: Social Media Todayの固定RSS fixtureを用い、公式Business Newsリンクを安全に抽出でき、重複URLが一度だけ検証・表示されることを確認する読み取り専用の実証を1回行う。
- Revisit when: Social Media Today RSSから有効な公式Business Newsリンクを少なくとも1件確認する; 同一公式URLがJon LoomerとSocial Media Todayの両方から検出されるfixtureで、重複なし・証跡保持を確認する; 公式原本を独立表示したことが利用者の確認手順を短縮した事例を確認する
- Override: not applied

<!-- idea-gate:20260916t205709-meta-ads-official-discovery-multi-origin-probe -->
## Social Media Todayを含む複数の非公式sourceからMeta公式Business Newsを発見・昇格する

- Record ID: `20260916t205709-meta-ads-official-discovery-multi-origin-probe`
- Evaluated: 2026-09-16T20:57:09+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 72/100
- Confidence: medium - Social Media Today RSSで有効な公式リンク5件を確認できたが、継続的な検出頻度と利用者の確認手順短縮は未測定

### Problem Card

- Who: Meta Ads Personal Feedを使う個人運用者と同僚
- When: 非公式RSS記事の中でMeta公式Business Newsへのリンクが示されたとき
- Problem: 現在はJon Loomer Digitalだけが公式リンクの抽出・検証・昇格対象であり、Social Media Today経由で見つかる同種の公式発表は公式として独立表示されない
- Current behavior: 利用者は非公式記事を読み、公式リンクがあれば手動で開く。Jon Loomer由来だけは既存の昇格機能により公式記事として表示される

### Evidence

- Tier: 2
- 既存mainにはJon Loomer DigitalをfromSourceIdとしてMeta for Business Newsを検証・公式昇格する実装と固定テストがある
- 2026-08の運用で、非公式記事から見つかるMeta for Business News原本は価値が高いと利用者が確認した
- 2026-09-16の読み取り専用probeで、Social Media TodayのRSSは20記事を解析し、許可host・HTTPS・/business/news/の制約を満たす重複なしのMeta公式Business Newsリンクを5件検出した
- このprobeはstate、公開feed、artifactを更新していない

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 12/20 |
| `current_workaround_gap` | 10/20 |
| `evidence_strength` | 15/20 |
| `behavior_outcome_impact` | 10/15 |
| `strategic_fit_reuse` | 10/10 |
| `ui_operational_lightness` | 15/15 |
| **Total** | **72/100** |

### Alternatives

- **SHRINK - Social Media Todayだけを個別の公式発見元として追加する:** EXPERIMENT_ONLY (66/100). 複数origin契約にせず、Social Media Today用の個別経路を追加する。
- **INTEGRATE - 複数originを宣言できる既存の公式発見経路へ統合する:** EXPERIMENT_ONLY (72/100). 発見元を配列で宣言し、同一公式URLを一度だけ取得・表示し、発見元を証跡として保持する。
- **NO_FEATURE - Social Media Todayの公式リンクを手動確認する:** STOP (56/100). RSS記事からの公式リンク昇格は増やさず、利用者が非公式記事を開いて必要時だけ原本を確認する。

### Next Step

- Allowed action: 明示overrideがある場合に限り、複数origin宣言・URL単位の重複排除・発見元証跡の保持を実装し、固定fixtureとsource-local reseedで検証する。
- Revisit when: 公式原本を独立表示したことで利用者の確認手順が短縮した事例を確認する; Social Media Todayの有効リンク検出が複数回継続する; 同一公式URLを複数originが示した際に発見元証跡が有用だと確認する
- Supersedes: `20260916t205514-meta-ads-official-discovery-multi-origin`
- Override: not applied

<!-- idea-gate:20260916t210000-meta-ads-official-discovery-multi-origin-override -->
## Social Media Todayを含む複数の非公式sourceからMeta公式Business Newsを発見・昇格する

- Record ID: `20260916t210000-meta-ads-official-discovery-multi-origin-override`
- Evaluated: 2026-09-16T21:00:00+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 72/100
- Confidence: medium - Social Media Today RSSで有効な公式リンクを繰り返し確認できたが、公式原本の独立表示による確認手順短縮は未測定

### Problem Card

- Who: Meta Ads Personal Feedを使う個人運用者と同僚
- When: 非公式RSS記事の中でMeta公式Business Newsへのリンクが示されたとき
- Problem: 現在はJon Loomer Digitalだけが公式リンクの抽出・検証・昇格対象であり、Social Media Today経由で見つかる同種の公式発表は公式として独立表示されない
- Current behavior: 利用者は非公式記事を読み、公式リンクがあれば手動で開く。Jon Loomer由来だけは既存の昇格機能により公式記事として表示される

### Evidence

- Tier: 2
- 既存mainにはJon Loomer DigitalをfromSourceIdとしてMeta for Business Newsを検証・公式昇格する実装と固定テストがある
- 2026-08の運用で、非公式記事から見つかるMeta for Business News原本は価値が高いと利用者が確認した
- 2026-09-16の読み取り専用probeで、Social Media TodayのRSSは20記事を解析し、許可host・HTTPS・/business/news/の制約を満たす重複なしのMeta公式Business Newsリンクを5件検出した
- 指定されたCreator partnership記事に含まれる公式URLは、Social Media TodayのRSS本文でも1件から検出できた

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 12/20 |
| `current_workaround_gap` | 10/20 |
| `evidence_strength` | 15/20 |
| `behavior_outcome_impact` | 10/15 |
| `strategic_fit_reuse` | 10/10 |
| `ui_operational_lightness` | 15/15 |
| **Total** | **72/100** |

### Alternatives

- **SHRINK - Social Media Todayだけを個別の公式発見元として追加する:** EXPERIMENT_ONLY (66/100). 複数origin契約にせず、Social Media Today用の個別経路を追加する。
- **INTEGRATE - 複数originを宣言できる既存の公式発見経路へ統合する:** EXPERIMENT_ONLY (72/100). 発見元を配列で宣言し、同一公式URLを一度だけ取得・表示し、発見元を証跡として保持する。
- **NO_FEATURE - Social Media Todayの公式リンクを手動確認する:** STOP (56/100). RSS記事からの公式リンク昇格は増やさず、利用者が非公式記事を開いて必要時だけ原本を確認する。

### Next Step

- Allowed action: overrideの制約内で、複数origin宣言・URL単位の重複排除・発見元証跡の保持を実装し、固定fixtureとsource-local reseedで検証する。
- Revisit when: 公式原本の独立表示による確認手順の短縮を観察する; Social Media Todayの有効リンク検出を複数回観察する
- Supersedes: `20260916t205709-meta-ads-official-discovery-multi-origin-probe`
- Override: applied by yas at 2026-09-16T21:00:00+08:00
- Override reason: 個人・同僚向けの実用性を優先して実装する
- Override constraints: 既存のHTTPS・許可host・/business/news/・canonical metadata・日付検証を弱めない。; 新しいUI、source、外部API、定期workflowを追加しない。; 同一の公式URLは1回だけ取得・state・feedへ保存し、発見元はmatchEvidenceへすべて残す。; Social Media TodayとJon Loomerの固定fixture、重複URL、片方の公式ページ取得失敗を検証する。

<!-- idea-gate:20260919t111534-meta-ads-jev-relevance-shadow -->
## 既存の人間ラベルを使うJev Ads Relevance artifact-only shadow probe

- Record ID: `20260919t111534-meta-ads-jev-relevance-shadow`
- Evaluated: 2026-09-19T11:15:34+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 76/100
- Confidence: medium - 既存ラベルとURLは再現できたが、Jevの実測結果、provider保持条件、credential境界はまだ未検証

### Problem Card

- Who: Meta Ads Personal Feedを保守する個人運用者
- When: 記事のMeta広告関連度をACTION・WATCH・DROP候補へ振り分ける前に意味的な補助信号を得たいとき
- Problem: 14日間の手動レビューは1件約15分、手戻り率ほぼ100%で中断され、意味的な関連度確認を継続できなかった
- Current behavior: keywordとsource固有ruleでincludedまたはdropを決め、曖昧な意味判断は人間が記事ごとに確認する

### Evidence

- Tier: 2
- 過去の人間レビューは1件約15分、手戻り率ほぼ100%となり途中で断念した
- main履歴の15件golden caseにはACTION・WATCH・DROPの人間分類が残っている
- MuseはWATCH、Jon LoomerのChatGPT Adsは訂正後DROPという既知edge caseがある
- 現行stateで15件すべてをsource ID、URL、fingerprintへ機械的に再結合できた

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 15/20 |
| `current_workaround_gap` | 16/20 |
| `evidence_strength` | 15/20 |
| `behavior_outcome_impact` | 8/15 |
| `strategic_fit_reuse` | 9/10 |
| `ui_operational_lightness` | 13/15 |
| **Total** | **76/100** |

### Alternatives

- **SHRINK - 同じ15件で既存rule-based baselineだけを再計測する:** EXPERIMENT_ONLY (71/100). 外部semantic modelを使わず、現行keyword・source ruleの誤分類だけを固定fixtureで可視化する
- **INTEGRATE - Jevをproduction routingへ直接統合する:** DISQUALIFIED (not scored). 収集時にJev判定を実行し、公開対象またはDROPを自動決定する
- **NO_FEATURE - 現行ruleと人間確認だけを維持する:** STOP (56/100). semantic sensorを追加せず、必要な記事だけを都度人間が確認する

### Next Step

- Allowed action: API接続とproduction変更を行わず、既存15件のhuman laneをsource ID、URL、fingerprint由来のstable item IDへ結合した固定fixtureと、その完全性を検証するテストだけを追加する
- Revisit when: fixtureの15件すべてが元artifactのURLと既存human laneへ推測なしで結合できる; Jevの公式provider保持条件、学習利用、credential境界を確認できる; 固定model IDとversioned question setを使うartifact-only runnerの契約を別Checkpointで確定する
- Override: not applied

<!-- idea-gate:20260919t120104-meta-ads-jev-artifact-runner -->
## 固定15件を使うJev Ads Relevance artifact-only runner

- Record ID: `20260919t120104-meta-ads-jev-artifact-runner`
- Evaluated: 2026-09-19T12:01:04+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 74/100
- Confidence: medium - 比較対象と入力境界は確定したが、Jevの実測精度・障害率・providerの具体的な保持期間は未観測である

### Problem Card

- Who: Meta Ads Personal Feedを保守する個人運用者
- When: 既存の15件人間分類とsemantic modelの一致・不一致を一度だけ確認したいとき
- Problem: keywordとsource固有ruleだけでは曖昧な関連度判断の妥当性を測れず、productionへ接続する前の比較証跡もない
- Current behavior: 固定fixtureに人間分類を保持し、semantic判定は実行せずに手動確認だけを行う

### Evidence

- Tier: 2
- main上のhuman_labels.jsonはACTION/WATCH/DROP各5件の人間確認済み15件を固定している
- 前CheckpointではAPI接続を行わないfixture-only実装に限定され、runner契約の確定が再評価条件だった
- Jevの公開API資料は固定model IDとchoice questionを用いる回答形式を示し、providerのprivacy policyは入力を学習・fine-tuneに使わない一方、保持期間を合理的に必要な期間としか定めていない
- fixtureに入るのは公開URL、公開タイトル、短いsourceContextと人間分類であり、credential・production state・response本文は入力に含めない

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 15/20 |
| `current_workaround_gap` | 15/20 |
| `evidence_strength` | 15/20 |
| `behavior_outcome_impact` | 8/15 |
| `strategic_fit_reuse` | 9/10 |
| `ui_operational_lightness` | 12/15 |
| **Total** | **74/100** |

### Alternatives

- **SHRINK - 既存rule-based分類だけを15件fixtureで再計測する:** EXPERIMENT_ONLY (70/100). 外部semantic providerを使わず、既存分類とhuman laneの差だけを可視化する
- **INTEGRATE - Jevをdaily collectorの自動lane判定へ直接統合する:** DISQUALIFIED (not scored). Jevの出力をACTION/WATCH/DROPまたは公開判定に直接用いる
- **NO_FEATURE - Jev比較を実行せず、既存の人間確認を続ける:** EXPERIMENT_ONLY (62/100). 外部providerへの送信を避け、必要な記事だけを人間が判断する

### Next Step

- Allowed action: 固定15件のみを読み、--live明示時だけJev APIを呼び、public入力の最小化・credential非保存・raw response非保存・production非接続を機械的に検証するartifact-only runnerを1本だけ実装する
- Revisit when: 15件のartifactを人間laneと比較し、ACTIONからDROPへの不一致を個別に確認する; transport/validation失敗がartifactに安全な分類だけで残り、raw response・credential・fixture本文が出力されないことを確認する; production統合の検討は比較結果、provider保持条件、明示的な人間レビューを別途揃えてから再評価する
- Supersedes: `20260919t111534-meta-ads-jev-relevance-shadow`
- Override: not applied

<!-- idea-gate:20260920t110645-meta-ads-jev-production-shadow -->
## Jevを本番候補へ接続し、判定をartifact-onlyで継続観察する

- Record ID: `20260920t110645-meta-ads-jev-production-shadow`
- Evaluated: 2026-09-20T11:06:45+08:00
- Project: Meta Ads Personal Feed
- Rubric: 1.0.0
- Decision: **EXPERIMENT_ONLY**
- Score: 73/100
- Confidence: medium - API実行と15件の分類は直接確認したが、実際の本番候補に対する安定性、費用、遅延、判定分布はまだ観測していない

### Problem Card

- Who: Meta Ads Personal Feedを個人・同僚向けに運用する本人
- When: 本番collectorが新しい公式・非公式候補を収集し、関連性判定の挙動を確認するとき
- Problem: 固定fixtureの手動実行だけでは実際の候補分布に対するJevの判定、失敗、遅延を継続観測できず、追加の人間ラベル検証は主観性と運用負担が大きい
- Current behavior: deterministicなfreshness・source relevanceルールで掲載対象を決め、Jevは固定15件をローカルで一度だけartifact-only実行し、本番routingには使用していない

### Evidence

- Tier: 2
- 2026-09-20に固定15件をjev-1.13.0で実行し、15/15分類成功、API失敗0件を確認した
- 人間ラベルとの一致は8/15、不一致は7/15で、ACTIONからDROPへの重大な不一致は0件だった
- 利用者は人間ラベル自体も小規模かつ主観的で、追加の正解判定プロセスは時間に見合わないと判断した
- 既存Personal Feedは複数日のartifact観察を運用しており、source別relevance ruleの修正を繰り返してきた
- Jev runnerはtitleと最大4000文字のsourceContextだけを送信し、credential・raw provider response・顧客情報をartifactへ保存しない
- TypeSafe APIアクセスとjev-1.13.0の実行成功を確認済みである

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 14/20 |
| `current_workaround_gap` | 15/20 |
| `evidence_strength` | 15/20 |
| `behavior_outcome_impact` | 10/15 |
| `strategic_fit_reuse` | 9/10 |
| `ui_operational_lightness` | 10/15 |
| **Total** | **73/100** |

### Alternatives

- **SHRINK - 本番候補を明示指定する手動artifact-only workflow:** EXPERIMENT_ONLY (71/100). scheduleを追加せず、workflow_dispatchで本番候補を最大15件だけJevへ送り、比較なしの観測artifactを生成する
- **INTEGRATE - 本番collectorと独立した期間限定Jev shadow workflow:** EXPERIMENT_ONLY (73/100). 既存stateまたはfeedの公開情報だけを読み、Jev結果を非公開artifactへ保存する。失敗しても収集・公開・stateを変更しない
- **NO_FEATURE - deterministic relevance ruleと手動artifact観察を維持:** STOP (59/100). Jevを本番へ接続せず、現在のsource別ルールと必要時のローカルfixture実行だけを続ける

### Next Step

- Allowed action: ユーザーoverrideにより、本番routingから独立した期間限定Jev shadowを実装できる。最初はworkflow_dispatchで1回成功させ、その後もartifact-only、fail-open、件数上限、固定model/question version、kill switch、費用・遅延統計を維持する
- Revisit when: 本番候補で少なくとも5回のartifactを生成し、API成功率、判定分布、latency、実行件数を確認する; Jev障害時もcollector、state、公開feed、Pages更新が停止しないことを確認する; 送信項目がtitleとbounded sourceContextだけで、raw provider responseとsecretが保存されないことを確認する; 自動DROP・自動掲載・Hard validator置換を検討する場合は別Idea Gateで再評価する; API費用または失敗率が個人運用で許容できない場合はkill switchで停止する
- Supersedes: `20260919t120104-meta-ads-jev-artifact-runner`
- Override: applied by yas at 2026-09-20T11:06:45+08:00
- Override reason: 人間ラベルも15件の主観的基準であり、どちらが正しいかを追加検証する時間とプロセスの負担が価値に見合わないため、既存artifact観察を根拠に本番候補でshadow観測を続けたい
- Override constraints: Jev結果を掲載、DROP、承認、公開停止へ使用しない; Jev失敗をcollectorと公開workflowへ伝播させない; titleとbounded sourceContext以外を送信しない; raw provider response、secret、顧客情報を保存しない; 固定model IDとquestion version、件数上限、kill switchを維持する; 自動routingは別評価なしに追加しない

<!-- idea-gate:20260916t101916-malaysia-selection-observation -->
## 選定前から最終決定までのselection observation artifact

- Record ID: `20260916t101916-malaysia-selection-observation`
- Evaluated: 2026-09-16T10:19:16+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.0.0
- Decision: **GO**
- Score: 89/100
- Confidence: high - 直近3日分の本番artifactと選定コードを突き合わせ、情報が失われる位置と既存artifact経路を確認した

### Problem Card

- Who: Malaysia Newsの品質を日常的に確認する運用者
- When: scheduled run後に特定テーマの記事が選定されなかった理由を確認するとき
- Problem: artifactには最終選定記事しか残らず、選定前候補の有無と除外段階を後から検証できない
- Current behavior: selected_itemsと生成結果だけを確認し、未選定の記事は当時のRSSを再現できないため調査を断念する

### Evidence

- Tier: 3
- 2026-09-14から16日の3件のscheduled artifactで、選定済みヘイズ記事は確認できたが未選定ヘイズ記事の有無は復元できなかった
- 現行select_itemsはscore、重複、除外、noise gate、各capをメモリ上で処理し、selected_items.jsonには最終selectedだけを書き出している
- artifact uploadはrun directory全体を保存するため、追加JSONは既存のartifact経路へ自然に統合できる

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 16/20 |
| `current_workaround_gap` | 17/20 |
| `evidence_strength` | 18/20 |
| `behavior_outcome_impact` | 13/15 |
| `strategic_fit_reuse` | 10/10 |
| `ui_operational_lightness` | 15/15 |
| **Total** | **89/100** |

### Alternatives

- **SHRINK - 除外記事だけを観察するJSON:** GO (81/100). 最終selected以外の記事と最初の除外理由だけを保存する
- **INTEGRATE - 既存run directoryへ全選定段階の観察JSONを統合:** GO (89/100). RSS記事ごとに最終結果と決定段階を保存し、既存artifact uploadへ含める
- **NO_FEATURE - 必要時にRSSを再取得して手動比較:** STOP (56/100). artifactは増やさず、後日RSSを再取得して候補を推定する

### Next Step

- Allowed action: 既存select_itemsの決定を観察専用で記録し、selection_observation.jsonをrun directoryへ出力する
- Revisit when: artifactサイズまたはGitHub Actionsの実行時間が実用上問題になる; 候補数が増えても除外理由が運用判断に使われない; 選定ロジック変更なしに観察JSONが選定結果を変える
- Override: not applied

<!-- idea-gate:20260920t100000-malaysia-jev-selector-shadow -->
## JevによるMalaysia News selector shadow評価

- Record ID: `20260920t100000-malaysia-jev-selector-shadow`
- Evaluated: 2026-09-20T10:00:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.0.0
- Decision: **GO**
- Score: 85/100
- Confidence: medium - 選定観察の欠落とJevの同一repository内の通信実績は確認できるが、Malaysia Newsの記事分類への適合性は未検証である

### Problem Card

- Who: Malaysia Newsの選定品質を確認・改善する運用者
- When: scheduled run後に、記事が選定・除外された理由と意味上の妥当性を確認するとき
- Problem: 現行selectorとvalidatorは決定的な規則中心で、記事の意味を要する不一致を比較・分類する仕組みがない
- Current behavior: selected_itemsとartifactを手動で読み、未選定記事は選定時点の候補や意味判断を十分に比較できない

### Evidence

- Tier: 3
- 2026-09-14から16日の3件のMalaysia News artifactで、未選定記事の有無と除外理由を後から復元できなかった
- 2026-09-16にselection_observation.jsonを追加する実装を専用ブランチへ記録し、候補と決定段階を追跡する土台を作った
- 同一repositoryのMeta Ads TrackerではJevをartifact-only shadowとして50件実行し、失敗0件・production effectなしを確認している

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 16/20 |
| `current_workaround_gap` | 16/20 |
| `evidence_strength` | 17/20 |
| `behavior_outcome_impact` | 13/15 |
| `strategic_fit_reuse` | 9/10 |
| `ui_operational_lightness` | 14/15 |
| **Total** | **85/100** |

### Alternatives

- **SHRINK - 選定観察JSONだけを追加して人手で候補を確認する:** GO (81/100). Jevを使わず、選定前候補と決定段階だけをartifactへ残す
- **INTEGRATE - 既存Malaysia workflowにJev artifact-only shadowを統合する:** GO (85/100). 同一の選定候補をJevへ送り、現行selector・hard validatorとの不一致をartifactにのみ保存する
- **NO_FEATURE - 不一致が疑われる日だけ手動でRSSと公開結果を比較する:** STOP (59/100). 新しい通信やartifactを追加せず、必要時だけ候補を再調査する

### Next Step

- Allowed action: 公開経路に接続しないJev selector shadowを実装し、現行selector・hard validator・Jevの決定を同一artifactへ記録する
- Revisit when: Jev APIのMalaysia News向け通信またはJSON契約が安定しない; shadow artifactの不一致が運用判断に使われない; Jevの判定がselectorやvalidatorの改善候補を示せない; artifactのコストまたは実行時間がscheduled運用に不釣り合いになる
- Override: not applied

<!-- idea-gate:20260920t160000-malaysia-haze-practical-value -->
## 空気質・ヘイズ記事をfinal_noise_gateの一律除外から保護する

- Record ID: `20260920t160000-malaysia-haze-practical-value`
- Evaluated: 2026-09-20T16:00:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.0.0
- Decision: **GO**
- Score: 86/100
- Confidence: high - 同一runのselector段階、Jev判定、除外理由をartifactで照合でき、原因箇所もコードで特定できる

### Problem Card

- Who: Malaysia Newsを日常的に確認する個人読者
- When: 日次選定後に生活影響のある空気質記事を読むとき
- Problem: 実データで生活影響ありと判断できるヘイズ記事5件がfinal_noise_gateで一律除外された
- Current behavior: selection_observationとJev shadowの不一致を確認し、必要なら出典を個別に調べている

### Evidence

- Tier: 3
- 2026-09-20のJev shadow artifactでヘイズ・空気質記事5件がfinal_noise_gateから除外され、direct_life_impactと判定された
- 同artifactで通信失敗0、selected記事のunrelated_noiseなしを確認した
- 既存has_practical_life_valueはweather、flood、transport等を扱うがhaze・air qualityを扱っていない
- selection_observationで5件すべてが候補段階まで到達した後にfinal_noise_gateで除外されている

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 16/20 |
| `current_workaround_gap` | 15/20 |
| `evidence_strength` | 18/20 |
| `behavior_outcome_impact` | 13/15 |
| `strategic_fit_reuse` | 10/10 |
| `ui_operational_lightness` | 14/15 |
| **Total** | **86/100** |

### Alternatives

- **SHRINK - 今回観測した5件だけを追加候補として扱う:** EXPERIMENT_ONLY (79/100). 今回のヘイズ記事だけを個別fixtureとして保護し、一般化した生活影響判定は変更しない
- **INTEGRATE - 空気質・健康リスクを既存の生活影響判定へ統合する:** GO (87/100). 既存has_practical_life_valueに空気質・ヘイズの汎用シグナルを加え、final_noise_gateの一般判定を再利用する
- **NO_FEATURE - Jev shadowだけ継続し、selectorは変更しない:** EXPERIMENT_ONLY (73/100). 次のartifactを待ってから判断し、現行final_noise_gateの除外を維持する

### Next Step

- Allowed action: 既存has_practical_life_valueへ空気質・ヘイズの汎用シグナルを追加し、golden fixtureとself-testで検証する
- Revisit when: 空気質記事が誤って大量掲載される; 同一ヘイズ事象のcanonical deduplicationが機能しない; 非生活影響の大気・環境記事まで実質的に保護される
- Override: not applied

<!-- idea-gate:20260920t170519-malaysia-jev-editorial-budget -->
## 固定カテゴリ枠を廃止し、Jev判定後の編集予算へ置き換える

- Record ID: `20260920t170519-malaysia-jev-editorial-budget`
- Evaluated: 2026-09-20T17:05:19+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.0.0
- Decision: **GO**
- Score: 87/100
- Confidence: high - 同一日のbefore/after artifact、selectorの決定段階、Jevの成功した実測が揃っており、固定枠が意味判定より先に効く原因を再現できている

### Problem Card

- Who: Malaysia Newsを日常的に確認する個人読者と運用者
- When: 日次選定で、生活影響のある記事がカテゴリ上限や合計上限で押し出されるとき
- Problem: 固定カテゴリ枠がJevの意味判定より先に働くため、生活影響記事が選定対象から外れ、記事の意味に基づく優先順位を公開結果へ反映できない
- Current behavior: selection_observationとJev shadow artifactを手動照合し、押し出された記事を個別のdeterministic rule修正で救済している

### Evidence

- Tier: 3
- 2026-09-20の初回Jev shadow artifactで、生活影響のあるヘイズ・空気質記事5件がfinal_noise_gateで除外された
- 同日、空気質を既存生活影響判定へ統合した再実行で5件はfinal_noise_gateを通過したが、2件が知っておくと得カテゴリ上限8件でcategory_capとなった
- 再実行ではヘイズ関連4件が選定され、残る2件はsemantic relevanceではなく固定カテゴリ枠により未選定だった
- Phase 1 Jev shadowは30件を分類し、通信失敗0件、productionEffect=falseで記事ごとのbaseline不一致を記録できている
- 既存selectorはcategory_limitsとoverall selector cap 15をJev実行より前に適用している

### Assessment

| Axis | Score |
|---|---:|
| `problem_severity_frequency` | 17/20 |
| `current_workaround_gap` | 16/20 |
| `evidence_strength` | 19/20 |
| `behavior_outcome_impact` | 13/15 |
| `strategic_fit_reuse` | 10/10 |
| `ui_operational_lightness` | 12/15 |
| **Total** | **87/100** |

### Alternatives

- **SHRINK - カテゴリ上限だけを撤廃する:** GO (83/100). 知っておくと得などの固定カテゴリ枠だけを外し、合計15件上限と既存selector順序は維持する
- **INTEGRATE - cap前候補をJev判定後の編集予算で選定する:** GO (87/100). 既存のhard safety、鮮度、重複排除を通過した候補をJevで優先順位化し、固定カテゴリ枠ではなく後段の編集予算で公開候補を決める。Jev障害時は旧selectorへfail-openする
- **NO_FEATURE - 現行capを維持し、個別ルール修正を続ける:** EXPERIMENT_ONLY (65/100). Jevは観察だけに留め、固定枠による除外は記事種別ごとのdeterministic rule追加で対応する

### Next Step

- Allowed action: 既存selectorのcap前候補をartifactへ出力し、Jev成功時だけ後段の編集予算でrouted selected JSONを生成する。Jev routing kill switchがfalseまたは通信・契約失敗なら既存selector JSONをそのまま使う
- Revisit when: Jev routingによるselected記事数またはsource-only記事数が日次ページの可読性を明確に損なう; Jev障害時に旧selector-only JSONへfail-openできない; direct_life_impactの保護と重複排除が両立しない; Jevのunrelated_noise判定が人間確認で繰り返し誤りと分かる
- Supersedes: `20260920t100000-malaysia-jev-selector-shadow`
- Override: not applied

<!-- idea-gate:20260922t055419-malaysia-selector-responsibility-split -->
## 構造整理、Jev関連度判定、編集予算、公開内容検査の責務を分離する

- Record ID: `20260922t055419-malaysia-selector-responsibility-split`
- Evaluated: 2026-09-22T05:54:19+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 95/100
- Confidence: high - 複数の実artifactで除外段階とJev判定を照合でき、原因となる処理順と復旧経路もコードで確認できる

### Idea Card

- Purpose: 旧selectorの多重な意味判定による取りこぼしと個別例外の増加を減らし、記事の生活関連度を一つの明示的な編集方針で判断する
- First experience: 鮮度・URL・canonical重複だけを整理した候補をJevへ渡し、Jev判定後に件数・媒体・金融トピックの偏りを調整して公開候補を生成できる
- Scope and cost: 既存のMalaysia News workflow内に限定し、Jev呼び出しは構造整理後の24時間候補、最大150件とする。旧selector baselineとkill switchを維持する
- Continuation boundary: scheduled artifactでrouting成功、URL保持、validator通過、旧baselineへのfallbackを確認できれば継続する。候補上限超過、分類失敗増加、生活情報の明確な悪化があれば旧selectorへ戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 15/15 |
| `evidence_and_learning` | 15/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **95/100** |

### Next Step

- Action: 最新origin/mainの専用branchで構造候補を生成し、Jev判定後に編集予算と偏り調整を適用する。旧selector JSONをfallbackとして保持する
- Revisit when: Jev候補数または実行時間がscheduled運用に収まらない; unrelated_noiseまたはunclearの扱いで有用記事が繰り返し失われる; 媒体・金融トピックの後段調整でdirect_life_impactが押し出される; 旧selector fallbackと新経路の責務が再び混在する
- Supersedes: `20260920t170519-malaysia-jev-editorial-budget`

<!-- idea-gate:20260922t203000-malaysia-display-categories -->
## Jevの関連度判断に合わせて、Malaysia Newsの公開表示を2分類へ簡素化する

- Record ID: `20260922t203000-malaysia-display-categories`
- Evaluated: 2026-09-22T20:30:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 91/100
- Confidence: high - 実production artifact、Jev routing結果、MarkdownとHTMLの表示コードが同じ不一致を示している

### Idea Card

- Purpose: 日次ニュースを読む人が、自分の暮らしへの更新と社会・経済の動きを区別して一覧できるようにする
- First experience: Jevで直接的な生活影響と判断された記事と、公共情報と判断された記事が、日別ページとトップで別の見出しに表示される
- Scope and cost: 既存のJev routing、Markdown renderer、HTML index parserの表示カテゴリだけを変更する。LLM呼び出し、掲載数、選定順、RSS-only rollbackは変更しない
- Continuation boundary: 次のartifactで記事が2分類へ過不足なく表示され、過去Markdownも読め、読者が分類名を有用と感じれば継続する。分類が読解を妨げるかJevの曖昧判定が目立てば旧表示へ戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **91/100** |

### Alternatives

- **NO_FEATURE - 旧3分類の名称だけを変更する:** 表示名だけを変え、既存の語彙ベース分類を維持する

### Next Step

- Action: Jev routingの判定を表示カテゴリとして保存し、rendererとindex parserを新2分類および旧Markdown互換へ更新する
- Revisit when: Jevのdirect_life_impactとpublic_informationが読者の分類意図と繰り返し異なる; RSS-only rollbackで旧3分類を読めなくなる; 新しい表示が選定結果やURL保持を変える

<!-- idea-gate:20260923t120000-meta-ads-jev-keyword-shrink -->
## Jev有効時の旧キーワード除外を縮小する

- Record ID: `20260923t120000-meta-ads-jev-keyword-shrink`
- Evaluated: 2026-09-23T12:00:00+08:00
- Project: ysmsnsmr.github.io / Meta Ads Personal Feed
- Rubric: 1.1.0
- Decision: **TRY**
- Score: 91/100
- Confidence: high - 実productionログとオフライン固定fixtureで、旧判定によるJev到達前除外を確認できている。追加候補の有用性は次回artifactで観察する

### Idea Card

- Purpose: Jevへ届く前の主観的なキーワード足切りによる取りこぼしを減らし、個人・同僚向けの公式リンク発見と掲載候補の実用性を高める
- First experience: 次回のartifactで、従来キーワードに該当しないがJevが掲載対象と判断した記事を確認できる
- Scope and cost: Jevが有効なMeta Ads Personal Feedの2ソースだけを対象とし、取得安全性・鮮度・件数上限・モデル呼出し上限・Jev無効時の旧経路は維持する
- Continuation boundary: 追加候補が有用でノイズと費用が許容範囲なら継続し、ノイズ・API負荷・誤掲載が明確に増えればkill switchまたは旧経路へ戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **91/100** |
- Trial limit: 1つのPRと次回の1回のscheduled artifact観察。追加の長期評価や人間ラベル作成は行わない
- Trial stop condition: 候補数・実行時間・費用が上限を超える、または明確な誤掲載が確認された時点でkill switchまたは旧経路へ戻す

### Alternatives

- **SHRINK - 旧キーワード判定を維持し、公式リンク探索だけを独立化する:** 変更負担は最小だが、Jevへ届かない候補の取りこぼしは解消しない

### Next Step

- Action: Jev有効時のみ旧キーワード条件を縮小し、Jev無効時の旧経路と安全な取得境界を維持したPRを作成する
- Revisit when: 追加候補に対する明確な誤掲載がartifactで確認される; Jev API呼出し数、実行時間、費用が現在の運用上限を超える; Jev kill switchによる旧経路へのrollbackが必要になる

<!-- idea-gate:20260923t062218-malaysia-jev-candidate-evidence -->
## Jev候補の話題単位重複排除と本文語彙ブロックを外す

- Record ID: `20260923t062218-malaysia-jev-candidate-evidence`
- Evaluated: 2026-09-23T06:22:18+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 94/100
- Confidence: high - 現行コードと実artifact、合成再現が同じ原因を示している。次artifactで重複候補の増加と本文利用による要約品質を観察できる

### Idea Card

- Purpose: 地域・時刻・対象が異なる生活情報を話題名だけで消さず、取得できた記事本文を要約根拠として利用する
- First experience: Jev候補poolにURLごとに記事を残し、清掃後の本文根拠があれば記事の話題によらずGroqへ渡す
- Scope and cost: Jev候補生成と本文根拠選択の2モジュールに限定し、既存URL重複排除、根拠検査、RSS-only rollback、追加API呼び出しなしで行う
- Continuation boundary: 次artifactで地域別の運用情報が候補に残り、本文根拠の利用率とhard safety結果を確認する。重複記事による編集予算の圧迫または根拠検査の悪化が続けば変更を戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 15/15 |
| `evidence_and_learning` | 15/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **94/100** |

### Next Step

- Action: Jev候補poolのcanonical重複排除を外し、本文語彙ブロックを清掃済み本文の有無による判定へ置き換える
- Revisit when: 同じ出来事の複数記事が15件の編集予算を繰り返し圧迫する; 本文根拠を使った記事でhard safety rejectまたは誤訳が増える; candidate poolが150件のrouting上限を継続して超える

<!-- idea-gate:20260926t140000-malaysia-event-match-observation -->
## Jev高関連候補を1回のモデル呼び出しで同一イベント照合する

- Record ID: `20260926t140000-malaysia-event-match-observation`
- Evaluated: 2026-09-26T14:00:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 89/100
- Confidence: medium - 重複と誤除外の実例はあるが、まとめて照合するモデル精度は未観測

### Idea Card

- Purpose: 同じ出来事の複数記事による編集枠の圧迫を減らし、異なる時刻・影響対象の続報は残す
- First experience: 最大24件を1回照合し、同一出来事のペアをartifactで確認する
- Scope and cost: 既存120Bへの追加呼び出しは1 runあたり最大1回。表示・選定は変更しない
- Continuation boundary: 実artifactの同一イベントと続報を人間が確認し、誤統合がなければ表示統合を別変更で検討する

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **89/100** |

### Next Step

- Action: artifact-onlyの1回イベント照合を追加し、同一イベントの候補ペアを観察する
- Revisit when: 候補ペアに続報や影響範囲の異なる記事が含まれる; Groqの通信・JSON契約失敗が多い; 照合結果を編集予算へ反映する価値が実artifactで確認される

<!-- idea-gate:20260927t080100-meta-ads-manual-url-exclusions -->
## 人間確認済みURLを公開フィードから除外する

- Record ID: `20260927t080100-meta-ads-manual-url-exclusions`
- Evaluated: 2026-09-27T08:01:00+08:00
- Project: ysmsnsmr.github.io / Meta Ads Personal Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 94/100
- Confidence: high - 対象URLと望む結果が明確で、現行の収集・公開経路も確認済み

### Idea Card

- Purpose: 明らかな誤掲載を本人が確実に除外し、Jevの判定変化による再掲載を防ぐ
- First experience: 指定された14 URLが公開JSONから消え、次回収集でも再掲載されない
- Scope and cost: 既存のcollectorと公開feedにURL完全一致の小さな除外一覧を追加する。追加API呼び出しや新しい画面はなく、一覧の変更はコードレビューで管理する
- Continuation boundary: 次回収集で除外が持続し、対象外の記事に影響しなければ継続する。誤除外が見つかれば該当URLを一覧から外して再生成する

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 15/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **94/100** |

### Next Step

- Action: URL単位の人間除外一覧を検証してcollectorと公開feedに適用する
- Revisit when: 人間が誤除外を見つけた; 除外件数や更新頻度が増え、コードレビューで管理できなくなった

<!-- idea-gate:20260927t120000-malaysia-twice-daily-freshness -->
## Update at 05:00 and 17:00 MYT, publish as-of times, and distinguish expired guidance

- Record ID: `20260927t120000-malaysia-twice-daily-freshness`
- Evaluated: 2026-09-27T12:00:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 80/100
- Confidence: medium - The stale-alert issue is observed, but the quality and cost of twice-daily runs still need operational evidence.

### Idea Card

- Purpose: Provide Malaysia residents with useful news at morning and evening reading times without mistaking expired alerts for current guidance.
- First experience: Two daily runs publish one date page with an explicit update time and time-limited guidance marked by its target time.
- Scope and cost: Reuse the existing Jev and Groq workflow twice daily; inspect the first few artifacts and API usage; no new service.
- Continuation boundary: Keep two runs if publication stays accurate and cost acceptable; revert to one run or RSS-only if expiry handling or reliability regresses.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 15/20 |
| **Total** | **80/100** |

### Next Step

- Action: Add two MYT schedules and explicit as-of and expiry presentation, then verify the first runs.
- Revisit when: Expired weather or transport guidance is still shown as current.; Twice-daily Jev or Groq calls cause unacceptable costs or failures.; The evening run does not improve actionable coverage.

<!-- idea-gate:20260929t122050-meta-ads-adsuploader-blog -->
## Ads Uploader Blogを非公式ソースとして追加

- Record ID: `20260929t122050-meta-ads-adsuploader-blog`
- Evaluated: 2026-09-29T12:20:50Z
- Project: ysmsnsmr.github.io / Meta Ads Personal Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 82/100
- Confidence: medium - 利用目的と取得可能性は確認済みだが、継続的な有用性とHTML構造の安定性は未観測

### Idea Card

- Purpose: 同僚が勧めた広告運用ブログから、既存ソースにない具体的な変更と実務上の提案を学ぶ
- First experience: 新着記事が既存フィードの非公式カテゴリに出て、原文へ進める
- Scope and cost: 既存の週2回workflowに公開ブログ一覧の限定取得を追加し、1 run最大12件を処理する。追加契約はしない
- Continuation boundary: 有用な記事が継続して見つかり安全に取得できれば維持し、重複・誤掲載・アクセス制限が続けば停止する

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 14/20 |
| **Total** | **82/100** |

### Alternatives

- **SHRINK - 手動参照だけに留める:** 保守負担は最小だが、フィード上で発見できない
- **INTEGRATE - 既存の非公式フィードへ統合:** 新しい画面を設けず、既存のJev判定と注意表示を再利用する

### Next Step

- Action: 公開ブログ一覧の新着を安全に取り込み、非公式カテゴリの候補として既存workflowで検証する
- Revisit when: HTML構造変更やアクセス拒否で定例収集が止まる; 既存記事との重複または誤掲載が継続する

<!-- idea-gate:20261002t090000-malaysia-daily-20-item-budget-trial -->
## 朝1回更新とし、Jev掲載予算とGroq要約上限を20件へ増やす7日間試行

- Record ID: `20261002t090000-malaysia-daily-20-item-budget-trial`
- Evaluated: 2026-10-02T09:00:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **TRY**
- Score: 89/100
- Confidence: medium - 上限と重複しない候補の存在はartifactで確認できたが、16〜20件目の公開品質は実運用で未検証

### Idea Card

- Purpose: 日次ページを朝の一度の更新にまとめながら、読者に届ける記事の幅を広げる
- First experience: 03:45 MYTに1日1回実行し、Jev予算20件とGroq上限20件で7日分のページを公開する
- Scope and cost: 既存Malaysia News workflowのscheduleと上限を変更する。1日最大20件のGroq要約で、現行の2回実行・各12件の最大24件/日を下回る。新規サービスや依存関係は追加しない
- Continuation boundary: 16〜20件目の記事が読者価値を増やし、要約fallbackとvalidator結果が許容範囲なら継続する。低関連記事や品質劣化が目立てば元のscheduleと上限へ戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **89/100** |
- Trial limit: 7 calendar days; one scheduled run per day; Jev target 20; Groq request cap 20 per run
- Trial stop condition: Stop or revert if the added items are repeatedly low relevance, validator or fallback behavior regresses, or scheduled execution fails to publish reliably.

### Next Step

- Action: Set one 03:45 MYT schedule, raise the Jev target and Groq request cap to 20, then inspect the next seven daily artifacts.
- Revisit when: More than 15 articles consistently improve the daily page without diluting relevance; Jev or Groq failures, RSS fallback volume, or actual API cost increase beyond the observed baseline
- Supersedes: `20260927t120000-malaysia-twice-daily-freshness`

<!-- idea-gate:20261003t120700-malaysia-pickup-summary-preview -->
## TOPページのピックアップ3件に要約文を再表示する

- Record ID: `20261003t120700-malaysia-pickup-summary-preview`
- Evaluated: 2026-10-03T12:07:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 94/100
- Confidence: high - 対象表示と以前の実装がスクリーンショット・Git履歴の両方から確認できる

### Idea Card

- Purpose: 記事一覧で各記事の概要を読めるようにし、出典を開く前に内容を把握する
- First experience: TOPのピックアップ3カードで見出しの下に各記事の要約を1行表示する
- Scope and cost: 既存カードのHTML/CSSと表示テストのみを変更し、既存の1行省略を使う
- Continuation boundary: カードが読みやすく概要が役立てば継続し、表示が混雑する場合は要約表示だけを戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **94/100** |

### Next Step

- Action: TOPのピックアップカードに概要1行を再表示する
- Revisit when: カード内の情報量が増え、見出しや全体の一覧性を損なう; 見出しと概要の重複が継続して目立つ

<!-- idea-gate:20261003t150000-meta-ads-reading-first-list -->
## Replace the three-column Meta Ads update cards with a headline-first horizontal list

- Record ID: `20261003t150000-meta-ads-reading-first-list`
- Evaluated: 2026-10-03T15:00:00+08:00
- Project: ysmsnsmr.github.io / Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **TRY**
- Score: 93/100
- Confidence: medium - The mock is extensively checked, but production integration and real-content density still need regression tests and user observation.

### Idea Card

- Purpose: Make the feed easier for the owner and colleagues to scan and read.
- First experience: On the production feed, scan update headlines in a single-column list while retaining source/date context, search, filters, and favorites.
- Scope and cost: One reversible UI PR; change only the feed presentation and its tests. Keep URLs, data schemas, collection, publication, localization, and favorites behavior intact; no new service or recurring cost.
- Continuation boundary: Keep the layout if headlines are easier to scan without losing existing actions or mobile accessibility. Revert the layout if line-item density, navigation, or usability regresses.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **93/100** |
- Trial limit: One production UI PR and observation through one real content cycle; no paid services or data migrations.
- Trial stop condition: Do not merge if existing routes, filtering, favorites, accessibility, or mobile behavior regress; revert only the list presentation if the first real content cycle is harder to scan.

### Next Step

- Action: Implement the reviewed horizontal-list structure in an isolated branch and run the existing contract, functional, accessibility, and responsive UI checks.
- Revisit when: Real articles with long headlines or metadata make the list hard to scan on mobile or desktop.; Search, filters, favorites, locale routes, or detail navigation do not remain clear and accessible.

<!-- idea-gate:20261003-meta-ads-list-summary -->
## Show an available article summary on one line below its list headline

- Record ID: `20261003-meta-ads-list-summary`
- Evaluated: 2026-10-03T21:50:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 90/100
- Confidence: high - The requested first experience and required data are both present; only final visual fit needs verification.

### Idea Card

- Purpose: Help readers understand an update before opening its detail page
- First experience: Completed English and Japanese presentations show a single clipped summary line below the headline
- Scope and cost: A small UI-only change using existing published presentation data, with no new API calls or stored state
- Continuation boundary: Keep the display if it improves scanning without crowding the list; remove or adjust it if mobile readability suffers

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **90/100** |

### Next Step

- Action: Add a one-line summary to completed list items and verify it in English and Japanese at desktop and mobile widths.
- Revisit when: Readers report that the extra line makes the list harder to scan.

<!-- idea-gate:20261004t211500-malaysia-haze-followup-coverage -->
## 同日ヘイズの一般続報を代表記事へ整理し、Klang Valleyへの新しい影響は残す

- Record ID: `20261004t211500-malaysia-haze-followup-coverage`
- Evaluated: 2026-10-04T21:15:00+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 88/100
- Confidence: medium - 実データの重複は明確だが、新しいKlang Valley影響の意味判定は実APIで未検証

### Idea Card

- Purpose: 同じ状況を伝えるヘイズ記事が掲載20件の枠を圧迫しないようにする
- First experience: 同日の一般ヘイズ続報が代表1件になり、Klang Valleyへの新しい影響がある続報は別記事として残る
- Scope and cost: 既存Jev routing後のヘイズ候補に限り、追加Groq照合は1日1回・最大12候補。公開形式とAPIMS数値抽出は変更しない
- Continuation boundary: 初回実artifactで除外と保持の根拠を確認し、Klang Valley影響の取りこぼしがあればevent coverageを無効化して戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 16/20 |
| **Total** | **88/100** |

### Next Step

- Action: 既存event coverageスイッチの下で同日APIMSヘイズ続報だけを追加照合し、掲載予算前に安全に抑制する
- Revisit when: Klang Valleyへの新しい影響が誤って除外される; 一般続報が複数残り、枠圧迫が解消しない; 追加APIの失敗率や待機時間が日次運用に影響する

<!-- idea-gate:20261004-meta-ads-email-copy-button -->
## Copy email-ready plain text from the article detail page

- Record ID: `20261004-meta-ads-email-copy-button`
- Evaluated: 2026-10-04T21:24:26+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 94/100
- Confidence: high - The intended interaction and required data are specified; the change is local and reversible.

### Idea Card

- Purpose: Make a relevant update easy to share with a client by email
- First experience: Click one button to copy the displayed headline, available summary, original title, and source URL as readable plain text
- Scope and cost: A small English/Japanese detail-page UI change using existing feed fields, with no new API calls, storage, or paid service
- Continuation boundary: Keep the button if copied text is clear in email drafts; adjust or remove it if clients mistake AI summaries or unofficial sources for verified Meta statements

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 14/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **94/100** |

### Next Step

- Action: Add a copy button to English and Japanese detail pages, omit missing summaries, and verify the clipboard text and fallback behavior.
- Revisit when: A colleague finds that the copied text needs different labels or spacing in their email client.

<!-- idea-gate:20261010-meta-ads-developer-blog-promotion -->
## Promote verified Meta for Developers blog articles discovered in existing unofficial RSS

- Record ID: `20261010-meta-ads-developer-blog-promotion`
- Evaluated: 2026-10-09T23:48:49Z
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 84/100
- Confidence: medium - The URL family has real examples, but GitHub Actions fetch reliability and production metadata consistency remain untested.

### Idea Card

- Purpose: Recover relevant official Developer Blog announcements that the current Meta for Business News URL rule misses.
- First experience: A production run records a verified Developer Blog candidate or a safe rejection without interrupting the existing feed.
- Scope and cost: One URL family from the existing Jon Loomer and Social Media Today RSS origins; capped official-page fetches, existing Jev and presentation paths, no new account or source crawl.
- Continuation boundary: Keep it if verified relevant articles appear without false promotions or collection failures; disable this discovered source if the page format or access proves unreliable.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **84/100** |

### Next Step

- Action: Add one strictly validated Developer Blog discovered source from the two existing RSS origins, run tests and CI, then observe the first production artifact.
- Revisit when: Official-page fetches or publication dates repeatedly fail in GitHub Actions.; A page is promoted without reliable article identity or an independently verified announcement date.; The added candidates create disproportionate Jev or presentation work.

<!-- idea-gate:20261012t183524-malaysia-air-quality-role-split -->
## Separate official air-quality observations and forecasts from ordinary haze-impact news

- Record ID: `20261012t183524-malaysia-air-quality-role-split`
- Evaluated: 2026-10-12T18:35:24+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 83/100
- Confidence: medium - The need and official sources are clear; usefulness of a link-only entry point is not yet observed.

### Idea Card

- Purpose: Let the owner quickly check Klang Valley air quality without building a fragile haze-specific news summary system.
- First experience: A compact route to official observations and forecasts, clearly labelled as different information types.
- Scope and cost: Two static official links in existing pages; no API ingestion, new model calls, data retention, or recurring review.
- Continuation boundary: Observe the published page for several days; retain only if the links are useful and unambiguous, otherwise remove them.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 14/20 |
| **Total** | **83/100** |

### Alternatives

- **SHRINK - Official links first:** Link to observations and forecasts without reproducing dynamic values or maintaining a seasonal data collector.

### Next Step

- Action: Add clearly separated official-source links to the existing index and day page, and test their rendering.
- Revisit when: Links are unused or overwhelm the news page.; A verified official machine-readable source and a real need justify a time-stamped local snapshot.

<!-- idea-gate:20261012t190100-meta-ads-early-twice-weekly -->
## Start the existing Tuesday and Friday collection at 00:17 Malaysia time

- Record ID: `20261012t190100-meta-ads-early-twice-weekly`
- Evaluated: 2026-10-12T19:01:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **TRY**
- Score: 90/100
- Confidence: medium - The previous delays are measured, but GitHub does not guarantee future schedule timing.

### Idea Card

- Purpose: Have the updated feed visible by 08:00 Malaysia time on Tuesday and Friday.
- First experience: The first scheduled Tuesday and Friday runs publish their feed before 08:00 Malaysia time.
- Scope and cost: Change one cron entry in the existing workflow; observe four scheduled runs over two weeks, with no additional runs or paid services.
- Continuation boundary: Keep the schedule if the four runs publish by 08:00; reassess the trigger or publishing path if a run misses the target.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **90/100** |
- Trial limit: Four scheduled runs through 2026-10-23; no extra scheduled execution or spending.
- Trial stop condition: After four runs, compare Pages deployment and live feed times with the 08:00 MYT goal.

### Next Step

- Action: Change the existing cron to 17 16 * * 1,4 and inspect the next four scheduled runs.
- Revisit when: A run or its Pages deployment misses 08:00 MYT.; The earlier source snapshot proves too stale for readers.

<!-- idea-gate:20261013t193800-meta-ads-article-link-discovery -->
## Discover existing eligible Meta official article links from unofficial article pages

- Record ID: `20261013t193800-meta-ads-article-link-discovery`
- Evaluated: 2026-10-13T19:38:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **TRY**
- Score: 84/100
- Confidence: medium - The gap and implementation boundary are clear; useful-link yield and external-page reliability remain unmeasured.

### Idea Card

- Purpose: Find official Meta articles that are linked in unofficial article pages but absent from RSS descriptions.
- First experience: A bounded run discovers an eligible Business News or Developer Blog link in an article page while leaving Meta Help outside promotion.
- Scope and cost: Only existing unofficial RSS sources, capped page fetches per run, no new paid service, no raw body persistence, and no new UI or official URL categories.
- Continuation boundary: Keep if eligible links are found without harming collection reliability; disable if page fetches repeatedly fail, add excessive latency, or produce no useful links.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 15/20 |
| **Total** | **84/100** |
- Trial limit: At most 10 article-page fetches per unofficial source per run, using existing source response limits and no paid API.
- Trial stop condition: After two scheduled runs, review page-fetch outcomes and eligible-link yield; disable if reliability or latency worsens.

### Next Step

- Action: Add capped, best-effort article-page link extraction for the existing unofficial RSS sources, retain existing official-page validation, and test failures and exclusions.
- Revisit when: Two scheduled runs produce no eligible new links.; Article-page fetching adds meaningful latency or causes repeated fetch failures.

<!-- idea-gate:20261014t120000-meta-official-references -->
## Show validated Meta reference links found in unofficial articles without promoting the article or undated Help pages to news

- Record ID: `20261014t120000-meta-official-references`
- Evaluated: 2026-10-14T12:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 84/100
- Confidence: medium - The desired experience is clear, but live Meta Help page availability varies.

### Idea Card

- Purpose: Let readers verify Meta-owned reference material cited by an unofficial article
- First experience: An unofficial article detail page shows a Meta Help link found in its article body, alongside its original source link
- Scope and cost: Reuse bounded article-page fetching; store only a small allowlisted set of canonical URLs; no new API, model request, or account
- Continuation boundary: Keep if references are trustworthy and useful; remove the section if links are misleading or recurring maintenance grows

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **84/100** |

### Next Step

- Action: Add allowlisted reference URLs to state/feed and render them only on unofficial detail pages.
- Revisit when: References routinely fail to open or imply an endorsement of the unofficial article.

<!-- idea-gate:20261014t120517-malaysia-current-day-weather-policy -->
## Current-day validity for short-lived weather and Klang Valley-only previous-day haze actions

- Record ID: `20261014t120517-malaysia-current-day-weather-policy`
- Evaluated: 2026-10-14T12:05:17+08:00
- Project: ysmsnsmr.github.io / Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 87/100
- Confidence: medium - The failure is reproduced, but RSS truncation makes recall of multi-region Klang Valley actions uncertain.

### Idea Card

- Purpose: Keep morning Malaysia News useful without presenting expired weather notices as current or carrying irrelevant haze actions forward.
- First experience: One daily run retains only verifiably current short-term weather and dated Klang Valley haze actions.
- Scope and cost: A narrow selector/publication check, focused tests and artifact observation; no new paid API or screen.
- Continuation boundary: Continue if replay and one live artifact show correct inclusion/exclusion; roll back if valid local notices are lost or stale guidance appears.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 12/15 |
| `ownership_and_reversibility` | 16/20 |
| **Total** | **87/100** |

### Alternatives

- **SHRINK - Only reject expired warnings:** Leaves ambiguous same-day validity and outside-region haze carryover unresolved.

### Next Step

- Action: Implement a narrow evidence-based gate shared by legacy and Jev candidate pools, then replay the observed artifact.
- Revisit when: A current Klang Valley action is repeatedly missed because the RSS preview omits its location.; A stale weather notice or relative target day is still displayed after publication.

<!-- idea-gate:20261017-otabe-public-slot -->
## 友人がブラウザで開ける食材スロットを静的公開する

- Record ID: `20261017-otabe-public-slot`
- Evaluated: 2026-10-17T12:00:00+08:00
- Project: ysmsnsmr.github.io / 今日のおたべ！
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 88/100
- Confidence: medium - 目的と最小体験は明確だが、友人の実機フィードバックと正式な文言は未確認

### Idea Card

- Purpose: 友人同士で身内ネタの食材スロットを気軽に楽しむ
- First experience: スマホでURLを開きSTARTから停止・結果表示まで一回遊べる
- Scope and cost: 静的ページ1枚、既存GitHub Pages、追加費用と個人データ保存なし
- Continuation boundary: 実機で友人が遊べれば一区切り。追加演出は反応と画像使用許可を得てから判断

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **88/100** |

### Next Step

- Action: 新しい静的ページを作り、既存GitHub Pagesで公開してURLを検証する
- Revisit when: 友人の反応を得て演出を追加する場合; 友人の画像を利用する許可を得た場合

<!-- idea-gate:20261026t184336-malaysia-news-location-map -->
## 日別ニュースから記事の地域を共通地図で確認する

- Record ID: `20261026t184336-malaysia-news-location-map`
- Evaluated: 2026-10-26T18:43:36+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 86/100
- Confidence: medium - 実装経路は明確だが、日々の地名カバレッジと表示の使いやすさは運用観察が必要

### Idea Card

- Purpose: 記事に出る州や地域がマレーシアのどこにあるか分かるようにする
- First experience: 日別ページの記事内の地名から共通地図を開き、地図から記事へ戻れる
- Scope and cost: 既存の静的ページと確認済みの地名一覧だけを使い、追加の有料APIを使わない
- Continuation boundary: 曖昧な地名や位置の誤表示が増える場合は地名一覧を見直すか表示を止める

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **86/100** |

### Next Step

- Action: 日別ページに共通地図と記事への相互リンクを実装する
- Revisit when: 地名の誤結合が見つかる; 表示対象外の地名が頻繁に必要になる; 地図の読み込みやモバイル表示が本文の閲覧を妨げる

<!-- idea-gate:20261027-meta-ads-cloudflare-mirror-trial -->
## Cloudflare Pagesへの限定公開と社内到達性の検証

- Record ID: `20261027-meta-ads-cloudflare-mirror-trial`
- Evaluated: 2026-10-27T18:59:12+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **TRY**
- Score: 77/100
- Confidence: medium - 既存サイトの構成は確認済みだが、社内からの閲覧と自動更新は未実証。

### Idea Card

- Purpose: 会社PCからMeta Ads更新情報を確認できる配信経路を試す
- First experience: 公開ファイルだけのCloudflare複製で日英表示と詳細を開く
- Scope and cost: 既存無料枠で1回の限定実験、追加課金なし、現行サイトと収集設定は維持
- Continuation boundary: 社内到達性と更新反映を確認し、利用不能や運用負担が大きければ配信停止

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 9/15 |
| `expected_outcome` | 10/15 |
| `scope_and_fit` | 12/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **77/100** |
- Trial limit: 1サイト・無料枠・追加課金なし
- Trial stop condition: 日英詳細・配信範囲・更新反映を確認し、社内到達性の結果を待つ

### Next Step

- Action: 公開対象を限定したnoindexの複製を作成し、GitHub Pagesとは独立に検証する。
- Revisit when: 社内PCでアクセスできない; 自動更新が反映されない; 無料枠や管理負担が許容範囲を超える

<!-- idea-gate:20261028t101800-malaysia-news-term-explanations -->
## 日別記事の用語に短い説明を付ける

- Record ID: `20261028t101800-malaysia-news-term-explanations`
- Evaluated: 2026-10-28T10:18:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 82/100
- Confidence: medium - 記事中の必要性は確認できるが、表示の使いやすさは運用観察が必要

### Idea Card

- Purpose: 記事中の分かりにくい用語を読みながら確認する
- First experience: 少数の用語を押すと短い説明が開く
- Scope and cost: 既存ページに3語の手動辞書を追加し、追加APIを使わない
- Continuation boundary: 説明が邪魔になったり辞書の維持が負担になれば対象を見直す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **82/100** |

### Next Step

- Action: 日別記事に少数の用語説明を追加して操作を検証する
- Revisit when: 説明が重複する; 地名リンクと混同する; 辞書の維持が負担になる

<!-- idea-gate:20261028-malaysia-cloudflare-public-mirror -->
## Cloudflare PagesでMalaysia Newsを公開する

- Record ID: `20261028-malaysia-cloudflare-public-mirror`
- Evaluated: 2026-10-28T10:54:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 82/100
- Confidence: medium - 静的ファイルは再利用できるがCloudflare側の初期設定と自動更新は未確認

### Idea Card

- Purpose: 既存のMalaysia NewsをCloudflareからも閲覧できるようにする
- First experience: 一覧、日別記事、地図、MarkdownをCloudflare版で開く
- Scope and cost: 公開済みニュースファイルだけを別のPagesプロジェクトで配信し、追加の有料APIを使わない
- Continuation boundary: 更新が反映されないか運用負担が大きければCloudflare側の自動配信を停止する

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **82/100** |

### Next Step

- Action: ニュース用の限定ビルドを作成しCloudflare Pagesで公開と自動更新を確認する
- Revisit when: 定期更新が反映されない; 配信費用や運用負担が許容範囲を超える; 地図など外部資産が表示されない

<!-- idea-gate:20261028-malaysia-post-markdown -->
## 日次Markdownから投稿用Markdownを生成

- Record ID: `20261028-malaysia-post-markdown`
- Evaluated: 2026-10-28T12:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 80/100
- Confidence: medium - 入力形式は確認済み、投稿先への貼り付けは未検証

### Idea Card

- Purpose: noteやSubstack向けに読みやすく転用する
- First experience: 1日分を出典リンク付きで変換
- Scope and cost: 手動のローカル変換、外部APIや自動公開なし
- Continuation boundary: 表示や出典保持を確認し、合わなければ停止

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 16/20 |
| **Total** | **80/100** |

### Next Step

- Action: 既存Markdownを変更しない手動変換を実装
- Revisit when: 投稿先で書式が維持されない; 原文情報を保持できない

<!-- idea-gate:20261031t120000-meta-undated-official-build -->
## Discover official Meta pages without publication dates

- Record ID: `20261031t120000-meta-undated-official-build`
- Evaluated: 2026-10-31T12:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 73/100
- Confidence: medium - One help page has been verified; other help pages may have different metadata or access restrictions.

### Idea Card

- Purpose: Include useful official Meta information even when it has no publication date.
- First experience: Determine whether an undated official article or help page can be safely identified and displayed.
- Scope and cost: Read-only checks of representative pages, without API or publication changes.
- Continuation boundary: Proceed to a narrowly scoped implementation once page identity and display behavior are clear.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 16/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 9/15 |
| `expected_outcome` | 11/15 |
| `scope_and_fit` | 10/15 |
| `ownership_and_reversibility` | 15/20 |
| **Total** | **73/100** |

### Next Step

- Action: Implement undated Business News and narrowly scoped numeric Business Help discovery with clearly labelled observation dates.
- Revisit when: Reconsider if unrelated documents dominate, identity cannot be verified, or the source cannot be fetched.

<!-- idea-gate:20261101-malaysia-daily-page-cleanup -->
## 日別ページの重複表示整理と常時地図・先頭移動

- Record ID: `20261101-malaysia-daily-page-cleanup`
- Evaluated: 2026-11-01T10:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 86/100
- Confidence: high - 希望する変更と既存経路が明確

### Idea Card

- Purpose: 長い日別ニュースを読みやすくし場所と先頭へ移動しやすくする
- First experience: 日別ページで地図が表示されスクロール後に先頭へ戻れる
- Scope and cost: 既存rendererと静的JSの変更、追加料金なし
- Continuation boundary: PCとスマートフォンで確認し読みやすさを損ねれば戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **86/100** |

### Next Step

- Action: 日別rendererと地図JSを変更しPCとモバイルで確認
- Revisit when: 地図の初期読込で操作性が悪化する; 先頭移動ボタンが記事を隠す

<!-- idea-gate:20261101t150000-meta-ads-product-tags -->
## Find current updates by product and feature tags

- Record ID: `20261101t150000-meta-ads-product-tags`
- Evaluated: 2026-11-01T15:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 82/100
- Confidence: medium - Purpose is clear; deterministic title matching has not been evaluated against all topics.

### Idea Card

- Purpose: Find product and feature updates when explaining them to clients.
- First experience: Select Meta Muse or Meta One on the home page or tag directory to see matching current articles.
- Scope and cost: Use a small fixed bilingual tag catalog and existing published feed; no account, external API, or new model calls.
- Continuation boundary: Keep if useful; refine terms when omissions or irrelevant results are noticed; remove the static pages and filter if unused.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 12/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **82/100** |

### Next Step

- Action: Add the fixed catalog, major tags and tag directory to the existing bilingual static feed, and verify filtering and deployment.
- Revisit when: Tag matching misses useful updates or groups irrelevant content.

<!-- idea-gate:20261103-malaysia-home-production -->
## 最新の日別まとめをTOPにし過去一覧へ遷移

- Record ID: `20261103-malaysia-home-production`
- Evaluated: 2026-11-03T18:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 87/100
- Confidence: high - 承認済みモックと既存生成・配布経路を確認済み

### Idea Card

- Purpose: 最新ニュースと公式大気情報に直接アクセスし過去記事にも移動できるようにする
- First experience: TOPに最新日別記事と大気情報、過去一覧へのリンクを表示
- Scope and cost: 既存の静的生成とCloudflare配布を変更し、追加課金なし
- Continuation boundary: 公開後に導線と日々の更新を確認し、使いにくさやリンク不具合があれば見直す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **87/100** |

### Next Step

- Action: 生成と配布を更新し自動更新と両公開先の導線を検証
- Revisit when: 最新記事が自動更新されない; 既存リンクや地図が動かない; 過去記事への移動が分かりにくい

<!-- idea-gate:20261107-meta-ads-header-order -->
## Reorder the header and unofficial information notice

- Record ID: `20261107-meta-ads-header-order`
- Evaluated: 2026-11-07T12:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 84/100
- Confidence: medium - The layout issue is visible; usability after deployment is not yet observed.

### Idea Card

- Purpose: Make the feed title, controls and source caveat easier to understand.
- First experience: See the title first and a concise caveat near the filters.
- Scope and cost: One reversible bilingual static UI change, no new service.
- Continuation boundary: Keep if readable on desktop and mobile; otherwise revert.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 16/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **84/100** |

### Next Step

- Action: Reorder existing elements and verify both locales.
- Revisit when: The notice becomes difficult to find or the new layout is unclear.

<!-- idea-gate:20261107-meta-ads-simple-search -->
## Simplify search to keyword and product tags

- Record ID: `20261107-meta-ads-simple-search`
- Evaluated: 2026-11-07T12:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 88/100
- Confidence: high - The requested scope and visual intent are explicit.

### Idea Card

- Purpose: Reduce clutter and find updates through search and tags.
- First experience: See only the search field and featured tags instead of source filters.
- Scope and cost: A reversible bilingual UI and filter removal; no new service or data.
- Continuation boundary: Keep unless users need source filtering again; restore through a separate change if needed.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **88/100** |

### Next Step

- Action: Remove source filters and verify search, tags, return links and both locales.
- Revisit when: Users need source-based filtering again.

<!-- idea-gate:20261107-meta-ads-summary-search -->
## Search published AI summaries as well as headlines

- Record ID: `20261107-meta-ads-summary-search`
- Evaluated: 2026-11-07T12:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 89/100
- Confidence: high - The requested outcome and existing data are clear; real-world result quality remains to be observed.

### Idea Card

- Purpose: Find relevant articles even when the keyword appears only in a summary.
- First experience: A keyword in an available English or Japanese summary returns the article.
- Scope and cost: Reuse existing public presentation fields; no extra AI calls, services, or saved data.
- Continuation boundary: Keep if useful and relevant; revert or narrow if matching is confusing.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **89/100** |

### Next Step

- Action: Reuse the published tag text selection for search and verify both locales and partial summaries.
- Revisit when: Search results become misleading or users request locale-specific matching.

<!-- idea-gate:20261107-meta-ads-all-tags-home -->
## Show all retained tags on the feed home page

- Record ID: `20261107-meta-ads-all-tags-home`
- Evaluated: 2026-11-07T12:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 87/100
- Confidence: high - The requested scope and existing tag interaction are clear.

### Idea Card

- Purpose: Access all relevant tags directly and remove tags the owner no longer wants.
- First experience: See the complete revised tag list on the home page and select any tag.
- Scope and cost: A reversible client-side catalog and layout adjustment; no extra service or saved data.
- Continuation boundary: Keep while the list is readable; reconsider layout if the catalog grows.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **87/100** |

### Next Step

- Action: Update the fixed catalog and render the retained tags on TOP; verify responsive behavior.
- Revisit when: The tag list grows enough to crowd the home page.

<!-- idea-gate:20261116-malaysia-disaster-display-build -->
## Group concrete natural disaster impacts for display, prioritizing Klang Valley representatives

- Record ID: `20261116-malaysia-disaster-display-build`
- Evaluated: 2026-11-16T10:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 83/100
- Confidence: medium - Display intent is approved; semantic classification still requires live observation.

### Idea Card

- Purpose: Reduce disaster coverage visual dominance while preserving every selected article.
- First experience: Show up to three representative headlines, remaining disaster impacts in a disclosure, and working map/deep links.
- Scope and cost: Existing static renderer plus one daily Luna classification call; no selector, summary contract, or article budget changes.
- Continuation boundary: Owner Yas reviews public output; remove display metadata to roll back if classification or grouping harms readability.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **83/100** |

### Next Step

- Action: Implement optional display-only metadata and renderer disclosures with fail-open behavior.
- Revisit when: Disaster policy articles are repeatedly grouped incorrectly.; Non-Klang Valley locations are repeatedly prioritized as Klang Valley.; Daily classification cost or failures become disproportionate.

<!-- idea-gate:20261118-malaysia-home-screen-icons -->
## Provide recognizable home-screen shortcut icons on phones and tablets

- Record ID: `20261118-malaysia-home-screen-icons`
- Evaluated: 2026-11-18T09:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 89/100
- Confidence: high - Standard static metadata addresses the request without new operational responsibilities; physical-device appearance still requires owner confirmation.

### Idea Card

- Purpose: Recognize the news site quickly on the owner's phone and tablet home screens.
- First experience: A coherent green MY news icon, touch icons and manifest work on both hosts.
- Scope and cost: Static icons, head metadata and manifest only; no notifications, service worker, offline caching or recurring cost.
- Continuation boundary: Owner reviews actual device appearance; revert metadata or replace image assets if unsatisfactory.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **89/100** |

### Next Step

- Action: Add static icon assets and metadata; verify dimensions, hosting paths and browser loading before publication.
- Revisit when: Physical-device shortcut appearance is not legible or cached icons do not update.

<!-- idea-gate:20261118-meta-ads-home-screen-icon -->
## Provide recognizable home-screen shortcut icons for phones and tablets

- Record ID: `20261118-meta-ads-home-screen-icon`
- Evaluated: 2026-11-18T10:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 84/100
- Confidence: medium - The need and low-risk scope are clear; actual home-screen behavior varies by browser and device.

### Idea Card

- Purpose: Make the feed easy and pleasant to recognize on phone and tablet home screens.
- First experience: An existing feed shortcut uses a distinctive feed icon on a supported mobile browser.
- Scope and cost: Static local assets and localized browser metadata only; no paid service, accounts, tracking, notifications, or offline feature.
- Continuation boundary: Keep while useful; remove or adjust metadata and assets if browser behavior or appearance is unsatisfactory.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **84/100** |

### Next Step

- Action: Create a recognizable icon and wire it to both locale routes and mirror assets, then test without changing feed behavior.
- Revisit when: The icon is unclear on real devices or browser installation behavior changes.

<!-- idea-gate:20261119-malaysia-statements-display -->
## Group political and administrative statements in the existing display classification

- Record ID: `20261119-malaysia-statements-display`
- Evaluated: 2026-11-19T09:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: medium - Display behavior is established; the boundary between general statements and concrete decisions requires a real-data check.

### Idea Card

- Purpose: Keep political statements available without crowding out concrete news.
- First experience: Up to three statement headlines, remaining headlines collapsed, every article and source retained.
- Scope and cost: Extend the existing single Luna classification request and renderer; no extra API calls, selector changes, summary regeneration or publication-budget changes.
- Continuation boundary: Owner Yas reviews real output; revert grouping metadata if concrete policy decisions are repeatedly misclassified.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **85/100** |

### Next Step

- Action: Extend the shared label enum and render disclosures; verify a saved news day with one artifact-only classification call before publication.
- Revisit when: Actionable decisions or disaster information are repeatedly grouped as statements.; Grouping does not improve readability.

<!-- idea-gate:20261120-malaysia-40-item-budget -->
## Raise the existing selection and summary budgets from 30 to 40 on the next update

- Record ID: `20261120-malaysia-40-item-budget`
- Evaluated: 2026-11-20T09:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: high - This is a reversible parameter change with focused boundary tests; the next real 40-item scheduled artifact remains to be observed.

### Idea Card

- Purpose: Allow more relevant news to receive summaries each day.
- First experience: Next scheduled update can select and summarize up to 40 eligible articles.
- Scope and cost: Existing budget constants and workflow configuration only; up to ten additional article generations, unchanged per-article limits and one shared display classification call.
- Continuation boundary: Owner reviews duration, cost and output quality; revert the coordinated caps to 30 if unsuitable. Existing published news is not regenerated.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **85/100** |

### Next Step

- Action: Align all production budgets at 40, test 40/41 boundaries and fallback behavior, and merge without rerunning publication.
- Revisit when: Runtime or cost becomes disproportionate.; Lower-priority news weakens the reading experience.

<!-- idea-gate:20261121-malaysia-public-impact-fires -->
## Align relevance and display policies for fires with concrete public effects

- Record ID: `20261121-malaysia-public-impact-fires`
- Evaluated: 2026-11-21T12:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: medium - The policy gap is verified; real-model selection accuracy is not established by mocked fixtures.

### Idea Card

- Purpose: Avoid missing fire news that changes residents' actions or access to services.
- First experience: Selection and display both explicitly cover evacuation, road closures, power interruption and harmful smoke caused by fires.
- Scope and cost: Extend existing prompts and display label, add focused fixtures; no extra model calls or budget changes.
- Continuation boundary: Owner Yas reviews subsequent artifacts; revert this policy change if isolated incidents crowd out useful news. Stop implementation after tests and CI pass.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **85/100** |

### Next Step

- Action: Update existing relevance and display policies, retain conservative uncertainty handling, test and deploy the scoped change.
- Revisit when: Isolated fires begin receiving disproportionate coverage.; Supplied RSS snippets omit the public effects needed for classification.

<!-- idea-gate:20261121-malaysia-50-item-budget -->
## Raise the existing selection and summary budgets from 40 to 50 on the next update

- Record ID: `20261121-malaysia-50-item-budget`
- Evaluated: 2026-11-21T15:30:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: high - This is a reversible parameter change with focused boundary tests; actual 50-item runtime and quality remain to be observed.

### Idea Card

- Purpose: Allow more relevant news to receive summaries each day.
- First experience: The next scheduled update can select and summarize up to 50 eligible articles.
- Scope and cost: Existing budget constants and workflow configuration only; up to ten additional article generations, unchanged per-article limits and one shared display classification call.
- Continuation boundary: Owner Yas reviews runtime, cost and output quality; revert coordinated caps to 40 if unsuitable. Stop after tests, CI and main integration; do not regenerate existing published news.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **85/100** |

### Next Step

- Action: Align production budgets at 50, test 50/51 boundaries and configuration fallback, then merge without rerunning publication.
- Revisit when: Runtime or cost becomes disproportionate.; Lower-priority news weakens the reading experience.
- Supersedes: `20261120-malaysia-40-item-budget`

<!-- idea-gate:20261123-meta-ads-section-jumps -->
## Jump between existing article sections

- Record ID: `20261123-meta-ads-section-jumps`
- Evaluated: 2026-11-23T00:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 90/100
- Confidence: high - Native links target existing sections without a new dependency

### Idea Card

- Purpose: Avoid scrolling through long lists manually
- First experience: Jump to either visible section and return to the top
- Scope and cost: Native fragment links and local styles; no service or data changes
- Continuation boundary: Keep if useful; remove links if they clutter the page

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **90/100** |

### Next Step

- Action: Add and test navigation for both languages
- Revisit when: Navigation crowds the mobile layout

<!-- idea-gate:meta-ads-production-typography -->
## Apply approved font mock to production

- Record ID: `meta-ads-production-typography`
- Evaluated: 2026-11-24T00:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 88/100
- Confidence: high - Shared stylesheet limits scope and fallback remains available

### Idea Card

- Purpose: Use consistent Japanese and Latin typography
- First experience: Production feed uses Inter and Noto Sans JP
- Scope and cost: Shared stylesheet only; no paid service or collection changes
- Continuation boundary: Yas can revert the stylesheet if typography or loading disappoints

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **88/100** |

### Next Step

- Action: Verify font loading and publish the stylesheet change
- Revisit when: Font availability or layout degrades

<!-- idea-gate:meta-ads-recent-topic-tags -->
## Add three recurring topics from the November feed

- Record ID: `meta-ads-recent-topic-tags`
- Evaluated: 2026-11-24T00:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 87/100
- Confidence: high - Current articles demonstrate overlap within each topic

### Idea Card

- Purpose: Find related updates faster
- First experience: Filter multiple existing articles by a specific topic
- Scope and cost: Three reversible bilingual catalog entries; no new API
- Continuation boundary: Yas can prune tags if they become noisy

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 16/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **87/100** |

### Next Step

- Action: Add three specific tags and test matches and nonmatches
- Revisit when: Tags become noisy or one-off

<!-- idea-gate:20261125-meta-ads-headline-translations-backend -->
## Three-language headline translation backend without public UI

- Record ID: `20261125-meta-ads-headline-translations-backend`
- Evaluated: 2026-11-25T18:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **TRY**
- Score: 81/100
- Confidence: medium - The scope is clear, while production translation quality and running costs remain unmeasured.

### Idea Card

- Purpose: Explore making article headlines accessible in Chinese, Spanish and Korean.
- First experience: Validate independent headline translation and failure handling without changing existing English or Japanese output.
- Scope and cost: Backend contract and offline tests only; no scheduled generation, publication or paid live calls.
- Continuation boundary: Only consider display and recurring execution after the contract and offline tests pass and the owner approves the next step.

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 16/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **81/100** |
- Trial limit: Backend contract and tests, no paid calls or public UI.
- Trial stop condition: Stop after offline validation and preserve the existing production path.

### Next Step

- Action: Implement an isolated, opt-in generation contract and test failures and English/Japanese compatibility.
- Revisit when: Review translation quality, cost, publication and scheduling before enabling them.

<!-- idea-gate:20261126-meta-ads-multilingual-production -->
## Publish three translated headline views

- Record ID: `20261126-meta-ads-multilingual-production`
- Evaluated: 2026-11-26T09:00:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 80/100
- Confidence: medium - Live generation worked, but only three articles were evaluated.

### Idea Card

- Purpose: Help readers scan headlines in three additional languages
- First experience: Select a language, open English detail, and return to the selected list
- Scope and cost: Headlines only; at most nine new translations per existing collection run
- Continuation boundary: Keep English fallback and allow generation to be disabled independently

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 16/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 16/20 |
| **Total** | **80/100** |

### Next Step

- Action: Integrate bounded generation and headline-only views
- Revisit when: Pause generation if cost, errors or translation quality become problematic.
- Supersedes: `20261125-meta-ads-headline-translations-backend`

<!-- idea-gate:20261205-malaysia-publish-recovery -->
## Explicit same-day publication recovery

- Record ID: `20261205-malaysia-publish-recovery`
- Evaluated: 2026-12-05T00:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: high - Existing production pipeline and Git publication can be reused

### Idea Card

- Purpose: Recover missed morning issues
- First experience: Owner can dispatch on main with today's MYT date when missing
- Scope and cost: Reuse production pipeline only on demand; no recurring jobs
- Continuation boundary: Owner Yas reviews first use; revert workflow change if unsuitable

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 19/20 |
| **Total** | **85/100** |

### Next Step

- Action: Test and merge; do not trigger publication for verification
- Revisit when: Recovery is needed frequently or dispatcher availability is insufficient

<!-- idea-gate:20261217-malaysia-related-display -->
## Keep related articles and fold them for reading

- Record ID: `20261217-malaysia-related-display`
- Evaluated: 2026-12-17T12:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: medium - Semantic grouping is probabilistic and must preserve fallback

### Idea Card

- Purpose: Reduce visually repetitive news without losing articles or attribution
- First experience: Related articles remain intact behind disclosures
- Scope and cost: Disable event-based omission; classify relatedness for presentation; no new publication targets
- Continuation boundary: Owner reviews first production artifacts and can revert changes if grouping is misleading

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **85/100** |

### Next Step

- Action: Implement selection and display grouping; test and observe
- Revisit when: Incorrect grouping makes independent reporting difficult to find; Operational cost or failures become excessive

<!-- idea-gate:20261226t110000-malaysia-edition-reader -->
## Local reader

- Record ID: `20261226t110000-malaysia-edition-reader`
- Evaluated: 2026-12-26T11:00:00+08:00
- Project: Malaysia News
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 84/100
- Confidence: medium - Owner tried and explicitly adopted the mock; existing rendering and editorial data are retained.

### Idea Card

- Purpose: Scan headlines
- First experience: Select and read a story
- Scope and cost: One hour local only, no paid API
- Continuation boundary: Stop after desktop and mobile checks

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 10/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **84/100** |

### Next Step

- Action: Integrate the approved reader on the production home only.
- Revisit when: Revert the home enhancement if browsing or direct article links regress.

## Publish the approved split reader layout

- Record ID: `20261226t212154-meta-ads-reader`
- Evaluated: 2026-12-26T21:21:54+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 86/100
- Confidence: medium - 閲覧目的は明確、運用後の使い勝手は未検証

### Idea Card

- Purpose: クライアントに紹介する記事を効率的に探す
- First experience: 一覧を離れずに記事の要約と原文を確認
- Scope and cost: 既存静的UIのみ。追加API・定期処理なし
- Continuation boundary: PCとスマホの閲覧経路が維持できる場合のみ公開

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 11/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **86/100** |

### Next Step

- Action: 既存詳細を再利用し、壊れる場合はレイアウトの変更を戻す。
- Revisit when: 一覧への復帰・共有に不便がある; デスクトップの動作が重い

<!-- idea-gate:20261228t202154-meta-reader-all-locales -->
## Extend the split reader to the three translated headline editions

- Record ID: `20261228t202154-meta-reader-all-locales`
- Evaluated: 2026-12-28T20:21:54+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 87/100
- Confidence: high - 既存の詳細URLと同一サイトのペインを再利用できる

### Idea Card

- Purpose: 言語によらず同じ一覧操作を使えるようにする
- First experience: 現地語の記事一覧から英語詳細を右ペインに表示
- Scope and cost: 既存の静的UIのみ。翻訳生成・API・定期実行の追加なし
- Continuation boundary: 3言語のPCとスマホの遷移テストに通る場合に公開

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 12/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **87/100** |

### Next Step

- Action: 既存のペインを3言語に有効化し、英語注釈と携帯の復帰を検証する。
- Revisit when: 一覧への復帰や言語切替に回帰があれば変更を戻す

<!-- idea-gate:20261229t223538-meta-tally -->
## 静的改善掲示板とTally受付の分離

- Record ID: `20261229t223538-meta-tally`
- Evaluated: 2026-12-29T22:35:38+00:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 78/100
- Confidence: medium - 表示は試せるが実運用は未検証

### Idea Card

- Purpose: 改善状況を共有
- First experience: 掲示板を開いて状況を確認
- Scope and cost: サイト管理者による手動更新、追加費用なし
- Continuation boundary: 管理負担が大きければ入口を撤去

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 16/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 10/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **78/100** |

### Next Step

- Action: 管理者が選んだ要望のみ掲載しURL未設定時は受付停止
- Revisit when: 本番と実受付は別途承認

<!-- idea-gate:20261230t184600-meta-tally-public -->
## 改善掲示板の本番公開とTally受付

- Record ID: `20261230t184600-meta-tally-public`
- Evaluated: 2026-12-30T18:46:00+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 78/100
- Confidence: medium - 送受信と導線は確認済み。投稿量と運用負担は未確認。

### Idea Card

- Purpose: 利用者から改善要望を受け、対応状況を知らせる
- First experience: サイトの改善掲示板からTallyへ送り、運営者が受信する
- Scope and cost: 追加の有料サービスなし。受付はTally、掲載は運営者が手動で確認した要約のみ
- Continuation boundary: 負担や迷惑投稿が増えたら受付を停止できる

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 16/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 10/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **78/100** |

### Next Step

- Action: 回帰テストとPR CIを確認して掲示板を公開し、公開URLで導線を確認する。
- Revisit when: 迷惑投稿が増えたらTally受付を停止; 手動確認の負担が増えたら公開項目を絞る
- Supersedes: `20261229t223538-meta-tally`

<!-- idea-gate:20270101t072754-engineering-production -->
## 既存定期収集へのEngineering at Meta取り込み

- Record ID: `20270101t072754-engineering-production`
- Evaluated: 2027-01-01T07:27:54+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 82/100
- Confidence: medium - 隔離収集と実Jev4件を確認済みだがサイトごとに本文取得可否が異なる

### Idea Card

- Purpose: 広告関連の公式技術資料を引用元とともに見られるようにする
- First experience: 定期実行が引用された個別記事だけを検証し、新着記事と参考資料を区別する
- Scope and cost: 既存の収集・Jevを再利用、1回最大5記事。運用責任者はサイト管理者
- Continuation boundary: CI、公開反映まで。取得失敗や誤判定が続く場合は設定やPRを見直す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 10/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **82/100** |

### Next Step

- Action: PRとCIで収集・表示の回帰を確認し、マージ後に配信を確認
- Revisit when: 上限超過や本文取得失敗が続く; 既知のコーパス外で誤判定が見つかる

<!-- idea-gate:20270101t074633-engineering-incremental -->
## Engineering全カテゴリの差分収集と持ち越し

- Record ID: `20270101t074633-engineering-incremental`
- Evaluated: 2027-01-01T07:46:33+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 82/100
- Confidence: medium - 公式索引は取得済み。索引の改版や実行時間は定期運用で確認する

### Idea Card

- Purpose: 非公式の引用を待たず新しい公式広告技術記事を拾う
- First experience: サイトマップから直近365日を確認し、後続実行で差分と保留URLのみ取得
- Scope and cost: 既存の週2回・Jevを利用。記事件数の固定上限なし、着手時間を制限。365日超は引用時のみ
- Continuation boundary: CIと本番コードの確認まで。手動収集は起動しない

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 10/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **82/100** |

### Next Step

- Action: 状態にURLと更新情報を保持し、初回・差分・再開・引用限定をテストしてから公開
- Revisit when: 索引の構造変更や保留の積み上がりが見られたとき
- Supersedes: `20270101t072754-engineering-production`

<!-- idea-gate:20270101t101245-meta-official-archive -->
## Meta公式の過去365日を別画面で閲覧

- Record ID: `20270101t101245-meta-official-archive`
- Evaluated: 2027-01-01T10:12:45+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 82/100
- Confidence: medium - 公式索引は取得済み。索引の改版や実行時間は定期運用で確認する

### Idea Card

- Purpose: 実務で必要な公式アップデートを1年分さかのぼる
- First experience: 通常一覧とは別に日付付きの過去365日と日付不明のヘルプ資料を見られる
- Scope and cost: 既存状態から生成、外部サービス追加なし。並行してEngineeringのみ既存予算内で手動検証
- Continuation boundary: CIと表示確認まで。公開済みの通常一覧の上限や並びは変えない

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 10/15 |
| `scope_and_fit` | 15/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **82/100** |

### Next Step

- Action: アーカイブ生成・日英表示の回帰を確認して公開
- Revisit when: アーカイブのデータ量や過去欠落が運用上問題になったとき

<!-- idea-gate:20270101t111022-meta-feed-200 -->
## 通常一覧で検索できる記事を最大200件に拡大

- Record ID: `20270101t111022-meta-feed-200`
- Evaluated: 2027-01-01T11:10:22+08:00
- Project: Meta Ads Update Feed
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 89/100
- Confidence: high - 対象件数と運用範囲が明確で、公開前の検証が可能

### Idea Card

- Purpose: 既存の検索とタグでより過去の広告更新を探す
- First experience: 追加100件の見出しが既存5言語の一覧で読め、スマホでも検索・タグ絞り込みができる
- Scope and cost: 既存Luna接続で新規100記事×3言語。既存フィードから生成し、鮮度と保持期間を変えない
- Continuation boundary: 全件の翻訳とスマホ実測、CIを通過した場合のみ公開

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 13/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **89/100** |

### Next Step

- Action: 隔離ブランチの翻訳結果とスマホ操作を検証し、CI通過後に公開
- Revisit when: 初回表示や翻訳更新の負荷が実運用で問題になる場合は上限を再評価

<!-- idea-gate:20270101t135444-unified-official -->
## 公式1年分を既存タブに統合

- Record ID: `20270101t135444-unified-official`
- Evaluated: 2027-01-01T13:54:44+08:00
- Project: Meta Ads
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 89/100
- Confidence: high - 既存の公式判定と詳細表示を再利用可能

### Idea Card

- Purpose: 公式ニュースの一元閲覧
- First experience: Engineering記事を一覧から詳細まで読む
- Scope and cost: 既存データと既存の収集経路のみ。新規サービスなし
- Continuation boundary: 除外と期限を維持できなければ差し戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 14/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 14/15 |
| `scope_and_fit` | 13/15 |
| `ownership_and_reversibility` | 17/20 |
| **Total** | **89/100** |

### Next Step

- Action: 公式タブに統合し検証後に公開
- Revisit when: サイト管理者Yasが欠落や表示負荷を確認したらPRを戻す
- Supersedes: `20270101t101245-meta-official-archive`

<!-- idea-gate:20270101t144244-tag-pins -->
## タグのピン留め

- Record ID: `20270101t144244-tag-pins`
- Evaluated: 2027-01-01T14:42:44+08:00
- Project: Meta Ads
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 83/100
- Confidence: high - 既存のタグとブラウザ保存を利用

### Idea Card

- Purpose: よく見るタグに直行
- First experience: 5件選択してTOPで確認
- Scope and cost: 既存サイトのブラウザ内設定のみ、追加APIなし
- Continuation boundary: PCとスマホで検証、問題時は固定5件に戻す

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 17/20 |
| `reason_to_make` | 12/15 |
| `evidence_and_learning` | 10/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 18/20 |
| **Total** | **83/100** |

### Next Step

- Action: Yas管理の本番サイトへCI後に反映
- Revisit when: 保存や検索に問題があれば差し戻し

<!-- idea-gate:20270101t163100-news-usage -->
## Cloudflare版で同意後のみ3操作を計測

- Record ID: `20270101t163100-news-usage`
- Evaluated: 2027-01-01T16:31:00+08:00
- Project: マレーシア生活ニュース
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: medium - 実機未検証、イベント動作は検証済み

### Idea Card

- Purpose: 記事や出典の見つけやすさの改善
- First experience: カテゴリ、記事、原文の選択を個別に確認
- Scope and cost: 専用GA4とGTMのみ。広告なし、追加課金なし
- Continuation boundary: 重複、混入、同意前送信があれば停止

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 15/20 |
| **Total** | **85/100** |

### Next Step

- Action: 本番専用プロパティと同意制御を検証後に導入
- Revisit when: 本番で意図しない送信や重複が判明

<!-- idea-gate:20270101t190000-news-feedback -->
## 改善掲示板と専用フォームの分離

- Record ID: `20270101t190000-news-feedback`
- Evaluated: 2027-01-01T19:00:00+08:00
- Project: マレーシア生活ニュース
- Rubric: 1.1.0
- Decision: **BUILD**
- Score: 85/100
- Confidence: medium - 既存実装を利用できるが投稿数は未知

### Idea Card

- Purpose: 読者の要望と改善状況を共有
- First experience: トップから対応状況を確認
- Scope and cost: 手動更新のみ、外部フォームは別途確認
- Continuation boundary: 運営者の確認負担が大きければ受付を停止

### Assessment

| Axis | Score |
|---|---:|
| `personal_value` | 18/20 |
| `reason_to_make` | 13/15 |
| `evidence_and_learning` | 13/15 |
| `expected_outcome` | 12/15 |
| `scope_and_fit` | 14/15 |
| `ownership_and_reversibility` | 15/20 |
| **Total** | **85/100** |

### Next Step

- Action: 非公開で掲示板と受付前表示を確認
- Revisit when: 専用フォーム確定時、管理負担増加時

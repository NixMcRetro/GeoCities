# 🔍 Historical Addressing, URL Resolution and Shared Resources

1st January 2027. This is a controlling research and requirements document for
historical GeoCities resource identity, URL resolution, shared assets, redirects,
username/neighbourhood identity and temporal mapping. It supplements
[HISTORICAL-COHERENCE.md](HISTORICAL-COHERENCE.md),
[ARCHITECTURE.md](ARCHITECTURE.md), [SCOPE-ASSESSMENT.md](SCOPE-ASSESSMENT.md) and
[CURRENT-STATUS.md](CURRENT-STATUS.md). It records current evidence and gaps; it
does not authorise downloading the large collection, executing archived content,
live network fallback or automatic merging.

## 1. Required Separation of Evidence and Decisions

For every reference and reconstructed resource, keep these layers distinct and
auditable; never silently collapse one into another:

1. **Original recorded URL identity**: exact original reference spelling, source
   occurrence, original raw path bytes, host spelling, scheme, query, fragment and
   the raw archived payload that preserves them.
2. **Standards-compliant URL resolution**: relative, root-relative, absolute,
   protocol-relative, `<base>` and CSS/frame/script/query resolution with explicit
   documented rules and edge-case handling.
3. **Historically demonstrated aliases and redirects**: mappings evidenced from
   archived HTTP redirects/Location headers, HTML meta-refresh redirects, archived
   directory listings, account/profile evidence, historical infrastructure records
   or other dated evidence. They are time-dependent and never assumed permanent.
4. **Byte-identical content across different URLs**: content-addressed payload
   equality only; it is not proof of URL or site identity.
5. **Probable intended resources inferred from contextual evidence**: directory
   index conventions, unique case fallbacks, declared-charset path alternates,
   shared-resource candidates or other probabilistic inference, carrying
   provenance, confidence and reason, and never replacing the original reference.
6. **Ambiguous or unresolved references**: conflicts, missing captures, malformed
   or unsupported references and cross-period uncertainty retained explicitly; no
   silent selection or fabrication.

The current reconstruction must not blindly collapse hostnames, paths, protocols,
case variants, regional/numbered hosts, username/neighbourhood addressing or
historical versions. Any inferred substitution must retain its original reference,
reason/confidence and provenance in an auditable decision record and remain
reversible. Prefer exact, temporally appropriate matches.

## 2. Historical GeoCities Addressing and Redirect Context

Public historical summaries and community research establish that:

- Early GeoCities sites used neighbourhood/sub-neighbourhood plus four-digit
  street-address URLs; after Yahoo! acquired GeoCities (1999), vanity URLs based on
  member/Yahoo! names became prevalent. Some accounts appear under both forms, and
  a `.geo` suffix was offered where a Yahoo! name conflicted with an existing ID.
- Username changes, re-registration and Yahoo! account migration can make one
  historical site correspond to more than one URL over time; a mapping observed in
  one year cannot be assumed valid in another.
- GeoCities used bare and `www` hosts, regional hosts, shared/image/visit hosts and
  directory areas such as `/pictures/`, `/clipart/` and `/images/`. Historical
  worklog and community collections identify platform-provided assets and image
  hosts distinct from personal sites.
- Archived raw TAR/7z payload collections generally lack HTTP response headers, so
  HTTP redirect status and Location chains are absent from the current test
  collection. HTML meta-refresh tags, hyperlinks, directory pages and external
  historical/web-archive evidence are potential mapping evidence; current raw
  payloads preserve them, but the pilot does not extract or follow them.

References consulted (public research; no live fetching used for reconstruction):
Archive Team GeoCities wiki/FAQ and torrent documentation; McRetro GeoCities
rebuild worklog (shared image hosts and neighbourhood/YahooID structure);
OoCities/One Terabyte of Kilobyte Age research on neighbourhoods, `/pictures/`,
`/clipart/` and shared graphics; GeoCities history summaries (Yahoo! neighbourhood
to vanity URL transition, `.geo` suffix); pywb rewrite/canonicalisation and replay
documentation; Memento RFC 7089 temporal negotiation; and the existing project
research in HISTORICAL-COHERENCE/ARCHITECTURE. These are leads and methodology
references, not authority over any individual site identity.

## 3. Empirically Observed Test-Bed Evidence (Geo24-JCN)

Read-only aggregate census via
`python3 -m geocities_rebuild.international_pilot reference-audit <workspace>` on
the retained three-archive `Geo24-JCN` reconstruction (v2 re-verification: 108.65 s,
926,508 KiB peak RSS; 82,071 records, 30,959 HTML plus 60 CSS occurrences scanned,
30,854 unique payload/kind parses; private URLs and identities are not output):

- **Reference syntax observed** (HTML/CSS parsed occurrences): 382,928 plain
  relative, 499,847 absolute HTTP, 52,687 other-scheme, 61,826 root-relative,
  31,700 dot-relative, 25,076 fragments, 526 absolute HTTPS, 53 protocol-relative,
  788 empty, 1,466 query-only and 130 backslash-path classifications. Raw features:
  6,968 contain percent escapes (6,958 percent-hex, 627 encoded separators), 9,996
  contain spaces, 354 contain non-ASCII and 416 contain backslashes. Structure:
  617 pages use `<base>` (574 same-host, 43 other-host), 3,426 style blocks and
  190,816 style attributes, 102,489 script elements and 192 meta-refresh elements
  across 191 pages (190 with extractable URL targets, 2 delay-only/no-target).
  These counts are parser-dependent observations, not complete browser-equivalence
  claims. The reproducible `reference-audit` count was re-verified after
  distinguishing meta-refresh elements from extractable targets (108.65 s, 926,508
  KiB peak RSS).
- **Missing reference reasons**: 604,346 total: 550,757 not-captured, 53,090
  unsupported URL schemes (including mailto, ftp, javascript and other schemes),
  483 conflicting candidates and 16 malformed. HTTP is the dominant scheme (about
  551,400); HTTPS accounts for 526.
- **Missing-target population** (new read-only manifest-only `missing-audit`, 9.50 s,
  1,104,764 KiB peak RSS; exact-string targets, no private target names emitted):
  604,346 missing occurrences refer to 264,729 unique target strings. 71,779 targets
  are referenced more than once and account for 411,396 occurrences (192,950 are
  referenced once; 21 targets have 500+ references, max 29,638). 30,290 unique
  targets are referenced from multiple candidate source sites (241,213 occurrences;
  1,310 targets span 5+ sites, 312 span 10+ sites, max 2,233 sites); 4,719 targets
  span multiple source archives and 137 span multiple source hosts. By target host
  category (unique targets / occurrences): `yimg` 89/59,644; `visit_geocities`
  14,623/29,562; `www_geocities` 78,475/169,611; `bare_geocities` 534/955;
  `pic_geocities` 173/1,442; `geocities_yahoo` 175/637; `regional_geocities`
  343/1,733; `other_external` 140,325/291,392; `invalid` 29,982/49,349. Shared path
  prefixes: `/pictures/` 89 targets/15,084 occurrences; `/clipart/` 172/633;
  `/images/` 1,430/4,188. Target path shapes: host-root 83,361, username/directory
  95,672, neighbourhood-three-part 38,937, neighbourhood-two-part 16,777, invalid
  29,982. Unique-target reasons (unique targets/occurrences): not-captured
  232,464/550,757; unsupported-url 32,207/53,090; conflicting-candidates 44/483;
  malformed-url 14/16. These quantify candidate shared-resource and recovery
  populations but do not establish identity, recoverability or authorial intent;
  repeated references and candidate site spans are evidence for prioritised
  bounded experiments, not automatic substitutions.
- **Host/identity relations**: about 170,200 missing references point to the same
  host; about 1,075 look like bare/www swaps; about 3,172 are other
  GeoCities-family hosts; hundreds of thousands point outside GeoCities.
  Approximately 180 missing references have a path that exists under the swapped
  bare/www host, 211 under the source host at the same path, and 49,863 same-host
  basename matches exist in other directories. These are candidate leads only, not
  evidence of intended identity or authorial intent.
- **Platform/shared-resource evidence**: 15,717 missing references begin with
  `/pictures/` or `/clipart/` and 4,188 with `/images/`; known GeoCities/Yahoo!
  image and visitor/platform hosts account for tens of thousands more missing
  references (including a large block of references to Yahoo!/yimg platform hosts
  and visit/counter hosts). Individual shared filenames such as `gc_icon.gif` and
  `geocities.gif` recur thousands of times, often under `/pictures/` or
  `/clipart/`. The `pics.geocities.com`, `pictures.geocities.com` and
  `share.geocities.com` literal hostnames were absent from this particular
  three-archive subset, even though historical sources document shared-platform
  usage; absence is not evidence that they did not exist.
- **Numbered `ww#` hosts**: 68 missing references point to external ISP `ww#`
  hostnames across 16 external patterns; no `ww#.geocities.com` host appeared in
  the indexed records or missing references in this subset. Do not create a
  GeoCities `ww#` alias without independent historical evidence.
- **Shared bytes across URLs/hosts**: 3,099 payload digests occur at more than one
  distinct URL (7,873 occurrences), and 23 payload digests occur across more than
  one host (110 occurrences). Using the browser's path-shape candidate-site
  grouping (2,350 candidate site groups), 2,793 payload digests recur across more
  than one candidate site prefix (6,786 occurrences; maximum 40 candidate sites).
  Content-addressed storage already shares these bytes without merging URL
  identities.
- **Temporal/overlapping-archive conflict**: 978 exact URL keys contain more than
  one distinct payload (1,956 occurrences); all 978 span multiple source archives
  in this three-archive corpus, with 723 differing TAR mtimes and 255 matching
  mtimes. Mtime is not capture evidence; no automatic temporal winner is selected.
- **Username/neighbourhood/regional identity**: page path shapes comprise 14,367
  three-part neighbourhood-style, 5,525 two-part neighbourhood-style, 11,043
  username/directory-style and 24 host-root pages. Twelve identical HTML page
  digests occur across more than one candidate site (25 occurrences, maximum
  three), and nine same-digest/same-basename cases span both neighbourhood-style
  and username-style paths. Missing references include 13,011 same-host
  username/directory-to-neighbourhood candidates and 29,581
  neighbourhood-to-username candidates. These are overlap candidates, not proof
  that the URLs represent one site or capture period.
- **Redirect/meta-refresh evidence**: a new read-only `redirect-audit` (55.06 s,
  926,008 KiB peak RSS; 30,959 pages scanned with a byte prefilter) found 191 pages
  containing 192 HTML meta-refresh elements: 190 with extractable targets and 2
  delay-only/no-target (`180`, `0;`). Four non-standard syntax cases were preserved
  rather than normalised: missing separator (`15 URL=...`), colon, comma and a
  leading-dot delay (`.5; url=...`); 186 were standard unquoted and none were
  quoted in this test bed. Target forms: 170 absolute HTTP, 19 relative, 1
  root-relative. Against captured URLs, 37 targets resolve (34 exact, 2 unique-case,
  1 directory-index) and 153 are not captured; 55 are same-host, 2 bare/www swaps
  and 133 GeoCities-vs-external links. 143 targets change path shape (for example
  46 neighbourhood-three-part to host-root, 20 neighbourhood-three-part to
  username/directory, 28 neighbourhood-two-part to host-root and 28 to
  username/directory), and 47 keep the same shape. These are direct authored
  observations with unknown validity dates, not proof of applied redirects or site
  identity: targets were not followed, HTTP status/Location headers are absent from
  raw TAR payloads, and presentation still strips meta refresh while raw payloads
  retain it. `redirect-audit --evidence` can write a private JSONL observation file
  outside the workspace (192 records in the local Geo24 run, SHA-256
  `e24d62f36e794a6d5593cdabd682ba1b4bb546a722286b412c4b046534ad185d`) with source
  identity, raw content/target, resolved target, method/candidate count, selected
  target identity/hash, TAR-mtime metadata, host relation, path-shape transition
  and `followed=false`/`decision-effect=observation-only`; that file is private and
  not committed.

## 4. Current Implementation Status and Gaps

Implemented and verified:

- raw payload bytes preserve original HTML/CSS references and meta-refresh tags;
- exact host/path/query matching, directory-index candidates, charset-path
  alternative, unique case-fold fallback and ambiguity refusal;
- source-affine resolution only within the canonical candidate tier, with
  conflicts preserved and all source occurrences retained;
- content-addressed payload storage sharing byte-identical data across URLs/hosts
  while retaining separate URL/occurrence records;
- `missing` and `source_affine` decision records now preserve the original
  reference (`ref`) used for the decision; missing detail pages display the
  original reference alongside the resolved target;
- read-only `redirect-audit` extracts/classifies raw HTML meta-refresh evidence
  without following or applying it, with optional private bounded JSONL sidecar and
  aggregate-only stdout; non-standard refresh syntax is recorded explicitly;
- temporal/version distinctions remain explicit: identical URLs with distinct
  payloads remain conflicts and multiple page versions remain separate;
- regression fixtures cover reference forms, base/CSS/frame/script/query/fragment,
  ambiguous/unique case, encoded space, shared bytes with separate hosts,
  snapshot temporal conflicts, neighbourhood/username/regional identity and raw
  meta-refresh retention.

Outstanding gaps to address through bounded experimentation:

1. **Resolved reference decision ledger**: ordinary exact and inferred resolved
   references (including unique-case and directory-index fallbacks) are not all
   persisted as per-edge decision records in the pilot manifest; raw payloads
   preserve the originals. A future sidecar or manifest revision should carry
   source occurrence, original reference, resolved target, method/reason,
   confidence tier and temporal context for all edges, without exceeding catalogue
   import/value budgets.
2. **Standards/canonicalisation edge cases**: Python `urljoin`/`urlsplit` differs
   from browser WHATWG rules for backslashes, spaces, uppercase schemes and encoded
   separators; the current resolver unquotes percent-encoded path bytes including
   potential `%2F`/`%5C`. These must be classified and tested rather than blindly
   normalised or collapsed.
3. **Redirect/mapping recovery**: read-only meta-refresh extraction/classification
   now exists (aggregate plus optional private observation sidecar), but hyperlink,
   directory-listing, profile/account and HTTP status/Location evidence are not yet
   extracted or linked into time-bounded candidate mappings. Evidence sources are
   time-dependent and require confidence/validity-period records before use; no
   meta-refresh target is followed or applied.
4. **Shared-resource catalogue**: platform hosts/paths and shared byte-identical
   assets are observed and stored content-addressed, but there is no evidence-based
   shared-resource mapping with temporal scope; do not equate `/images/...`,
   `images/...`, `dog8.gif` or similar names/hosts automatically.
5. **Username/homestead mapping**: no automatic mapping between neighbourhood and
   vanity URLs, regional/global hosts, renamed/reassigned accounts or same-content
   sites; historical evidence and temporal validity are needed first.
6. **Scalability**: current monolithic manifest and full payload/site duplicate
   layout are bounded test-bed tools; larger-collection mapping indexes will need
   streaming/sharded metadata and on-demand presentation as described in
   SCOPE-ASSESSMENT.

## 5. Research and Implementation Priorities

1. Extend the existing regression matrix with observed quirks from the test bed
   (protocol-relative, HTTPS, base elements with other-host bases, CSS imports and
   style attributes, frames/scripts, spaces and percent escapes, ambiguous case,
   shared bytes with distinct URLs, temporal changed URLs, neighbourhood/username
   and regional host collisions, meta refresh evidence). Keep fixtures synthetic
   and deterministic; do not commit real historical URLs/content.
2. Extend read-only extraction/classification of redirect and linkage evidence
   without executing or following it: meta refresh is implemented at observation
   level; next add HTML links, directory/profile/list evidence and (when future
   header/WARC sources exist) HTTP status/Location; link candidate mappings with
   source, date/time evidence, confidence and an explicit reversal/revision path,
   without automatically applying them.
3. Persist a bounded reference-decision sidecar/ledger for reviewed reconstructions
   containing original reference, standards-resolved URL, selected occurrence or
   unresolved/conflict status, method/reason, confidence, time basis and target
   hash. Keep raw originals separate and never rewrite them with derived decisions.
4. Build an evidence-gated shared-resource catalogue over content hashes, URLs and
   capture/time metadata; prefer exact same-URL/time matches and demonstrated
   aliases; treat cross-URL byte equality as a fallback candidate with disclosed
   confidence, not automatic substitution.
5. Investigate username/homestead mappings from dated HTTP/HTML redirects,
   directory listings, account/YAHOOIDS metadata, hyperlinks and overlapping
   captures; enforce time windows and reject merges based only on same username,
   same content or proximity.
6. Reuse upstream URL canonicalisation/replay lessons (pywb, Wayback/Memento,
   Restorativland/GifCities/OoCities research) and existing project trials
   (`HISTORICAL-COHERENCE`, `tests/storage_*`) rather than inventing new policies
   without evidence.
7. At larger scale, keep separate streaming indexes for URL identity, content
   hashes, temporal captures, redirect evidence and mapping confidence on the
   planned working drive; never require a giant monolithic JSON manifest or full
   duplicate static output.

All of this remains within preservation boundaries: original archives immutable,
no archived-code execution, no live-network fallback, no automatic merge, and no
public disclosure of private historical identities or inventories.

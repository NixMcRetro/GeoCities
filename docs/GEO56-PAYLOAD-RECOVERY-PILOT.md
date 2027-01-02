# GEO56 — Targeted historical payload recovery pilot (approval-gated)

2 January 2027. Privacy-safe aggregate record; target identifiers and detailed
evidence remain private on the N100.

## Status

**Stopped before private-target payload retrieval.** Research found that
Arquivo.pt's official original-payload retrieval mechanism requires the target
URL and timestamp in an HTTP request path to `arquivo.pt`; sending a private
target URL to that external service requires separate explicit owner approval.
No private target URL was transmitted and no payload was retrieved.

No frozen Phase 0/1 files, sample, truth labels or Stage A configuration were
modified. No real M0–M4, Stage A, Stage A2, holdout evaluation or scoring ran.
No bulk WARC downloads, NAS mount, USB transfer, package installation or
infrastructure change occurred.

## Official retrieval research

- Arquivo.pt publishes CDXJ indexes plus API/url replay access. The official
  bulk-download guidance builds retrieval links from each record's `timestamp`
  and `url`, or uses the APIs; no public WARC-file download or
  `filename`/`offset` byte-retrieval endpoint is documented.
- `filename` and `offset` in CDXJ/open-api metadata identify the WARC record
  location, but payload retrieval documented by Arquivo.pt is via:
  - original archived payload:
    `https://arquivo.pt/noFrame/replay/<timestamp>id_/<url>`
  - replayed/rewritten page:
    `https://arquivo.pt/wayback/<timestamp>/<url>` or `/noFrame/replay/<timestamp>/<url>`
- A public documentation example (`publico.pt`) was probed: the `id_` endpoint
  returned the archived original payload bytes without Arquivo.pt replay-frame
  markup; `/wayback` returned rewritten HTML with replay UI/meta content.
- Current documented rate limits: `/noFrame/replay` 500 requests/60s per IP,
  `/wayback` 1,000 requests/60s, APIs 250 requests/60s; excess gives HTTP 429,
  busy service gives 503 with Retry-After. Terms permit research use;
  commercial use/redistribution restricted.
- Public Internet Archive searches and the public Arquivo WARC URL index did
  not show publicly hosted Arquivo.pt Geocities WARC files; Arquivo.pt storage
  paths tested returned 404. No filename/offset-only retrieval route was found.

## Selected first batch (aggregate only)

The private selection manifest contains the exact-URL evidence rows for the
**23 targets without digest conflicts**:

- 23 targets, **28 exact records** (18 targets with one record, 5 with two
  same-digest records); 23 unique archive digests; 21 WARC filenames.
- MIME: 15 `image/gif`, 7 `text/html`, 4 `image/jpeg`, 2 `audio/midi`.
- 22 records timestamped 2009 and 6 timestamped 2010 (conversion timestamps
  may be folder-derived and are not verified HTTP capture dates).
- **0 `warc/revisit` records**: revisit resolution is not needed for this first
  batch.
- Sum of CDXJ compressed record `length` fields: **178,417 bytes** across 28
  records (122,423 bytes selecting one earliest record per target).

## Specific approval requested

Permission to issue **28 sequential HTTP GET requests** to Arquivo.pt original
payload replay URLs `/noFrame/replay/<capture_timestamp>id_/<target_url>` for
the 23 selected target URLs. This necessarily transmits those 23 private target
URLs and capture timestamps to Arquivo.pt in request paths/server logs. No
labels, sample IDs, evidence packets or bulk list would be sent; requests would
be serialized at >=1 s spacing, stop on errors/429/503, retrieve only original
archived payload bytes, verify archive digest where available, compute
independent SHA-256, detect redirects/error/archive-generated responses, and
store recovered bytes and provenance privately in a separate external-recovery
layer on Samsung. No substitution into websites or frozen-study modification.

The 14 exact targets with digest conflicts are excluded from this request; they
will be handled separately without auto-selecting a winner.

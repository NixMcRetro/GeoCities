# 📦 GEO56 - Targeted Historical Payload Recovery Pilot

2nd January 2027. Privacy-safe aggregate record. Target identifiers, captured
payloads and detailed evidence remain private outside Git.

## Status

**COMPLETE - GEO56.1 approved bounded historical payload retrieval completed for the 23-target non-conflict batch.**

The owner approved disclosure of the 23 selected target URLs and associated
capture timestamps to Arquivo.pt for the specified 28 original-payload HTTP GET
requests. All **28 records across 23 targets** were retrieved and verified as raw
original archived payloads. The earlier approval HOLD is retained below as
historical context.

No frozen Phase 0/1 inputs, 200-target sample, truth labels or Stage A
configuration were modified. No real M0 to M4, Stage A, Stage A2, holdout
evaluation or scoring ran. No automatic substitution into reconstructed websites
was performed. The 14 digest-conflict targets, variant-only targets and wider
external searches remain outside this approval and were untouched. No bulk WARC
downloads, NAS mounts, USB transfers, package installations, infrastructure
changes or Mainframe changes occurred.

## Official Retrieval Research

- Arquivo.pt publishes CDXJ indexes plus API/URL replay access. The official
  bulk-download guidance builds retrieval links from each record's `timestamp`
  and `url`, or uses the APIs; no public WARC-file download or
  `filename`/`offset` byte-retrieval endpoint was documented.
- `filename` and `offset` in CDXJ/open-api metadata identify the WARC record
  location. Official payload access uses URL/timestamp replay paths:
  - original archived payload:
    `https://arquivo.pt/noFrame/replay/<timestamp>id_/<url>`
  - replayed/rewritten page:
    `https://arquivo.pt/wayback/<timestamp>/<url>` or `/noFrame/replay/<timestamp>/<url>`
- A public documentation example (`publico.pt`) confirmed that `id_` returns
  original payload bytes without Arquivo.pt replay-frame rewriting, while
  `/wayback` returns rewritten HTML with replay UI/meta content.
- Documented limits at research time: `/noFrame/replay` 500 requests/60s per IP;
  `/wayback` 1,000 requests/60s; APIs 250 requests/60s; excess gives HTTP 429,
  and service load can give 503 with `Retry-After`. Terms permit research use;
  commercial use and redistribution are restricted.
- Public Internet Archive searches and the public Arquivo WARC URL index did not
  show publicly hosted Arquivo.pt Geocities WARC files; tested Arquivo.pt storage
  paths returned 404. No filename/offset-only retrieval route was found.
- Because official original-payload retrieval requires the private target URL and
  timestamp in the request path, retrieval stopped for specific owner approval.
  No private target URL was transmitted before that approval.

## Approval Scope and Safeguards

The approved request covered **28 sequential HTTP GET requests** to the official
Arquivo.pt original-payload replay endpoint for the **23 selected private target
URLs / 28 exact records**:

- Requests were restricted to HTTPS, host `arquivo.pt`, and the approved
  `/noFrame/replay/<capture_timestamp>id_/<target_url>` path prefix.
- Only one attempt per record was issued: 28 attempted GET requests, retry limit
  0, serialised with at least 1 second spacing using a monotonic clock.
- Per-request limits: 30 second socket timeout, 60 second total request deadline,
  4 MiB raw response cap, 16 MiB decoded response cap, no redirect following.
- No sample IDs, labels, evidence packets or bulk target list were uploaded.
  Requests were issued one by one, not as a batch.
- Retrieved raw bytes and complete provenance were preserved privately in a
  separate external-recovery evidence layer on Samsung. Raw response bytes were
  never rendered, executed or loaded as embedded resources, and no live-web
  fallback was attempted.
- Redirects, HTTP errors, size-limit responses, transport failures and
  archive-generated responses were designed to be preserved distinctly rather
  than treated as recovered payloads.

## Selected Batch

The private selection manifest contains the exact-URL evidence rows for the
**23 targets without digest conflicts**:

- 23 targets, **28 exact records**: 18 targets with one record and 5 targets with
  two same-digest records.
- 23 unique target URLs, 23 unique archive digests and 21 WARC filenames.
- Expected MIME record counts: 15 GIF, 7 HTML, 4 JPEG, 2 MIDI.
- 22 records timestamped 2009 and 6 timestamped 2010. These are CDXJ conversion
  timestamps and may be folder-derived rather than verified HTTP capture dates.
- **0 `warc/revisit` records**: revisit resolution was not needed for this batch.
- Sum of CDXJ compressed record `length` fields: **178,417 bytes** across 28
  records.

## Recovery Results

| Check | Verified Result |
| --- | ---: |
| Requests attempted | **28** |
| Set limit | 28 |
| Retries used | **0** |
| HTTP 200 responses | **28 / 28** |
| Records verified as raw original payload | **28 / 28** |
| Unique targets with all selected records verified | **23 / 23** |
| Unique archive digests / unique independent SHA-256 hashes | **23 / 23** |
| Two-record targets with byte-identical records | **5 / 5** |
| Expected Content-Type matches | **28 / 28** |
| Payload signature/magic matches | **28 / 28** |
| Content-Encoding identity (no encoded transfer payload) | **28 / 28** |
| Redirects not followed / HTTP errors / suspected archive-generated responses | **0 / 0 / 0** |
| Archive digest matched on raw response body (Base32 SHA-1) | **28 / 28** |
| Raw response body bytes actually received | **464,688** |
| Raw bytes stored read-only | **464,688** |
| Unique payload bytes across 23 targets | **272,280** |
| Byte-identical duplicate-record bytes across 5 targets | **192,408** |

### Per-MIME Results

| Expected MIME | Records | Verified | Actual Bytes | Unique Payloads |
| --- | ---: | ---: | ---: | ---: |
| `image/gif` | 15 | 15 | 99,937 | 12 |
| `text/html` | 7 | 7 | 27,641 | 7 |
| `image/jpeg` | 4 | 4 | 31,794 | 3 |
| `audio/midi` | 2 | 2 | 305,316 | 1 |

### Digest Semantics and Encoding Verification

- CDXJ `digest` is a Base32-encoded SHA-1 of the archived HTTP payload.
- The retrieved raw response body SHA-1 (Base32) matched the manifest archive
  digest for all **28 / 28** records.
- Response Content-Encoding was absent/identity for all 28 responses, so no
  content-decoding fallback was required. The verification pipeline checked raw
  response bytes first, then declared Content-Encoding decoding, and isolated any
  unlabeled gzip candidate separately before interpreting a mismatch.
- Independent SHA-256 was computed for every received raw body and rechecked from
  each preserved file. Five two-record targets produced byte-identical payloads;
  every version was preserved separately rather than deduplicated away.
- Payload magic and Content-Type matched expected formats for all records: GIF,
  HTML, JPEG and MIDI.

## Transfer, Timing and Preservation

- Run wall time: **65 seconds** on 2nd January 2027 (02:53:29 UTC to 02:54:34 UTC).
- Sum of per-request elapsed times: **37.714 seconds**; per-request elapsed range
  0.912 to 4.659 seconds.
- Actual response body bytes received and stored: **464,688 bytes**. The CDXJ
  compressed record `length` sum of 178,417 bytes is metadata about WARC record
  storage, not the actual HTTP transfer size.
- All retrieved payload files are stored read-only with separate provenance,
  response headers, digest checks, classification and SHA-256 records. No
  payload was rendered or executed.
- Verification re-read all 28 evidence rows and all 28 preserved files: no errors;
  all endpoints matched the approved HTTPS Arquivo.pt prefix; all files matched
  recorded size, SHA-256 and archive digest.

## Limitations and Remaining Boundaries

- Archive digest matching confirms consistency with the published Arquivo.pt CDXJ
  payload digest. It does not independently prove authenticity against the
  original 2009/2010 HTTP server or establish complete historical identity.
- Capture timestamps may be folder-derived conversion timestamps rather than
  verified HTTP capture times.
- Only the approved 23-target, 28-record batch was retrieved. The 14 exact
  targets with digest conflicts, variant-only targets and wider external searches
  remain unresolved or unsearched and require separate approval.
- The recovered bytes remain in a separate external-recovery evidence layer.
  They have not been substituted into reconstructed sites, frozen labels or
  Stage A inputs. The 161 targets with no hit in the Arquivo.pt index remain
  unresolved rather than proven absent globally.

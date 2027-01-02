# 🧪 W2 - Reproducible Private Test-Bed Demonstration

**Status:** W2 demonstration complete (2nd January 2027) under the accepted Option C balanced incremental delivery path and W1-W5 sequence. This work used only the existing public implementation, read-only verification of the retained private test-bed workspace and a deterministic synthetic fixture created outside the repository. No original archive was modified, no new source data was acquired and no speculative architecture was activated.

## 1. Purpose and Scope

W2 provides a reproducible path to:

1. build and verify a small synthetic reconstruction using only the public repository and Python standard library;
2. exercise the aggregate audit commands and private loopback browsing acceptance checks;
3. verify the retained three-archive private test-bed workspace read-only without rewriting its manifest, payloads or presentation; and
4. record exact aggregate observations, pins, resource measurements and known limitations.

It is a **demonstration and verification baseline**, not full-collection capacity proof, historical fidelity acceptance or production deployment. Full-collection scalability remains unproven; no full-collection ingestion or benchmark was attempted.

## 2. Runtime and Clean-Install Baseline

- Target platform: Ubuntu Server 26.04.1 LTS x86-64, with Ubuntu 26.04 container CI.
- Software: Python 3.12+ standard library; verified review environment Python 3.14.4 and SQLite 3.46.1. No third-party Python package or network download is required for the synthetic demonstration or reading verification.
- Observed review host: 4 vCPU, 15,249 MiB visible RAM, approximately 432 GiB free on the Samsung working filesystem.
- No package installation, service change, archive mutation or host configuration change is part of W2.
- Commands below assume a POSIX shell, a fresh private working directory outside all source archive directories, and execution from the repository root. Use a disposable `$WORK` location with sufficient free space.

## 3. Public Synthetic Reproduction

### 3.1 Create a Deterministic Synthetic TAR.GZ

The fixture is invented test content only. Its gzip header uses fixed `mtime=0`, fixed member metadata and fixed member order so the archived bytes and resulting pins are reproducible.

```sh
WORK="/path/to/new/private-w2-work"
mkdir -p "$WORK/source"
python3 - "$WORK/source/synthetic-w2.tar.gz" <<'PY'
import gzip
import io
import sys
import tarfile

entries = [
    ("www.geocities.com/SiliconValley/Heights/4242/index.html",
     b'<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="style.css"></head><body><h1>W2 Synthetic Homepage</h1><img src="logo.gif"><img src="missing.gif"><a href="page.html">Page</a></body></html>'),
    ("www.geocities.com/SiliconValley/Heights/4242/page.html",
     b'<!doctype html><html><head><meta http-equiv="refresh" content="0; url=index.html"></head><body><p>Synthetic page.</p></body></html>'),
    ("www.geocities.com/SiliconValley/Heights/4242/style.css",
     b'body { background: #fff5ce; color: #202050; }'),
    ("www.geocities.com/SiliconValley/Heights/4242/logo.gif",
     b'GIF89a-synthetic-logo-bytes'),
    ("www.geocities.com/SiliconValley/Heights/4242/duplicate.gif",
     b'GIF89a-synthetic-logo-bytes'),
]
with open(sys.argv[1], "wb") as raw:
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar:
            for name, data in entries:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mtime = 1234567890
                info.mode = 0o644
                tar.addfile(info, io.BytesIO(data))
PY
sha256sum "$WORK/source/synthetic-w2.tar.gz"
```

Expected synthetic source: **471 bytes**, SHA-256 `0d10443bc85a0aeebb5450a1637f924f6c18d8d3585dd3e226757c7fa2fa6a93`.

### 3.2 Build, Verify and Audit

The output directory must be new and must not be inside the source archive's parent directory. The commands below use a sibling output directory:

```sh
PIN="$(sha256sum "$WORK/source/synthetic-w2.tar.gz" | cut -d' ' -f1)"
export PYTHONDONTWRITEBYTECODE=1

python3 -m geocities_rebuild.international_pilot build \
  "$WORK/source/synthetic-w2.tar.gz" "$WORK/run" --sha256 "$PIN"

python3 -m geocities_rebuild.international_pilot verify-workspace "$WORK/run"
python3 -m geocities_rebuild.international_pilot reference-audit "$WORK/run"
python3 -m geocities_rebuild.international_pilot redirect-audit "$WORK/run"
python3 -m geocities_rebuild.international_pilot missing-audit "$WORK/run"
python3 -m geocities_rebuild.international_pilot verify-browse "$WORK/run"
```

Observed aggregate results from the W2 run:

| Operation | Result |
| --- | --- |
| `build` | 1 archive, 5 entries, 5 regular files, 4 distinct payloads, 447 payload bytes, 420 stored bytes, 27 deduplicated bytes, 2 HTML pages, 1 site, 1 host, 1 missing reference, 3 exact resolutions, 1 not-captured resolution, 0 conflicting keys, charset `utf-8`; archive identity `0d10443bc85a0aeebb5450a1637f924f6c18d8d3585dd3e226757c7fa2fa6a93` |
| `verify-workspace` | **PASS**; 4 payload objects and 5 presentation files verified; manifest SHA-256 `1c4d4926b2ab329b9c91a56100c20569a4be1039d4e62c2925e25eff6522bd49`; summary SHA-256 `29dfe07155e53fcb9116b80a69fd8af1d87d2730aa16bd8f54d65e9f60f59b25` |
| `reference-audit` | **PASS**; 5 records, 2 pages and 1 stylesheet scanned; 5 relative references; 1 meta-refresh element/target; 1 missing reference (`not-captured`) |
| `redirect-audit` | **PASS**; 1 page with refresh, 1 element, 1 extractable target; unquoted syntax; delay zero; relative same-host exact target; 1 aggregate evidence record; observation-only, not followed |
| `missing-audit` | **PASS**; 1 missing reference to 1 unique exact-string target; `not-captured`; `www_geocities` category |
| `verify-browse` | **PASS**; 20 route checks with expected 200/400/404 statuses, loopback-only temporary server, manifest load and directory index under 0.001 s, peak process RSS 26,416 KiB |

All synthetic commands completed with exit status 0; `verify-browse` used its temporary loopback server and closed it. The synthetic fixture is illustrative only and does not establish historical coverage, browser rendering fidelity or full-collection scalability.

### 3.3 Public Regression Tests

From a clean checkout with the same Python environment:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests.test_international_pilot
```

Observed result: **20 tests passed** in 26.514 s, exit status 0, peak RSS 764,056 KiB, including synthetic single- and multi-archive builds, content addressing, source-affine resolution, aggregate audits, verification and browsing checks.

## 4. Private Retained Test-Bed Verification

The retained three-archive `Geo24-JCN` baseline was verified read-only using the same public commands. The private workspace path is intentionally not published in Git; supply the locally retained path in place of `<VERIFIED_PRIVATE_WORKSPACE>`:

```sh
python3 -m geocities_rebuild.international_pilot verify-workspace <VERIFIED_PRIVATE_WORKSPACE>
python3 -m geocities_rebuild.international_pilot verify-browse <VERIFIED_PRIVATE_WORKSPACE>
```

Observed W2 results on the retained three-archive baseline:

| Verification | Observed result |
| --- | --- |
| `verify-workspace` | **PASS**; 3 archives, 82,071 records, 77,521 regular files, 70,310 distinct payloads, 1,899,893,106 payload bytes, 70,310 payload objects verified, 77,519 presentation files verified, 604,346 missing references, 9,362 source-affine references, manifest SHA-256 `c8b853c365689facdd7bb1ec1ded0dffb0cfed58dfba01b89641a3812579033e`, summary SHA-256 `8fd612388602e3829be2c858f0a75acf35c402dd75e8b5fe2e0bfe47937063f2`; 41.55 s wall, 926,004 KiB peak RSS, exit 0 |
| `verify-browse` | **PASS**; 82,071 records, 604,346 missing references (`not-captured` 550,757; `unsupported-url` 53,090; `conflicting-candidates` 483; `malformed-url` 16), 76 route checks with expected 200/400/404 statuses, 39 equivalent and 15 conflicting case groups across 120 occurrences; manifest load 2.13 s, directory index 5.79 s; 12.84 s wall, 926,032 KiB peak RSS, exit 0 |

No source archive, manifest, payload object or presentation file was modified. The verification only read the retained workspace and ran a temporary loopback server for route checks.

### 4.1 Interactive Private Preview

For a live private demonstration after verification:

```sh
python3 -m geocities_rebuild.international_pilot serve <VERIFIED_PRIVATE_WORKSPACE> \
  --browse --port 8765
```

Access only through a local browser or an SSH-forwarded loopback connection. The server is intentionally loopback-only and must not be exposed publicly. Archived scripts are disabled by CSP; unresolved resources have no live fallback. `verify-browse` automates the bounded acceptance checks and is preferred for repeatable verification.

## 5. Evidence, Reproducibility and Limitations

- W2 used only public code, a deterministic synthetic fixture and read-only checks of retained private workspace; the detailed private W2 receipt and logs remain outside Git with the existing private evidence layers.
- The synthetic fixture is deterministic only when the exact gzip/tar recipe and fixed metadata are preserved. Changing member content, ordering, metadata, gzip options or Python/tar behaviour can change resulting digests; record any changed pins rather than treating them as fixed constants.
- The private baseline is a bounded three-archive, non-probability test bed. Its counts describe only that workspace and are not full-collection coverage, recovery success or population estimates.
- `verify-workspace` verifies current `sha256-v1` workspaces and does not establish capture dates, historical authenticity, URL equivalence or rendered appearance. `verify-browse` checks bounded HTTP routes, response sizes and security headers, not full visual or browser fidelity.
- Full-collection scalability remains **unproven**. The current 82k-entry workspace already peaks near 0.9 GiB RSS for verification/browsing; no full-collection ingestion or benchmark has been performed, and planned drives are not installed.
- W2 created no architectural or schema change. The next research step is the W3 evidence and uncertainty architecture proposal, which also remains a proposal only.

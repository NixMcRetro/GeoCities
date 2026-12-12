# GeoCities Reconstruction

Modern, preservation-first reconstruction tooling for the Archive Team
GeoCities collections. This is a work in progress, not yet a production
restoration pipeline.

> **Restart here (13th December 2026):** Read the [current technical handover](docs/HANDOVER.md), then the
> [architecture and research checkpoint](docs/ARCHITECTURE.md),
> [roadmap](docs/ROADMAP.md), and [agent safety rules](AGENTS.md).
> The [November handover](docs/HANDOVER-2026-11-23.md) is historical;
> confirm current hardware availability before any machine-level work.

This repository descends from
[Dragan Espenschied's original work](https://github.com/despens/Geocities),
through `kyledrake/Geocities`. The original tools were developed for Ubuntu
12.04 and released under AGPL-3.0-or-later. The historic project licence is
retained in `LICENSE` and `agpl3.txt`.

The earlier NixMcRetro reconstruction scripts and history live on
[`2022-archived`](../../tree/2022-archived). Do not run the old
scripts against originals without separate review: some delete, move or
rewrite archive files.

## Current status

**Phase 5E - synthetic-only:** the development branch now includes bounded source and decoder trials, exact URL/capture chronology, explicit cohort and source provenance, parent-pinned canonical manifest, four candidate storage backends, and a test-only publication/recovery marker. See [Phase 5](docs/PHASE-5.md), [current handover](docs/HANDOVER.md), [decoder gate](docs/7Z-DECODER-GATE.md), and [kernel containment](docs/KERNEL-CONTAINMENT.md) for measured results and unresolved gates. These are not production ingestion, immutable storage, or historical replay; no backend/decoder selected. Live kernel/scratch/snapshot and physical durability remain open.


The original `develop-ubuntu-2604` CLI remains a **read-only pilot**:
- source preflight checks and a deliberately small test fixture;
- SHA-256 inventory, timestamps and original filename-byte recording;
- reporting of case-insensitive filename collisions;
- symlink recording without following directory symlinks;
- refusal to overwrite manifests or write them inside the source;
- compatibility tests for Ubuntu 26.04.

**Not implemented:** extracting real 7z/tar collections, full-scale
reconstruction, database migrations, archive serving or resumable batches.

## Platforms

Sole target: Ubuntu Server 26.04.1 LTS on a case-sensitive Linux filesystem.
CI targets Ubuntu 26.04 only. The pilot uses only the Python 3.12+
standard library and does not require PostgreSQL yet.

The intended deployment is a private local server, with Apache preferred.
SQLite metadata and content-addressed storage now have synthetic-only
prototypes; production URL resolution and final backend selection remain open. Preserve exact filename
bytes and case; apply historical URL aliases only in the resolution layer.
Keep original collections immutable and confirm storage capacity before any
full archive run.

## Try the non-destructive pilot

From the repository root on Ubuntu (Python 3.12 or newer):

```sh
python3 scripts/create_fixture.py /tmp/geocities-fixture
python3 -m geocities_rebuild preflight --source /tmp/geocities-fixture
python3 -m geocities_rebuild scan --source /tmp/geocities-fixture --output /tmp/geocities-test.manifest.json
python3 -m unittest discover -s tests -v
```

The fixture generator refuses to reuse an existing directory. The scan reads
and hashes files but never changes the source. The manifest is created only
if the requested output does not already exist. Remove the temporary fixture
and manifest manually when finished.

For local paths, copy `config.example.toml` to `config.local.toml` and edit
it. The local config is excluded from Git.

```sh
python3 -m geocities_rebuild --config config.local.toml preflight
python3 -m geocities_rebuild --config config.local.toml scan --output /tmp/my-test.manifest.json
```

The default scan limit is 10,000 entries and is deliberately unsuitable for
the full GeoCities collection. The preflight does not yet establish the disk
capacity needed for complete reconstruction.

## Synthetic Phase 3 comparison

See [Phase 3 policy and benchmark results](docs/PHASE-3.md). The two prototype
stores compare identical deterministic data, never an original archive:

```sh
python3 -m geocities_rebuild.storage_benchmark
```

The generator is capped at 10,000 occurrences and 64 MiB aggregate payloads.
It uses disposable temporary workspaces only. Do not extrapolate CI timings
or storage ratios to the real collection or N100.

## Phase 4 - source-first reconstruction

See [Phase 4](docs/PHASE-4.md) for the synthetic-only source discovery and per-volume fixity pilot. Original collections are authoritative subject to verification; Rebuild v5 is historical comparison only. No real-data execution or backend selection is authorised.

## Roadmap and review

See [docs/ROADMAP.md](docs/ROADMAP.md). Develop on a separate branch and
review before merging into `main`. Historical branches remain unchanged.

## Licence and attribution

AGPL-3.0-or-later. Preserve original author and contributor attribution when
carrying forward historical scripts. Archive content may have different rights
and is **not** part of this Git repository.

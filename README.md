# 🌐 GeoCities Reconstruction

**Rebuilding a little corner of the old web, one preserved file at a time.**

A modern, preservation-first reconstruction toolkit for the Archive Team
GeoCities collections, bringing the 2022 preservation work forward to current
operating systems.

## Current Status - Alpha

See the [current project status](docs/CURRENT-STATUS.md) for verified CI, active
synthetic capacity trials, outstanding gates, and the documentation map.

The current ~18 GB source collection and bounded pilot are a **research,
development and validation test bed** for the ultimate objective: a historically
faithful, practically browsable, private GeoCities reconstruction potentially
incorporating the full Archive Team collection and complementary sources. Current
browsing is an interim milestone, not project completion; see the
[scope and preservation assessments](docs/SCOPE-ASSESSMENT.md).

On 14th December 2026, a bounded real TAR.GZ pilot successfully reconstructed
archived HTML and assets for private HTTP browsing on an Ubuntu server,
including international GeoCities hosts. This is an operator-reported functional
milestone, not a full restoration or production release. Visual fidelity and native-scale missing-resource recovery remain open.
Independent additions-only integration, catalogue renewal, and recoverable
publication have passed bounded synthetic tests; native-scale integration and
Apache deployment remain separately gated.

- [Current technical handover](docs/HANDOVER.md)
- [GEO49.2 immediate storage migration procedure](docs/GEO49.2-STORAGE-MIGRATION.md)
- [GEO49 recovery/migration plan](docs/GEO49-RECOVERY-AND-MIGRATION.md),
  [GEO49.1 security review](docs/GEO49-SECURITY-REVIEW.md),
  [owner runbook](docs/GEO49-OWNER-RUNBOOK.md),
  [synthetic test results](docs/GEO49-TEST-RESULTS.md) and
  [production acceptance checklist](docs/GEO49-ACCEPTANCE-CHECKLIST.md)
- [Alpha scope and pilot instructions](docs/ALPHA.md)
- [Architecture](docs/ARCHITECTURE.md), [roadmap](docs/ROADMAP.md), and
  [agent instructions](AGENTS.md)
- [Historical 2022 implementation](../../tree/2022-archived)

## What Are We Rebuilding?

- Preserve original archive data, filename bytes, case, metadata, and distinct
  occurrences.
- Resolve historical URLs without collapsing regional hosts or silently
  discarding conflicting variants.
- Support resumable, verifiable reconstruction and private local browsing.
- Replace obsolete platform dependencies and retain useful earlier preservation
  work with reproducible tests.

The alpha includes a read-only inventory CLI, bounded TAR reconstruction pilot,
synthetic demonstrations, and research prototypes for storage, URL resolution,
and archive decoding. Experimental Phase 5E components are not production
features; the specialist diagnostic campaign remains suspended. Stage D and
Phase 5F are not authorised by this milestone. No final backend or decoder has
been selected.

## Platform

The sole supported target is Ubuntu Server 26.04.1 LTS (x86-64), with Ubuntu
26.04 container CI. The TAR pilot uses Python 3.12+ standard-library tooling.
macOS may be used for remote administration, not as a supported reconstruction
server. PostgreSQL is not currently required.

Keep source collections immutable. Use a separate working directory on a
case-sensitive filesystem, verify available storage, and serve privately.
Apache is preferred for future deployment; the alpha preview uses a temporary
loopback HTTP server. Do not expose it publicly.

## Try the Synthetic Demonstration

From the repository root:

```sh
python3 -m geocities_rebuild.demo /tmp/geocities-demo
python3 -m unittest discover -s tests -v
```

The demo generates fictional data and refuses an existing output directory.
See [alpha instructions](docs/ALPHA.md) for the bounded real-data pilot.
The original read-only inventory CLI is also available:

```sh
python3 scripts/create_fixture.py /tmp/geocities-fixture
python3 -m geocities_rebuild preflight --source /tmp/geocities-fixture
python3 -m geocities_rebuild scan --source /tmp/geocities-fixture --output /tmp/geocities-test.manifest.json
```

## The Digital Time Capsules

The intended source collections include the Archive Team GeoCities Snapshot,
Chronomex, JCN Grab, Latecomer, and Santiago Grab. Source completeness and
published fixity must be verified independently. Never upload archive content,
private inventories, or credentials to this repository.

## A Little History

This repository descends from [Dragan Espenschied's original work](https://github.com/despens/Geocities),
through `kyledrake/Geocities`, and the contributions to One Terabyte of Kilobyte
Age. Nix McRetro's 2022 reconstruction pipeline expanded that work across
multiple Archive Team collections. Historical scripts and their history remain
in the [2022-archived branch](../../tree/2022-archived). Do not execute unreviewed
legacy scripts against originals.

## Preservation and Licensing

The reconstruction software is licensed under [AGPL-3.0-or-later](agpl3.txt).
Preserve the [original copyright notice](LICENSE) and contributor credits.

If you modify the software and people interact with your version over a
network, [section 13 of the AGPL](agpl3.txt#L540) requires you to prominently
offer those users the corresponding source for that version at no charge.

The archive collections are held separately. Each archived website retains
its own copyright and permissions.

**The old web deserves a second life. 💾**

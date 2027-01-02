# 📜 Licensing, Attribution and Redistribution Boundaries

This document states the project's public licensing and attribution boundaries for developers and researchers reusing or contributing to the repository. It describes current practice; legal terms in the repository licences and any third-party licences always govern.

## Project Software Licence

- The reconstruction software is licensed under **AGPL-3.0-or-later**; the full licence text is in [`agpl3.txt`](../agpl3.txt).
- The original copyright notice in [`LICENSE`](../LICENSE), attributed to **One Terabyte Of Kilobyte Age**, Copyright (C) 2013 Dragan Espenschied, is preserved unchanged. Its permission notice states that the toolset is free software under the GNU Affero General Public License, version 3 or any later version.
- Contributors and redistributors must preserve `LICENSE`, `agpl3.txt` and existing copyright/attribution notices when reusing or modifying repository code.
- The AGPL includes network-use obligations (section 13): if a modified version is made available for interaction over a network, users must be offered the corresponding source of that version. Any future private or network deployment must therefore retain a clear source-availability plan before deployment approval.
- Repository documentation, synthetic fixtures and test code are part of the software repository unless otherwise stated, while historical quotations and third-party material retain their original status and attribution.

## Archive Content and Historical Websites

- Original Archive Team collections, downloaded indexes, preserved payloads, reconstructed workspaces, private manifests and detailed evidence are **not relicensed** by this project and are not distributed through the public repository.
- Archived historical websites remain subject to their original copyrights, privacy interests and any applicable terms from their archival source. The project's public reports publish only aggregate results, methods and limitations.
- Public synthetic fixtures are invented for testing and must not incorporate real historical payloads, target identities, personal data or restricted archive content.
- Terms from external sources such as Arquivo.pt, Internet Archive or torrent metadata remain separate from the software licence. Access, citation, redistribution and storage conditions must be checked before any future retrieval or reuse.
- Ethical and privacy limitations for personal historical web content apply even where a copy is technically accessible. Do not publish private target lists, personal data, credentials or raw historical excerpts in public issues, commits, documentation or tests.

## Attribution and Upstream Lineage

- The project descends from [One Terabyte of Kilobyte Age / Dragan Espenschied's original work](https://github.com/despens/Geocities), through later community work including `kyledrake/Geocities`. The repository history, `LICENSE`, `README.md` and historical branches preserve that lineage; do not erase attribution in refactoring or documentation consolidation.
- Prior project research and external sources are cited in the [research register](RESEARCH-REGISTER.md), [scope assessment](SCOPE-ASSESSMENT.md) and relevant specialist documents. That research informed the project's methods and requirements; citations do not imply the project bundles third-party code.
- Collaborators are credited through Git history and documented contributor notes. New contributions should preserve human authorship where possible and should not use shared or automated accounts to misrepresent attribution.

## Third-Party Code, Tools and Licences

- No third-party runtime dependency is required by the current bounded standard-library pilot beyond Python, SQLite and ordinary operating-system tools. CI installs reviewed Ubuntu packages and fetches a pinned test oracle for synthetic tests; those components remain governed by their own upstream licences and are not relicensed by this repository.
- Upstream projects reviewed for potential future use (for example replay, catalogue/index or WARC tooling) carry their own licences, including copyleft and permissive licences. They were evaluated as research references; no adoption or bundling is authorised solely by their mention in public documentation.
- Before adding any third-party code, model, data fixture, font, image or other asset, record in the relevant change:
  1. project and version;
  2. source/commit and attribution;
  3. exact licence and any notices;
  4. whether and how it is bundled or linked;
  5. compatibility with AGPL-3.0-or-later distribution and the proposed deployment;
  6. security, maintenance and removal plan.
- Do not copy code from a repository whose licence is unclear or incompatible. Preserve required licence and attribution files when a dependency is added. Prefer standard-library code and small, clearly documented components where practical.
- Third-party archival or research data must be handled separately from code licensing: verify access terms, permission, privacy and redistribution conditions before storing or publishing.

## Reuse, Extraction and Future Components

- Reusable components extracted in future from this project must carry clear provenance and licence information. The default for project-derived code is AGPL-3.0-or-later with preserved attribution; any alternative licence arrangement requires explicit owner legal review and cannot retrospectively change existing releases.
- Documentation and schema specifications should identify the licence under which reusable examples and fixtures are provided. Reusable formats should avoid embedding restricted archive data.
- Attribution to this project is appreciated when methods or formats are reused, and required attribution for upstream components must be preserved. The goal is fair, transparent contribution to future historical web preservation work, not restricted or ambiguous reuse.

## Operational Boundaries

- Public licensing does not authorise access to private archive copies, original source archives, personal data, credentials or restricted services.
- No real historical payloads, private evidence, original archive inventories or restricted third-party datasets may be committed to Git. See [AGENTS.md](../AGENTS.md) and [PRESERVATION-AUDIT.md](PRESERVATION-AUDIT.md) for operational safety rules.
- Questions about licence compatibility, redistribution or external deployment must be resolved before publication or deployment; they are not implied approved by a documentation update.

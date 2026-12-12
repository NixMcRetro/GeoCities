# Current development handover

13th December 2026. This is the primary public technical restart point; GitHub
contains the code, decisions, documentation and CI history. Private historical
evidence, inventories, machine-specific details and any real archive data stay
outside Git. Do not copy private Drive documents or archive listings into Git.

## Controlling decisions

- Ubuntu Server 26.04.1 LTS x86-64 only; Ubuntu 26.04 container CI.
- Original compressed captures are authoritative subject to provenance/fixity.
  Rebuild v5 is independent historical comparison only, never a production base.
- Preserve raw bytes, case, membership, distinct captures and original metadata.
- Private LAN replay, Apache preferred; no final storage backend selected.
- Synthetic fixtures only until explicit approval for any original-data or
  hardware access. No legacy script execution, downloads of source collections
  or downloads over 100 MB without approval. Never modify original material.
- Work on develop-ubuntu-2604, keep PR #1 draft, do not modify main or historical
  branches. Verify GitHub identity and current head, CI, and PR state first.

## Start here

Read AGENTS.md, README.md, ARCHITECTURE.md, ROADMAP.md, PHASE-3.md, PHASE-4.md,
LEGACY-AUDIT.md and HISTORICAL-RULES.md. The November handover is historical.
Private evidence may be consulted only through authorised access; it is not a
dependency of synthetic development.

## Verified baseline

Commit 536ff29745e49900bef41efb6e85f2ec63d1e91f: [CI run 48984379451](https://github.com/NixMcRetro/GeoCities/actions/runs/48984379451)
passed 40 tests in 119.914 seconds (Ubuntu 26.04). Earlier run 48983642585
passed 32 tests. Phase 3 compared 12 backend/profile combinations successfully;
packed had least allocation, SQLite BLOB fastest in those synthetic trials.
Neither is a native N100 measurement or a production choice.

## Verified Phase 4B

Commit 3d53c758fac1a4f02a675f430d1ebe5ea192a454: [CI run 48984961417](https://github.com/NixMcRetro/GeoCities/actions/runs/48984961417) passed all 47 tests in 48.889 seconds on Ubuntu 26.04. Actual log inspected.

## Next gates

Phase 4D adds bounded batch scheduling, multi-publisher conflict reports and
process-interruption tests around atomic checkpoint publication. Verify Phase
4C and 4D CI logs; both were still running at authoring. Actual metadata
dialects, reviewed mapping and conversion, independent snapshot validation,
batch ledger and storage limits remain open. Then synthetic bounded stream
adapters, additional storage comparisons and independent Rebuild v5 regression testing.
Never infer complete archives from observed numbering or treat metadata hashes
as proof of publisher authenticity. No approved real-data or host trial.

See [Phase 4](PHASE-4.md) for exact implementation state and limitations. Update
this file and relevant technical docs at meaningful checkpoints rather than
duplicating private handovers.

## Phase 4E implementation checkpoint - 13th December 2026

Phase 4D verified in actual job log: 63 tests in 46.744 seconds, [CI 48985726752](https://github.com/NixMcRetro/GeoCities/actions/runs/48985726752). Phase 4E adds reviewed conversion and bounded latest-observation batch ledger; see [Phase 4](PHASE-4.md) for scope, limits and remaining gaps. CI for new implementation must be inspected. Next: strengthen audit persistence and ledger accounting/recovery as needed, then synthetic streaming adapters. No real data or hardware, no backend selection, PR remains draft.

## Phase 5A activation and implementation - 13th December 2026

Phase 4E initial 69 tests / 85.860 s and final 70 tests / 95.429 s verified in actual Ubuntu 26.04 logs, [final run 48986646972](https://github.com/NixMcRetro/GeoCities/actions/runs/48986646972) on 9e0f21da8c13ad025482cb743ab4be26e8660d03. Phase 5A adds strict sequential USTAR inventory bound to an expected SHA-256 and exact manifest. Read [Phase 5](PHASE-5.md) for limits and remaining gates. New CI not yet verified. No extraction, real-data use, host access or backend selection. Keep draft PR unmerged. Next: inspect CI, then compressed TAR and ZIP synthetic adapters; retain separate Phase 4 limitations.

## Phase 5B implementation - 13th December 2026

Phase 5A final 80 tests / 97.331 s verified on 0dc54708f02b0c86973f92b9881216edb0152618 ([CI 48987337763](https://github.com/NixMcRetro/GeoCities/actions/runs/48987337763)); initial 78 tests / 151.398 s also verified. Phase 5B adds bounded single-stream gzip/bzip2/XZ USTAR inventory with independent compressed/expanded caps and full compressed fixity. See [Phase 5](PHASE-5.md). New tests require actual CI verification. Next ZIP and nested/multipart adapters; no real source, host, backend selection or merge authorised.

## Phase 5C implementation - 13th December 2026

Phase 5B initial 87 tests / 88.807 s and final 88 tests / 47.790 s verified in actual Ubuntu 26.04 logs, [final CI 48988872873](https://github.com/NixMcRetro/GeoCities/actions/runs/48988872873) on 496c5634007f55c4275ea90efc33a366288f3b60. Phase 5C adds strict sequential ZIP32 stored/DEFLATE inventory with raw names, CRC, local/central checks and exact source fixity; see [Phase 5](PHASE-5.md) for scope and limits. New CI not yet verified. Next nested lineage/budgets and multipart/solid 7z, then durable publication and backend comparisons. No real data, host, backend selection or merge authorised.

## Phase 5D implementation - 13th December 2026

Phase 5C initial 97 tests / 100.610 s and final 98 tests / 81.099 s verified in actual Ubuntu 26.04 logs, [final CI 48989303023](https://github.com/NixMcRetro/GeoCities/actions/runs/48989303023) on 45a5a19b467500991f8d4201f5a4b28f23173386. Phase 5D adds explicit nested ordinal selection, bounded in-memory capture, cumulative work limits and parent-member lineage. Read [Phase 5](PHASE-5.md). New CI pending. Next verify actual logs, then multipart/solid 7z dependency/resource evaluation and derived publication. No real-data access, host access, backend selection or merge authorised.

## Phase 5E first gate - 13th December 2026

Phase 5D initial 105 tests / 47.399 s and final 107 tests / 96.885 s verified in actual Ubuntu 26.04 logs, [final CI 48990665761](https://github.com/NixMcRetro/GeoCities/actions/runs/48990665761) on 659b6cf573e5bed227243a7647c04a231332020b. Phase 5E first preflight adds pinned multipart ordering, per-volume fixity and strict 7z outer envelope CRC validation without concatenation or decode. Read [Phase 5](PHASE-5.md) and [7z decoder gate](7Z-DECODER-GATE.md). New CI pending. Next virtual seek stream and bounded real-format synthetic decoder trials; no member-level 7z support yet, no selected dependency/backend, no real-data/host access or merge authorised.

## Phase 5E virtual input checkpoint - 13th December 2026

First 7z preflight verified at fbd3b8f098bcc2597d387ebcef4b52936d349b34, [CI 48992791336](https://github.com/NixMcRetro/GeoCities/actions/runs/48992791336), 114 tests in 84.805 s, actual Ubuntu 26.04 log OK. Immutable synthetic virtual seek reader implemented with bounded rereads and operations; new CI pending. Next inspect CI, review exact decoder dependency and run actual-format synthetic solid/non-solid trials in a constrained worker. No disk-backed source adapter or actual 7z decoding yet; no real data, hardware, backend selection or merge authorised.

## Phase 5E virtual input verified - decoder trial activation - 13th December 2026

Implementation commit 56caaba0a9573e0fc6dff9e455342d05b06e41dd: [CI 48993690744](https://github.com/NixMcRetro/GeoCities/actions/runs/48993690744), actual Ubuntu 26.04 log inspected, 121 tests in 97.767 s, OK (all seven new virtual reader tests passed). This is the latest verified implementation baseline, not a real-format decoder trial. Next session: verify live account, branch, draft PR, and any newer documentation CI; read PHASE-5.md and 7Z-DECODER-GATE.md; review exact dependency version and security/support/licence, then implement a constrained synthetic solid/non-solid 7z trial with independently known member identities and measured resource usage. Prefer evaluating libarchive first, not adopting it without evidence. Keep raw UTF-16 name code units, ordinal and provenance separate from decoded paths; no filename-based extraction or unbounded solid-block allocation. If candidate cannot preserve identity, document and compare SDK/py7zr. Keep synthetic-only gate; no source archive, SSD, host, service access, original downloads, downloads over 100 MB, protected branch changes or backend choice without separate approval. Continue persistent derived publication and storage comparisons only after decoder gates are understood; all earlier unresolved real-data and durability limitations remain.

## Phase 5E first actual-format decoder trial - 13th December 2026

Restart documentation CI 48994110819 verified, 121 tests / 48.225 s. Preliminary Debian libarchive memory probe decoded three occurrences in both synthetic solid/non-solid LZMA2 archives. Added test-only constrained worker with verified virtual callbacks and fixed fixture cases, exact Ubuntu candidate package and dependency review in [decoder gate](7Z-DECODER-GATE.md). New Ubuntu CI pending; raw UTF-16 metadata parser, encoded headers, hardened containment, disk snapshot adapter and production dependency selection remain open. No real data/hardware access, PR remains draft and unmerged.

## Phase 5E decoder trial verified and disk input pilot - 13th December 2026

First actual-format trial 43b2916e3053e6a36f5cf9fde52bd8aabdd6f9b9 verified: [CI 48994812371](https://github.com/NixMcRetro/GeoCities/actions/runs/48994812371), 126 tests / 100.741 s actual log, exact Ubuntu libarchive13t64 3.8.5-1ubuntu2.3. Solid/non-solid/multipart decoding and duplicate occurrences, converted name/timestamp/payload fixity, CRC and read-budget rejection passed. New synthetic disk-backed cursor derives block digests during pinned preflight and revalidates touched chunks, descriptor identity, and final full reread under physical work cap; no immutable filesystem snapshot claim. Integrated disk multipart trial; new CI pending. See [decoder gate](7Z-DECODER-GATE.md). Raw UTF-16 parsing, encoded header, larger fixture and hardened containment gates remain. No dependency/backend selected, no real data/hardware/merge authorised.

## Verified disk input - 13th December 2026

Commit b62dfefda8bddbab6f3f35c38dbdb4af78a8760d, [CI 48995324230](https://github.com/NixMcRetro/GeoCities/actions/runs/48995324230): actual Ubuntu 26.04 log inspected, 133 tests in 100.778 s, OK. Disk multipart trial: 158 B input, 131 B decoded, 284 B logical read work, 442 B physical block work/10 calls including final recheck, 16,384 B allocated fixture volume blocks (not total scratch), 98,528 KiB peak worker RSS, 0.049844 s CPU, 0.001283906 s decode and recheck. Final snapshot recheck true. All six disk cursor tests passed. No production snapshot or throughput inference.

## Independent header metadata trial - 13th December 2026

Added strict synthetic-only sevenzip_header reader over paired verified cursor/preflight report. Independently parses plain headers and one inline Copy/LZMA2 encoded header stream with required decoded CRC, exact length/EOF, 4 MiB header cap and 8 MiB dictionary cap. Main streams restricted to one Copy/LZMA2 coder per folder, bounded packed/unpacked extents, substream counts/sizes/CRC claims. Raw UTF-16LE name bytes preserved by ordinal before conversion, including invalid surrogate sequences (flagged, not normalised); inline FILETIME and attributes retained as integers, empty file/directory flags recorded. Duplicate/unknown/external properties, anti-items, unsupported coders, malformed extents and oversized limits rejected. No member payload verification or filesystem path approval from metadata alone. Integrated independent metadata comparison before libarchive decoding of all existing synthetic regular-file cases, plus encoded header worker and seven parser tests; expected 141 tests, CI pending. Strict subset, not general 7z support; additional coders, external properties, encryption, mixed empty entries in decoder, independent external fixture oracle, sandbox and production snapshot remain open. Do not use on real data.

## Verified independent header trial - 13th December 2026

Implementation 63549615bf00d8983ef2a5c39f7368345156d290, [CI 48996034382](https://github.com/NixMcRetro/GeoCities/actions/runs/48996034382): actual Ubuntu 26.04 log inspected, 141 tests in 50.010 s, OK. Seven parser tests and one new encoded-header worker passed; all previous regressions passed. Independent parsed raw UTF-16LE names matched fixture identity by ordinal for all five successful worker modes, including two identical names with different payloads. Encoded header trial: 179 B archive, 131 B output, 580 B combined metadata/decoder read work, five reads/seven seeks, 98,584 KiB worker peak RSS and 0.00094883 s combined metadata/decode wall time. Disk multipart with independent parser: 390 B logical/560 B physical block work, 11 physical block calls, final snapshot recheck retained. These are tiny synthetic observations, not N100 production measurements. Header CRC mismatch is now rejected by metadata comparison before payload decode in the bad-CRC worker; the earlier decoder-only rejection remains separately verified. Next strengthen cursor/report identity binding, add independently generated and corrupted packed-data fixtures, expand codec/empty-entry coverage where justified and harden worker isolation. No production decoder/backend selected; Phase 5E remains active. No real data, host, SSD, service, or protected-branch changes; draft PR remains unmerged.

## Phase 5E identity and containment continuation - 13th December 2026 AEDT

Fresh regular ChatGPT chat requested. This activation supersedes earlier operational next steps only. Verified implementation 63549615bf00d8983ef2a5c39f7368345156d290: CI 48996034382, 141 tests / 50.010 s. Documentation head 78c78c51654f9083d42093bc07a6733b05b5b1d3 also verified from actual Ubuntu 26.04 log: [CI 48996233512](https://github.com/NixMcRetro/GeoCities/actions/runs/48996233512), 141 tests / 49.667 s, OK. PR #1 remains draft and unmerged. No production decoder/backend selected.

Restart with AGENTS.md, this handover, PHASE-5.md, 7Z-DECODER-GATE.md, ARCHITECTURE.md, ROADMAP.md and PR comments/review threads. Verify authenticated NixMcRetro account, branch, latest CI and private operational handover. Next: (1) bind verified cursor to immutable manifest/report identity internally; reject mismatched or mutated reports and preserve cumulative read accounting; (2) add independently generated tiny solid/non-solid, plain/encoded and multipart 7z fixtures with reviewed/pinned generator, corruption and unsupported/encrypted feature rejection, compare per-occurrence metadata and payload digests with independent oracle; (3) strengthen worker containment and test CPU/memory/wall/output/scratch/process/network restrictions and crash cleanup, distinguish enforced limits from observations; (4) address strict-subset limitations and immutable production snapshot/scale design without real-data access; (5) proceed toward Phase 5F persistent derived publication, interrupted recovery and backend comparisons only when relevant gates pass. Keep public technical documentation in GitHub and private evidence separate. No original archives, hardware, external SSD, service changes, downloads over 100 MB or original archive downloads, protected branch writes or PR merge without separate approval. Use synthetic fixtures only, Ubuntu Server 26.04.1 LTS x86-64 sole deployment target, original-source-first, Rebuild v5 comparison only. Record measured results, limitations and actual CI, not inferred performance.

## Phase 5E report identity binding - 13th December 2026

Activation head deda124dff8b33ee9c5b2e713367a83ce34df8d3, [CI 48996842260](https://github.com/NixMcRetro/GeoCities/actions/runs/48996842260), actual Ubuntu 26.04 log inspected: 141 tests in 85.154 s, OK. Both virtual cursor factories now bind the complete preflight report as immutable canonical JSON bytes, including the disk snapshot key. The header parser verifies equality before any seek/read, uses a detached internal report, and includes the report SHA-256, manifest/archive/collection/role and optional snapshot identity in metadata. Equal JSON content is allowed for identical verified source identities; no object-identity or hostile Python-caller security claim. Mismatched input is rejected without resetting or consuming cursor work; subsequent valid reads remain cumulatively charged. The shared preflight now rejects non-synthetic evidence claims before reading. Four binding tests, one non-synthetic preflight test and one repinned corrupt packed-data worker test added (147 expected tests, CI pending). The packed corruption case leaves outer header intact; no successful decode report may be emitted. Independent generator/oracle, stronger worker containment, compatibility and production snapshot gates remain open. No real data, hardware, backend selection or merge authorised.

## Phase 5E constrained worker lifecycle trial - 13th December 2026

The synthetic worker now uses a Linux x86-64 default-deny seccomp allowlist after trusted fixture preparation, dependency/converter preload and cursor verification. The exact CI-only libseccomp2 candidate is 2.6.0-2ubuntu5 ([Ubuntu package index](https://packages.ubuntu.com/libseccomp2), [API](https://man7.org/linux/man-pages/man3/seccomp_rule_add.3.html)); no host installation. Sets no_new_privs, fails closed if filter installation fails, allows only listed descriptor/memory/time/signal/exit syscalls, denies new path opens, process creation, socket creation, exec and new pipes. Parent creates a private scratch root, closes inherited descriptors, uses bounded stdout/stderr files, starts a new process session and kills/reaps the worker on timeout/interruption; scratch is cleaned by parent even after child crash. Existing 256 MiB address-space, 2 s CPU, 64 KiB per IPC file, 32 FD and zero core limits retained. Six new tests exercise syscall denials, allocation limit, hard CPU kill, wall timeout, file output limit, partial-output crash and fresh-worker recovery; CI pending (153 expected total if previous run passes). No claim of a complete production sandbox: trusted preparation runs before filter, allowed stat calls may expose metadata, inherited descriptors and allowed native calls remain a boundary, no cgroup-wide accounting or quota/power-loss guarantees. Scratch fixture bytes are measured, not a general temporary storage quota. No production dependency/backend selected.

Independent generator review: Ubuntu 26.04 public 7zip 26.00+dfsg-1 is in universe; [USN-9534-1](https://ubuntu.com/security/notices/USN-9534-1) lists 26.00+dfsg-1ubuntu0.1~esm1 via ESM Apps. Avoid unpatched distro package for trials. Upstream [7-Zip 26.06 release](https://github.com/ip7z/7zip/releases/tag/26.06), Linux x64 asset 7z2606-linux-x64.tar.xz, 1,575,552 bytes, GitHub asset digest sha256:2b539cf067b2ad48e1baa5093dbaa8818b73542d1222a0ffde9dc5f2922ea62e. Candidate for fixed synthetic generator/oracle only, not downloaded or executed in this commit; review licence/security/provenance and enforce digest and bounded execution before use. No originals or hardware accessed.

## Phase 5E independently produced fixture and oracle trial - 13th December 2026

Added CI-only upstream 7zz 26.06 release retrieval with exact 1,575,552-byte length and SHA-256 pin, reads only the regular executable member from the verified release tarball (no general archive extraction, no committed binary). Release and asset digest checked against [upstream release metadata](https://github.com/ip7z/7zip/releases/tag/26.06); [licence](https://github.com/ip7z/7zip/blob/26.06/DOC/License.txt) mainly LGPL with separate unRAR restriction; [CVE-2026-125742](https://nvd.nist.gov/vuln/detail/cve-2026-125742) fixed in 26.06. Not a general security clearance or production dependency choice. Disposable CI only; <2 MB release download, <8 MiB extracted executable, no host install. Trusted setup phase generates fixed synthetic 7z archives using independent executable and compares technical listing and exact-name stdout payloads against known input size/CRC/SHA-256 before libarchive decoding by ordinal. Oracle does not extract files by archive path; names are known distinct synthetic inputs, so this cannot be the oracle for duplicate-name identity. Hand-authored duplicate-name tests retained. Six new cases: plain solid/non-solid, independently split multipart, encoded-header compatibility observation, encrypted-header and unsupported LZMA codec rejection. Actual Ubuntu CI pending (159 expected total if preceding runs pass). Unsupported encoded-header outcomes explicitly reported, not counted as successful decoding. Remaining empty-entry decoding, further metadata dialects, aggregate scratch/cgroup limits, stronger production isolation and snapshot gates open. No original data, host, protected branch or merge authorised.

## Phase 5E identity, containment and independent oracle checkpoint - 13th December 2026

Actual Ubuntu 26.04 job logs inspected:

| Implementation | CI | Result |
| --- | --- | --- |
| `deda124dff8b33ee9c5b2e713367a83ce34df8d3` | [48996842260](https://github.com/NixMcRetro/GeoCities/actions/runs/48996842260) | 141 passed, 85.154 s |
| `3985925c80bc403c597a91fb3c26039a2a9f32aa` | [48997774042](https://github.com/NixMcRetro/GeoCities/actions/runs/48997774042) | 147 passed, 101.625 s; identity binding and corrupt packed bytes |
| `99450b7f77ace039cd1567f08f1632a7cb4c89a8` | [48998160293](https://github.com/NixMcRetro/GeoCities/actions/runs/48998160293) | 153 passed, 80.936 s; six containment/lifecycle tests |
| `ee4f0aa8af054551f790913610e95fc95a696413` | [48998508531](https://github.com/NixMcRetro/GeoCities/actions/runs/48998508531) | 159 run, three failures, 54.548 s; independent trial |
| `8a18d875f68ba847e714361ee3dbed664555dda3` | [48998960809](https://github.com/NixMcRetro/GeoCities/actions/runs/48998960809) | Correction CI pending at authoring; 160 expected tests |

The independent generator release length and digest were verified in CI; executable SHA-256 `f94066e93f9a807547a3bff1021b3ec79d5ea4f57dfead018e9698182ad283b5`. Independent listing and payload oracle succeeded for the three explicit compatibility rejections (encoded header unsupported coder; encrypted header exceeds numeric budget; plain unsupported coder). This is rejection evidence, not positive libarchive decode or precise encryption classification. The positive independent plain solid and multipart cases failed at a lazy Python UTF-16 codec import blocked by seccomp; non-solid failed at duplicate/unsupported file property. Correction preloads the codec without weakening the filter, accepts repeated zero-only alignment dummy properties (with a regression for nonzero rejection), and adds a property tag to the rejection diagnostic. The latter is a compatibility hypothesis until the corrected run is inspected.

Continue with corrected CI logs, independent ordinal comparisons, bounded encoded-header dialect support, empty files/directories and explicit encrypted-feature classification. Retain strict unsupported-feature rejection and existing duplicate-name fixtures. Production snapshot, aggregate worker isolation, native N100 measurements, durable publication and storage backend selection remain open. See [Architecture](ARCHITECTURE.md) for production boundary design. No original archives, host, SSD, service or protected branch access; PR #1 remains draft/unmerged.

## Phase 5E independent compatibility expansion - 13th December 2026

Corrected implementation 8a18d875f68ba847e714361ee3dbed664555dda3, [CI 48998960809](https://github.com/NixMcRetro/GeoCities/actions/runs/48998960809): actual Ubuntu 26.04 log, 160 tests / 101.896 s, OK. Documentation head bec524367846583909eab35915586875c6290805, [CI 48999089803](https://github.com/NixMcRetro/GeoCities/actions/runs/48999089803), 160 tests / 55.533 s, OK. Independent 7zz plain solid/non-solid/native four-volume solid matched raw UTF-16LE names, timestamps, ordinals, sizes, CRC and SHA-256 against libarchive. 206/244/206 B input, 131 B decoded, 534/626/534 B logical cursor work; 98,540 KiB peak RSS in implementation run; tiny CI observations only. Three explicit compatibility rejections remained. New trial supports bounded single-coder LZMA1 only for encoded headers, not member data; pinned packed extent, exact decoded size and mandatory CRC, dictionary 4 KiB–8 MiB and lc/lp/pb validation. Python raw LZMA1 without EOS cannot attest full compressed consumption; expose EOF observation, do not claim canonical compressed termination. Single AES coder explicitly rejected; multi-coder graphs rejected before interpretation, not necessarily encryption classified. Added mixed empty regular file/directory independent oracle and decoder comparison (directory slash conversion distinguished from raw name), positive encoded header requirement, two parser regressions; 163 expected tests, CI pending. No new production dependency, backend, hardware, original-data or merge approval.

## Phase 5E parent validation trial - 13th December 2026

Verified implementation 21518f7f9856c80ea750045afbd56ae003a1d96c, [CI 49001849608](https://github.com/NixMcRetro/GeoCities/actions/runs/49001849608): actual Ubuntu 26.04 job log, 163 tests / 120.994 s, OK. Independent LZMA1 encoded header succeeded without EOS (226 B input, 131 B output, 768 B logical work, 12 operations); mixed directory/empty regular file plus three streams succeeded (286 B input, 131 B output, 774 B logical work, seven operations). Both 98,700 KiB worker peak RSS. Raw directory name does not include libarchive's converted trailing slash. Encrypted multi-coder header rejected before coder interpretation; single AES rejection regression passed. Unsupported member LZMA rejected. Tiny CI observations, not N100 performance.

New synthetic-only parent validation requires normal exit, empty diagnostic, bounded UTF-8 JSON, no duplicate fields/nonfinite constants, exact result/occurrence schema, parent-known fixture sequence, identity pins, independent payload bytes/CRC/SHA-256 recalculation, size and cursor budgets, and explicit rejection-only schema for excluded codecs. Fixed external positive pins are from prior independently produced CI fixtures; changes in generator output must be reviewed, never automatically repinned. Parent reconstructs hand-authored inputs. Bytes are capped at 1 KiB, report at 64 KiB; no files published. Two new tests exercise failed exit, malformed/duplicate/oversized IPC, false identities, reordered records, altered bytes/digests and resource claims; 165 expected tests, CI pending. This validates synthetic protocol/data, not execution attestation: compromised worker could fabricate known fixture bytes or metrics; external fixture creation still occurs within trusted worker setup, and production descriptor binding, parent-side actual byte staging, aggregate cgroups/quota and exact non-EOS compressed consumption remain open. No production dependencies or backend selected; no originals, hardware or merge authorised.

## Phase 5E trusted preparation separation - 13th December 2026

Verified implementation 661ca871617186a21cfd12601a9e0bfdf8b88d06, [CI 49002543667](https://github.com/NixMcRetro/GeoCities/actions/runs/49002543667): actual Ubuntu 26.04 job log, 165 tests / 130.542 s, OK; both adversarial parent tests passed. New trial separates independently generated fixture/oracle preparation into its own resource-capped process and private scratch root, with a bounded binary volume packet returned to the parent. Parent derives actual input pins, compares fixed positive fixture pins, and binds rejection-only reports to actual generated input (including random encrypted fixture). Parent seals the bounded packet in a Linux memfd against writes, growth and shrinkage, and passes it as decoder stdin; decoder verifies seals and exact packet extents. No generator executable environment in decoder. Disk multipart case uses parent-created read-only inherited regular volume descriptors; parent rechecks bytes after worker exit, existing worker block verification and final snapshot check retained. Two tests cover sealed write/truncate denial, unsealed and malformed packet rejection; 167 expected tests, CI pending. Preparation and decoder each retain existing per-process resource bounds and separate wall supervision; this is not aggregate cgroup accounting, and trusted preparation still precedes decoder seccomp for input/descriptor validation and library preload. Memfd is bounded tiny synthetic transport only, not a scalable production snapshot or proof of worker honesty. No originals, hardware, production backend or merge authorised.

## Phase 5E serial aggregate accounting trial - 13th December 2026

Verified implementation 5e3ac9af4f21091ff83bf4bd9bb1eadc44d406ce, [CI 49003384006](https://github.com/NixMcRetro/GeoCities/actions/runs/49003384006): actual Ubuntu 26.04 job log, 167 tests / 56.309 s, OK; sealed mutation and malformed/unsealed rejection tests passed. New synthetic parent ledger shares 25 s job wall deadline between stages, retains per-stage timeouts, charges waited-child CPU deltas (6 s cumulative acceptance cap), cumulative IPC (192 KiB), named scratch logical observations (256 KiB), named scratch + IPC allocated observations (1 MiB), 128 named entries per observation and 64 KiB sealed packet. Reports per-stage and aggregate observations, requires both stages for external acceptance, latches budget rejection, and rejects symlink/nonregular/aliased scratch entries. Four new tests (171 expected): cumulative cap exhaustion, shared deadline/stage order, scratch inventory, actual worker IPC rejection and fresh recovery. CI pending. CPU is post-reap serial RUSAGE_CHILDREN accounting, not live process-tree enforcement; named scratch is post-stage, unlinked generator temporary files are not observed, and allocations may exceed limits transiently. No aggregate RSS inference or kernel cgroup/quota claim. Production requires delegated cgroup v2 memory/pids/CPU controls and dedicated scratch capacity enforcement plus independent wall supervision; no host changes or cgroup writes authorised. No original data, production backend or merge authorised.

## Geo7 closure / Geo8 activation - 13th December 2026 AEDT

Verified implementation `f2039a601ca60951a2bbdd3c2e67bb6e2248188e`, [CI 49008679800](https://github.com/NixMcRetro/GeoCities/actions/runs/49008679800), actual Ubuntu 26.04 job 150742295072: 171 tests in 104.983 s, OK. All four serial budget tests passed (cumulative caps, deadline/order, scratch inventory, actual worker rejection and recovery). Prior verified implementations: 21518f7 (163 tests), 661ca87 (165), 5e3ac9a (167). Serial job observations include a native four-volume independent fixture with 0.162492 s waited-child CPU, 0.229211 s wall, 2,309 B IPC, 337 B named logical scratch, 36,864 B observed allocated storage, 230 B sealed packet; tiny CI data, not production or peak memory. No live aggregate kernel quota claim.

Next chat: Phase 5E remains active. Read complete controlling documents and review threads, verify authenticated NixMcRetro and current development head/CI. First design and test delegated cgroup v2 containment (memory/pids, CPU usage/deadline and whole-group termination), dedicated scratch capacity enforcement, and fail-closed capability detection using synthetic CI only. Do not alter actual host cgroups, mount points, storage, services or privileges. If CI cannot provide delegation, explicitly distinguish model/unit tests from live enforcement and record the blocker. Then develop scalable parent-owned immutable source snapshots, exact non-EOS compressed consumption evidence where feasible, and durable staging/recovery design for Phase 5F; no production ingest until gates and approval. Compare SQLite shards, packed storage, WARC and ext4 before backend selection. Retain all existing source preservation and provenance rules, synthetic-only access, no original archive downloads or downloads above 100 MB, no host/SSD/service/destructive actions, no execution of archived content, no protected history changes, no merge of draft PR #1 without explicit approval. GitHub remains public-safe primary record; private evidence stays in existing private Drive. Continue autonomously in ordinary Chat, minimal manual tasks, actual CI evidence only.

## Geo8 - Kernel Containment Contract Model - 13th December 2026 AEDT

Restart activation head `79fdfa1f02f56d023f0c0eaf93866e6aaf727bf9`, [CI 49009011370](https://github.com/NixMcRetro/GeoCities/actions/runs/49009011370), actual Ubuntu 26.04 job 150743357373: 171 tests / 102.680 s, OK. Implementation baseline separately verified again: 171 / 104.983 s.

New test-only containment contract and read-only conventional cgroup mount observation. Six tests model strict prerequisites, terminal rejection, cumulative CPU/deadline, resource events, monotonic counters, empty group/reaping and parent output validation. The diagnostic checks mount type, read-only flag and visible controllers, never writes cgroups or infers delegation from visibility. Live launch unconditionally refuses; model acceptance is not kernel enforcement. CI pending (177 expected). Existing synthetic decoder path unchanged.

See [Kernel containment and snapshot design](KERNEL-CONTAINMENT.md) for the proposed delegated boundary, scratch capacity, immutable sources and acceptance tests. No host changes, originals, production dependency/backend choice, or merge authorised. Phase 5E remains active.

## Geo8 - Synthetic fs-verity and Descriptor Window Trial - 13th December 2026 AEDT

Added test-only Linux x86-64 UAPI fs-verity enable/measure experiment on freshly created, exclusive synthetic files in a private disposable test directory. No original source input, no mount, filesystem feature enablement, privilege or host configuration. Each synthetic file is capped at 1 MiB and the ordered set at eight volumes. After sealing, full streamed SHA-256 is checked against independently known fixture bytes; verity measurement is separately pinned. A one-descriptor-per-read window verifies ordinal, device, inode, length and verity digest before and after each read, rejects reordered or aliased pin sets, and latches failure; 64 reopens, 64 KiB/request and 2 MiB total logical read cap. No decoder integration, source manifest binding, durable directory identity or production scale claim. The caller is a trusted synthetic test supervisor, not an adversarial Python caller.

Four additional tests: simulated identity/order/budget and replacement/digest rejection; actual unsealed-file refusal; optional live kernel fs-verity synthetic enable, verified read and write-open denial. If the filesystem or permissions do not support verity, the live test is explicitly skipped with errno, not treated as successful enforcement. No fallback to an unsealed file. The fs-verity experiment does not prove cgroup or scratch quota support. CI pending (181 tests expected including any explicit skip). See [Linux fs-verity UAPI](https://docs.kernel.org/filesystems/fsverity.html) and [containment design](KERNEL-CONTAINMENT.md). No production selection or Phase 5F activation.

## Geo8 Verification and Exact LZMA1 Consumption Investigation - 13th December 2026 AEDT

Verified containment model implementation `2c625b4cad1995a27657ec336e6beb591f92b5db`: [Ubuntu 26.04 CI 49009633642](https://github.com/NixMcRetro/GeoCities/actions/runs/49009633642), actual job 150745386844, **177 tests in 100.312 s, OK**. All six new model/diagnostic tests passed. Actual probe: v2 conventional mount present; cpu, memory, pids visible (no required controllers missing); mount_readonly=true; live_verified=false. Thus no writable delegated group was demonstrated in existing container, no live enforcement or scratch quota exercised. No attempt to change runner privileges/mounts/cgroups.

Separate snapshot trial `f54b5d3fb069dd7dc57a713654425f6fd3b864e9`, [CI 49009907616](https://github.com/NixMcRetro/GeoCities/actions/runs/49009907616), compilation and pinned generator setup passed; fixture results still pending at this checkpoint. 181 tests expected including any explicit unavailable skip. Do not claim fs-verity positive until actual log inspected.

Preliminary exact-consumption research: [liblzma LZMA1EXT options](https://www.tukaani.org/xz/liblzma-api/structlzma__options__lzma.html) and [raw-buffer API](https://tukaani.org/xz/liblzma-api/filter_8h.html) expose known expanded size, optional end marker, and input/output positions. [7-Zip SDK LZMA API](https://github.com/ip7z/7zip/blob/main/DOC/lzma.txt) also exposes consumed input and finish status; compare later. Executed standalone synthetic C diagnostic (source preserved in tests/lzma1ext_probe.c; not an automated CI test) in disposable x86-64 Debian 13 environment using already available cc and liblzma 5.8.1, no installation or download. 44-byte known payload, 4 KiB dictionary, fixed 256-byte buffers, same library generated and decoded fixtures. Compiled with cc -std=c11 -Wall -Wextra -Werror and -llzma.

| Case | Return | Input consumed/available | Output/expected | Accepted by complete check |
| --- | --- | --- | --- | --- |
| No EOS exact | 0 | 50/50 | 44/44 | Yes |
| No EOS appended byte | 0 | 50/51 | 44/44 | No |
| No EOS truncated | 9 | 0/49 | 0/44 | No |
| No EOS wrong expected size | 0 | 49/50 | 43/43 | No |
| EOS allowed exact | 0 | 55/55 | 44/44 | Yes |
| EOS appended byte | 0 | 55/56 | 44/44 | No |
| EOS forbidden | 9 | 0/55 | 0/44 | No |

This shows return success alone does not establish complete packed consumption; compare exact input extent, expected decoded length, independently known CRC/digest and finish semantics. Failure positions are not consumption evidence. No assertion of canonical termination or all-stream correctness. Next validate exact Ubuntu package/version/security/licence, use independently generated pinned 7zz encoded-header fixture and repinned appended/truncated cases, impose existing dictionary/output caps and integrate only after independent compatibility evidence. Do not introduce native ABI bindings or relax existing seccomp in production prematurely.

Remaining gates: actual delegated kernel controls, scratch byte/inode quota including unlinked files, immutable volume set/manifest binding and production descriptor lifetime, exact non-EOS consumption on independent fixtures. For the test-only snapshot trial, harden reopened special-file handling (nonblocking open before regular-file validation) and narrow unavailable classification to enable-time failures; no publication until all relevant gates pass. Durable staging and backend comparisons remain planned; Phase 5F not activated. No originals, protected branches, hardware, privileges, services or merge authorised.

## Geo8 Snapshot CI Verification and Hardening - 13th December 2026 AEDT

Snapshot trial `f54b5d3fb069dd7dc57a713654425f6fd3b864e9`, [CI 49009907616](https://github.com/NixMcRetro/GeoCities/actions/runs/49009907616), actual Ubuntu 26.04 job 150746273390: 181 tests run in 137.212 s, 180 passed, one explicit skip, no failures. Both simulated window tests and actual unsealed ordinary-file refusal passed. The live fs-verity enable test reported errno 25 (ENOTTY), unavailable or not permitted, and was skipped; no immutable kernel file success established. Existing CI cgroup mount remains read-only. Documentation/research head `064228dd4a46be9e44193482f76a244c27d507b9` has separate [CI 49010192287](https://github.com/NixMcRetro/GeoCities/actions/runs/49010192287) pending at this checkpoint.

Follow-up hardening: nonblocking open prevents a substituted FIFO from blocking before regular-file validation; new synthetic FIFO regression. Only recognised errors from the enable ioctl itself now cause the explicit unavailable skip, not later verification/read errors. 182 tests expected including any explicit skip; CI pending. No production snapshot or kernel enforcement claim; Phase 5E remains active.

## Geo8 Independent Native LZMA1EXT Trial - 13th December 2026 AEDT

Hardening head `181958399ce164c697b877676cb2b1ee460aaba2` verified in actual Ubuntu 26.04 [CI 49010322529](https://github.com/NixMcRetro/GeoCities/actions/runs/49010322529): job 150747642477, 182 run in 118.279 s, 181 passed, one explicit fs-verity ENOTTY skip, no failures. FIFO regression passed.

New test-only native liblzma ABI experiment uses the installed liblzma.so.5 (no new packages, compiler, downloads or decoder changes). Linux x86-64 public lzma_options_lzma prefix, library-owned options allocated via lzma_properties_decode, checked ABI/property fields, explicit LZMA1EXT known expanded size and EOS flag, 64 KiB input/output and 8 MiB dictionary caps, exact successful input/output positions. Native probe runs on fixed trusted synthetic fixture bytes only, outside the decoder sandbox. It is not an approved native binding. Two new tests: same-library EOS/append behaviour and independently generated fixed 7zz encoded-header (existing pinned 226-byte archive and exact manifest hash), independent oracle preparer remains separate, strict parser locates the packed header, native output must match decoded CRC and prior Python header SHA-256, appended/truncated packed byte and wrong size must reject. Mutations are directly at the isolated packed-stream boundary, not repinned complete archives. Logs report version, return code, input/output positions and acceptance; no results claimed before CI. 184 expected including optional explicit skips; target CI requires 7zz. Further full archive mutation tests and production ABI/security review remain open. [liblzma options reference](https://www.tukaani.org/xz/liblzma-api/structlzma__options__lzma.html). Phase 5E remains active; no original data or host changes.

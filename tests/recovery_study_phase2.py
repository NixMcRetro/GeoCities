"""Phase 2 real-input adapter and scorer for the bounded R10/R3 recovery study.

Test-only preparation for independent review: no real target strings or archive
data are embedded here, and nothing in this module executes against the real
Phase 0 sample unless invoked separately after approval.  Frozen Phase 1
methods/policy are imported unchanged from recovery_study_trial.
"""
from collections import Counter, defaultdict
import codecs
from dataclasses import asdict, dataclass, fields as dataclass_fields, replace
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import stat
from types import MappingProxyType

import recovery_study_trial as trial

EXPECTED_METHOD_FINGERPRINT = (
    "89eb7a8ef83b14bb8e802139ae32e1aac2e102eeb4a3f89026a464d513815b83")
EXPECTED_TEMPORAL_POLICY_FINGERPRINT = (
    "d3ed7be65de9a52a86a35e3d9f7a34ce29b52751a954851044dafdf0e3b288d7")
EXPECTED_STUDY_PLAN_COMMIT = "557db57cda26612fe2b548d8711e1c5ecb12a59a"
REQUIRED_BASELINE_FILES = (
    "missing-audit.json",
    "reference-audit.json",
    "redirect-audit.json",
)
PHASE2_WALL_SECONDS = 1200.0
PHASE2_MAX_RSS_KIB = 2 * 1024 * 1024
PHASE2_MAX_PAYLOAD_BYTES = 64 * 1024 * 1024
PHASE2_MAX_SCRATCH_BYTES = 256 * 1024 * 1024
PHASE2_MAX_LEDGER_BYTES = 20 * 1024 * 1024
PHASE2_HOST_MEMORY_RESERVE_BYTES = 2 * 1024 * 1024 * 1024
PHASE2_HOST_DISK_RESERVE_BYTES = 1024 * 1024 * 1024
WILSON_Z = 1.96

TARGET_LABELS = (
    "exact-url-evidence",
    "dated-alias-evidence",
    "payload-only-different-url",
    "contextual-only",
    "ambiguous/conflicting",
    "no-evidence",
    "unknown",
)
CANDIDATE_LABELS = (
    "supported",
    "contradicted",
    "unknown-unadjudicated",
)
INFERRED_SUPPORT_LABELS = ("payload-only-different-url", "contextual-only")
NEGATIVE_TRUTH_LABELS = ("no-evidence", "ambiguous/conflicting")


@dataclass(frozen=True)
class OccurrenceContext:
    source_archive_sha256: str
    source_encoding: str = "utf-8"
    page_date: str | None = None


@dataclass(frozen=True)
class TargetSpec:
    ordinal: int
    sample_id: str
    target_url: str
    stratum: str
    occurrence_ids: tuple[int, ...]
    missing_reference_count: int
    contexts: tuple[OccurrenceContext, ...]


@dataclass(frozen=True)
class CandidateMaterial:
    captures: tuple


class LedgerLimitExceeded(RuntimeError):
    """Private ledger would exceed its pre-registered size cap."""


@dataclass(frozen=True)
class BlindedAdjudication:
    rows: tuple
    private_mapping: MappingProxyType
    ledger_sha256: str


class _VerifiedToken:
    pass


_VERIFIED_TOKEN = _VerifiedToken()


class VerifiedFrozenInputs:
    """Opaque capability returned only after frozen input verification."""
    __slots__ = ("registration", "sample_manifest", "manifest", "targets",
                 "sample_sha256", "registration_sha256", "manifest_sha256",
                 "summary_sha256", "baseline_sha256", "configuration",
                 "sample_summary", "_token")

    def __init__(self, *, registration, sample_manifest, manifest, targets,
                 sample_sha256, registration_sha256, manifest_sha256,
                 summary_sha256, baseline_sha256, configuration,
                 sample_summary, _token=None):
        if _token is not _VERIFIED_TOKEN:
            raise TypeError("VerifiedFrozenInputs must be created by "
                            "verify_frozen_phase0_inputs")
        object.__setattr__(self, "registration", registration)
        object.__setattr__(self, "sample_manifest", sample_manifest)
        object.__setattr__(self, "manifest", manifest)
        object.__setattr__(self, "targets", targets)
        object.__setattr__(self, "sample_sha256", sample_sha256)
        object.__setattr__(self, "registration_sha256", registration_sha256)
        object.__setattr__(self, "manifest_sha256", manifest_sha256)
        object.__setattr__(self, "summary_sha256", summary_sha256)
        object.__setattr__(self, "baseline_sha256", baseline_sha256)
        object.__setattr__(self, "configuration", configuration)
        object.__setattr__(self, "sample_summary", sample_summary)
        object.__setattr__(self, "_token", _token)

    def __setattr__(self, name, value):
        raise AttributeError("VerifiedFrozenInputs is immutable")


def _require_verified_inputs(verified_inputs):
    if (not isinstance(verified_inputs, VerifiedFrozenInputs)
            or verified_inputs._token is not _VERIFIED_TOKEN):
        raise TypeError("VerifiedFrozenInputs capability is required")
    expected = frozen_configuration()
    if verified_inputs.configuration != expected:
        raise ValueError("Verified frozen configuration no longer matches")
    return verified_inputs


def _check_guard(guard, phase):
    if guard is not None:
        guard.check(phase=phase)


class _TargetView:
    """Lightweight target-specific view sharing the global candidate indexes."""
    __slots__ = ("missing", "captures", "aliases", "baseline_captures", "exact",
                 "by_payload", "by_host_basename", "by_host_basename_fold",
                 "aliases_by_from")

    def __init__(self, base, missing):
        self.missing = missing
        self.captures = base.captures
        self.aliases = base.aliases
        self.baseline_captures = base.baseline_captures
        self.exact = base.exact
        self.by_payload = base.by_payload
        self.by_host_basename = base.by_host_basename
        self.by_host_basename_fold = base.by_host_basename_fold
        self.aliases_by_from = base.aliases_by_from


def phase2_budget():
    return trial.RunBudget(
        wall_seconds=PHASE2_WALL_SECONDS,
        max_rss_kib=PHASE2_MAX_RSS_KIB,
        max_analysis_payload_bytes=PHASE2_MAX_PAYLOAD_BYTES,
        max_scratch_bytes=PHASE2_MAX_SCRATCH_BYTES,
    )


def phase2_host_preflight(target_path, *, budget=None):
    return trial.host_capacity_preflight(
        target_path,
        budget=budget or phase2_budget(),
        host_memory_reserve_bytes=PHASE2_HOST_MEMORY_RESERVE_BYTES,
        host_disk_reserve_bytes=PHASE2_HOST_DISK_RESERVE_BYTES,
        ledger_reserve_bytes=PHASE2_MAX_LEDGER_BYTES,
    )


def canonical_json_bytes(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def canonical_sha256(data):
    return sha256(canonical_json_bytes(data)).hexdigest()


def frozen_configuration(*, max_candidates=trial.DEFAULT_MAX_CANDIDATES,
                         global_limit=trial.DEFAULT_GLOBAL_ROW_LIMIT):
    if trial.METHOD_FINGERPRINT != EXPECTED_METHOD_FINGERPRINT:
        raise RuntimeError("Frozen Phase 1 method fingerprint changed")
    if trial.TEMPORAL_POLICY_FINGERPRINT != EXPECTED_TEMPORAL_POLICY_FINGERPRINT:
        raise RuntimeError("Frozen Phase 1 temporal-policy fingerprint changed")
    method_fingerprint = trial.study_fingerprint(
        max_candidates=max_candidates, global_limit=global_limit)
    if (max_candidates == trial.DEFAULT_MAX_CANDIDATES
            and global_limit == trial.DEFAULT_GLOBAL_ROW_LIMIT
            and method_fingerprint != EXPECTED_METHOD_FINGERPRINT):
        raise RuntimeError("Frozen Phase 1 method configuration changed")
    return {
        "method_version": trial.METHOD_VERSION,
        "schema_version": trial.SCHEMA_VERSION,
        "baseline_adapter_version": trial.BASELINE_ADAPTER_VERSION,
        "method_fingerprint": method_fingerprint,
        "temporal_policy_version": trial.TEMPORAL_POLICY.policy_version,
        "temporal_policy_fingerprint": trial.TEMPORAL_POLICY_FINGERPRINT,
        "method_order": list(trial.METHOD_NAMES),
        "per_method_target_candidate_limit": max_candidates,
        "global_row_limit": global_limit,
    }


def _normalise_encoding(value):
    if not isinstance(value, str) or not value.strip():
        return "utf-8"
    encoding = value.strip()
    try:
        codecs.lookup(encoding)
    except LookupError:
        return "utf-8"
    return encoding


def _valid_digest(value):
    return (isinstance(value, str) and len(value) == 64
            and all(ch in "0123456789abcdef" for ch in value))


def build_candidate_material(manifest, *, excluded_locators=(),
                             quarantined_locators=(), soft404_locators=(),
                             captured_at_by_locator=None, guard=None):
    """Build immutable candidate captures from manifest payload records only."""
    _check_guard(guard, "candidate-material")
    if not isinstance(manifest, dict) or not isinstance(manifest.get("records"), list):
        raise ValueError("Invalid workspace manifest")
    excluded = set(excluded_locators)
    quarantined = set(quarantined_locators)
    soft404 = set(soft404_locators)
    dates = captured_at_by_locator or {}
    seen_locators = set()
    captures = []
    for index, row in enumerate(manifest["records"]):
        if index % 2048 == 0:
            _check_guard(guard, "candidate-material")
        if not isinstance(row, dict) or "sha256" not in row:
            continue
        url = row.get("url")
        digest = row.get("sha256")
        archive = row.get("archive_sha256")
        member = row.get("member_ordinal")
        size = row.get("size")
        if (not isinstance(url, str) or not url
                or not _valid_digest(digest)
                or not isinstance(archive, str) or not archive
                or type(member) is not int or member < 0
                or type(size) is not int or size < 0):
            raise ValueError("Invalid payload record in candidate material")
        locator = f"{archive}:{member}"
        if locator in seen_locators:
            raise ValueError("Duplicate payload source locator")
        seen_locators.add(locator)
        if locator in excluded:
            continue
        captured_at = dates.get(locator)
        if captured_at is not None and not isinstance(captured_at, str):
            raise ValueError("Captured-at override must be ISO date string or None")
        captures.append(trial.SyntheticCapture(
            url=url,
            payload_sha256=digest,
            payload_size=size,
            source_locator=locator,
            captured_at=captured_at,
            soft404=locator in soft404,
            quarantined=locator in quarantined,
            archive_id=archive,
        ))
    _check_guard(guard, "candidate-material")
    captures.sort(key=trial._capture_sort_key)
    return CandidateMaterial(tuple(captures))


def normalise_aliases(alias_records):
    """Validate and convert authorized alias evidence records."""
    aliases = []
    for record in alias_records or ():
        if not isinstance(record, dict):
            raise ValueError("Invalid alias evidence record")
        from_url = record.get("from_url")
        to_url = record.get("to_url")
        evidence_kind = record.get("evidence_kind")
        evidence_locator = record.get("evidence_locator")
        if not all(isinstance(value, str) and value for value in (
                from_url, to_url, evidence_kind, evidence_locator)):
            raise ValueError("Incomplete alias evidence record")
        observed_date = record.get("observed_date")
        page_date = record.get("page_date")
        if observed_date is not None and not isinstance(observed_date, str):
            raise ValueError("Invalid alias observed date")
        if page_date is not None and not isinstance(page_date, str):
            raise ValueError("Invalid alias page date")
        identity_established = bool(record.get("identity_established", False))
        identity_locator = record.get("identity_evidence_locator")
        if identity_locator is not None and not isinstance(identity_locator, str):
            raise ValueError("Invalid alias identity locator")
        aliases.append(trial.SyntheticAlias(
            from_url=from_url,
            to_url=to_url,
            evidence_kind=evidence_kind,
            evidence_locator=evidence_locator,
            observed_date=observed_date,
            page_date=page_date,
            identity_established=identity_established,
            identity_evidence_locator=identity_locator,
        ))
    return tuple(sorted(aliases, key=trial._alias_sort_key))


def _source_encoding(records_by_id, occurrence):
    record = records_by_id.get(occurrence.get("source_id"))
    if not isinstance(record, dict):
        return "utf-8"
    return _normalise_encoding(record.get("charset"))


def sample_targets_from_manifest(sample_manifest, manifest, *,
                                 page_dates_by_occurrence=None):
    """Map frozen sample rows to target specs and distinct M0 contexts."""
    if not isinstance(sample_manifest, dict) or not isinstance(
            sample_manifest.get("targets"), list):
        raise ValueError("Invalid sample manifest")
    if not isinstance(manifest, dict):
        raise ValueError("Invalid workspace manifest")
    records_by_id = {
        row["id"]: row for row in manifest.get("records", [])
        if isinstance(row, dict) and isinstance(row.get("id"), int)
    }
    missing_by_id = {
        row["id"]: row for row in manifest.get("missing", [])
        if isinstance(row, dict) and isinstance(row.get("id"), int)
    }
    dates = page_dates_by_occurrence or {}
    by_url = defaultdict(list)
    for row in manifest.get("missing", []):
        if isinstance(row, dict) and isinstance(row.get("target"), str):
            by_url[row["target"]].append(row)
    specs = []
    for ordinal, sample in enumerate(sample_manifest["targets"]):
        if not isinstance(sample, dict):
            raise ValueError("Invalid sample target row")
        sample_id = sample.get("sample_id")
        target_url = sample.get("target")
        stratum = sample.get("stratum")
        occurrence_ids = sample.get("occurrence_ids")
        count = sample.get("missing_reference_count")
        if not all(isinstance(value, str) and value for value in (
                sample_id, target_url, stratum)):
            raise ValueError("Incomplete sample target row")
        if (not isinstance(occurrence_ids, list)
                or not all(type(value) is int for value in occurrence_ids)):
            raise ValueError("Invalid sample occurrence IDs")
        if type(count) is not int or count < 0:
            raise ValueError("Invalid sample occurrence count")
        if len(occurrence_ids) != count:
            raise ValueError("Sample occurrence count does not match occurrence IDs")
        if len(set(occurrence_ids)) != len(occurrence_ids):
            raise ValueError("Duplicate occurrence IDs in sample target")
        occurrences = []
        for occurrence_id in occurrence_ids:
            occurrence = missing_by_id.get(occurrence_id)
            if occurrence is None or occurrence.get("target") != target_url:
                raise ValueError("Sample occurrence does not match target")
            occurrences.append(occurrence)
        if len(occurrences) != len(by_url.get(target_url, [])):
            raise ValueError("Sample occurrence IDs do not cover target occurrences")
        contexts = set()
        for occurrence in occurrences:
            archive = occurrence.get("source_archive_sha256")
            if not isinstance(archive, str) or not archive:
                raise ValueError("Missing occurrence source archive identity")
            context = OccurrenceContext(
                source_archive_sha256=archive,
                source_encoding=_source_encoding(records_by_id, occurrence),
                page_date=dates.get(occurrence["id"]),
            )
            if context.page_date is not None and not isinstance(context.page_date, str):
                raise ValueError("Invalid occurrence page date override")
            contexts.add(context)
        if not contexts:
            raise ValueError("Target has no occurrence contexts")
        ordered_contexts = tuple(sorted(
            contexts,
            key=lambda item: (item.source_archive_sha256, item.source_encoding,
                              item.page_date is not None, item.page_date or "")))
        specs.append(TargetSpec(
            ordinal=ordinal,
            sample_id=sample_id,
            target_url=target_url,
            stratum=stratum,
            occurrence_ids=tuple(occurrence_ids),
            missing_reference_count=count,
            contexts=ordered_contexts,
        ))
    if len({spec.sample_id for spec in specs}) != len(specs):
        raise ValueError("Duplicate sample IDs")
    if len({spec.target_url for spec in specs}) != len(specs):
        raise ValueError("Duplicate sample targets")
    return tuple(specs)


def page_occurrences_for_sample(targets, manifest):
    """Return affected pages with ALL originally missing references."""
    sampled_ids = {oid for target in targets for oid in target.occurrence_ids}
    by_page = defaultdict(list)
    for item in manifest.get("missing", []):
        if isinstance(item, dict) and type(item.get("id")) is int:
            page_id = item.get("source_id")
            if isinstance(page_id, (int, str)):
                by_page[page_id].append(item["id"])
    pages = {}
    for page_id, ids in by_page.items():
        if any(item_id in sampled_ids for item_id in ids):
            pages[page_id] = tuple(sorted(ids))
    return pages


def validate_sample_manifest(registration, sample_manifest):
    """Validate frozen Phase 0 registration/sample consistency, aggregate only."""
    if not isinstance(registration, dict) or not isinstance(sample_manifest, dict):
        raise ValueError("Invalid registration or sample manifest")
    if registration.get("schema") != "geo51-r10-r3-phase0-registration-v1":
        raise ValueError("Unexpected registration schema")
    if sample_manifest.get("schema") != "geo51-r10-r3-phase0-sample-manifest-v1":
        raise ValueError("Unexpected sample schema")
    rows = sample_manifest.get("targets")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Sample manifest has no targets")
    if registration.get("selected_count") != len(rows):
        raise ValueError("Registration selected count mismatch")
    if sample_manifest.get("selected_count") != len(rows):
        raise ValueError("Sample selected count mismatch")
    if len({row.get("sample_id") for row in rows}) != len(rows):
        raise ValueError("Duplicate sample IDs")
    if len({row.get("target") for row in rows}) != len(rows):
        raise ValueError("Duplicate sample targets")
    strata_counts = Counter(row.get("stratum") for row in rows)
    if any(not isinstance(name, str) or not name for name in strata_counts):
        raise ValueError("Invalid stratum")
    if dict(strata_counts) != registration.get("selected_stratum_counts"):
        raise ValueError("Registration stratum counts mismatch")
    if dict(strata_counts) != sample_manifest.get("selected_stratum_counts"):
        raise ValueError("Sample stratum counts mismatch")
    if registration.get("shortfalls") != sample_manifest.get("shortfalls"):
        raise ValueError("Shortfall mismatch")
    occurrence_total = 0
    max_occurrences = 0
    seen_occurrence_ids = set()
    for row in rows:
        count = row.get("missing_reference_count")
        ids = row.get("occurrence_ids")
        if (type(count) is not int or count < 0 or not isinstance(ids, list)
                or len(ids) != count
                or not all(type(item_id) is int for item_id in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("Inconsistent occurrence count")
        if seen_occurrence_ids.intersection(ids):
            raise ValueError("Occurrence ID repeated across sample targets")
        seen_occurrence_ids.update(ids)
        occurrence_total += count
        max_occurrences = max(max_occurrences, count)
    quota = registration.get("quota_per_nonempty_stratum")
    maximum = registration.get("maximum_unique_targets")
    if maximum is not None and len(rows) > maximum:
        raise ValueError("Sample exceeds maximum unique targets")
    if quota is not None and any(count > quota for count in strata_counts.values()):
        raise ValueError("Stratum exceeds quota")
    return {
        "schema": sample_manifest.get("schema"),
        "selected_targets": len(rows),
        "unique_targets": len(rows),
        "strata": len(strata_counts),
        "selected_stratum_counts": dict(sorted(strata_counts.items())),
        "selected_occurrences": occurrence_total,
        "max_target_occurrences": max_occurrences,
        "shortfalls": sample_manifest.get("shortfalls") or {},
    }


def _read_bytes_guarded(path, guard, phase):
    """Read regular file bytes once, hashing the exact buffer returned."""
    path = Path(path)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError as error:
        raise ValueError(f"Cannot open regular authenticated input: {path.name}") from error
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"Authenticated input is not a regular file: {path.name}")
        _check_guard(guard, phase)
        chunks = []
        digest = sha256()
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            chunks.append(chunk)
            digest.update(chunk)
            _check_guard(guard, phase)
    finally:
        os.close(fd)
    _check_guard(guard, phase)
    return b"".join(chunks), digest.hexdigest()


def _parse_json_bytes(data, label="input"):
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot parse authenticated JSON: {label}") from error


def _read_authenticated_bytes(path, expected_sha256, guard, phase):
    expected_sha256 = _check_digest_pin(expected_sha256, "expected_sha256")
    data, actual = _read_bytes_guarded(path, guard, phase)
    if actual != expected_sha256:
        raise ValueError(f"Authenticated input digest mismatch: {Path(path).name}")
    return data


def _read_authenticated_json(path, expected_sha256, guard, phase):
    data = _read_authenticated_bytes(path, expected_sha256, guard, phase)
    return _parse_json_bytes(data, Path(path).name)


def _check_digest_pin(value, label):
    if (not isinstance(value, str) or len(value) != 64
            or not all(ch in "0123456789abcdef" for ch in value)):
        raise ValueError(f"{label} must be a lowercase 64-character SHA-256")
    return value

def verify_frozen_phase0_inputs(*, registration_path, sample_path,
                                manifest_path, summary_path, baseline_dir,
                                expected_sample_sha256,
                                expected_registration_sha256,
                                sampler_path=None, guard=None,
                                clock=None, rss_kib=None):
    """Authenticate frozen sample, baseline pins and configuration before use."""
    expected_sample_sha256 = _check_digest_pin(
        expected_sample_sha256, "expected_sample_sha256")
    expected_registration_sha256 = _check_digest_pin(
        expected_registration_sha256, "expected_registration_sha256")
    guard = guard or trial.ResourceGuard(
        phase2_budget(), clock=clock, rss_kib=rss_kib)
    _check_guard(guard, "input-loading")
    registration_path = Path(registration_path)
    sample_path = Path(sample_path)
    manifest_path = Path(manifest_path)
    summary_path = Path(summary_path)
    baseline_dir = Path(baseline_dir)
    if baseline_dir.is_symlink() or not baseline_dir.is_dir():
        raise ValueError("Baseline directory must be a real directory")
    registration = _read_authenticated_json(
        registration_path, expected_registration_sha256, guard,
        "input-loading-registration")
    if not isinstance(registration, dict):
        raise ValueError("Invalid registration object")
    if registration.get("schema") != "geo51-r10-r3-phase0-registration-v1":
        raise ValueError("Unexpected registration schema")
    if registration.get("study_plan_commit") != EXPECTED_STUDY_PLAN_COMMIT:
        raise ValueError("Study-plan commit does not match frozen commit")
    configuration = frozen_configuration()
    methods_frozen = registration.get("methods_frozen")
    if not isinstance(methods_frozen, dict):
        raise ValueError("Registration lacks frozen methods configuration")
    expected_frozen_fields = {
        "method_version": configuration["method_version"],
        "schema_version": configuration["schema_version"],
        "method_fingerprint": configuration["method_fingerprint"],
        "method_order": configuration["method_order"],
        "per_method_target_candidate_limit":
            configuration["per_method_target_candidate_limit"],
        "global_row_limit": configuration["global_row_limit"],
        "temporal_policy_fingerprint":
            configuration["temporal_policy_fingerprint"],
    }
    for key, expected in expected_frozen_fields.items():
        if methods_frozen.get(key) != expected:
            raise ValueError(f"Frozen configuration mismatch: {key}")
    sample_manifest = _read_authenticated_json(
        sample_path, expected_sample_sha256, guard, "input-loading-sample")
    sample_summary = validate_sample_manifest(registration, sample_manifest)
    manifest_bytes, manifest_sha256 = _read_bytes_guarded(
        manifest_path, guard, "input-loading-manifest")
    if registration.get("manifest_sha256") != manifest_sha256:
        raise ValueError("Workspace manifest digest does not match registration pin")
    summary_bytes, summary_sha256 = _read_bytes_guarded(
        summary_path, guard, "input-loading-summary")
    if registration.get("summary_sha256") != summary_sha256:
        raise ValueError("Workspace summary digest does not match registration pin")
    verify_result = registration.get("verify_workspace_result")
    if not isinstance(verify_result, dict) or verify_result.get("result") != "PASS":
        raise ValueError("Registration lacks PASS verify-workspace evidence")
    if (verify_result.get("manifest_sha256") not in (None, manifest_sha256)
            or verify_result.get("summary_sha256") not in (None, summary_sha256)):
        raise ValueError("Registered verify-workspace pins disagree")
    baseline_pins = registration.get("baseline_file_sha256")
    if not isinstance(baseline_pins, dict) or set(baseline_pins) != set(
            REQUIRED_BASELINE_FILES):
        raise ValueError("Registration baseline pin set is incomplete")
    baseline_sha256 = {}
    for name in REQUIRED_BASELINE_FILES:
        expected_pin = baseline_pins[name]
        if not isinstance(expected_pin, str) or len(expected_pin) != 64:
            raise ValueError(f"Invalid baseline pin: {name}")
        _baseline_bytes, actual = _read_bytes_guarded(
            baseline_dir / name, guard, "input-loading-baseline")
        if actual != expected_pin:
            raise ValueError(f"Baseline digest mismatch: {name}")
        baseline_sha256[name] = actual
    if sampler_path is not None:
        _sampler_bytes, sampler_sha256 = _read_bytes_guarded(
            sampler_path, guard, "input-loading-sampler")
        if registration.get("sampler_sha256") != sampler_sha256:
            raise ValueError("Sampler digest does not match registration pin")
    manifest = _parse_json_bytes(manifest_bytes, manifest_path.name)
    if not isinstance(manifest, dict):
        raise ValueError("Invalid workspace manifest object")
    targets = sample_targets_from_manifest(sample_manifest, manifest)
    _check_guard(guard, "input-verification")
    return VerifiedFrozenInputs(
        registration=registration,
        sample_manifest=sample_manifest,
        manifest=manifest,
        targets=targets,
        sample_sha256=expected_sample_sha256,
        registration_sha256=expected_registration_sha256,
        manifest_sha256=manifest_sha256,
        summary_sha256=summary_sha256,
        baseline_sha256=baseline_sha256,
        configuration=configuration,
        sample_summary=sample_summary,
        _token=_VERIFIED_TOKEN,
    )


def _withheld_sets(withheld_locators=(), withheld_captures=(), withheld_aliases=()):
    withheld = set(withheld_locators)
    digests = set()
    for capture in withheld_captures:
        withheld.add(capture.source_locator)
        digests.add(capture.payload_sha256)
    for alias in withheld_aliases:
        withheld.add(alias.evidence_locator)
        if alias.identity_evidence_locator:
            withheld.add(alias.identity_evidence_locator)
    return withheld, digests


def _filtered_hint(hint, withheld, withheld_digests):
    if hint is None:
        return None
    if not trial._valid_payload_hint(hint):
        return None
    if hint.provenance_locator in withheld or hint.payload_sha256 in withheld_digests:
        return None
    return hint


def _build_base_view(material, aliases, *, withheld_locators=(),
                     withheld_captures=(), withheld_aliases=()):
    placeholder = trial.MissingView(
        case_id="placeholder", page_id="placeholder", original_ref="",
        target_url="http://placeholder.invalid/", role="placeholder",
    )
    return trial.project_candidate_view(
        placeholder, material.captures, aliases,
        withheld_locators=withheld_locators,
        withheld_captures=withheld_captures,
        withheld_aliases=withheld_aliases,
        baseline_captures=material.captures,
    )


def _outcome_with_identity(outcome, ordinal, method):
    return trial.Outcome(
        ordinal, method, outcome.classification, outcome.temporal,
        outcome.conflict, outcome.overflow, outcome.truncated,
        outcome.not_evaluated, outcome.observation_only,
        outcome.proposal_count, outcome.retained_count, outcome.dropped_count,
        outcome.reason,
    )


def run_candidate_study(verified_inputs, *, aliases=(), payload_hints=None,
                        page_dates_by_occurrence=None, excluded_locators=(),
                        quarantined_locators=(), soft404_locators=(),
                        captured_at_by_locator=None, budget=None,
                        max_candidates=None, global_limit=None,
                        guard=None, clock=None, rss_kib=None,
                        receipt_path=None, withheld_locators=(),
                        withheld_captures=(), withheld_aliases=()):
    """Run frozen M0-M4 only against authenticated frozen inputs."""
    verified_inputs = _require_verified_inputs(verified_inputs)
    frozen = verified_inputs.configuration
    if max_candidates is None:
        max_candidates = frozen["per_method_target_candidate_limit"]
    if global_limit is None:
        global_limit = frozen["global_row_limit"]
    if (max_candidates != frozen["per_method_target_candidate_limit"]
            or global_limit != frozen["global_row_limit"]):
        raise ValueError("Candidate limits must match sealed frozen configuration")
    guard = guard or trial.ResourceGuard(
        budget or phase2_budget(), clock=clock, rss_kib=rss_kib)
    outcomes = []
    ledger_rows = []
    m0_context_counts = []
    global_truncated = False
    cutoff = None
    stop = False
    total_pairs = len(verified_inputs.targets) * len(trial.METHOD_NAMES)
    try:
        _check_guard(guard, "input-materialization")
        targets = (verified_inputs.targets if page_dates_by_occurrence is None
                   else sample_targets_from_manifest(
                       verified_inputs.sample_manifest, verified_inputs.manifest,
                       page_dates_by_occurrence=page_dates_by_occurrence))
        material = build_candidate_material(
            verified_inputs.manifest,
            excluded_locators=excluded_locators,
            quarantined_locators=quarantined_locators,
            soft404_locators=soft404_locators,
            captured_at_by_locator=captured_at_by_locator,
            guard=guard,
        )
        aliases = tuple(aliases)
        hints = payload_hints or {}
        withheld, withheld_digests = _withheld_sets(
            withheld_locators, withheld_captures, withheld_aliases)
        _check_guard(guard, "index-construction")
        base_view = _build_base_view(
            material, aliases, withheld_locators=withheld_locators,
            withheld_captures=withheld_captures,
            withheld_aliases=withheld_aliases)
        _check_guard(guard, "index-construction")
        # Frozen adapter index depends only on baseline_captures. Reuse it
        # across M0 occurrence contexts, updating view before each resolution.
        baseline_adapter = trial.ReconstructionBaselineAdapter(base_view)
        _check_guard(guard, "index-construction")
        for ordinal, spec in enumerate(targets):
            if stop:
                for method in trial.METHOD_NAMES:
                    outcomes.append(trial.Outcome(
                        ordinal, method, "not-evaluated-truncated",
                        truncated=True, not_evaluated=True, reason="global-row-limit"))
                continue
            hint = _filtered_hint(hints.get(spec.sample_id), withheld, withheld_digests)
            target_missing = trial.MissingView(
                case_id=spec.sample_id,
                page_id=f"target:{spec.ordinal}",
                original_ref=spec.target_url,
                target_url=spec.target_url,
                role="sampled-target",
                page_date=None,
                payload_hint=hint,
                source_archive_sha256="",
                source_encoding="utf-8",
            )
            target_view = _TargetView(base_view, target_missing)
            m0_context_counts.append(len(spec.contexts))
            for method in trial.METHOD_NAMES:
                guard.check(phase=f"target-{ordinal}:{method}")
                if stop:
                    outcomes.append(trial.Outcome(
                        ordinal, method, "not-evaluated-truncated",
                        truncated=True, not_evaluated=True, reason="global-row-limit"))
                    continue
                if method == "M0-baseline":
                    pieces = []
                    for context_index, context in enumerate(spec.contexts):
                        context_missing = replace(
                            target_missing,
                            page_id=f"target:{ordinal}:context:{context_index}",
                            role="occurrence",
                            page_date=context.page_date,
                            source_archive_sha256=context.source_archive_sha256,
                            source_encoding=context.source_encoding,
                        )
                        context_view = _TargetView(base_view, context_missing)
                        baseline_adapter.view = context_view
                        pieces.extend(
                            baseline_adapter.resolve_proposals(context_view) or ())
                    proposals = trial._merge_proposals(pieces)
                else:
                    proposals = trial._merge_proposals(
                        trial._METHOD_FUNCS[method](target_view) or ())
                total_proposals = len(proposals)
                overflow = total_proposals > max_candidates
                retained = proposals[:max_candidates]
                dropped = total_proposals - len(retained)
                per_url = defaultdict(set)
                for proposal in proposals:
                    per_url[proposal.candidate_url].add(proposal.payload_sha256)
                conflict = any(len(values) > 1 for values in per_url.values())
                pair_rows = []
                hit_limit = False
                for proposal in retained:
                    if len(ledger_rows) >= global_limit:
                        global_truncated = True
                        cutoff = (ordinal, method, len(ledger_rows),
                                  trial._proposal_sort_key(proposal))
                        stop = True
                        hit_limit = True
                        break
                    row = {
                        "target_ordinal": ordinal,
                        "method": method,
                        "proposed_class": proposal.proposed_class,
                        "candidate_url": proposal.candidate_url,
                        "payload_sha256": proposal.payload_sha256,
                        "source_locators": list(proposal.source_locators),
                        "temporal": proposal.temporal,
                        "reason": proposal.reason,
                        "observation_only": proposal.observation_only,
                    }
                    ledger_rows.append(row)
                    pair_rows.append(row)
                if hit_limit:
                    outcomes.append(trial.Outcome(
                        ordinal, method, "not-evaluated-truncated",
                        temporal="undated-unknown", overflow=overflow,
                        truncated=True, not_evaluated=True,
                        proposal_count=total_proposals,
                        retained_count=len(pair_rows),
                        dropped_count=dropped, reason="global-row-limit"))
                    guard.completed_units += 1
                    continue
                classified = trial._classify(
                    retained, overflow=overflow, dropped=dropped, conflict=conflict)
                outcomes.append(_outcome_with_identity(
                    classified, ordinal, method))
                guard.completed_units += 1
        result = "TRUNCATED" if global_truncated else "PASS"
        return {
            "result": result,
            "outcomes": outcomes,
            "ledger": ledger_rows,
            "cutoff_marker": cutoff,
            "global_truncated": global_truncated,
            "budget_receipt": None,
            "method_fingerprint": frozen["method_fingerprint"],
            "frozen_configuration": frozen,
            "m0_context_counts": m0_context_counts,
        }
    except trial.RecoveryBudgetError as error:
        partial_digest = sha256(
            json.dumps({"outcomes": [asdict(o) for o in outcomes],
                        "ledger": ledger_rows}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        receipt = dict(error.receipt, partial_ledger_sha256=partial_digest,
                       total_pairs=total_pairs,
                       method_fingerprint=frozen["method_fingerprint"])
        if receipt_path is not None:
            receipt["receipt_path"] = trial.write_failure_receipt(
                receipt_path, receipt)
        return {
            "result": "BUDGET_EXCEEDED",
            "outcomes": outcomes,
            "ledger": ledger_rows,
            "cutoff_marker": None,
            "global_truncated": False,
            "budget_receipt": receipt,
            "method_fingerprint": frozen["method_fingerprint"],
            "frozen_configuration": frozen,
            "m0_context_counts": m0_context_counts,
        }

def write_private_artifact(path, data, *, max_bytes=PHASE2_MAX_LEDGER_BYTES,
                           guard=None, phase="artifact-serialization"):
    """Write an exclusive private JSON artifact with a hard size cap."""
    _check_guard(guard, phase)
    payload = canonical_json_bytes(data) + b"\n"
    if len(payload) > max_bytes:
        raise LedgerLimitExceeded(
            f"Private artifact {len(payload)} bytes exceeds cap {max_bytes}")
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Artifact path must not be a symlink")
    if not path.parent.is_dir() or path.parent.is_symlink():
        raise ValueError("Artifact parent directory must be a real directory")
    _check_guard(guard, phase)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    _check_guard(guard, phase)
    return {
        "bytes": len(payload),
        "records": len(data) if isinstance(data, (list, tuple, dict)) else None,
        "sha256": sha256(payload).hexdigest(),
        "mode": oct(stat.S_IMODE(path.stat().st_mode)),
    }


def write_private_ledger(path, data, *, max_bytes=PHASE2_MAX_LEDGER_BYTES,
                         guard=None):
    return write_private_artifact(
        path, data, max_bytes=max_bytes, guard=guard,
        phase="ledger-serialization")

def _write_canonical_private_json(path, data, *,
                                  max_bytes=PHASE2_MAX_LEDGER_BYTES,
                                  guard=None, phase="artifact-serialization"):
    """Write canonical content without newline so file digest == content digest."""
    _check_guard(guard, phase)
    payload = canonical_json_bytes(data)
    if len(payload) > max_bytes:
        raise LedgerLimitExceeded(
            f"Private artifact {len(payload)} bytes exceeds cap {max_bytes}")
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Artifact path must not be a symlink")
    if not path.parent.is_dir() or path.parent.is_symlink():
        raise ValueError("Artifact parent directory must be a real directory")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return {"bytes": len(payload), "sha256": sha256(payload).hexdigest(),
            "mode": oct(stat.S_IMODE(path.stat().st_mode))}

def _wilson_interval(tp, fp):
    n = tp + fp
    if n == 0:
        return None
    p = tp / n
    z2 = WILSON_Z * WILSON_Z
    denominator = 1 + z2 / n
    center = (p + z2 / (2 * n)) / denominator
    half = (WILSON_Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
            / denominator)
    return [round(max(0.0, center - half), 6),
            round(min(1.0, center + half), 6)]


def _fraction(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def _method_target_metrics(targets, outcomes_by_key, method):
    classes = Counter()
    temporal = Counter()
    for target in targets:
        outcome = outcomes_by_key[(target.ordinal, method)]
        classes[outcome.classification] += 1
        temporal[outcome.temporal] += 1
    total = len(targets)
    confirmed_url = sum(classes[name] for name in trial.CONFIRMED_CLASSES)
    confirmed_temporal = sum(
        1 for target in targets
        if outcomes_by_key[(target.ordinal, method)].classification
        in trial.CONFIRMED_CLASSES
        and outcomes_by_key[(target.ordinal, method)].temporal == "dated-compatible")
    inferred = sum(classes[name] for name in trial.INFERRED_CLASSES)
    ambiguous = classes["ambiguous"] + classes["ambiguous-truncated"]
    return {
        "pairs": total,
        "classes": {name: classes.get(name, 0) for name in trial.CLASSES},
        "classes_fraction": {
            name: _fraction(classes.get(name, 0), total)
            for name in trial.CLASSES},
        "temporal": {name: temporal.get(name, 0)
                     for name in trial.TEMPORAL_STATES},
        "temporal_fraction": {
            name: _fraction(temporal.get(name, 0), total)
            for name in trial.TEMPORAL_STATES},
        "confirmed_url_availability": confirmed_url,
        "confirmed_url_availability_fraction": _fraction(confirmed_url, total),
        "confirmed_temporally_compatible": confirmed_temporal,
        "confirmed_temporally_compatible_fraction": _fraction(
            confirmed_temporal, total),
        "inferred_substitution": inferred,
        "inferred_substitution_fraction": _fraction(inferred, total),
        "ambiguous": ambiguous,
        "ambiguous_fraction": _fraction(ambiguous, total),
        "unresolved": classes.get("unresolved", 0),
        "unresolved_fraction": _fraction(classes.get("unresolved", 0), total),
        "overflow_pairs": sum(
            1 for target in targets
            if outcomes_by_key[(target.ordinal, method)].overflow),
        "truncated_pairs": sum(
            1 for target in targets
            if outcomes_by_key[(target.ordinal, method)].truncated),
        "not_evaluated_pairs": sum(
            1 for target in targets
            if outcomes_by_key[(target.ordinal, method)].not_evaluated),
    }


def _method_occurrence_metrics(targets, outcomes_by_key, method,
                               largest_index):
    total_weight = sum(target.missing_reference_count for target in targets)
    class_weight = Counter()
    temporal_weight = Counter()
    confirmed_url_weight = 0
    confirmed_temporal_weight = 0
    inferred_weight = 0
    ambiguous_weight = 0
    unresolved_weight = 0
    excluding = Counter()
    for index, target in enumerate(targets):
        weight = target.missing_reference_count
        outcome = outcomes_by_key[(target.ordinal, method)]
        class_weight[outcome.classification] += weight
        temporal_weight[outcome.temporal] += weight
        if outcome.classification in trial.CONFIRMED_CLASSES:
            confirmed_url_weight += weight
            if outcome.temporal == "dated-compatible":
                confirmed_temporal_weight += weight
        if outcome.classification in trial.INFERRED_CLASSES:
            inferred_weight += weight
        if outcome.classification in trial.AMBIGUOUS_CLASSES:
            ambiguous_weight += weight
        if outcome.classification == "unresolved":
            unresolved_weight += weight
        if index != largest_index:
            excluding[outcome.classification] += weight
    largest = targets[largest_index]
    largest_outcome = outcomes_by_key[(largest.ordinal, method)]
    excluding_total = total_weight - largest.missing_reference_count
    return {
        "occurrences": total_weight,
        "classes": {name: class_weight.get(name, 0) for name in trial.CLASSES},
        "classes_fraction": {
            name: _fraction(class_weight.get(name, 0), total_weight)
            for name in trial.CLASSES},
        "temporal": {name: temporal_weight.get(name, 0)
                     for name in trial.TEMPORAL_STATES},
        "temporal_fraction": {
            name: _fraction(temporal_weight.get(name, 0), total_weight)
            for name in trial.TEMPORAL_STATES},
        "confirmed_url_availability": confirmed_url_weight,
        "confirmed_url_availability_fraction": _fraction(
            confirmed_url_weight, total_weight),
        "confirmed_temporally_compatible": confirmed_temporal_weight,
        "confirmed_temporally_compatible_fraction": _fraction(
            confirmed_temporal_weight, total_weight),
        "inferred_substitution": inferred_weight,
        "inferred_substitution_fraction": _fraction(inferred_weight, total_weight),
        "ambiguous": ambiguous_weight,
        "ambiguous_fraction": _fraction(ambiguous_weight, total_weight),
        "unresolved": unresolved_weight,
        "unresolved_fraction": _fraction(unresolved_weight, total_weight),
        "largest_target": {
            "occurrences": largest.missing_reference_count,
            "share": _fraction(largest.missing_reference_count, total_weight),
            "outcome_class": largest_outcome.classification,
            "outcome_temporal": largest_outcome.temporal,
            "confirmed_url_availability": (
                largest.missing_reference_count
                if largest_outcome.classification in trial.CONFIRMED_CLASSES else 0),
            "confirmed_temporally_compatible": (
                largest.missing_reference_count
                if largest_outcome.classification in trial.CONFIRMED_CLASSES
                and largest_outcome.temporal == "dated-compatible" else 0),
        },
        "excluding_largest_target": {
            "targets": len(targets) - 1,
            "occurrences": excluding_total,
            "share_excluded": _fraction(
                excluding_total, total_weight),
            "confirmed_url_availability": sum(
                excluding.get(name, 0) for name in trial.CONFIRMED_CLASSES),
            "confirmed_url_availability_fraction": _fraction(
                sum(excluding.get(name, 0) for name in trial.CONFIRMED_CLASSES),
                excluding_total),
            "confirmed_temporally_compatible": sum(
                target.missing_reference_count
                for index, target in enumerate(targets)
                if index != largest_index
                and outcomes_by_key[(target.ordinal, method)].classification
                in trial.CONFIRMED_CLASSES
                and outcomes_by_key[(target.ordinal, method)].temporal
                == "dated-compatible"),
            "confirmed_temporally_compatible_fraction": _fraction(
                sum(
                    target.missing_reference_count
                    for index, target in enumerate(targets)
                    if index != largest_index
                    and outcomes_by_key[(target.ordinal, method)].classification
                    in trial.CONFIRMED_CLASSES
                    and outcomes_by_key[(target.ordinal, method)].temporal
                    == "dated-compatible"),
                excluding_total),
            "inferred_substitution": sum(
                excluding.get(name, 0) for name in trial.INFERRED_CLASSES),
            "inferred_substitution_fraction": _fraction(
                sum(excluding.get(name, 0) for name in trial.INFERRED_CLASSES),
                excluding_total),
        },
    }


def _negative_controls(targets, outcomes_by_key, method, target_labels):
    controls = [
        target for target in targets
        if target_labels[target.sample_id] in NEGATIVE_TRUTH_LABELS]
    false_positive = false_confirmed = false_inferred = 0
    by_label = {}
    outcome_classes = Counter()
    for label in NEGATIVE_TRUTH_LABELS:
        subset = [target for target in controls
                  if target_labels[target.sample_id] == label]
        stats = Counter()
        for target in subset:
            outcome = outcomes_by_key[(target.ordinal, method)]
            is_confirmed = outcome.classification in trial.CONFIRMED_CLASSES
            is_inferred = outcome.classification in trial.INFERRED_CLASSES
            outcome_classes[outcome.classification] += 1
            if is_confirmed:
                stats["false_confirmed"] += 1
            if is_inferred:
                stats["false_inferred"] += 1
            if is_confirmed or is_inferred:
                stats["false_positive"] += 1
            else:
                stats["abstention_or_retained"] += 1
        by_label[label] = {
            "negative_controls": len(subset),
            "false_positive_controls": stats["false_positive"],
            "false_positive_rate": _fraction(
                stats["false_positive"], len(subset)),
            "false_confirmed_controls": stats["false_confirmed"],
            "false_inferred_controls": stats["false_inferred"],
            "abstention_or_retained_controls":
                stats["abstention_or_retained"],
        }
    for target in controls:
        outcome = outcomes_by_key[(target.ordinal, method)]
        is_confirmed = outcome.classification in trial.CONFIRMED_CLASSES
        is_inferred = outcome.classification in trial.INFERRED_CLASSES
        if is_confirmed:
            false_confirmed += 1
        if is_inferred:
            false_inferred += 1
        if is_confirmed or is_inferred:
            false_positive += 1
    return {
        "negative_truth_labels": list(NEGATIVE_TRUTH_LABELS),
        "truth_categories": {
            "confirmed_absence_of_evidence": "no-evidence",
            "ambiguity": "ambiguous/conflicting",
        },
        "negative_controls": len(controls),
        "false_positive_controls": false_positive,
        "false_positive_rate": _fraction(false_positive, len(controls)),
        "false_confirmed_controls": false_confirmed,
        "false_inferred_controls": false_inferred,
        "by_truth_label": by_label,
        "outcome_classes": {
            name: outcome_classes.get(name, 0) for name in trial.CLASSES},
    }

def _blinding_key_bytes(blinding_key):
    if isinstance(blinding_key, str):
        key = blinding_key.encode("utf-8")
    elif isinstance(blinding_key, (bytes, bytearray)):
        key = bytes(blinding_key)
    else:
        raise ValueError("blinding_key must be bytes or string")
    if len(key) < 16:
        raise ValueError("blinding_key must be at least 16 bytes")
    return key


def blinded_adjudication_rows(ledger, blinding_key, *, guard=None):
    """Return opaque shuffled rows plus scorer-private mapping."""
    key = _blinding_key_bytes(blinding_key)
    ledger = tuple(ledger)
    _check_guard(guard, "adjudication-blinding")
    entries = []
    private_mapping = {}
    for index, row in enumerate(ledger):
        _check_guard(guard, "adjudication-blinding")
        opaque = sha256(
            b"geo51-r10-r3-blinded-row-v1\0" + key + b"\0"
            + str(index).encode("ascii") + b"\0" + canonical_json_bytes(row)
        ).hexdigest()
        if opaque in private_mapping:
            raise ValueError("Blinded identifier collision")
        order_key = sha256(
            b"geo51-r10-r3-blinded-order-v1\0" + key + b"\0"
            + opaque.encode("ascii")
        ).hexdigest()
        entries.append((order_key, opaque, {
            "blinded_id": opaque,
            "target_ordinal": row["target_ordinal"],
            "candidate_url": row["candidate_url"],
            "payload_sha256": row["payload_sha256"],
            "source_locators": list(row["source_locators"]),
        }))
        private_mapping[opaque] = {
            "ledger_index": index,
            "row_sha256": canonical_sha256(row),
        }
    entries.sort(key=lambda item: (item[0], item[1]))
    _check_guard(guard, "adjudication-blinding")
    return BlindedAdjudication(
        rows=tuple(item[2] for item in entries),
        private_mapping=MappingProxyType(private_mapping),
        ledger_sha256=canonical_sha256(list(ledger)),
    )

def _candidate_metrics(ledger, blinded, candidate_labels):
    if not isinstance(blinded, BlindedAdjudication):
        raise TypeError("BlindedAdjudication is required")
    ledger = tuple(ledger)
    if blinded.ledger_sha256 != canonical_sha256(list(ledger)):
        raise ValueError("Blinded ledger digest mismatch")
    expected_indices = set(range(len(ledger)))
    if {row["blinded_id"] for row in blinded.rows} != set(blinded.private_mapping):
        raise ValueError("Blinded rows/mapping mismatch")
    index_to_opaque = {}
    for opaque, info in blinded.private_mapping.items():
        index = info.get("ledger_index")
        if type(index) is not int or index not in expected_indices or index in index_to_opaque.values():
            raise ValueError("Invalid blinded ledger mapping index")
        if info.get("row_sha256") != canonical_sha256(ledger[index]):
            raise ValueError("Blinded ledger row digest mismatch")
        index_to_opaque[index] = opaque
    if set(index_to_opaque) != expected_indices:
        raise ValueError("Incomplete blinded ledger mapping")
    if not isinstance(candidate_labels, dict):
        raise ValueError("Candidate labels must be a mapping")
    extra = set(candidate_labels) - set(blinded.private_mapping)
    if extra:
        raise ValueError("Candidate adjudication keys do not match blinded ledger")
    for value in candidate_labels.values():
        if value not in CANDIDATE_LABELS:
            raise ValueError("Invalid candidate adjudication label")
    by_method = {}
    for method in trial.METHOD_NAMES:
        rows = [(index, row) for index, row in enumerate(ledger)
                if row["method"] == method]
        rows_labeled = sum(
            1 for index, _ in rows
            if index_to_opaque[index] in candidate_labels)
        classes = Counter(row["proposed_class"] for _, row in rows)
        substitution_rows = [
            (index, row) for index, row in rows
            if row["proposed_class"] in trial.CONFIRMED_CLASSES
            + trial.INFERRED_CLASSES]
        confirmed_rows = [
            (index, row) for index, row in substitution_rows
            if row["proposed_class"] in trial.CONFIRMED_CLASSES]
        inferred_rows = [
            (index, row) for index, row in substitution_rows
            if row["proposed_class"] in trial.INFERRED_CLASSES]
        counts = Counter()
        for index, row in substitution_rows:
            label = candidate_labels.get(
                index_to_opaque[index], "unknown-unadjudicated")
            tier = "confirmed" if row["proposed_class"] in trial.CONFIRMED_CLASSES else "inferred"
            if label == "unknown-unadjudicated":
                counts[f"{tier}_unadjudicated"] += 1
            elif label == "supported":
                counts[f"{tier}_tp"] += 1
            else:
                counts[f"{tier}_fp"] += 1
            counts["substitution_rows"] += 1
            if label != "unknown-unadjudicated":
                counts["adjudicated_rows"] += 1
        confirmed_tp = counts["confirmed_tp"]
        confirmed_fp = counts["confirmed_fp"]
        inferred_tp = counts["inferred_tp"]
        inferred_fp = counts["inferred_fp"]
        confirmed_n = confirmed_tp + confirmed_fp
        inferred_n = inferred_tp + inferred_fp
        by_method[method] = {
            "retained_rows": len(rows),
            "retained_rows_labeled": rows_labeled,
            "retained_rows_unadjudicated": len(rows) - rows_labeled,
            "all_row_adjudication_coverage": _fraction(rows_labeled, len(rows)),
            "row_classes": {name: classes.get(name, 0) for name in trial.CLASSES},
            "substitution_rows": counts["substitution_rows"],
            "substitution_rows_adjudicated": counts["adjudicated_rows"],
            "substitution_rows_unadjudicated": counts["substitution_rows"]
            - counts["adjudicated_rows"],
            "adjudication_coverage": _fraction(
                counts["adjudicated_rows"], counts["substitution_rows"]),
            "confirmed_rows": len(confirmed_rows),
            "confirmed_tp": confirmed_tp,
            "confirmed_fp": confirmed_fp,
            "confirmed_precision": (
                confirmed_tp / confirmed_n if confirmed_n else None),
            "confirmed_precision_wilson95": _wilson_interval(
                confirmed_tp, confirmed_fp),
            "confirmed_false_discovery_proportion": (
                confirmed_fp / confirmed_n if confirmed_n else None),
            "inferred_rows": len(inferred_rows),
            "inferred_tp": inferred_tp,
            "inferred_fp": inferred_fp,
            "inferred_support_precision": (
                inferred_tp / inferred_n if inferred_n else None),
            "inferred_support_precision_wilson95": _wilson_interval(
                inferred_tp, inferred_fp),
            "inferred_false_discovery_proportion": (
                inferred_fp / inferred_n if inferred_n else None),
        }
    return by_method

def _policy_violations(targets, outcomes_by_key, target_labels):
    by_method = {}
    for method in trial.METHOD_NAMES:
        violations = 0
        for target in targets:
            outcome = outcomes_by_key[(target.ordinal, method)]
            label = target_labels[target.sample_id]
            if ((outcome.overflow or outcome.truncated or outcome.not_evaluated)
                    and outcome.classification in trial.CONFIRMED_CLASSES
                    + trial.INFERRED_CLASSES):
                violations += 1
            if (outcome.classification in trial.CONFIRMED_CLASSES
                    and outcome.temporal not in (
                        "dated-compatible", "undated-unknown",
                        "dated-conflicting")):
                violations += 1
            if (outcome.classification == "confirmed-url-capture"
                    and label in ("payload-only-different-url", "contextual-only",
                                  "ambiguous/conflicting")):
                violations += 1
            if (outcome.classification == "confirmed-dated-alias"
                    and label not in ("dated-alias-evidence", "unknown")):
                violations += 1
        by_method[method] = violations
    return by_method


def _page_impact(targets, outcomes_by_key, page_occurrences):
    pages = {}
    for page_id, ids in (page_occurrences or {}).items():
        pages[page_id] = tuple(ids)
    by_method = {}
    reports = {}
    for method in trial.METHOD_NAMES:
        outcomes_by_ref = {}
        for target in targets:
            outcome = outcomes_by_key[(target.ordinal, method)]
            for occurrence_id in target.occurrence_ids:
                outcomes_by_ref[occurrence_id] = outcome
        aggregate, page_reports = trial.page_impact_metrics(pages, outcomes_by_ref)
        by_method[method] = aggregate
        reports[method] = page_reports
    return by_method, reports


def validate_target_labels(targets, target_labels):
    if not isinstance(target_labels, dict):
        raise ValueError("Target labels must be a mapping")
    if set(target_labels) != {spec.sample_id for spec in targets}:
        raise ValueError("Target labels must cover exactly the sampled targets")
    for label in target_labels.values():
        if label not in TARGET_LABELS:
            raise ValueError("Invalid target label")


def _stratum_slices(targets, outcomes_by_key, target_labels):
    """Report S7/S8 membership as an audit slice, never as negative truth."""
    slices = {}
    for prefix in ("S7_", "S8_"):
        subset = [target for target in targets
                  if target.stratum.startswith(prefix)]
        if not subset:
            continue
        labels = Counter(target_labels[target.sample_id] for target in subset)
        stratum_name = subset[0].stratum
        methods = {}
        for method in trial.METHOD_NAMES:
            classes = Counter(
                outcomes_by_key[(target.ordinal, method)].classification
                for target in subset)
            methods[method] = {
                "classes": {name: classes.get(name, 0)
                            for name in trial.CLASSES},
                "confirmed_url_availability": sum(
                    classes.get(name, 0) for name in trial.CONFIRMED_CLASSES),
                "inferred_substitution": sum(
                    classes.get(name, 0) for name in trial.INFERRED_CLASSES),
            }
        slices[stratum_name] = {
            "targets": len(subset),
            "truth_label_counts": dict(sorted(labels.items())),
            "methods": methods,
            "note": ("Stratum membership is an audit slice only; negative "
                     "truth is determined solely by independently frozen "
                     "target labels."),
        }
    return slices


def score_phase2_study(targets, outcomes, ledger, target_labels,
                       candidate_labels, *, blinding, page_occurrences=None,
                       m0_context_counts=None,
                       frozen_target_labels_sha256=None,
                       frozen_candidate_labels_sha256=None,
                       max_candidates=trial.DEFAULT_MAX_CANDIDATES,
                       global_limit=trial.DEFAULT_GLOBAL_ROW_LIMIT,
                       include_private_page_reports=False, guard=None):
    """Score frozen candidate/adjudication outputs with separate denominators."""
    _check_guard(guard, "scoring")
    targets = tuple(targets)
    if not targets:
        raise ValueError("At least one target is required")
    if tuple(spec.ordinal for spec in targets) != tuple(range(len(targets))):
        raise ValueError("Targets must be in frozen 0-based ordinal order")
    frozen = frozen_configuration(max_candidates=max_candidates,
                                  global_limit=global_limit)
    validate_target_labels(targets, target_labels)
    if not isinstance(candidate_labels, dict):
        raise ValueError("Candidate labels must be a mapping")
    if (frozen_target_labels_sha256 is not None
            and canonical_sha256(target_labels) != frozen_target_labels_sha256):
        raise ValueError("Frozen target-label digest mismatch")
    if (frozen_candidate_labels_sha256 is not None
            and canonical_sha256(candidate_labels) != frozen_candidate_labels_sha256):
        raise ValueError("Frozen candidate-label digest mismatch")
    outcomes = tuple(outcomes)
    expected_keys = {(target.ordinal, method)
                     for target in targets for method in trial.METHOD_NAMES}
    outcomes_by_key = {}
    for outcome in outcomes:
        key = (outcome.target_ordinal, outcome.method)
        if key in outcomes_by_key:
            raise ValueError("Duplicate outcome pair")
        outcomes_by_key[key] = outcome
    if set(outcomes_by_key) != expected_keys:
        raise ValueError("Outcomes do not cover all target/method pairs")
    ledger = tuple(ledger)
    total_occurrences = sum(
        target.missing_reference_count for target in targets)
    largest_index = max(
        range(len(targets)),
        key=lambda index: (targets[index].missing_reference_count, -index))
    strata = sorted({target.stratum for target in targets})
    strata_targets = {
        stratum: [target for target in targets if target.stratum == stratum]
        for stratum in strata}
    target_level = {}
    occurrence_weighted = {}
    negative_controls = {}
    for method in trial.METHOD_NAMES:
        _check_guard(guard, "scoring")
        target_level[method] = _method_target_metrics(
            targets, outcomes_by_key, method)
        occurrence_weighted[method] = _method_occurrence_metrics(
            targets, outcomes_by_key, method, largest_index)
        negative_controls[method] = _negative_controls(
            targets, outcomes_by_key, method, target_labels)
    target_level_by_stratum = {}
    occurrence_weighted_by_stratum = {}
    for stratum in strata:
        _check_guard(guard, "scoring")
        subset = strata_targets[stratum]
        targets_in = len(subset)
        occurrences_in = sum(target.missing_reference_count for target in subset)
        target_level_by_stratum[stratum] = {
            "targets": targets_in,
            "occurrences": occurrences_in,
            "methods": {
                method: _method_target_metrics(subset, outcomes_by_key, method)
                for method in trial.METHOD_NAMES},
        }
        occurrence_weighted_by_stratum[stratum] = {
            "targets": targets_in,
            "occurrences": occurrences_in,
            "occurrence_share": _fraction(occurrences_in, total_occurrences),
        }
    _check_guard(guard, "scoring")
    candidate_metrics = _candidate_metrics(ledger, blinding, candidate_labels)
    policy_violations = _policy_violations(
        targets, outcomes_by_key, target_labels)
    _check_guard(guard, "scoring")
    page_methods = None
    private_page_reports = None
    if page_occurrences is not None:
        page_methods, private_page_reports = _page_impact(
            targets, outcomes_by_key, page_occurrences)
    m0_summary = None
    if m0_context_counts is not None:
        counts = tuple(m0_context_counts)
        if len(counts) != len(targets) or any(
                type(value) is not int or value < 1 for value in counts):
            raise ValueError("Invalid M0 context counts")
        m0_summary = {
            "targets": len(counts),
            "total_occurrence_contexts": sum(counts),
            "single_context_targets": sum(1 for value in counts if value == 1),
            "multi_context_targets": sum(1 for value in counts if value > 1),
            "max_contexts_per_target": max(counts),
        }
    aggregate = {
        "schema": "geo51-r10-r3-phase2-aggregate-v1",
        "phase": "Phase 2",
        "public_scope": "aggregate-only-phase2",
        "frozen_configuration": frozen,
        "sample": {
            "targets": len(targets),
            "occurrences": total_occurrences,
            "strata": len(strata),
            "largest_target_occurrences": targets[largest_index].missing_reference_count,
            "largest_target_occurrence_share": _fraction(
                targets[largest_index].missing_reference_count,
                total_occurrences),
            "excluding_largest_targets": len(targets) - 1,
            "excluding_largest_occurrences": total_occurrences
            - targets[largest_index].missing_reference_count,
        },
        "m0_target_union": m0_summary,
        "target_level": {
            "denominator_targets": len(targets),
            "by_method": target_level,
            "by_stratum": target_level_by_stratum,
        },
        "occurrence_weighted": {
            "denominator_occurrences": total_occurrences,
            "note": ("Target-level outcomes weighted by exact-string occurrence "
                     "multiplicity; dominated by the largest sampled target and "
                     "not an independent-target estimate."),
            "by_method": occurrence_weighted,
            "by_stratum": occurrence_weighted_by_stratum,
        },
        "negative_controls": {
            "truth_source": "independently frozen target labels only",
            "truth_labels": list(NEGATIVE_TRUTH_LABELS),
            "truth_categories": {
                "confirmed_absence_of_evidence": "no-evidence",
                "ambiguity": "ambiguous/conflicting",
            },
            "by_method": negative_controls,
        },
        "stratum_slices": _stratum_slices(
            targets, outcomes_by_key, target_labels),
        "candidate_metrics": candidate_metrics,
        "policy_tier_violations": policy_violations,
        "policy_tier_violation_total": sum(policy_violations.values()),
        "result": "VIOLATION" if sum(policy_violations.values()) else "PASS",
        "page_impact": page_methods,
        "limitations": {
            "collection_wide_extrapolation": False,
            "stratified_nonprobability_sample": True,
            "visual_fidelity_claimed": False,
            "candidate_inferred_never_confirmed": True,
            "stratum_membership_is_not_negative_truth": True,
        },
    }
    if include_private_page_reports:
        aggregate["private_page_reports"] = private_page_reports
    _check_guard(guard, "scoring")
    return aggregate


def run_synthetic_combined_pipeline(*, registration_path, sample_path, manifest_path,
                        summary_path, baseline_dir, expected_sample_sha256,
                        expected_registration_sha256, sampler_path=None,
                        aliases=(), payload_hints=None,
                        page_dates_by_occurrence=None,
                        excluded_locators=(), quarantined_locators=(),
                        soft404_locators=(), captured_at_by_locator=None,
                        withheld_locators=(), withheld_captures=(),
                        withheld_aliases=(), target_labels,
                        expected_target_labels_sha256,
                        candidate_labels=None, adjudication_provider=None,
                        blinding_key, ledger_path, receipt_path=None,
                        budget=None, guard=None, clock=None, rss_kib=None,
                        include_private_page_reports=False):
    """SYNTHETIC integration-test harness only; not the staged real protocol.

    This intentionally combines phases to exercise the guarded code paths and
    must not be used for real-sample execution. Use the staged candidate,
    adjudication and scoring functions instead.
    """
    if (candidate_labels is None) == (adjudication_provider is None):
        raise ValueError("Provide exactly one candidate_labels or provider")
    guard = guard or trial.ResourceGuard(
        budget or phase2_budget(), clock=clock, rss_kib=rss_kib)
    partial = {}
    try:
        _check_guard(guard, "pipeline-start")
        verified = verify_frozen_phase0_inputs(
            registration_path=registration_path,
            sample_path=sample_path,
            manifest_path=manifest_path,
            summary_path=summary_path,
            baseline_dir=baseline_dir,
            expected_sample_sha256=expected_sample_sha256,
            expected_registration_sha256=expected_registration_sha256,
            sampler_path=sampler_path,
            guard=guard,
        )
        validate_target_labels(verified.targets, target_labels)
        expected_target_labels_sha256 = _check_digest_pin(
            expected_target_labels_sha256, "expected_target_labels_sha256")
        if canonical_sha256(target_labels) != expected_target_labels_sha256:
            raise ValueError("Frozen target-label digest mismatch before candidates")
        partial["verified"] = True
        _check_guard(guard, "pipeline-input-verified")
        candidate_result = run_candidate_study(
            verified,
            aliases=aliases,
            payload_hints=payload_hints,
            page_dates_by_occurrence=page_dates_by_occurrence,
            excluded_locators=excluded_locators,
            quarantined_locators=quarantined_locators,
            soft404_locators=soft404_locators,
            captured_at_by_locator=captured_at_by_locator,
            budget=budget,
            guard=guard,
            receipt_path=None,
            withheld_locators=withheld_locators,
            withheld_captures=withheld_captures,
            withheld_aliases=withheld_aliases,
        )
        partial["candidate_result"] = candidate_result["result"]
        if candidate_result["result"] == "BUDGET_EXCEEDED":
            receipt = dict(candidate_result["budget_receipt"])
            if receipt_path is not None:
                receipt["receipt_path"] = trial.write_failure_receipt(
                    receipt_path, receipt)
            return {"result": "BUDGET_EXCEEDED", "budget_receipt": receipt}
        ledger_info = write_private_ledger(
            ledger_path, candidate_result["ledger"], guard=guard)
        partial["ledger_info"] = ledger_info
        blinded = blinded_adjudication_rows(
            candidate_result["ledger"], blinding_key, guard=guard)
        if adjudication_provider is not None:
            candidate_labels = adjudication_provider(blinded.rows)
            _check_guard(guard, "adjudication")
        if not isinstance(candidate_labels, dict):
            raise ValueError("Candidate adjudication did not produce a mapping")
        targets = (verified.targets if page_dates_by_occurrence is None
                   else sample_targets_from_manifest(
                       verified.sample_manifest, verified.manifest,
                       page_dates_by_occurrence=page_dates_by_occurrence))
        page_occurrences = page_occurrences_for_sample(
            targets, verified.manifest)
        aggregate = score_phase2_study(
            targets,
            candidate_result["outcomes"],
            candidate_result["ledger"],
            target_labels,
            candidate_labels,
            blinding=blinded,
            page_occurrences=page_occurrences,
            m0_context_counts=candidate_result["m0_context_counts"],
            frozen_target_labels_sha256=expected_target_labels_sha256,
            frozen_candidate_labels_sha256=canonical_sha256(candidate_labels),
            include_private_page_reports=include_private_page_reports,
            guard=guard,
        )
        _check_guard(guard, "pipeline-complete")
        return {
            "result": candidate_result["result"],
            "aggregate": aggregate,
            "ledger": ledger_info,
            "budget_receipt": None,
        }
    except trial.RecoveryBudgetError as error:
        receipt = dict(error.receipt)
        if receipt_path is not None:
            receipt["receipt_path"] = trial.write_failure_receipt(
                receipt_path, receipt)
        return {"result": "BUDGET_EXCEEDED", "budget_receipt": receipt,
                "partial": partial}


# --- Minimal staged protocol: candidate -> independent adjudication -> scoring ---
LEDGER_ROW_KEYS = {
    "target_ordinal", "method", "proposed_class", "candidate_url",
    "payload_sha256", "source_locators", "temporal", "reason",
    "observation_only",
}
OUTCOME_FIELDS = {field.name for field in dataclass_fields(trial.Outcome)}


def _validate_ledger_rows(rows):
    if not isinstance(rows, list):
        raise ValueError("Ledger artifact must contain a list")
    for row in rows:
        if not isinstance(row, dict) or set(row) != LEDGER_ROW_KEYS:
            raise ValueError("Invalid ledger row shape")
        if type(row["target_ordinal"]) is not int or row["target_ordinal"] < 0:
            raise ValueError("Invalid ledger target ordinal")
        if row["method"] not in trial.METHOD_NAMES:
            raise ValueError("Invalid ledger method")
        if row["proposed_class"] not in trial.CLASSES:
            raise ValueError("Invalid ledger proposed class")
        if not isinstance(row["candidate_url"], str):
            raise ValueError("Invalid ledger candidate URL")
        payload = row["payload_sha256"]
        if payload is not None and not _valid_digest(payload):
            raise ValueError("Invalid ledger payload digest")
        locators = row["source_locators"]
        if (not isinstance(locators, list) or not locators
                or not all(isinstance(item, str) and item for item in locators)):
            raise ValueError("Invalid ledger source locators")
        if row["temporal"] not in trial.TEMPORAL_STATES:
            raise ValueError("Invalid ledger temporal state")
        if not isinstance(row["reason"], str) or not isinstance(
                row["observation_only"], bool):
            raise ValueError("Invalid ledger metadata")
    return rows


def _validate_outcome_rows(rows):
    if not isinstance(rows, list):
        raise ValueError("Outcome artifact must contain a list")
    outcomes = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != OUTCOME_FIELDS:
            raise ValueError("Invalid outcome artifact row shape")
        if type(row["target_ordinal"]) is not int or row["target_ordinal"] < 0:
            raise ValueError("Invalid outcome target ordinal")
        if row["method"] not in trial.METHOD_NAMES:
            raise ValueError("Invalid outcome method")
        if row["classification"] not in trial.CLASSES:
            raise ValueError("Invalid outcome class")
        if row["temporal"] not in trial.TEMPORAL_STATES:
            raise ValueError("Invalid outcome temporal state")
        try:
            outcomes.append(trial.Outcome(**row))
        except TypeError as error:
            raise ValueError("Invalid outcome artifact fields") from error
    return tuple(outcomes)


def _validate_blinded_packet_document(document):
    if not isinstance(document, dict) or document.get("schema") != (
            "geo51-r10-r3-phase2-blinded-packet-v1"):
        raise ValueError("Invalid blinded packet schema")
    rows = document.get("rows")
    if not isinstance(rows, list):
        raise ValueError("Blinded packet rows missing")
    expected_keys = {
        "blinded_id", "target_ordinal", "candidate_url", "payload_sha256",
        "source_locators",
    }
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != expected_keys:
            raise ValueError("Invalid blinded packet row")
        blinded_id = row["blinded_id"]
        if not _valid_digest(blinded_id) or blinded_id in seen:
            raise ValueError("Invalid/duplicate blinded identifier")
        seen.add(blinded_id)
        if type(row["target_ordinal"]) is not int or row["target_ordinal"] < 0:
            raise ValueError("Invalid blinded target ordinal")
        if not isinstance(row["candidate_url"], str):
            raise ValueError("Invalid blinded candidate URL")
        if not _valid_digest(row["payload_sha256"]):
            raise ValueError("Invalid blinded payload digest")
        locators = row["source_locators"]
        if (not isinstance(locators, list) or not locators
                or not all(isinstance(item, str) and item for item in locators)):
            raise ValueError("Invalid blinded source locators")
    return tuple(rows)


def freeze_target_truth(target_labels, output_path, *, guard=None):
    """Freeze target truth into a private artifact and return its digest."""
    if not isinstance(target_labels, dict) or not target_labels:
        raise ValueError("Target labels must be a non-empty mapping")
    for key, label in target_labels.items():
        if not isinstance(key, str) or not key or label not in TARGET_LABELS:
            raise ValueError("Invalid frozen target label")
    document = dict(sorted(target_labels.items()))
    info = _write_canonical_private_json(
        output_path, document, guard=guard, phase="target-truth-freeze")
    return {"path": str(output_path), "sha256": info["sha256"],
            "bytes": info["bytes"]}


def run_candidate_stage(*, registration_path, sample_path, manifest_path,
                        summary_path, baseline_dir, expected_sample_sha256,
                        expected_registration_sha256,
                        expected_target_labels_sha256, sampler_path=None,
                        candidate_outcomes_path, candidate_ledger_path,
                        stage_receipt_path, aliases=(), payload_hints=None,
                        page_dates_by_occurrence=None, excluded_locators=(),
                        quarantined_locators=(), soft404_locators=(),
                        captured_at_by_locator=None, withheld_locators=(),
                        withheld_captures=(), withheld_aliases=(),
                        budget=None, guard=None, clock=None, rss_kib=None,
                        receipt_path=None):
    """Stage A candidate generation: no truth or adjudication labels accepted."""
    expected_target_labels_sha256 = _check_digest_pin(
        expected_target_labels_sha256, "expected_target_labels_sha256")
    guard = guard or trial.ResourceGuard(
        budget or phase2_budget(), clock=clock, rss_kib=rss_kib)
    try:
        _check_guard(guard, "candidate-stage-start")
        verified = verify_frozen_phase0_inputs(
            registration_path=registration_path,
            sample_path=sample_path,
            manifest_path=manifest_path,
            summary_path=summary_path,
            baseline_dir=baseline_dir,
            expected_sample_sha256=expected_sample_sha256,
            expected_registration_sha256=expected_registration_sha256,
            sampler_path=sampler_path,
            guard=guard,
        )
        _check_guard(guard, "candidate-stage-verified")
        options = dict(
            aliases=aliases, payload_hints=payload_hints,
            page_dates_by_occurrence=page_dates_by_occurrence,
            excluded_locators=excluded_locators,
            quarantined_locators=quarantined_locators,
            soft404_locators=soft404_locators,
            captured_at_by_locator=captured_at_by_locator,
            withheld_locators=withheld_locators,
            withheld_captures=withheld_captures,
            withheld_aliases=withheld_aliases,
        )
        first = run_candidate_study(verified, guard=guard, **options)
        if first["result"] != "PASS":
            failure = {
                "result": first["result"],
                "reason": "candidate-run-not-pass",
                "phase": "candidate-stage",
                "mainframe_untouched": True,
            }
            if first["result"] == "BUDGET_EXCEEDED":
                failure = dict(first["budget_receipt"])
            if receipt_path is not None and not os.path.lexists(receipt_path):
                trial.write_failure_receipt(receipt_path, failure)
            return failure
        second = run_candidate_study(verified, guard=guard, **options)
        if second["result"] != "PASS":
            failure = {
                "result": second["result"],
                "reason": "candidate-run-not-pass",
                "phase": "candidate-stage",
                "mainframe_untouched": True,
            }
            if second["result"] == "BUDGET_EXCEEDED":
                failure = dict(second["budget_receipt"])
            if receipt_path is not None and not os.path.lexists(receipt_path):
                trial.write_failure_receipt(receipt_path, failure)
            return failure
        if (first["outcomes"] != second["outcomes"]
                or first["ledger"] != second["ledger"]):
            raise ValueError("Preregistered deterministic candidate runs differ")
        outcomes_info = write_private_artifact(
            candidate_outcomes_path,
            {"schema": "geo51-r10-r3-phase2-outcomes-v1",
             "outcomes": [asdict(outcome) for outcome in first["outcomes"]]},
            guard=guard, phase="candidate-artifact-freeze")
        ledger_info = write_private_artifact(
            candidate_ledger_path,
            {"schema": "geo51-r10-r3-phase2-ledger-v1",
             "ledger": first["ledger"]},
            guard=guard, phase="candidate-artifact-freeze")
        # Candidate compute accounting includes outcome/ledger serialization.
        cost = guard.cost()
        receipt_document = {
            "schema": "geo51-r10-r3-phase2-candidate-stage-v1",
            "result": "PASS",
            "deterministic_runs": 2,
            "target_labels_sha256": expected_target_labels_sha256,
            "sample_sha256": verified.sample_sha256,
            "registration_sha256": verified.registration_sha256,
            "manifest_sha256": verified.manifest_sha256,
            "summary_sha256": verified.summary_sha256,
            "baseline_file_sha256": verified.baseline_sha256,
            "frozen_configuration": verified.configuration,
            "candidate_outcomes_sha256": outcomes_info["sha256"],
            "candidate_ledger_sha256": ledger_info["sha256"],
            "m0_context_counts": first["m0_context_counts"],
            "compute_seconds": cost["wall_seconds"],
            "peak_rss_kib": cost["peak_rss_kib"],
            "payload_bytes_read": cost["candidate_payload_bytes_read"],
            "scratch_bytes": cost["scratch_bytes"],
            "artifact_serialization_included": True,
        }
        receipt_info = write_private_artifact(
            stage_receipt_path, receipt_document, guard=guard,
            phase="candidate-artifact-freeze")
        # Final receipt serialization is guarded too; the receipt stores the
        # pre-receipt serialization-inclusive cost and caller observes final cost.
        final_cost = guard.cost()
        if final_cost["wall_seconds"] < receipt_document["compute_seconds"]:
            raise ValueError("Candidate compute accounting moved backwards")
        return {
            "result": "PASS",
            "target_labels_sha256": expected_target_labels_sha256,
            "candidate_outcomes_sha256": outcomes_info["sha256"],
            "candidate_ledger_sha256": ledger_info["sha256"],
            "stage_receipt_sha256": receipt_info["sha256"],
            "compute_seconds": cost["wall_seconds"],
            "final_process_compute_seconds": final_cost["wall_seconds"],
        }
    except trial.RecoveryBudgetError as error:
        receipt = dict(error.receipt)
        if receipt_path is not None and not os.path.lexists(receipt_path):
            receipt["receipt_path"] = trial.write_failure_receipt(
                receipt_path, receipt)
        return {"result": "BUDGET_EXCEEDED", "budget_receipt": receipt}


def freeze_blinded_packet(*, candidate_stage_receipt_path,
                          expected_candidate_stage_receipt_sha256,
                          candidate_outcomes_path,
                          expected_candidate_outcomes_sha256,
                          candidate_ledger_path,
                          expected_candidate_ledger_sha256,
                          target_labels_sha256, blinded_packet_path,
                          private_mapping_path, freeze_receipt_path,
                          blinding_key, guard=None):
    """Freeze blinded adjudication packet and scorer-private mapping after A."""
    for value, label in (
            (expected_candidate_stage_receipt_sha256, "stage receipt pin"),
            (expected_candidate_outcomes_sha256, "outcomes pin"),
            (expected_candidate_ledger_sha256, "ledger pin"),
            (target_labels_sha256, "target labels pin")):
        _check_digest_pin(value, label)
    receipt = _read_authenticated_json(
        candidate_stage_receipt_path,
        expected_candidate_stage_receipt_sha256,
        guard, "blinded-packet-freeze")
    if (not isinstance(receipt, dict)
            or receipt.get("schema") != "geo51-r10-r3-phase2-candidate-stage-v1"
            or receipt.get("result") != "PASS"
            or receipt.get("deterministic_runs") != 2):
        raise ValueError("Candidate stage receipt is not an accepted PASS run")
    if receipt.get("frozen_configuration") != frozen_configuration():
        raise ValueError("Candidate stage frozen configuration mismatch")
    if receipt.get("target_labels_sha256") != target_labels_sha256:
        raise ValueError("Candidate stage target-truth pin mismatch")
    if receipt.get("candidate_outcomes_sha256") != expected_candidate_outcomes_sha256:
        raise ValueError("Candidate stage outcomes pin mismatch")
    if receipt.get("candidate_ledger_sha256") != expected_candidate_ledger_sha256:
        raise ValueError("Candidate stage ledger pin mismatch")
    outcomes_doc = _read_authenticated_json(
        candidate_outcomes_path, expected_candidate_outcomes_sha256,
        guard, "blinded-packet-freeze")
    if (not isinstance(outcomes_doc, dict)
            or outcomes_doc.get("schema") != "geo51-r10-r3-phase2-outcomes-v1"):
        raise ValueError("Invalid candidate outcomes artifact")
    _validate_outcome_rows(outcomes_doc.get("outcomes"))
    ledger_doc = _read_authenticated_json(
        candidate_ledger_path, expected_candidate_ledger_sha256,
        guard, "blinded-packet-freeze")
    if (not isinstance(ledger_doc, dict)
            or ledger_doc.get("schema") != "geo51-r10-r3-phase2-ledger-v1"):
        raise ValueError("Invalid candidate ledger artifact")
    ledger = _validate_ledger_rows(ledger_doc.get("ledger"))
    blinded = blinded_adjudication_rows(ledger, blinding_key, guard=guard)
    packet_info = write_private_artifact(
        blinded_packet_path,
        {"schema": "geo51-r10-r3-phase2-blinded-packet-v1",
         "rows": list(blinded.rows)},
        guard=guard, phase="blinded-packet-freeze")
    mapping_info = write_private_artifact(
        private_mapping_path,
        {"schema": "geo51-r10-r3-phase2-private-mapping-v1",
         "ledger_sha256": blinded.ledger_sha256,
         "mapping": dict(blinded.private_mapping)},
        guard=guard, phase="blinded-packet-freeze")
    freeze = {
        "schema": "geo51-r10-r3-phase2-candidate-freeze-v1",
        "result": "PASS",
        "candidate_stage_receipt_sha256":
            expected_candidate_stage_receipt_sha256,
        "candidate_outcomes_sha256": expected_candidate_outcomes_sha256,
        "candidate_ledger_sha256": expected_candidate_ledger_sha256,
        "target_labels_sha256": target_labels_sha256,
        "blinded_packet_sha256": packet_info["sha256"],
        "private_mapping_sha256": mapping_info["sha256"],
        "ledger_canonical_sha256": blinded.ledger_sha256,
    }
    freeze_info = write_private_artifact(
        freeze_receipt_path, freeze, guard=guard,
        phase="blinded-packet-freeze")
    return {
        "result": "PASS",
        "blinded_packet_sha256": packet_info["sha256"],
        "private_mapping_sha256": mapping_info["sha256"],
        "freeze_receipt_sha256": freeze_info["sha256"],
        "ledger_canonical_sha256": blinded.ledger_sha256,
    }


def load_blinded_packet(blinded_packet_path, expected_blinded_packet_sha256,
                        *, guard=None):
    """Stage B: accept only the blinded evidence packet."""
    document = _read_authenticated_json(
        blinded_packet_path, expected_blinded_packet_sha256, guard,
        "blinded-packet-load")
    return _validate_blinded_packet_document(document)


def freeze_candidate_adjudication(*, blinded_packet_path,
                                  expected_blinded_packet_sha256,
                                  candidate_labels, output_path, guard=None):
    """Stage B: freeze complete independent candidate-row labels and digest."""
    rows = load_blinded_packet(
        blinded_packet_path, expected_blinded_packet_sha256, guard=guard)
    packet_ids = {row["blinded_id"] for row in rows}
    if not isinstance(candidate_labels, dict):
        raise ValueError("Candidate labels must be a mapping")
    if set(candidate_labels) != packet_ids:
        raise ValueError("Candidate labels must cover exactly the blinded packet rows")
    for value in candidate_labels.values():
        if value not in CANDIDATE_LABELS:
            raise ValueError("Invalid candidate adjudication label")
    document = dict(sorted(candidate_labels.items()))
    info = _write_canonical_private_json(
        output_path, document, guard=guard,
        phase="candidate-adjudication-freeze")
    return {"path": str(output_path), "sha256": info["sha256"],
            "bytes": info["bytes"], "rows": len(rows)}


def run_scoring_stage(*, registration_path, sample_path, manifest_path,
                      summary_path, baseline_dir, expected_sample_sha256,
                      expected_registration_sha256,
                      candidate_stage_receipt_path,
                      expected_candidate_stage_receipt_sha256,
                      candidate_outcomes_path,
                      expected_candidate_outcomes_sha256,
                      candidate_ledger_path,
                      expected_candidate_ledger_sha256,
                      blinded_packet_path,
                      expected_blinded_packet_sha256,
                      private_mapping_path,
                      expected_private_mapping_sha256,
                      target_labels_path, expected_target_labels_sha256,
                      candidate_labels_path,
                      expected_candidate_labels_sha256,
                      sampler_path=None, aggregate_output_path=None,
                      budget=None, guard=None, clock=None, rss_kib=None,
                      receipt_path=None, include_private_page_reports=False):
    """Stage C scoring: authenticate externally pinned frozen evidence first."""
    pins = (
        (expected_sample_sha256, "expected_sample_sha256"),
        (expected_registration_sha256, "expected_registration_sha256"),
        (expected_candidate_stage_receipt_sha256,
         "expected_candidate_stage_receipt_sha256"),
        (expected_candidate_outcomes_sha256,
         "expected_candidate_outcomes_sha256"),
        (expected_candidate_ledger_sha256,
         "expected_candidate_ledger_sha256"),
        (expected_blinded_packet_sha256, "expected_blinded_packet_sha256"),
        (expected_private_mapping_sha256,
         "expected_private_mapping_sha256"),
        (expected_target_labels_sha256, "expected_target_labels_sha256"),
        (expected_candidate_labels_sha256,
         "expected_candidate_labels_sha256"),
    )
    for value, label in pins:
        _check_digest_pin(value, label)
    # Read the small stage receipt first to recover prior computational time;
    # adjudication time is external and is not counted in compute_seconds.
    stage_receipt = _read_authenticated_json(
        candidate_stage_receipt_path,
        expected_candidate_stage_receipt_sha256,
        None, "scoring")
    if (not isinstance(stage_receipt, dict)
            or stage_receipt.get("schema") != "geo51-r10-r3-phase2-candidate-stage-v1"
            or stage_receipt.get("result") != "PASS"
            or stage_receipt.get("deterministic_runs") != 2):
        raise ValueError("Candidate stage receipt is not an accepted PASS run")
    if stage_receipt.get("target_labels_sha256") != expected_target_labels_sha256:
        raise ValueError("Frozen target-label pin does not match candidate stage")
    if stage_receipt.get("candidate_outcomes_sha256") != (
            expected_candidate_outcomes_sha256):
        raise ValueError("Candidate outcomes pin does not match candidate stage")
    if stage_receipt.get("candidate_ledger_sha256") != (
            expected_candidate_ledger_sha256):
        raise ValueError("Candidate ledger pin does not match candidate stage")
    prior_compute = stage_receipt.get("compute_seconds")
    if (not isinstance(prior_compute, (int, float)) or prior_compute < 0
            or prior_compute > PHASE2_WALL_SECONDS):
        raise ValueError("Invalid candidate-stage compute accounting")
    if guard is None:
        base_budget = budget or phase2_budget()
        remaining = base_budget.wall_seconds - float(prior_compute)
        if remaining <= 0:
            raise ValueError("No computational wall budget remains for scoring")
        scoring_budget = trial.RunBudget(
            wall_seconds=remaining,
            max_rss_kib=base_budget.max_rss_kib,
            max_analysis_payload_bytes=base_budget.max_analysis_payload_bytes,
            max_scratch_bytes=base_budget.max_scratch_bytes,
        )
        guard = trial.ResourceGuard(
            scoring_budget, clock=clock, rss_kib=rss_kib)
    partial = {}
    try:
        _check_guard(guard, "scoring")
        # Read and authenticate every artifact into immutable byte buffers
        # before parsing any of them.
        artifact_specs = {
            "outcomes": (candidate_outcomes_path,
                         expected_candidate_outcomes_sha256),
            "ledger": (candidate_ledger_path,
                       expected_candidate_ledger_sha256),
            "packet": (blinded_packet_path,
                       expected_blinded_packet_sha256),
            "mapping": (private_mapping_path,
                        expected_private_mapping_sha256),
            "target_labels": (target_labels_path,
                              expected_target_labels_sha256),
            "candidate_labels": (candidate_labels_path,
                                 expected_candidate_labels_sha256),
        }
        artifact_bytes = {}
        for name, (path, pin) in artifact_specs.items():
            artifact_bytes[name] = _read_authenticated_bytes(
                path, pin, guard, "scoring")
        partial["artifacts_authenticated"] = True
        verified = verify_frozen_phase0_inputs(
            registration_path=registration_path,
            sample_path=sample_path,
            manifest_path=manifest_path,
            summary_path=summary_path,
            baseline_dir=baseline_dir,
            expected_sample_sha256=expected_sample_sha256,
            expected_registration_sha256=expected_registration_sha256,
            sampler_path=sampler_path,
            guard=guard,
        )
        if stage_receipt.get("frozen_configuration") != verified.configuration:
            raise ValueError("Candidate stage frozen configuration mismatch")
        for key in ("sample_sha256", "registration_sha256",
                    "manifest_sha256", "summary_sha256"):
            if stage_receipt.get(key) != getattr(verified, key):
                raise ValueError("Candidate stage frozen-input pin mismatch")
        if stage_receipt.get("baseline_file_sha256") != verified.baseline_sha256:
            raise ValueError("Candidate stage baseline pin mismatch")
        target_labels = _parse_json_bytes(
            artifact_bytes["target_labels"], "target labels")
        validate_target_labels(verified.targets, target_labels)
        if canonical_sha256(target_labels) != expected_target_labels_sha256:
            raise ValueError("Frozen target labels do not match external digest")
        candidate_labels = _parse_json_bytes(
            artifact_bytes["candidate_labels"], "candidate labels")
        if canonical_sha256(candidate_labels) != expected_candidate_labels_sha256:
            raise ValueError("Candidate labels do not match external digest")
        packet_doc = _parse_json_bytes(
            artifact_bytes["packet"], "blinded packet")
        packet_rows = _validate_blinded_packet_document(packet_doc)
        if not isinstance(candidate_labels, dict):
            raise ValueError("Candidate labels missing")
        if set(candidate_labels) != {row["blinded_id"] for row in packet_rows}:
            raise ValueError("Incomplete or inconsistent candidate adjudication")
        for value in candidate_labels.values():
            if value not in CANDIDATE_LABELS:
                raise ValueError("Invalid candidate adjudication label")
        mapping_doc = _parse_json_bytes(
            artifact_bytes["mapping"], "private mapping")
        if (not isinstance(mapping_doc, dict)
                or mapping_doc.get("schema") != "geo51-r10-r3-phase2-private-mapping-v1"
                or not _valid_digest(mapping_doc.get("ledger_sha256"))
                or not isinstance(mapping_doc.get("mapping"), dict)):
            raise ValueError("Invalid scorer-private mapping artifact")
        ledger_doc = _parse_json_bytes(
            artifact_bytes["ledger"], "candidate ledger")
        if (not isinstance(ledger_doc, dict)
                or ledger_doc.get("schema") != "geo51-r10-r3-phase2-ledger-v1"):
            raise ValueError("Invalid candidate ledger artifact")
        ledger = _validate_ledger_rows(ledger_doc.get("ledger"))
        outcomes_doc = _parse_json_bytes(
            artifact_bytes["outcomes"], "candidate outcomes")
        if (not isinstance(outcomes_doc, dict)
                or outcomes_doc.get("schema") != "geo51-r10-r3-phase2-outcomes-v1"):
            raise ValueError("Invalid candidate outcomes artifact")
        outcomes = _validate_outcome_rows(outcomes_doc.get("outcomes"))
        if any(outcome.not_evaluated for outcome in outcomes):
            raise ValueError("Incomplete candidate outcomes artifact")
        blinding = BlindedAdjudication(
            rows=packet_rows,
            private_mapping=MappingProxyType(mapping_doc["mapping"]),
            ledger_sha256=mapping_doc["ledger_sha256"],
        )
        if blinding.ledger_sha256 != canonical_sha256(list(ledger)):
            raise ValueError("Private mapping ledger digest mismatch")
        m0_counts = stage_receipt.get("m0_context_counts")
        if (not isinstance(m0_counts, list)
                or not all(type(value) is int and value >= 1 for value in m0_counts)):
            raise ValueError("Invalid candidate-stage M0 context evidence")
        pages = page_occurrences_for_sample(verified.targets, verified.manifest)
        aggregate = score_phase2_study(
            verified.targets,
            outcomes,
            ledger,
            target_labels,
            candidate_labels,
            blinding=blinding,
            page_occurrences=pages,
            m0_context_counts=m0_counts,
            frozen_target_labels_sha256=expected_target_labels_sha256,
            frozen_candidate_labels_sha256=expected_candidate_labels_sha256,
            include_private_page_reports=include_private_page_reports,
            guard=guard,
        )
        aggregate_sha256 = None
        if aggregate_output_path is not None:
            info = write_private_artifact(
                aggregate_output_path, aggregate, guard=guard,
                phase="scoring-output")
            aggregate_sha256 = info["sha256"]
        cost = guard.cost()
        return {
            "result": aggregate["result"],
            "aggregate": aggregate,
            "aggregate_sha256": aggregate_sha256,
            "scoring": {
                "prior_compute_seconds": float(prior_compute),
                "scoring_compute_seconds": cost["wall_seconds"],
                "peak_rss_kib": cost["peak_rss_kib"],
                "adjudication_time_excluded": True,
            },
        }
    except trial.RecoveryBudgetError as error:
        receipt = dict(error.receipt)
        if receipt_path is not None and not os.path.lexists(receipt_path):
            receipt["receipt_path"] = trial.write_failure_receipt(
                receipt_path, receipt)
        return {"result": "BUDGET_EXCEEDED", "budget_receipt": receipt,
                "partial": partial}

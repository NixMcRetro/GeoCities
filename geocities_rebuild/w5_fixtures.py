"""Deterministic synthetic fixtures and canonical primitives for W5.1.

This module is separate from accepted W3 1.1 and W4 code. It uses invented
synthetic records only and standard-library Python.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

from geocities_rebuild.w5_netguard import install_from_env

GENERATOR = "geocities_rebuild.w5_fixtures"
GENERATOR_VERSION = "1.2"
PROTOCOL_ID = "geocities.w5.partitioned-scale-synthetic-demonstration"
PROTOCOL_VERSION = "1.2"
PROTOCOL_SEED = "geocities-w5-geo62.1-2027-01-02"
SCHEMA_ID = "geocities.w5.synthetic.record"
SCHEMA_VERSION = "1.0"
PUBLIC_SCHEMA_ID = "geocities.w5.synthetic.disclosure-record"
PUBLIC_SCHEMA_VERSION = "1.0"
DISCLOSURE_BUNDLE_SCHEMA = "geocities.w5.synthetic.disclosure-bundle"
DISCLOSURE_BUNDLE_VERSION = "1.0"
DISCLOSURE_RECEIPT_SCHEMA = "geocities.w5.synthetic.disclosure-receipt"
DISCLOSURE_RECEIPT_VERSION = "1.0"
PRIVATE_AUDIT_SCHEMA = "geocities.w5.synthetic.private-disclosure-audit"
PRIVATE_AUDIT_VERSION = "1.0"
GENERATION_SCHEMA = "geocities.w5.generation"
GENERATION_VERSION = "1.0"
SEGMENT_SET_SCHEMA = "geocities.w5.segment-set"
SEGMENT_SET_VERSION = "1.0"
CURRENT_SCHEMA = "geocities.w5.current"
CURRENT_VERSION = "1.0"
INDEX_SCHEMA = "geocities.w5.sqlite-index"
INDEX_VERSION = "1.0"
FIXTURE_MANIFEST_SCHEMA = "geocities.w5.fixtures"
FIXTURE_MANIFEST_VERSION = "1.0"
MAX_CANONICAL_INTEGER = 2**53 - 1
MAX_RECORD_BYTES = 64 * 1024
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_RECEIPT_BYTES = 4 * 1024 * 1024
LOGICAL_BUCKET_COUNT = 256
LOGICAL_BUCKET_DOMAIN = "geocities.w5.logical-bucket-v1"
PARTITION_ASSIGNMENT_RULE = "geocities.w5.logical-bucket-modulo-v1"
MAX_SEGMENT_RECORDS = 4000
MAX_SEGMENT_BYTES = 8 * 1024 * 1024
MAX_OPEN_FILES = 128
CHUNK_RECORDS = 4000
SQLITE_CACHE_KIB = 32768
PUBLIC_SCOPE_PREFIX = "pubscope:v1:"
PUBLIC_RECORD_ID_PREFIX = "pubrec:v1:"
PUBLIC_RECORD_KIND = "public-record-v1"
DISCLOSURE_POLICY_ID = "geocities.w5.public-disclosure-policy"
DISCLOSURE_POLICY_VERSION = "1.0"
DISCLOSURE_POLICY_PROFILE = "w5-public-disclosure-v1"
PUBLIC_PROVENANCE = {
    "producer": {"id": "geocities-w5-public-disclosure-producer", "version": "1.0"},
    "rule": {"id": "geocities.w5.public-disclosure-rule", "version": "1.0"},
}
RECORD_TYPES = (
    "ObservationRecord",
    "RelationshipRecord",
    "DecisionRecord",
    "ReviewRecord",
    "VerificationReceipt",
)
PUBLIC_RECORD_TYPES = (
    "ObservationRecord",
    "RelationshipRecord",
    "DecisionRecord",
    "ReviewRecord",
)
WITHHELD_RECORD_TYPES = ("VerificationReceipt",)
STATUSES = (
    "observed", "candidate-only", "unresolved", "ambiguous", "conflicting",
    "inferred", "refused", "verified-context",
)
EVIDENCE_TIERS = (
    "layer-1-original-recorded-identity",
    "layer-2-standards-resolution",
    "layer-3-historical-alias-or-redirect",
    "layer-4-byte-identical-content",
    "layer-5-probable-intended-resource",
    "layer-6-ambiguous-or-unresolved",
    "policy-decision", "review-adjudication", "verification-receipt",
)
RELATIONSHIPS = (
    "reference-unresolved", "conflicting-versions", "contextual-candidate",
    "temporal-ambiguity", "source-affine-policy", "case-variant-candidate",
)
DECISION_OUTCOMES = (
    "preserve-unresolved", "preserve-conflict", "preserve-ambiguity",
    "show-alternatives-refuse-selection", "refuse-equivalence",
    "display-exact-capture", "display-byte-identical", "defer",
    "show-temporal-uncertainty",
)
REVIEW_VERDICTS = ("confirm", "correct", "retract", "refuse")
PUBLIC_ALLOWED_REASON_CODES = (
    "manifest-occurrence",
    "payload-observation",
    "not-captured",
    "preserve-unresolved",
    "conflict-preserved",
    "distinct-payloads-same-url",
    "contextual-similarity-only",
    "not-identity-evidence",
    "mtime-not-capture-time",
    "preserve-temporal-uncertainty",
    "no-live-fallback",
    "show-all-versions",
    "no-winner-selected",
    "source-affine-policy",
    "review-confirmation-recorded",
    "review-correction-recorded",
    "review-retraction-recorded",
    "verification-receipt-summary",
    "public-disclosure-summary",
)
PRIVATE_REASON_CODE = "private-diagnostic-note"
PRIVATE_NOTE_PREFIX = "SYNTHETIC-PRIVATE-NOTE-"
PRIVATE_PAYLOAD_PREFIX = "SYNTHETIC-PRIVATE-PAYLOAD-"
PRIVATE_MARKER = "SYNTHETIC-PRIVATE"
OBSERVATION_STATUSES = ("observed", "candidate-only", "unresolved", "ambiguous", "conflicting", "inferred", "refused")
RELATIONSHIP_STATUSES = ("candidate-only", "unresolved", "ambiguous", "conflicting", "inferred", "refused")
DECISION_STATUSES = ("candidate-only", "unresolved", "ambiguous", "conflicting", "refused")
REVIEW_STATUSES = ("observed", "refused")
RECEIPT_STATUSES = ("verified-context", "refused")
OBSERVATION_KINDS = ("occurrence", "missing-reference", "temporal-claim", "payload-observation")
OBSERVATION_SLOTS = set(range(0, 11)) | {24}
CLUSTER_SIZE = 25
PARTITION_KEY_MODES = {
    "uniform30": ("uniform", 30000),
    "uniform120": ("uniform", 120000),
    "skew120": ("skew64", 120000),
    "mixed120": ("mixed16", 120000),
    "update20": ("update_uniform", 20000),
    "golden100": ("uniform", 100),
}
SCENARIOS = {
    "S1": {"corpus": "uniform30", "partitions": 1},
    "S2": {"corpus": "uniform30", "partitions": 4},
    "S3": {"corpus": "uniform30", "partitions": 16},
    "S4": {"corpus": "uniform30", "partitions": 64},
    "S5": {"corpus": "uniform120", "partitions": 1},
    "S6": {"corpus": "uniform120", "partitions": 16},
    "S7": {"corpus": "uniform120", "partitions": 64},
    "S8": {"corpus": "skew120", "partitions": 64},
    "S9": {"corpus": "mixed120", "partitions": 16},
    "S10": {
        "corpus": "uniform120", "partitions": 16,
        "incremental_corpus": "update20", "incremental_partitions": 16,
    },
}
SKEW_COUNTS_64 = {
    0: 108000,
    **{p: 600 for p in range(1, 16)},
    **{p: 200 for p in range(16, 26)},
    **{p: 60 for p in range(26, 40)},
    **{p: 11 for p in range(40, 51)},
    **{p: 0 for p in range(51, 56)},
    **{p: 1 for p in range(56, 60)},
    60: 9, 61: 9, 62: 9, 63: 8,
}
MIXED_COUNTS_16 = {p: 7500 for p in range(16)}
PARTITION_RANGES_64 = []
_cumulative = 0
for _p in range(64):
    _count = SKEW_COUNTS_64[_p]
    PARTITION_RANGES_64.append((_cumulative, _cumulative + _count, _p))
    _cumulative += _count
assert _cumulative == 120000
PARTITION_RANGES_16 = [(p * 7500, (p + 1) * 7500, p) for p in range(16)]


class W5FixtureError(ValueError):
    pass


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise W5FixtureError("duplicate-json-key")
        result[key] = value
    return result


def _reject_constant(value):
    raise W5FixtureError("invalid-json-constant")


def _reject_float(token):
    raise W5FixtureError("floating-point-not-allowed")


def strict_json_loads(raw) -> object:
    if isinstance(raw, bytes):
        try:
            text = raw.decode("utf-8")
        except UnicodeError as error:
            raise W5FixtureError("invalid-utf8") from error
    elif isinstance(raw, str):
        text = raw
    else:
        raise W5FixtureError("unsupported-json-input")
    try:
        value = json.loads(
            text, object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_constant, parse_float=_reject_float)
    except W5FixtureError:
        raise
    except (json.JSONDecodeError, ValueError, UnicodeError) as error:
        raise W5FixtureError("malformed-json") from error
    _check_value(value)
    return value


def _check_value(value):
    if value is None or value is True or value is False or isinstance(value, str):
        if isinstance(value, str):
            try:
                value.encode("utf-8")
            except UnicodeError as error:
                raise W5FixtureError("invalid-unicode-surrogate") from error
        return
    if type(value) is int:
        if abs(value) > MAX_CANONICAL_INTEGER:
            raise W5FixtureError("integer-out-of-range")
        return
    if isinstance(value, (list, tuple)):
        for child in value:
            _check_value(child)
        return
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise W5FixtureError("non-string-json-key")
            _check_value(key)
            _check_value(child)
        return
    raise W5FixtureError("unsupported-json-value-type")


def _quote_string(text: str) -> str:
    try:
        text.encode("utf-8")
    except UnicodeError as error:
        raise W5FixtureError("invalid-unicode-surrogate") from error
    try:
        return json.dumps(text, ensure_ascii=False)
    except UnicodeEncodeError as error:
        raise W5FixtureError("invalid-unicode-surrogate") from error


def _canonical(value, parts):
    if value is None:
        parts.append("null")
    elif value is True:
        parts.append("true")
    elif value is False:
        parts.append("false")
    elif type(value) is int:
        if abs(value) > MAX_CANONICAL_INTEGER:
            raise W5FixtureError("integer-out-of-range")
        parts.append(str(value))
    elif isinstance(value, str):
        parts.append(_quote_string(value))
    elif isinstance(value, (list, tuple)):
        parts.append("[")
        for index, item in enumerate(value):
            if index:
                parts.append(",")
            _canonical(item, parts)
        parts.append("]")
    elif isinstance(value, dict):
        keys = list(value)
        if any(not isinstance(key, str) for key in keys):
            raise W5FixtureError("non-string-json-key")
        keys.sort(key=lambda item: item.encode("utf-16-be"))
        parts.append("{")
        for index, key in enumerate(keys):
            if index:
                parts.append(",")
            parts.append(_quote_string(key))
            parts.append(":")
            _canonical(value[key], parts)
        parts.append("}")
    else:
        raise W5FixtureError("unsupported-json-value-type")


def _fast_canonical_eligible(value) -> bool:
    stack = [value]
    while stack:
        item = stack.pop()
        if item is None or item is True or item is False:
            continue
        if type(item) is int:
            if abs(item) > MAX_CANONICAL_INTEGER:
                return False
            continue
        if isinstance(item, str):
            if not item.isascii():
                return False
            continue
        if isinstance(item, (list, tuple)):
            stack.extend(item)
            continue
        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str) or not key.isascii():
                    return False
                stack.append(child)
            continue
        return False
    return True


def canonical_json_bytes(value) -> bytes:
    if _fast_canonical_eligible(value):
        try:
            return json.dumps(
                value, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False).encode("ascii")
        except (TypeError, ValueError, UnicodeError):
            pass
    parts = []
    _canonical(value, parts)
    try:
        return "".join(parts).encode("utf-8")
    except UnicodeError as error:
        raise W5FixtureError("canonical-utf8-error") from error


def canonical_line(value) -> bytes:
    return canonical_json_bytes(value) + b"\n"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_json(value) -> str:
    return sha256_bytes(canonical_json_bytes(value))


def load_protocol(path):
    source = Path(path)
    if source.is_symlink() or not source.is_file():
        raise W5FixtureError("protocol-missing-or-symlink")
    raw = source.read_bytes()
    protocol = strict_json_loads(raw)
    if protocol.get("protocol_id") != PROTOCOL_ID or protocol.get("protocol_version") != PROTOCOL_VERSION:
        raise W5FixtureError("unsupported-protocol")
    if protocol.get("status") != "frozen-before-evaluation":
        raise W5FixtureError("protocol-not-frozen")
    return protocol, raw, sha256_bytes(raw)


def record_identity_body(record_type: str, content: dict) -> dict:
    return {
        "schema": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "record_type": record_type,
        "content": content,
    }


def compute_record_id(record_type: str, content: dict) -> str:
    return "rec:v1:" + hash_json(record_identity_body(record_type, content))


def make_record(record_type: str, content: dict) -> dict:
    if record_type not in RECORD_TYPES:
        raise W5FixtureError("unsupported-record-type")
    if not isinstance(content, dict):
        raise W5FixtureError("record-content-must-be-object")
    return {
        "schema": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "record_type": record_type,
        "record_id": compute_record_id(record_type, content),
        "content": content,
    }


def logical_bucket(partition_key: str) -> int:
    if not isinstance(partition_key, str) or not partition_key:
        raise W5FixtureError("invalid-partition-key")
    digest = hash_json({"domain": LOGICAL_BUCKET_DOMAIN, "partition_key": partition_key})
    return int(digest[:16], 16) % LOGICAL_BUCKET_COUNT


def physical_partition(partition_key: str, partition_count: int) -> int:
    if type(partition_count) is not int or partition_count < 1:
        raise W5FixtureError("invalid-partition-count")
    return logical_bucket(partition_key) % partition_count


@lru_cache(maxsize=256)
def key_for_partition(partition_count: int, partition: int) -> str:
    if type(partition_count) is not int or partition_count < 1:
        raise W5FixtureError("invalid-partition-count")
    if type(partition) is not int or not 0 <= partition < partition_count:
        raise W5FixtureError("invalid-partition")
    n = 0
    while True:
        key = f"w5-partition-key-v1-{partition_count}-{partition}-{n}"
        if logical_bucket(key) % partition_count == partition:
            return key
        n += 1


def partition_for_corpus_index(corpus: str, index: int) -> int:
    mode, records = PARTITION_KEY_MODES[corpus]
    if not 0 <= index < records:
        raise W5FixtureError("index-out-of-range")
    if mode == "skew64":
        for start, end, p in PARTITION_RANGES_64:
            if start <= index < end:
                return p
        raise W5FixtureError("skew-partition-lookup-failed")
    if mode == "mixed16":
        return index // 7500
    raise W5FixtureError("corpus-has-no-fixed-partition-index")


def partition_key_for(corpus: str, index: int) -> str:
    mode, records = PARTITION_KEY_MODES[corpus]
    if not 0 <= index < records:
        raise W5FixtureError("index-out-of-range")
    if mode == "uniform":
        return f"uniform-key-{index % 2048:04d}"
    if mode == "update_uniform":
        return f"update-key-{index % 2048:04d}"
    if mode == "skew64":
        return key_for_partition(64, partition_for_corpus_index(corpus, index))
    if mode == "mixed16":
        return key_for_partition(16, partition_for_corpus_index(corpus, index))
    raise W5FixtureError("unknown-partition-key-mode")


def derive_public_record_id(scope_id: str, ordinal: int) -> str:
    if not isinstance(scope_id, str) or not scope_id.startswith(PUBLIC_SCOPE_PREFIX):
        raise W5FixtureError("invalid-public-scope")
    scope_hex = scope_id[len(PUBLIC_SCOPE_PREFIX):]
    if len(scope_hex) != 64 or any(ch not in "0123456789abcdef" for ch in scope_hex):
        raise W5FixtureError("invalid-public-scope")
    if type(ordinal) is not int or ordinal < 0:
        raise W5FixtureError("invalid-public-ordinal")
    return PUBLIC_RECORD_ID_PREFIX + hash_json({
        "kind": PUBLIC_RECORD_KIND, "scope_id": scope_id, "ordinal": ordinal})


def synthetic_scope_id(protocol_seed: str, label: str) -> str:
    return PUBLIC_SCOPE_PREFIX + sha256_bytes(
        ("scope|" + protocol_seed + "|" + label).encode("utf-8"))


class RecordGenerator:
    def __init__(self, protocol: dict, corpus: str, base_generator=None):
        if corpus not in PARTITION_KEY_MODES:
            raise W5FixtureError("unknown-corpus")
        self.protocol = protocol
        self.corpus = corpus
        self.seed = protocol["seed"]
        self.mode, self.records = PARTITION_KEY_MODES[corpus]
        self.base = base_generator
        if self.mode == "update_uniform" and base_generator is None:
            raise W5FixtureError("update-corpus-requires-base-generator")

    def _digest(self, *parts) -> str:
        text = "|".join([str(self.seed), str(self.corpus)] + [str(p) for p in parts])
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def _choice(self, values, *parts):
        return values[int(self._digest(*parts)[:16], 16) % len(values)]

    def _payload_length(self, index: int) -> int:
        unit = int(self._digest("size", index)[:8], 16) % 1000
        h = int(self._digest("size-b", index)[:8], 16)
        if unit < 700:
            return 100 + h % 250
        if unit < 900:
            return 350 + h % 350
        if unit < 980:
            return 700 + h % 600
        if unit < 998:
            return 1300 + h % 1200
        return 4000 + h % 4000

    def _payload_text(self, index: int) -> str:
        length = self._payload_length(index)
        prefix = PRIVATE_PAYLOAD_PREFIX + self._digest("payload", index)[:12] + "-"
        if len(prefix) >= length:
            return prefix[:length]
        filler_unit = "synthetic-payload-data-0123456789abcdef"
        need = length - len(prefix)
        return prefix + (filler_unit * ((need // len(filler_unit)) + 1))[:need]

    def _base_content(self, index: int, partition_key: str) -> dict:
        return {
            "partition_key": partition_key,
            "payload_text": self._payload_text(index),
            "private_note": PRIVATE_NOTE_PREFIX + self._digest("note", index)[:16],
            "source_pin": self._digest("source", index % 257, "pin"),
            "privacy": {"classification": "private-synthetic"},
        }

    def _observation_content(self, index: int) -> dict:
        partition_key = partition_key_for(self.corpus, index)
        return self.observation_content_with_key(index, partition_key)

    def observation_content_with_key(self, index: int, partition_key: str) -> dict:
        status = self._choice(OBSERVATION_STATUSES, "obs-status", index)
        kind = self._choice(OBSERVATION_KINDS, "obs-kind", index)
        if status in ("unresolved", "ambiguous", "conflicting", "refused"):
            tier = "layer-6-ambiguous-or-unresolved"
        elif status in ("candidate-only", "inferred"):
            tier = "layer-5-probable-intended-resource"
        else:
            tier = "layer-1-original-recorded-identity"
        public_reason = {
            "observed": "manifest-occurrence" if kind == "occurrence" else "payload-observation",
            "candidate-only": "contextual-similarity-only",
            "unresolved": "not-captured",
            "ambiguous": "preserve-temporal-uncertainty",
            "conflicting": "conflict-preserved",
            "inferred": "source-affine-policy",
            "refused": "preserve-unresolved",
        }[status]
        reasons = [public_reason]
        if index % 5 == 0:
            reasons.append(PRIVATE_REASON_CODE)
        content = self._base_content(index, partition_key)
        content.update({
            "observation_kind": kind,
            "status": status,
            "evidence_tier": tier,
            "reason_codes": sorted(set(reasons)),
            "references": [],
            "reversibility": {"supersedes": [], "retracts": []},
        })
        return content

    def observation_record(self, index: int) -> dict:
        return make_record("ObservationRecord", self._observation_content(index))

    def _target_observation_index(self, source_index: int, tag: str, partition_choice=None) -> int:
        h = int(self._digest("target", source_index, tag)[:16], 16)
        if self.mode == "mixed16":
            source_partition = partition_for_corpus_index(self.corpus, source_index)
            if partition_choice is None:
                cross = (int(self._digest("cross", source_index, tag)[:8], 16) % 2 == 1)
                target_partition = source_partition if not cross else (source_partition + 1 + h % 15) % 16
            else:
                target_partition = partition_choice
            cluster = target_partition * 300 + (h % 300)
            slot = sorted(OBSERVATION_SLOTS)[h % len(OBSERVATION_SLOTS)]
            return cluster * CLUSTER_SIZE + slot
        clusters = self.records // CLUSTER_SIZE
        source_cluster = source_index // CLUSTER_SIZE
        delta = 1 + h % max(1, min(3, clusters - 1))
        target_cluster = (source_cluster + delta) % clusters
        slot = sorted(OBSERVATION_SLOTS)[int(self._digest("slot", source_index, tag)[:8], 16) % len(OBSERVATION_SLOTS)]
        target = target_cluster * CLUSTER_SIZE + slot
        if target == source_index:
            target = (target_cluster * CLUSTER_SIZE + sorted(OBSERVATION_SLOTS)[0])
        return target

    def _target_observation_id(self, source_index: int, tag: str, partition_choice=None) -> str:
        if self.mode == "update_uniform":
            base_index = self._update_base_observation_index(source_index, tag)
            return self.base.observation_record(base_index)["record_id"]
        target_index = self._target_observation_index(source_index, tag, partition_choice)
        return self.observation_record(target_index)["record_id"]

    def _update_base_observation_index(self, source_index: int, tag: str) -> int:
        h = int(self._digest("base-obs", source_index, tag)[:16], 16)
        cluster = h % (self.base.records // CLUSTER_SIZE)
        slot = sorted(OBSERVATION_SLOTS)[h % len(OBSERVATION_SLOTS)]
        return cluster * CLUSTER_SIZE + slot

    def _relationship_content(self, index: int) -> dict:
        slot = index % CLUSTER_SIZE
        target_id = self._target_observation_id(index, "rel")
        status = self._choice(RELATIONSHIP_STATUSES, "rel-status", index)
        relationship = self._choice(RELATIONSHIPS, "relationship", index)
        if relationship in ("conflicting-versions", "case-variant-candidate"):
            status = "conflicting"
            tier = "layer-6-ambiguous-or-unresolved"
            reason = "distinct-payloads-same-url"
        elif relationship == "contextual-candidate":
            status = "candidate-only"
            tier = "layer-5-probable-intended-resource"
            reason = "contextual-similarity-only"
        elif relationship == "source-affine-policy":
            status = "inferred"
            tier = "layer-5-probable-intended-resource"
            reason = "source-affine-policy"
        elif relationship == "temporal-ambiguity":
            status = "ambiguous"
            tier = "layer-6-ambiguous-or-unresolved"
            reason = "mtime-not-capture-time"
        else:
            status = self._choice(("unresolved", "refused"), "rel-fallback", index)
            tier = "layer-6-ambiguous-or-unresolved"
            reason = "not-captured" if status == "unresolved" else "preserve-unresolved"
        reasons = [reason]
        if index % 7 == 0:
            reasons.append(PRIVATE_REASON_CODE)
        content = self._base_content(index, partition_key_for(self.corpus, index))
        content.update({
            "relationship": relationship,
            "status": status,
            "evidence_tier": tier,
            "reason_codes": sorted(set(reasons)),
            "references": [target_id],
            "reversibility": {"supersedes": [], "retracts": []},
        })
        return content

    def _decision_content(self, index: int) -> dict:
        first = self._target_observation_id(index, "dec-1")
        second = self._target_observation_id(index, "dec-2")
        if second == first:
            second = self._target_observation_id(index, "dec-3")
        references = sorted({first, second})
        outcome = self._choice(DECISION_OUTCOMES, "outcome", index)
        status = self._choice(DECISION_STATUSES, "dec-status", index)
        if outcome in ("preserve-conflict", "display-exact-capture", "display-byte-identical"):
            status = "conflicting" if outcome != "preserve-unresolved" else "unresolved"
        if outcome in ("preserve-unresolved",):
            status = "unresolved"
        reason = {
            "preserve-unresolved": "preserve-unresolved",
            "preserve-conflict": "show-all-versions",
            "preserve-ambiguity": "preserve-temporal-uncertainty",
            "show-alternatives-refuse-selection": "no-winner-selected",
            "refuse-equivalence": "not-identity-evidence",
            "display-exact-capture": "public-disclosure-summary",
            "display-byte-identical": "public-disclosure-summary",
            "defer": "no-live-fallback",
            "show-temporal-uncertainty": "preserve-temporal-uncertainty",
        }[outcome]
        reasons = [reason]
        if index % 5 == 0:
            reasons.append(PRIVATE_REASON_CODE)
        content = self._base_content(index, partition_key_for(self.corpus, index))
        content.update({
            "outcome": outcome,
            "status": status,
            "evidence_tier": "policy-decision",
            "reason_codes": sorted(set(reasons)),
            "references": references,
            "reversibility": {"supersedes": [], "retracts": []},
        })
        return content

    def _receipt_content(self, index: int) -> dict:
        target = self._target_observation_id(index, "receipt")
        content = self._base_content(index, partition_key_for(self.corpus, index))
        content.update({
            "status": "verified-context",
            "evidence_tier": "verification-receipt",
            "reason_codes": ["verification-receipt-summary"],
            "checks": ["canonical-records", "global-roots", "index-logical-root"],
            "references": [target],
            "reversibility": {"supersedes": [], "retracts": []},
        })
        return content

    def _update_review_targets(self, index: int, cluster: int, slot: int):
        if slot == 17:
            target = self._record_without_cache(cluster * CLUSTER_SIZE + 14)
            return "confirm", target["record_id"], ([], [])
        if slot == 18:
            # Target a unique base ObservationRecord that has no base removal
            # source. The (cluster * 6) mapping over 800 update clusters is a
            # bijection onto all 4,800 base clusters, so no record receives two
            # active removal sources after append.
            base_cluster_index = (cluster * 6) % (self.base.records // CLUSTER_SIZE)
            target = self.base.record_for_index(base_cluster_index * CLUSTER_SIZE + 24)
            return "correct", target["record_id"], ([target["record_id"]], [])
        if slot == 19:
            target = self._record_without_cache(cluster * CLUSTER_SIZE + 18)
            return "retract", target["record_id"], ([], [target["record_id"]])
        if slot == 20:
            target = self._record_without_cache(cluster * CLUSTER_SIZE + 19)
            return "retract", target["record_id"], ([], [target["record_id"]])
        raise W5FixtureError("not-a-review-slot")

    def _review_content(self, index: int) -> dict:
        cluster = index // CLUSTER_SIZE
        slot = index % CLUSTER_SIZE
        if self.mode == "update_uniform":
            verdict, target_id, removal = self._update_review_targets(index, cluster, slot)
            supersedes, retracts = removal
            references = sorted(set([target_id] + supersedes + retracts))
            target_ids = [target_id]
        else:
            if slot == 17:
                target = self._target_review_record(cluster, index, "confirm-target", 14, "DecisionRecord")
                verdict, references, supersedes, retracts, target_ids = "confirm", [target["record_id"]], [], [], [target["record_id"]]
            elif slot == 18:
                target = self._target_review_record(cluster, index, "correct-target", 12, "RelationshipRecord")
                verdict, references, supersedes, retracts, target_ids = "correct", [target["record_id"]], [target["record_id"]], [], [target["record_id"]]
            elif slot == 19:
                target = self._target_review_record(cluster, index, "retract-target", 13, "RelationshipRecord")
                verdict, references, supersedes, retracts, target_ids = "retract", [target["record_id"]], [], [target["record_id"]], [target["record_id"]]
            elif slot == 20:
                target = self._record_without_cache(cluster * CLUSTER_SIZE + 19)
                verdict, references, supersedes, retracts, target_ids = "retract", [target["record_id"]], [], [target["record_id"]], [target["record_id"]]
            else:
                raise W5FixtureError("not-a-review-slot")
            references = sorted(set(references))
        status = "refused" if verdict == "refuse" else "observed"
        reason = {
            "confirm": "review-confirmation-recorded",
            "correct": "review-correction-recorded",
            "retract": "review-retraction-recorded",
            "refuse": "preserve-unresolved",
        }[verdict]
        content = self._base_content(index, partition_key_for(self.corpus, index))
        content.update({
            "verdict": verdict,
            "target_record_ids": sorted(set(target_ids)),
            "reviewer_kind": "simulated-synthetic",
            "status": status,
            "evidence_tier": "review-adjudication",
            "reason_codes": [reason],
            "references": references,
            "reversibility": {"supersedes": sorted(supersedes), "retracts": sorted(retracts)},
        })
        return content

    def _mixed_review_target_cluster(self, cluster: int, tag: str) -> int:
        """Return a unique target cluster with about half cross-partition edges.

        Each tag uses a fixed rotation over the 4,800 mixed16 clusters. A
        rotation is a bijection, so every review record type targets each
        cluster exactly once overall and no record receives two active removal
        reviews. Offsets near half a 300-cluster partition give approximately
        half same-partition and half cross-partition targets.
        """
        cluster_count = self.records // CLUSTER_SIZE
        offset = {"confirm": 149, "correct": 151, "retract": 147}[tag.split("-")[0]]
        return (cluster + offset) % cluster_count

    def _target_review_record(self, cluster: int, index: int, tag: str, slot: int, record_type: str) -> dict:
        if self.mode != "mixed16":
            return self._record_without_cache(cluster * CLUSTER_SIZE + slot)
        target_cluster = self._mixed_review_target_cluster(cluster, tag)
        return self._record_without_cache(target_cluster * CLUSTER_SIZE + slot)

    def _record_content(self, index: int):
        if not 0 <= index < self.records:
            raise W5FixtureError("record-index-out-of-range")
        if index % CLUSTER_SIZE in OBSERVATION_SLOTS:
            return "ObservationRecord", self._observation_content(index)
        slot = index % CLUSTER_SIZE
        if slot in (11, 12, 13):
            return "RelationshipRecord", self._relationship_content(index)
        if slot in (14, 15, 16):
            return "DecisionRecord", self._decision_content(index)
        if slot in (17, 18, 19, 20):
            return "ReviewRecord", self._review_content(index)
        if slot in (21, 22, 23):
            return "VerificationReceipt", self._receipt_content(index)
        raise W5FixtureError("unmapped-cluster-slot")

    def _record_without_cache(self, index: int) -> dict:
        record_type, content = self._record_content(index)
        return make_record(record_type, content)

    def record_for_index(self, index: int) -> dict:
        return self._record_without_cache(index)

    def iter_records(self):
        for index in range(self.records):
            yield self.record_for_index(index)


def build_protocol() -> dict:
    return {
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "revision_note": "v1.2 fixes the update20 review-target mapping after the preserved v1.1 failed evaluation found multiple active removal sources on append; thresholds, mixed16 and all other corpora are unchanged.",
        "status": "frozen-before-evaluation",
        "frozen_on": "2027-01-02",
        "seed": PROTOCOL_SEED,
        "synthetic_only": True,
        "authorised_scope": "GEO62.1 W5.1 synthetic partitioned-scale and streaming-disclosure demonstration",
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "public_schema_id": PUBLIC_SCHEMA_ID,
        "public_schema_version": PUBLIC_SCHEMA_VERSION,
        "disclosure_policy": {
            "id": DISCLOSURE_POLICY_ID,
            "version": DISCLOSURE_POLICY_VERSION,
            "profile": DISCLOSURE_POLICY_PROFILE,
            "public_record_types": list(PUBLIC_RECORD_TYPES),
            "withheld_record_types": list(WITHHELD_RECORD_TYPES),
            "allowed_reason_codes": list(PUBLIC_ALLOWED_REASON_CODES),
            "public_provenance": PUBLIC_PROVENANCE,
            "public_id_prefix": PUBLIC_RECORD_ID_PREFIX,
            "public_id_kind": PUBLIC_RECORD_KIND,
            "public_record_order": "public_ordinal_from_globally_sorted_private_record_id",
            "private_audit_location": "outside public disclosure directory",
        },
        "records": {
            "schema_id": SCHEMA_ID,
            "schema_version": SCHEMA_VERSION,
            "record_types": list(RECORD_TYPES),
            "statuses": list(STATUSES),
            "evidence_tiers": list(EVIDENCE_TIERS),
            "relationships": list(RELATIONSHIPS),
            "decision_outcomes": list(DECISION_OUTCOMES),
            "review_verdicts": list(REVIEW_VERDICTS),
            "private_marker": PRIVATE_MARKER,
            "max_record_bytes": MAX_RECORD_BYTES,
            "cluster_size": CLUSTER_SIZE,
            "observation_slots": sorted(OBSERVATION_SLOTS),
        },
        "partitioning": {
            "logical_bucket_count": LOGICAL_BUCKET_COUNT,
            "logical_bucket_domain": LOGICAL_BUCKET_DOMAIN,
            "assignment_rule": PARTITION_ASSIGNMENT_RULE,
            "physical_partition_function": "logical_bucket % partition_count",
            "max_segment_records": MAX_SEGMENT_RECORDS,
            "max_segment_bytes": MAX_SEGMENT_BYTES,
            "max_open_files": MAX_OPEN_FILES,
            "chunk_records": CHUNK_RECORDS,
            "sqlite_cache_kib": SQLITE_CACHE_KIB,
            "skew_counts_64": {str(k): v for k, v in SKEW_COUNTS_64.items()},
            "mixed_counts_16": {str(k): v for k, v in MIXED_COUNTS_16.items()},
        },
        "scenarios": {
            name: {
                **spec,
                "records": PARTITION_KEY_MODES[spec["corpus"]][1],
            } for name, spec in SCENARIOS.items()
        },
        "corpora": {
            name: {"mode": mode, "records": records}
            for name, (mode, records) in PARTITION_KEY_MODES.items()
        },
        "roots": {
            "logical_record_root": "sha256(concat canonical_line({record_id, record_sha256}) sorted by record_id)",
            "global_edge_root": "sha256(concat canonical_line({source_record_id, edge_kind, target_record_id}) sorted by (source_record_id, edge_kind, target_record_id))",
            "layout_root": "sha256(canonical_json_bytes(layout_object))",
            "generation_id": "gen:v1: + sha256(canonical_json_bytes(generation_body_without_generation_id))",
            "segment_id": "seg:v1: + sha256(segment_file_bytes)",
            "public_record_root": "sha256(concat canonical_line(public_record) in public_ordinal order)",
        },
        "storage_accounting": {
            "byte_unit": "logical file st_size bytes",
            "persistent_boundary": "all regular files under store root after clean scenario completion, including segment sets for all retained generations, generation manifests, current pointer, rebuilt index.sqlite and any journals/WAL/SHM, disclosure public bundle, private disclosure audit, and quarantine if present; excludes input fixture directory",
            "scratch_boundary": "maximum summed logical bytes during scenario in store .scratch, staging, available SQLite journals/WAL/SHM/temp files, external-sort chunks and merge files, index build temp files, disclosure staging/mapping database; excludes input fixture and committed persistent files",
            "input_boundary": "generated canonical input JSONL fixture bytes (base plus incremental input for S10)",
            "formula": {
                "persistent_max_x_input_basis_points": 25000,
                "scratch_peak_max_x_input_basis_points": 20000,
                "total_peak_max_x_input_basis_points": 40000,
                "basis_points_note": "10000 basis points = 1.0x canonical input bytes",
                "total_peak_formula": "input_bytes + max(prior_persistent_bytes + scratch_peak_bytes, final_persistent_bytes)",
            },
        },
        "memory_measurement": {
            "method": "Linux ru_maxrss KiB from os.wait4 for each serialised core child role plus orchestrator RUSAGE_SELF peak",
            "aggregate_formula": "orchestrator_peak_rss_kib + max(core_role_child_peak_rss_kib)",
            "max_aggregate_peak_rss_kib": 262144,
            "growth_formula": "peak_rss_120k - peak_rss_30k <= max(32768 KiB, ceil(peak_rss_30k * growth_ratio_basis_points / 10000))",
            "growth_ratio_basis_points": 12500,
            "growth_ratio_note": "12500 basis points = 1.25x peak; allowed absolute delta is max(32768 KiB, ceil(0.25 * peak_rss_30k))",
            "growth_pairs": [["S1", "S5"], ["S3", "S6"], ["S4", "S7"]],
            "test_suite_reported_separately": True,
        },
        "resource_limits": {
            "wall_seconds_per_30k_scenario_max": 300,
            "wall_seconds_per_120k_scenario_max": 600,
            "cumulative_core_wall_seconds_max": 1800,
            "cumulative_fixture_preparation_seconds_max": 300,
            "cumulative_total_evaluation_seconds_max": 2400,
            "test_suite_seconds_max": 300,
            "disk_free_before_bytes_min": 10 * 1024**3,
            "disk_free_floor_bytes_min": 5 * 1024**3,
            "workspace_persistent_bytes_max": 4 * 1024**3,
            "thermal_stop_millidegrees_c": 90000,
            "network_attempts_max": 0,
        },
        "disclosure": {
            "fresh_scope_per_scenario": True,
            "scope_derivation": "pubscope:v1: + sha256('scope|' + seed + '|' + label)",
            "scenario_scope_labels": {name: name.lower() for name in SCENARIOS},
            "two_pass": True,
            "bounded_mapping_database": "SQLite scratch mapping with bounded cache",
            "residual_correlation_risk": "Scoped IDs and allowlist do not prove graph topology/count/semantic category non-correlation; no real private disclosure authorised.",
        },
        "fault_injection": {
            "points": [
                "after_stage_segment_write",
                "after_stage_segment_fsync",
                "before_segment_set_rename",
                "after_segment_set_rename",
                "after_generation_manifest_fsync",
                "before_generation_manifest_rename",
                "after_generation_manifest_rename",
                "before_index_replace",
                "after_index_replace",
                "before_current_pointer_replace",
                "after_current_pointer_replace",
            ],
            "kinds": ["ENOSPC", "EIO", "SIGKILL"],
            "declared_semantics": "Application-level interruption/error simulation only, not physical power-loss durability.",
        },
        "acceptance_criteria": {
            "W5-AC1": "Deterministic partitions and roots",
            "W5-AC2": "Bounded memory",
            "W5-AC3": "Storage amplification",
            "W5-AC4": "Global integrity and negative controls",
            "W5-AC5": "Streaming canonicalisation and strict input",
            "W5-AC6": "Incremental updates and index rebuild",
            "W5-AC7": "Checkpoint, interruption and recovery",
            "W5-AC8": "Atomic publication and fixity",
            "W5-AC9": "Privacy and leakage",
            "W5-AC10": "Independent verifier and reproducibility",
            "W5-AC11": "N100 resource and operational safety",
            "W5-AC12": "Scope, freeze and review gate",
        },
        "negative_controls": [
            "partition-local-only-trap",
            "duplicate-record-id-cross-partition",
            "dangling-cross-partition-reference",
            "removal-cycle",
            "self-removal-link",
            "multiple-active-removal-sources",
            "contradictory-active-reviews",
            "tampered-segment-byte",
            "record-hash-mismatch",
            "manifest-root-mismatch",
            "truncated-segment",
            "malformed-utf8",
            "duplicate-json-key",
            "floating-point-value",
            "noncanonical-json",
            "oversized-record",
            "boundary-swap",
            "missing-extra-segment",
            "tampered-generation-manifest",
            "tampered-index",
            "index-as-authority-trap",
            "corrupt-checkpoint",
            "stale-lock",
            "partial-staging",
            "wrong-generation-pointer",
            "symlink-path-escape",
            "source-write-attempt",
            "network-attempt",
            "privacy-marker-leak",
            "withheld-record-leak",
            "stale-scope-reuse",
            "private-audit-inside-public",
            "deprecated-1.0-projection-marker",
        ],
    }


def generate_corpus(protocol: dict, corpus: str, output_path, *, base_input_path=None) -> dict:
    if corpus not in PARTITION_KEY_MODES:
        raise W5FixtureError("unknown-corpus")
    base_generator = None
    if PARTITION_KEY_MODES[corpus][0] == "update_uniform":
        if base_input_path is not None:
            # Base generator can be constructed without reading base file because
            # its records are fully deterministic from the frozen protocol.
            base_generator = RecordGenerator(protocol, "uniform120")
        else:
            base_generator = RecordGenerator(protocol, "uniform120")
    generator = RecordGenerator(protocol, corpus, base_generator)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    hasher = hashlib.sha256()
    byte_count = 0
    count = 0
    with path.open("wb") as stream:
        for record in generator.iter_records():
            line = canonical_line(record)
            if len(line) > MAX_RECORD_BYTES:
                raise W5FixtureError("generated-record-too-large")
            stream.write(line)
            hasher.update(line)
            byte_count += len(line)
            count += 1
    return {"corpus": corpus, "record_count": count, "bytes": byte_count,
            "sha256": hasher.hexdigest()}


def generate_golden_fixture(protocol: dict, output_path) -> dict:
    return generate_corpus(protocol, "golden100", output_path)


def build_golden_vectors() -> dict:
    values = [
        ("canonical-simple", {"b": [True, False, None, 0, -1, "line\nquote\"slash\\"], "a": {"z": 1, "a": 2}}),
        ("canonical-controls", "\u0000\u0001\u0008\u0009\u000a\u000b\u000c\u000d\u001f"),
        ("canonical-unicode-keys", {"\u00e9": 1, "\U0001f600": 2, "a": 3}),
        ("canonical-integers", [0, 1, -1, MAX_CANONICAL_INTEGER, -MAX_CANONICAL_INTEGER]),
    ]
    vectors = []
    for name, value in values:
        vectors.append({
            "name": name,
            "value": value,
            "canonical_hex": canonical_json_bytes(value).hex(),
            "canonical_utf8": canonical_json_bytes(value).decode("utf-8"),
        })
    sample_content = {
        "partition_key": "uniform-key-0000",
        "payload_text": "SYNTHETIC-PRIVATE-PAYLOAD-vector",
        "private_note": "SYNTHETIC-PRIVATE-NOTE-vector",
        "source_pin": "1" * 64,
        "privacy": {"classification": "private-synthetic"},
        "references": [],
        "reversibility": {"supersedes": [], "retracts": []},
        "reason_codes": ["manifest-occurrence"],
        "status": "observed",
        "evidence_tier": "layer-1-original-recorded-identity",
        "observation_kind": "occurrence",
    }
    sample_record = make_record("ObservationRecord", sample_content)
    vectors.append({
        "name": "record-identity-observation",
        "value": {"record_type": "ObservationRecord", "content": sample_content},
        "record_id": sample_record["record_id"],
        "canonical_record_hex": canonical_line(sample_record).hex(),
        "canonical_record_sha256": sha256_bytes(canonical_line(sample_record)),
    })
    for key in ("uniform-key-0000", "hot", "w5-partition-key-v1-16-7-0"):
        vectors.append({
            "name": "logical-bucket-" + key,
            "value": {"partition_key": key},
            "logical_bucket": logical_bucket(key),
        })
    scope = "pubscope:v1:" + "11" * 32
    for ordinal in (0, 1, 17):
        vectors.append({
            "name": f"public-id-{ordinal}",
            "value": {"scope_id": scope, "ordinal": ordinal},
            "public_record_id": derive_public_record_id(scope, ordinal),
        })
    return {
        "schema": "geocities.w5.golden-vectors",
        "version": "1.0",
        "vectors": vectors,
    }


def freeze_fixtures(protocol_path, output_dir) -> dict:
    import shutil
    import tempfile
    protocol_source = Path(protocol_path)
    raw = protocol_source.read_bytes()
    protocol = strict_json_loads(raw)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    golden_dir = output / "golden"
    golden_dir.mkdir(parents=True, exist_ok=True)
    golden_path = golden_dir / "golden-records.jsonl"
    golden_meta = generate_golden_fixture(protocol, golden_path)
    vectors = build_golden_vectors()
    vectors_path = output / "golden-vectors.json"
    vectors_path.write_bytes(canonical_line(vectors))
    corpora_meta = {}
    with tempfile.TemporaryDirectory(prefix="w5-freeze-") as temp:
        temp_root = Path(temp)
        for corpus in ("golden100", "uniform30", "uniform120", "skew120", "mixed120", "update20"):
            out_path = temp_root / f"{corpus}.jsonl"
            result = generate_corpus(protocol, corpus, out_path)
            corpora_meta[corpus] = {
                "mode": PARTITION_KEY_MODES[corpus][0],
                "records": result["record_count"],
                "bytes": result["bytes"],
                "sha256": result["sha256"],
            }
            out_path.unlink()
    scenarios_meta = {}
    for name, spec in SCENARIOS.items():
        if "incremental_corpus" in spec:
            input_corpora = [spec["corpus"], spec["incremental_corpus"]]
            record_count = sum(corpora_meta[c]["records"] for c in input_corpora)
            input_bytes = sum(corpora_meta[c]["bytes"] for c in input_corpora)
        else:
            input_corpora = [spec["corpus"]]
            record_count = corpora_meta[spec["corpus"]]["records"]
            input_bytes = corpora_meta[spec["corpus"]]["bytes"]
        scenarios_meta[name] = {
            **spec,
            "input_corpora": input_corpora,
            "record_count": record_count,
            "input_bytes": input_bytes,
        }
    manifest = {
        "schema": FIXTURE_MANIFEST_SCHEMA,
        "version": FIXTURE_MANIFEST_VERSION,
        "protocol_canonical_sha256": hash_json(protocol),
        "protocol_file_sha256": sha256_bytes(raw),
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "seed": protocol["seed"],
        "golden_fixture": {
            "path": "golden/golden-records.jsonl",
            "records": golden_meta["record_count"],
            "bytes": golden_meta["bytes"],
            "sha256": golden_meta["sha256"],
        },
        "golden_vectors": {
            "path": "golden-vectors.json",
            "count": len(vectors["vectors"]),
            "sha256": sha256_bytes(canonical_line(vectors)),
        },
        "corpora": corpora_meta,
        "scenarios": scenarios_meta,
    }
    manifest_bytes = canonical_line(manifest)
    (output / "fixtures-manifest.json").write_bytes(manifest_bytes)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="Generate a deterministic synthetic corpus")
    gen.add_argument("--protocol", required=True)
    gen.add_argument("--corpus", required=True)
    gen.add_argument("--output", required=True)
    vec = sub.add_parser("golden-vectors", help="Write canonical golden vectors")
    vec.add_argument("--output", required=True)
    frz = sub.add_parser("freeze", help="Write golden files and fixture manifest")
    frz.add_argument("--protocol", required=True)
    frz.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    guard = install_from_env("w5-fixtures")
    try:
        if args.command == "generate":
            raw = Path(args.protocol).read_bytes()
            protocol = strict_json_loads(raw)
            result = generate_corpus(protocol, args.corpus, args.output)
            print(json.dumps(result, sort_keys=True))
            return 0
        if args.command == "freeze":
            manifest = freeze_fixtures(args.protocol, args.output)
            print(json.dumps({
                "manifest_sha256": sha256_bytes(canonical_line(manifest)),
                "corpora": len(manifest["corpora"]),
                "scenarios": len(manifest["scenarios"]),
            }, sort_keys=True))
            return 0
        vectors = build_golden_vectors()
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(canonical_line(vectors))
        print(json.dumps({"vectors": len(vectors["vectors"]), "sha256": sha256_bytes(canonical_line(vectors))}, sort_keys=True))
        return 0
    except (OSError, W5FixtureError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

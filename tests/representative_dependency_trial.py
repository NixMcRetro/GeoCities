"""Bounded representative observation experiment, synthetic fixtures only.

The caller supplies an already verified full catalogue and a synthetic
payload reader. No native filesystem adapter, publication, or dependency
store is provided here. The returned plan contains private identities.
"""
from collections import Counter, defaultdict, deque
from hashlib import sha256
import json
import re
from urllib.parse import urljoin

from geocities_rebuild.catalogue import occurrence_identity, packed, pin, natural
from geocities_rebuild.catalogue_queries import (
    CandidateLimit, MAX_DEPENDENCY_EVENT, MAX_REFERENCE_BYTES,
    _observed_resolution_with_probes, reference_probes)
from geocities_rebuild.international_pilot import (
    BaseFinder, MAX_TEXT, Presentation, decode_text, rewrite_css)

MAX_SAMPLE = 256
MAX_REPRESENTATIVE = 192
MAX_CHALLENGE = 64
MAX_FRAME = 100000
MAX_PAYLOAD = 32 * 1024**2
MAX_EVENTS = 32 * 1024**2
MAX_REFS = 20000
SEED = "geocities-representative-v1"


def _rank(identity):
    return sha256((SEED + ":" + identity).encode("ascii")).hexdigest()


def plan_sample(catalogue, *, representative=MAX_REPRESENTATIVE,
                challenge=MAX_CHALLENGE):
    """Deterministic, disjoint cohorts; metadata only, not probability weights."""
    if (type(representative) is not int or not 1 <= representative <= MAX_REPRESENTATIVE
            or type(challenge) is not int or not 0 <= challenge <= MAX_CHALLENGE):
        raise ValueError("Invalid representative sample limits")
    groups = defaultdict(list)
    candidates = []
    population = Counter()
    sql = """SELECT o.raw,
                (SELECT count(*) FROM missing m WHERE m.source=o.id),
                (SELECT count(*) FROM missing m WHERE m.source=o.id
                 AND m.reason='conflicting-candidates')
             FROM occurrences o
             WHERE o.presentation LIKE '%/page.html'
                OR o.presentation LIKE '%/style.css'
             ORDER BY o.id"""
    for raw, missing, conflicts in catalogue.db.execute(sql):
        if len(candidates) >= MAX_FRAME:
            raise CandidateLimit("Sample frame exceeds source budget")
        row = json.loads(raw)
        identity = occurrence_identity(row["archive_sha256"], row["member_ordinal"])
        css = row["presentation"].endswith("/style.css")
        size = natural(row["size"])
        charset = row.get("charset") or "unrecorded"
        confidence = row.get("charset_confidence") or "unrecorded"
        skipped = bool(row.get("presentation_skipped") or size > MAX_TEXT)
        # Missing-only counts are selection hints, not total reference counts.
        density = "zero" if missing == 0 else "low" if missing < 10 else "high"
        size_band = "small" if size < 4096 else "medium" if size < 65536 else "large"
        stratum = (row["archive_sha256"], row["host"], "css" if css else "html",
                   charset, confidence, size_band, density, skipped)
        rank = _rank(identity)
        groups[stratum].append((rank, identity))
        candidates.append((identity, conflicts, missing, skipped, confidence, size, rank))
        population[stratum] += 1
    # Round-robin across strata ordered by a stable seeded hash, not SQL order.
    queues = deque(deque(sorted(groups[k])) for k in sorted(groups,
        key=lambda k: sha256((SEED + packed(k)).encode("ascii")).hexdigest()))
    chosen = []
    while queues and len(chosen) < representative:
        group = queues.popleft()
        chosen.append(group.popleft()[1])
        if group:
            queues.append(group)
    used = set(chosen)
    # A separate challenge cohort deliberately favours conflict, skip,
    # heuristic decoding and high missing density; do not combine it with
    # the representative cohort for population estimates.
    ordered = sorted(candidates, key=lambda x: (
        not bool(x[1]), not x[3], not x[4].startswith("heuristic"),
        -x[2], -x[5], x[6], x[0]))
    hard = [x[0] for x in ordered if x[0] not in used][:challenge]
    plan = dict(protocol=1, seed=SEED, population=len(candidates),
                strata=len(population), representative=chosen, challenge=hard,
                excluded=len(candidates)-len(chosen)-len(hard))
    return plan


def observe_sample(catalogue, plan, read_payload, emit):
    """Reparse all recognised references in selected members.

    The sink receives canonical bytes (including probe membership), not
    presentation HTML. It is caller-owned private synthetic scratch.
    On any exception the caller must reject the entire partial stream.
    A second invocation must use a fresh verified catalogue and payload read.
    """
    ids = plan["representative"] + plan["challenge"]
    if (not ids or len(ids) > MAX_SAMPLE or len(set(ids)) != len(ids)
            or len(plan["representative"]) > MAX_REPRESENTATIVE
            or len(plan["challenge"]) > MAX_CHALLENGE):
        raise ValueError("Invalid selected source membership")
    if plan["population"] != len(ids) + plan["excluded"]:
        raise ValueError("Invalid sample population accounting")
    # The caller must compare the plan to a fresh metadata-only plan
    # before using it. This function never alters the lookup catalogue.
    totals = Counter()
    roles = Counter()
    outcomes = Counter()
    digest = sha256()

    def record(event):
        raw = (packed(event) + "\n").encode("ascii")
        if len(raw) > MAX_DEPENDENCY_EVENT or totals["event_bytes"] + len(raw) > MAX_EVENTS:
            raise CandidateLimit("Sample observation byte budget exceeded")
        totals["event_bytes"] += len(raw)
        digest.update(raw)
        emit(raw)

    record(dict(event="sample-start", plan_sha256=sha256(packed(plan).encode("ascii")).hexdigest()))
    for cohort in ("representative", "challenge"):
        for identity in plan[cohort]:
            row = catalogue.source_member(identity)
            if row is None or not (row.get("presentation") or "").endswith(("/page.html", "/style.css")):
                raise ValueError("Selected source is not retained text")
            css = row["presentation"].endswith("/style.css")
            size, expected = natural(row["size"]), pin(row["sha256"])
            if totals["payload_bytes"] + size > MAX_PAYLOAD:
                raise CandidateLimit("Sample payload byte budget exceeded")
            # Reader contract: return at most size+1 bytes; no archive access.
            data = read_payload(row, size+1)
            if not isinstance(data, bytes) or len(data) != size or sha256(data).hexdigest() != expected:
                raise ValueError("Sample payload fixity mismatch")
            totals["payload_bytes"] += size
            totals["sources"] += 1
            skipped = bool(row.get("presentation_skipped") or size > MAX_TEXT)
            if skipped and (row.get("presentation_skipped") != "text size limit" or size <= MAX_TEXT):
                raise ValueError("Sample skipped text metadata mismatch")
            base = row["url"]
            encoding = confidence = declared = None
            if not skipped:
                text, encoding, confidence, declared = decode_text(data, row["host"], css)
                if (encoding, confidence, declared) != (row.get("charset"),
                        row.get("charset_confidence"), row.get("declared_charset")):
                    raise ValueError("Sample decoding metadata mismatch")
                if not css:
                    finder = BaseFinder()
                    finder.feed(text)
                    finder.close()
                    if finder.base:
                        try:
                            base = urljoin(base, finder.base)
                        except ValueError:
                            pass
            record(dict(event="source", cohort=cohort, identity=identity,
                        payload_sha256=expected, size=size, kind="css" if css else "html",
                        historical_url=row["url"], base=base, charset=encoding,
                        confidence=confidence, declared=declared))
            ordinal = 0

            def observe(ref, role):
                nonlocal ordinal
                ref = ref.strip()
                if len(ref.encode("utf-8", "surrogatepass")) > MAX_REFERENCE_BYTES:
                    raise CandidateLimit("Sample reference byte budget exceeded")
                if totals["references"] >= MAX_REFS:
                    raise CandidateLimit("Sample reference count exceeded")
                ordinal += 1
                totals["references"] += 1
                roles[role] += 1
                if ref.startswith("#"):
                    target = ref
                    status = "local-fragment"
                    outcome = dict(tier=status, method=status, selected_identity=None,
                                   selected_sha256=None, cross_archive_only=False)
                    probes = None
                else:
                    # Match the strict existing independent verifier: do not
                    # silently convert malformed/unclassified inputs to absence.
                    try:
                        target = urljoin(base, ref)
                    except (ValueError, UnicodeError) as exc:
                        raise ValueError("Unclassified sample reference requires review") from exc
                    probes = reference_probes(target, encoding)
                    status = "indexed" if probes is not None else "unclassified"
                    outcome = _observed_resolution_with_probes(catalogue, dict(target=target,
                        charset=encoding, source_identity=identity), probes)
                keys = [] if probes is None else [
                    [mode, host, path.hex()] for mode, group in enumerate(probes)
                    for host, path in sorted(group)]
                totals["postings"] += len(keys)
                totals[status] += 1
                outcomes[outcome["method"]] += 1
                record(dict(event="reference", source_identity=identity, ordinal=ordinal,
                            ref=ref, target=target, role=role, charset=encoding,
                            status=status, probes=keys, **outcome))
                return ref

            if skipped:
                totals["skipped_sources"] += 1
            elif css:
                text = re.sub(r'^\s*@charset\s+["\'][^"\']+["\']\s*;', "", text, flags=re.I)
                rewrite_css(text, observe)
            else:
                parser = Presentation(observe)
                parser.feed(text)
                parser.close()
            record(dict(event="source-end", source_identity=identity, references=ordinal,
                        coverage="skipped-text-limit" if skipped else "parser-complete"))
    if totals["sources"] != len(ids):
        raise ValueError("Sample membership mismatch")
    record(dict(event="sample-end", sources=totals["sources"],
                references=totals["references"]))
    return dict(totals=dict(totals), roles=dict(roles), outcomes=dict(outcomes),
                observation_sha256=digest.hexdigest())

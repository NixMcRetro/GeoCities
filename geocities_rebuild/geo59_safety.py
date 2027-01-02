"""Research-only, context-bound footer token comparison for GEO59.

This module is deliberately not a production normaliser, archive deduplication
policy or reconstruction resolver. It verifies raw payload identity first and
only considers a difference token-only when both payloads end in one exact
recognised server-footer template supplied by an explicit `FooterRule`.
It never renders, executes or fetches data.
"""
from base64 import b32encode
from dataclasses import dataclass
import hashlib
from html.parser import HTMLParser
import re


RULE_VERSION_SCHEMA = 'geo59-footer-rule-v1'

BYTE_IDENTICAL = 'byte_identical'
SCOPED_TOKEN_ONLY_EQUAL = 'verified_scoped_token_only_equal'
MEANINGFUL_DIFFERENCE = 'meaningful_difference'
AMBIGUOUS = 'ambiguous'
REFUSED = 'refused'


@dataclass(frozen=True)
class FooterRule:
    """An explicitly supplied terminal footer template and token allowlist."""
    rule_version: str
    marker: bytes
    segments: tuple
    field_names: tuple
    masked_fields: tuple
    token_shape_patterns: tuple

    def __post_init__(self):
        if not isinstance(self.rule_version, str) or not self.rule_version:
            raise ValueError('rule_version must be a nonempty string')
        if not isinstance(self.marker, bytes) or not self.marker:
            raise ValueError('marker must be nonempty bytes')
        if not isinstance(self.segments, tuple) or len(self.segments) != len(self.field_names) + 1:
            raise ValueError('segments must have one more item than field_names')
        if not self.field_names or any(not isinstance(n, str) or not n or not n.isidentifier()
                                       for n in self.field_names):
            raise ValueError('field_names must be identifiers')
        if len(set(self.field_names)) != len(self.field_names):
            raise ValueError('field_names must be unique')
        if not isinstance(self.masked_fields, tuple) or not set(self.masked_fields) <= set(self.field_names):
            raise ValueError('masked_fields must be a subset of field_names')
        if self.marker not in self.segments[0]:
            raise ValueError('marker must occur in the first template segment')
        if not all(isinstance(s, bytes) for s in self.segments):
            raise ValueError('segments must be bytes')
        if (not isinstance(self.token_shape_patterns, tuple) or
                not self.token_shape_patterns or
                any(not isinstance(p, bytes) or not p for p in self.token_shape_patterns)):
            raise ValueError('token_shape_patterns must be nonempty bytes')


@dataclass(frozen=True)
class _CompiledRule:
    regex: re.Pattern
    shape_patterns: tuple


def make_footer_rule(rule_version, marker, segments, field_names,
                     masked_fields, token_shape_patterns):
    """Construct a validated immutable rule from JSON-friendly values."""
    if isinstance(segments, (list, tuple)):
        segments = tuple(bytes.fromhex(x) if isinstance(x, str) else bytes(x) for x in segments)
    if isinstance(marker, str):
        marker = marker.encode('utf-8')
    if isinstance(masked_fields, (list, tuple)):
        masked_fields = tuple(masked_fields)
    if isinstance(field_names, (list, tuple)):
        field_names = tuple(field_names)
    if isinstance(token_shape_patterns, (list, tuple)):
        token_shape_patterns = tuple(
            p.encode('utf-8') if isinstance(p, str) else bytes(p) for p in token_shape_patterns)
    return FooterRule(rule_version, marker, segments, field_names,
                      masked_fields, token_shape_patterns)


def _compiled_rule(rule):
    if not isinstance(rule, FooterRule):
        raise TypeError('rule must be a FooterRule')
    pattern = bytearray(re.escape(rule.segments[0]))
    for index, name in enumerate(rule.field_names):
        pattern.extend(rb'(?P<' + name.encode('ascii') + rb'>[0-9]+)')
        pattern.extend(re.escape(rule.segments[index + 1]))
    pattern.extend(rb'\Z')
    regex = re.compile(bytes(pattern), re.DOTALL)
    shape_patterns = tuple(re.compile(p, re.I) for p in rule.token_shape_patterns)
    return _CompiledRule(regex, shape_patterns)


class _RawContextProbe(HTMLParser):
    """Track only raw-text parent elements in a byte-preserving prefix."""

    RAW_TAGS = frozenset({'script', 'style', 'title', 'textarea', 'xmp'})

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.raw_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.RAW_TAGS:
            self.raw_depth += 1

    def handle_startendtag(self, tag, attrs):
        return None

    def handle_endtag(self, tag):
        if tag.lower() in self.RAW_TAGS and self.raw_depth:
            self.raw_depth -= 1


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def archive_digest(data):
    """Base32 SHA-1 payload digest, matching the project CDXJ convention."""
    return b32encode(hashlib.sha1(data).digest()).decode('ascii').rstrip('=')


def _identity(data):
    return {
        'bytes': len(data),
        'sha256': sha256_hex(data),
        'archive_digest': archive_digest(data),
    }


def _prefix_context(prefix):
    reasons = []
    if b'\x00' in prefix:
        reasons.append('nul_byte_in_payload_prefix')
    if prefix.rfind(b'<!--') > prefix.rfind(b'-->'):
        reasons.append('footer_inside_unclosed_comment')
    if prefix.rfind(b'<') > prefix.rfind(b'>'):
        reasons.append('footer_inside_unclosed_tag_or_less_than_sign')
    probe = _RawContextProbe()
    try:
        probe.feed(prefix.decode('latin-1'))
        probe.close()
    except Exception:
        reasons.append('html_context_parse_error')
        return reasons
    if probe.raw_depth:
        reasons.append('footer_inside_raw_text_element')
    return reasons


def inspect_payload_context(data, rule):
    """Inspect bytes for one recognised terminal footer under an explicit rule.

    Returns a plain dictionary. Original bytes and token values are never
    rewritten; `normalized_bytes` exists only on a recognized safe context.
    `context_status` is `recognized`, `absent`, `ambiguous` or `refused`.
    """
    if not isinstance(data, bytes):
        raise TypeError('payload must be bytes')
    compiled = _compiled_rule(rule)
    marker_count = data.count(rule.marker)
    shape_counts = [len(pattern.findall(data)) for pattern in compiled.shape_patterns]
    result = {
        'raw_identity': _identity(data),
        'rule_version': rule.rule_version,
        'marker_count': marker_count,
        'token_shape_occurrence_counts': shape_counts,
        'context_status': None,
        'reasons': [],
        'footer_template_sha256': None,
        'footer_suffix_bytes': None,
        'field_values': None,
        'field_spans': None,
        'normalized_sha256': None,
        'normalized_bytes': None,
    }
    any_shape = any(count > 0 for count in shape_counts)
    if marker_count == 0:
        if any_shape:
            result['context_status'] = 'refused'
            result['reasons'].append('token_shaped_patterns_without_footer_marker')
        else:
            result['context_status'] = 'absent'
            result['reasons'].append('footer_marker_absent')
        return result
    if marker_count > 1:
        result['context_status'] = 'ambiguous'
        result['reasons'].append('multiple_footer_markers')
        return result
    marker_at = data.find(rule.marker)
    prefix = data[:marker_at]
    suffix = data[marker_at:]
    result['footer_suffix_bytes'] = len(suffix)
    match = compiled.regex.fullmatch(suffix)
    if match is None:
        result['context_status'] = 'refused'
        result['reasons'].append('footer_template_mismatch_or_truncated_or_moved')
        return result
    if any(count != 1 for count in shape_counts):
        result['context_status'] = 'ambiguous'
        result['reasons'].append('unexpected_token_shape_occurrence_count')
        return result
    prefix_reasons = _prefix_context(prefix)
    if prefix_reasons:
        result['context_status'] = 'refused'
        result['reasons'].extend(prefix_reasons)
        return result
    fields = {name: match.group(name).decode('ascii') for name in rule.field_names}
    spans = {}
    for name in rule.field_names:
        start, end = match.span(name)
        spans[name] = [marker_at + start, marker_at + end]
    normalized_suffix = bytearray(rule.segments[0])
    template_suffix = bytearray(rule.segments[0])
    for index, name in enumerate(rule.field_names):
        token_placeholder = b'<' + name.upper().encode('ascii') + b'>'
        template_suffix.extend(token_placeholder)
        if name in rule.masked_fields:
            normalized_suffix.extend(token_placeholder)
        else:
            normalized_suffix.extend(match.group(name))
        normalized_suffix.extend(rule.segments[index + 1])
        template_suffix.extend(rule.segments[index + 1])
    normalized = prefix + bytes(normalized_suffix)
    result.update({
        'context_status': 'recognized',
        'reasons': ['recognized_single_terminal_footer'],
        'footer_template_sha256': hashlib.sha256(bytes(template_suffix)).hexdigest(),
        'field_values': fields,
        'field_spans': spans,
        'normalized_sha256': sha256_hex(normalized),
        'normalized_bytes': normalized,
    })
    return result


def compare_payloads(
        payload_a, payload_b, *, rule,
        expected_sha256_a, expected_sha256_b,
        expected_archive_digest_a, expected_archive_digest_b):
    """Compare payloads after authenticating identities under an explicit rule.

    Outcomes: byte_identical, verified_scoped_token_only_equal,
    meaningful_difference, ambiguous, refused. The original byte arguments are
    never modified and no historical/rendering/version claims are made.
    """
    if not isinstance(payload_a, bytes) or not isinstance(payload_b, bytes):
        raise TypeError('payloads must be bytes')
    if not isinstance(rule, FooterRule):
        raise TypeError('rule must be a FooterRule')
    ident_a = _identity(payload_a)
    ident_b = _identity(payload_b)
    identity_reasons = []
    for side, ident, expected_sha, expected_archive in (
            ('a', ident_a, expected_sha256_a, expected_archive_digest_a),
            ('b', ident_b, expected_sha256_b, expected_archive_digest_b)):
        if not isinstance(expected_sha, str) or expected_sha != ident['sha256']:
            identity_reasons.append(f'identity_sha256_mismatch_{side}')
        if not isinstance(expected_archive, str) or expected_archive != ident['archive_digest']:
            identity_reasons.append(f'identity_archive_digest_mismatch_{side}')
    context_a = inspect_payload_context(payload_a, rule) if not identity_reasons else None
    context_b = inspect_payload_context(payload_b, rule) if not identity_reasons else None
    result = {
        'schema': 'geo59-context-payload-comparison-v1',
        'rule_version': rule.rule_version,
        'payload_a': {**ident_a, 'expected_sha256': expected_sha256_a,
                      'expected_archive_digest': expected_archive_digest_a},
        'payload_b': {**ident_b, 'expected_sha256': expected_sha256_b,
                      'expected_archive_digest': expected_archive_digest_b},
        'identity_verified': not identity_reasons,
        'identity_reasons': identity_reasons,
        'raw_equal': payload_a == payload_b,
        'context_a': _public_context(context_a),
        'context_b': _public_context(context_b),
        'normalized_sha256_a': context_a.get('normalized_sha256') if context_a else None,
        'normalized_sha256_b': context_b.get('normalized_sha256') if context_b else None,
        'normalized_equal': None,
        'outcome': None,
        'reasons': [],
        'unmasked_originals_preserved': True,
        'claims': {
            'historical_time': False,
            'origin_server_authenticity': False,
            'rendered_equivalence': False,
            'automatic_preferred_version': False,
        },
    }
    if identity_reasons:
        result['outcome'] = REFUSED
        result['reasons'] = list(identity_reasons)
        return result
    if payload_a == payload_b:
        result['outcome'] = BYTE_IDENTICAL
        result['reasons'] = ['raw_bytes_identical']
        return result
    status_a, status_b = context_a['context_status'], context_b['context_status']
    if 'ambiguous' in (status_a, status_b):
        result['outcome'] = AMBIGUOUS
        result['reasons'] = (
            [f'context_a:{r}' for r in context_a['reasons']]
            + [f'context_b:{r}' for r in context_b['reasons']])
        return result
    if 'refused' in (status_a, status_b):
        result['outcome'] = REFUSED
        result['reasons'] = (
            [f'context_a:{r}' for r in context_a['reasons']]
            + [f'context_b:{r}' for r in context_b['reasons']])
        return result
    if status_a != 'recognized' or status_b != 'recognized':
        result['outcome'] = MEANINGFUL_DIFFERENCE
        result['reasons'] = ['raw_difference_outside_recognised_footer_context',
                             f'context_status_a={status_a}',
                             f'context_status_b={status_b}']
        return result
    result['normalized_equal'] = context_a['normalized_bytes'] == context_b['normalized_bytes']
    if result['normalized_equal']:
        result['outcome'] = SCOPED_TOKEN_ONLY_EQUAL
        result['reasons'] = ['both_payloads_recognised_single_terminal_footer',
                             'raw_bytes_differ_only_in_scoped_footer_token_fields']
    else:
        result['outcome'] = MEANINGFUL_DIFFERENCE
        result['reasons'] = ['both_payloads_recognised_single_terminal_footer',
                             'normalized_bytes_differ_outside_scoped_footer_token_fields']
    return result


def _public_context(context):
    if context is None:
        return None
    return {
        'raw_identity': context['raw_identity'],
        'rule_version': context['rule_version'],
        'marker_count': context['marker_count'],
        'token_shape_occurrence_counts': context['token_shape_occurrence_counts'],
        'context_status': context['context_status'],
        'reasons': context['reasons'],
        'footer_template_sha256': context['footer_template_sha256'],
        'footer_suffix_bytes': context['footer_suffix_bytes'],
        'field_values': context['field_values'],
        'field_spans': context['field_spans'],
        'normalized_sha256': context['normalized_sha256'],
    }

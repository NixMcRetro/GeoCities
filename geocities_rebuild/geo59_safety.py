"""Research-only, context-bound footer token comparison for GEO59.

This module is deliberately not a production normaliser, archive deduplication
policy or reconstruction resolver. It verifies raw payload identity first and
only considers a difference token-only when both payloads end in one exact
recognised server-footer template supplied by an explicit `FooterRule`.
It never renders, executes or fetches data.

Context recognition is conservative: the payload prefix is scanned as raw
bytes for comments, declarations, unfinished tags/quoted attributes, legacy
raw-text/RCDATA/plaintext elements and unclosed foreign-content elements
(`svg`/`math`). The complete rule identity is pinned by a canonical SHA-256
digest, not only by the rule version string.
"""
from base64 import b32encode
from dataclasses import dataclass
import hashlib
import json
import re


RULE_IDENTITY_SCHEMA = 'geo59-footer-rule-identity-v1'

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
    field_digit_lengths: tuple = ()
    equal_field_pairs: tuple = ()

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
        if not isinstance(self.field_digit_lengths, tuple):
            raise ValueError('field_digit_lengths must be a tuple')
        seen_lengths = set()
        for item in self.field_digit_lengths:
            if not isinstance(item, tuple) or len(item) != 2:
                raise ValueError('field_digit_lengths entries must be (field, length) pairs')
            name, length = item
            if name not in self.field_names or name in seen_lengths:
                raise ValueError('field_digit_lengths names must be unique field_names')
            if isinstance(length, bool) or not isinstance(length, int) or length <= 0:
                raise ValueError('field_digit_lengths lengths must be positive integers')
            seen_lengths.add(name)
        if self.field_digit_lengths and seen_lengths != set(self.field_names):
            raise ValueError('field_digit_lengths must cover every field_name when supplied')
        if not isinstance(self.equal_field_pairs, tuple):
            raise ValueError('equal_field_pairs must be a tuple')
        seen_pairs = set()
        for item in self.equal_field_pairs:
            if not isinstance(item, tuple) or len(item) != 2:
                raise ValueError('equal_field_pairs entries must be (field, field) pairs')
            name_a, name_b = item
            if name_a not in self.field_names or name_b not in self.field_names or name_a == name_b:
                raise ValueError('equal_field_pairs must reference two distinct field_names')
            normalized = tuple(sorted((name_a, name_b)))
            if normalized in seen_pairs:
                raise ValueError('equal_field_pairs must be unique')
            seen_pairs.add(normalized)


@dataclass(frozen=True)
class _CompiledRule:
    regex: re.Pattern
    shape_patterns: tuple


def make_footer_rule(rule_version, marker, segments, field_names,
                     masked_fields, token_shape_patterns,
                     field_digit_lengths=(), equal_field_pairs=()):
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
    if isinstance(field_digit_lengths, dict):
        field_digit_lengths = tuple(
            (name, value) for name, value in field_digit_lengths.items())
    elif isinstance(field_digit_lengths, (list, tuple)):
        field_digit_lengths = tuple(tuple(item) for item in field_digit_lengths)
    if isinstance(equal_field_pairs, (list, tuple)):
        equal_field_pairs = tuple(tuple(pair) for pair in equal_field_pairs)
    return FooterRule(rule_version, marker, segments, field_names,
                      masked_fields, token_shape_patterns,
                      field_digit_lengths, equal_field_pairs)


def rule_identity_document(rule):
    """Return the canonical complete semantic identity of an explicit rule."""
    if not isinstance(rule, FooterRule):
        raise TypeError('rule must be a FooterRule')
    return {
        'schema': RULE_IDENTITY_SCHEMA,
        'rule_version': rule.rule_version,
        'marker_hex': rule.marker.hex(),
        'segments_hex': [segment.hex() for segment in rule.segments],
        'field_names': list(rule.field_names),
        'masked_fields': list(rule.masked_fields),
        'token_shape_patterns_hex': [pattern.hex() for pattern in rule.token_shape_patterns],
        'field_digit_lengths': [
            [name, length] for name, length in sorted(rule.field_digit_lengths)],
        'equal_field_pairs': [
            list(pair) for pair in sorted(tuple(sorted(pair)) for pair in rule.equal_field_pairs)],
    }


def rule_identity_sha256(rule):
    """Return the SHA-256 pin over the complete semantic rule contents."""
    canonical = json.dumps(
        rule_identity_document(rule), sort_keys=True, separators=(',', ':'),
        ensure_ascii=True).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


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


RAW_TEXT_TAGS = frozenset({
    b'script', b'style', b'xmp', b'iframe', b'noembed', b'noframes',
    b'noscript', b'title', b'textarea',
})
FOREIGN_TAGS = frozenset({b'svg', b'math'})
TAG_SPACE = b' \t\n\r\f'


def _is_ascii_alpha(byte_value):
    return (65 <= byte_value <= 90) or (97 <= byte_value <= 122)


def _scan_tag(prefix, pos):
    """Scan a start or end tag from its name and return (name, self_closing, next_pos).

    Returns None when the tag or a quoted attribute value never closes before
    the marker boundary. Quotes only delimit values after an attribute equals
    sign; quotes inside unquoted legacy values are treated as literal parse
    error characters, matching browser tokenisation closely enough to avoid
    mistaking authored `<` in attributes for markup.
    """
    length = len(prefix)
    start = pos
    while pos < length and prefix[pos] not in b' \t\n\r\f/>' and prefix[pos] != 0:
        pos += 1
    if pos == start:
        return None
    name = prefix[start:pos].lower()
    state = 'before_attr'
    quote = 0
    while pos < length:
        byte_value = prefix[pos]
        if state == 'quoted':
            if byte_value == quote:
                state = 'before_attr'
            pos += 1
            continue
        if state == 'before_attr':
            if byte_value in b' \t\n\r\f':
                pos += 1
                continue
            if byte_value == 47:
                if pos + 1 < length and prefix[pos + 1] == 62:
                    return name, True, pos + 2
                pos += 1
                continue
            if byte_value == 62:
                return name, False, pos + 1
            state = 'attr_name'
            pos += 1
            continue
        if state == 'attr_name':
            if byte_value in b' \t\n\r\f':
                state = 'after_name'
                pos += 1
                continue
            if byte_value == 61:
                state = 'before_value'
                pos += 1
                continue
            if byte_value == 47:
                if pos + 1 < length and prefix[pos + 1] == 62:
                    return name, True, pos + 2
                state = 'before_attr'
                pos += 1
                continue
            if byte_value == 62:
                return name, False, pos + 1
            pos += 1
            continue
        if state == 'after_name':
            if byte_value in b' \t\n\r\f':
                pos += 1
                continue
            if byte_value == 61:
                state = 'before_value'
                pos += 1
                continue
            if byte_value == 47:
                if pos + 1 < length and prefix[pos + 1] == 62:
                    return name, True, pos + 2
                state = 'before_attr'
                pos += 1
                continue
            if byte_value == 62:
                return name, False, pos + 1
            state = 'attr_name'
            pos += 1
            continue
        if state == 'before_value':
            if byte_value in b' \t\n\r\f':
                pos += 1
                continue
            if byte_value in (34, 39):
                quote = byte_value
                state = 'quoted'
                pos += 1
                continue
            if byte_value == 62:
                return name, False, pos + 1
            state = 'unquoted'
            pos += 1
            continue
        if state == 'unquoted':
            if byte_value in b' \t\n\r\f':
                state = 'before_attr'
                pos += 1
                continue
            if byte_value == 62:
                return name, False, pos + 1
            pos += 1
            continue
        pos += 1
    return None


def _find_raw_close(lower_prefix, start, name):
    """Find a real closing tag for a raw-text/RCDATA element name."""
    needle = b'</' + name
    search = start
    length = len(lower_prefix)
    while True:
        found = lower_prefix.find(needle, search)
        if found < 0:
            return None
        after = found + len(needle)
        if after >= length:
            return None
        byte_value = lower_prefix[after]
        if byte_value in b' \t\n\r\f/>':
            return found
        search = found + 2


def _prefix_context(prefix):
    """Conservatively classify the HTML lexical context at marker offset."""
    reasons = []
    if b'\x00' in prefix:
        reasons.append('nul_byte_in_payload_prefix')
    length = len(prefix)
    lower_prefix = prefix.lower()
    index = 0
    foreign_stack = []
    while index < length:
        if prefix[index] != 60:
            index += 1
            continue
        if index + 1 >= length:
            reasons.append('footer_inside_unclosed_tag_or_less_than_sign')
            break
        next_byte = prefix[index + 1]
        if prefix.startswith(b'<!--', index):
            if prefix.startswith(b'<!-->', index):
                index += 5
                continue
            if prefix.startswith(b'<!--->', index):
                index += 6
                continue
            comment_end = prefix.find(b'-->', index + 4)
            bang_end = prefix.find(b'--!>', index + 4)
            candidates = [x for x in (comment_end, bang_end) if x >= 0]
            if not candidates:
                reasons.append('footer_inside_unclosed_comment')
                break
            end = min(candidates)
            index = end + (4 if prefix.startswith(b'--!>', end) else 3)
            continue
        if next_byte in (33, 63):
            end = prefix.find(b'>', index + 2)
            if end < 0:
                reasons.append('footer_inside_unclosed_tag_or_less_than_sign')
                break
            index = end + 1
            continue
        if next_byte == 47:
            if index + 2 < length and _is_ascii_alpha(prefix[index + 2]):
                scanned = _scan_tag(prefix, index + 2)
                if scanned is None:
                    reasons.append('footer_inside_unclosed_tag_or_less_than_sign')
                    break
                name, _self_closing, index = scanned
                if foreign_stack and name == foreign_stack[-1]:
                    foreign_stack.pop()
                continue
            end = prefix.find(b'>', index + 2)
            if end < 0:
                reasons.append('footer_inside_unclosed_tag_or_less_than_sign')
                break
            index = end + 1
            continue
        if _is_ascii_alpha(next_byte):
            scanned = _scan_tag(prefix, index + 1)
            if scanned is None:
                reasons.append('footer_inside_unclosed_tag_or_less_than_sign')
                break
            name, self_closing, next_index = scanned
            if name == b'plaintext':
                reasons.append('footer_inside_raw_text_element')
                break
            if name in RAW_TEXT_TAGS:
                close_at = _find_raw_close(lower_prefix, next_index, name)
                if close_at is None:
                    reasons.append('footer_inside_raw_text_element')
                    break
                end_scanned = _scan_tag(prefix, close_at + 2)
                if end_scanned is None:
                    reasons.append('footer_inside_unclosed_tag_or_less_than_sign')
                    break
                _end_name, _end_self_closing, index = end_scanned
                continue
            if name in FOREIGN_TAGS and not self_closing:
                foreign_stack.append(name)
            index = next_index
            continue
        index += 1
    if foreign_stack:
        reasons.append('footer_inside_foreign_content')
    return reasons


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
        'rule_identity_sha256': rule_identity_sha256(rule),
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
    template_suffix = bytearray(rule.segments[0])
    for index, name in enumerate(rule.field_names):
        template_suffix.extend(b'<' + name.upper().encode('ascii') + b'>')
        template_suffix.extend(rule.segments[index + 1])
    result['footer_template_sha256'] = hashlib.sha256(bytes(template_suffix)).hexdigest()
    result['field_values'] = fields
    result['field_spans'] = spans
    constraint_reasons = []
    for name, required_length in rule.field_digit_lengths:
        value = fields.get(name)
        if not isinstance(value, str) or len(value) != required_length or not value.isdigit():
            constraint_reasons.append(f'field_length_constraint_failed:{name}')
    for name_a, name_b in rule.equal_field_pairs:
        if fields.get(name_a) != fields.get(name_b):
            constraint_reasons.append(f'field_relation_constraint_failed:{name_a}={name_b}')
    if constraint_reasons:
        result['context_status'] = 'refused'
        result['reasons'].extend(constraint_reasons)
        return result
    normalized_suffix = bytearray(rule.segments[0])
    for index, name in enumerate(rule.field_names):
        token_placeholder = b'<' + name.upper().encode('ascii') + b'>'
        if name in rule.masked_fields:
            normalized_suffix.extend(token_placeholder)
        else:
            normalized_suffix.extend(match.group(name))
        normalized_suffix.extend(rule.segments[index + 1])
    normalized = prefix + bytes(normalized_suffix)
    result.update({
        'context_status': 'recognized',
        'reasons': ['recognized_single_terminal_footer'],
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
        'rule_identity_sha256': rule_identity_sha256(rule),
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
        'rule_identity_sha256': context['rule_identity_sha256'],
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

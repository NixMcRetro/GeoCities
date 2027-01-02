"""Synthetic tests for the research-only GEO59 context-bound comparator."""
from dataclasses import replace
import hashlib
import unittest

from geocities_rebuild.geo59_safety import (
    AMBIGUOUS, BYTE_IDENTICAL, MEANINGFUL_DIFFERENCE, REFUSED,
    SCOPED_TOKEN_ONLY_EQUAL, FooterRule, archive_digest, compare_payloads,
    inspect_payload_context, make_footer_rule, rule_identity_document,
    rule_identity_sha256,
)

SYNTHETIC_RULE = FooterRule(
    rule_version='geo59-synthetic-footer-rule-v1',
    marker=b'<!-- synthetic footer marker -->',
    segments=(
        b'<!-- synthetic footer marker --><script>visit("http://example.invalid/visit.gif?us',
        b'");</script><img src="http://example.invalid/serv?s=',
        b'&t=',
        b'&f=us-w',
        b'" alt="tracker">\r\n',
    ),
    field_names=('us', 's', 't', 'f'),
    masked_fields=('us', 't', 'f'),
    token_shape_patterns=(
        rb'example\.invalid/visit\.gif\?us[0-9]+',
        rb'example\.invalid/serv\?s=[0-9]+&t=[0-9]+&f=us-w[0-9]+',
    ),
    field_digit_lengths=(('us', 10), ('s', 8), ('t', 10), ('f', 1)),
    equal_field_pairs=(('us', 't'),),
)


def footer(us='1111111111', site='76001061', t=None, f='1'):
    if t is None:
        t = us
    s = SYNTHETIC_RULE.segments
    return (s[0] + us.encode() + s[1] + site.encode() + s[2] +
            t.encode() + s[3] + f.encode() + s[4])


def compare(a, b, sha_a=None, sha_b=None, dig_a=None, dig_b=None):
    return compare_payloads(
        a, b, rule=SYNTHETIC_RULE,
        expected_sha256_a=sha_a if sha_a is not None else hashlib.sha256(a).hexdigest(),
        expected_sha256_b=sha_b if sha_b is not None else hashlib.sha256(b).hexdigest(),
        expected_archive_digest_a=dig_a if dig_a is not None else archive_digest(a),
        expected_archive_digest_b=dig_b if dig_b is not None else archive_digest(b))


class Geo59SafetyTests(unittest.TestCase):
    def test_byte_identical(self):
        payload = b'<html><body><p>Plain</p></body></html>\n'
        result = compare(payload, payload)
        self.assertEqual(result['outcome'], BYTE_IDENTICAL)
        self.assertTrue(result['identity_verified'])
        self.assertEqual(result['rule_version'], SYNTHETIC_RULE.rule_version)
        self.assertFalse(result['claims']['rendered_equivalence'])

    def test_scoped_footer_token_only_equal(self):
        a = b'<html><body><p>Same page</p></body></html>\r\n' + footer('1111111111', '76001061', f='1')
        b = b'<html><body><p>Same page</p></body></html>\r\n' + footer('2222222222', '76001061', f='7')
        result = compare(a, b)
        self.assertEqual(result['outcome'], SCOPED_TOKEN_ONLY_EQUAL)
        self.assertTrue(result['context_a']['context_status'] == 'recognized')
        self.assertTrue(result['context_b']['context_status'] == 'recognized')
        self.assertFalse(result['raw_equal'])
        self.assertTrue(result['normalized_equal'])
        self.assertFalse(result['claims']['historical_time'])
        self.assertEqual(result['context_a']['marker_count'], 1)

    def test_footer_site_identifier_is_not_masked(self):
        a = b'<html><body><p>Same</p></body></html>\n' + footer(site='76001061')
        b = b'<html><body><p>Same</p></body></html>\n' + footer(site='76001067')
        result = compare(a, b)
        self.assertEqual(result['outcome'], MEANINGFUL_DIFFERENCE)

    def test_authored_hyperlink_token_shaped_values_refused_without_footer(self):
        a = (b'<html><body><a href="http://example.invalid/serv?s=76001061&t=1111111111&f=us-w1">Stats</a></body></html>\n')
        b = (b'<html><body><a href="http://example.invalid/serv?s=76001061&t=2222222222&f=us-w2">Stats</a></body></html>\n')
        result = compare(a, b)
        self.assertEqual(result['outcome'], REFUSED)
        self.assertTrue(any(r.endswith('token_shaped_patterns_without_footer_marker')
                            for r in result['reasons']))

    def test_authored_reference_difference_not_erased_by_footer_context(self):
        head = b'<html><body><p>Static</p>'
        a = head + b'<a href="http://example.invalid/serv?s=1&t=1111111111&f=us-w1">x</a>' + b'</body></html>\n' + footer()
        b = head + b'<a href="http://example.invalid/serv?s=1&t=2222222222&f=us-w2">x</a>' + b'</body></html>\n' + footer('2222222222', f='2')
        result = compare(a, b)
        self.assertEqual(result['outcome'], AMBIGUOUS)
        self.assertFalse(result['normalized_equal'])

    def test_token_shaped_values_in_author_contexts_are_inert_and_preserved(self):
        body_a = (
            b'<html><head><meta name="x" content="http://example.invalid/visit.gif?us111"></head>'
            b'<body data-x="http://example.invalid/serv?s=1&t=111&f=us-w1">'
            b'<p>Text http://example.invalid/serv?s=1&t=111&f=us-w1</p>'
            b'<script>var x="http://example.invalid/visit.gif?us111";</script>'
            b'<style>.x{background:url(http://example.invalid/visit.gif?us111)}</style>'
            b'</body></html>\n')
        body_b = body_a.replace(b'111', b'222').replace(b'us-w1', b'us-w9')
        result = compare(body_a + footer(), body_b + footer())
        self.assertEqual(result['outcome'], AMBIGUOUS)
        self.assertEqual(result['context_a']['context_status'], 'ambiguous')
        self.assertEqual(result['context_b']['context_status'], 'ambiguous')

    def test_multiple_footers_are_ambiguous(self):
        a = b'<html><body>x</body></html>\n' + footer()
        b = b'<html><body>x</body></html>\n' + footer() + footer('2222222222', f='2')
        result = compare(a, b)
        self.assertEqual(result['outcome'], AMBIGUOUS)
        self.assertIn('multiple_footer_markers', result['context_b']['reasons'])

    def test_moved_or_truncated_footer_is_refused(self):
        base = b'<html><body>x</body></html>\n'
        f = footer()
        for label, payload in (
                ('moved', base + f + b'extra'),
                ('truncated', base + f[:-4]),
                ('marker_only', base + b'<!-- synthetic footer marker -->')):
            with self.subTest(label=label):
                result = compare(base + footer(), payload)
                self.assertIn(result['outcome'], (REFUSED, AMBIGUOUS))

    def test_malformed_footer_template_is_refused(self):
        base = b'<html><body>x</body></html>\n'
        bad = base + footer().replace(b'visit.gif?us', b'visit.gif?uid', 1)
        result = compare(base + footer(), bad)
        self.assertEqual(result['outcome'], REFUSED)

    def test_footer_inside_script_or_unclosed_comment_refused(self):
        f = footer()
        for label, payload in (
                ('script', b'<html><body><script>var x=1;\n' + f + b'</script></body></html>\n'),
                ('comment', b'<html><body><!-- open comment\n' + f + b'</body></html>\n')):
            with self.subTest(label=label):
                result = compare(f, payload)
                self.assertEqual(result['outcome'], REFUSED)

    def test_legacy_raw_text_and_plaintext_contexts_refused(self):
        f = footer()
        for label, marker in (
                ('plaintext', b'<plaintext>authored '),
                ('iframe', b'<iframe>authored '),
                ('noembed', b'<noembed>authored '),
                ('noframes', b'<noframes>authored '),
                ('noscript', b'<noscript>authored '),
                ('xmp', b'<xmp>authored '),
                ('title', b'<title>authored '),
                ('textarea', b'<textarea>authored ')):
            with self.subTest(label=label):
                result = compare(f, b'<html><body>' + marker + f)
                self.assertEqual(result['outcome'], REFUSED)
                self.assertIn('footer_inside_raw_text_element',
                              result['context_b']['reasons'])

    def test_mismatched_raw_text_closing_tags_do_not_close_context(self):
        f = footer()
        for label, prefix in (
                ('style_textarea', b'<html><body><style>body{}</textarea>'),
                ('textarea_style', b'<html><body><textarea>authored</style>'),
                ('title_script', b'<html><body><title>authored</script>'),
                ('iframe_noframes', b'<html><body><iframe>authored</noframes>'),
                ('noscript_script', b'<html><body><noscript>authored</script>')):
            with self.subTest(label=label):
                result = compare(f, prefix + f)
                self.assertEqual(result['outcome'], REFUSED)
                self.assertIn('footer_inside_raw_text_element',
                              result['context_b']['reasons'])

    def test_closed_raw_text_and_legacy_elements_allow_terminal_footer(self):
        f = footer()
        for label, prefix in (
                ('iframe_closed', b'<html><body><iframe>authored</iframe>'),
                ('noembed_closed', b'<html><body><noembed>authored</noembed>'),
                ('noframes_closed', b'<html><body><noframes>authored</noframes>'),
                ('noscript_closed', b'<html><body><noscript>authored</noscript>'),
                ('style_closed', b'<html><body><style>body{}</style>')):
            with self.subTest(label=label):
                context = inspect_payload_context(prefix + f, SYNTHETIC_RULE)
                self.assertEqual(context['context_status'], 'recognized')

    def test_malformed_attribute_angle_brackets_refused(self):
        f = footer()
        for label, prefix in (
                ('unclosed_quote_script_angle', b'<html><body><div title="<script>"'),
                ('unclosed_quote_gt', b'<html><body><div title=">"'),
                ('unclosed_single_quote', b"<html><body><div title='<a href=\"x\">'"),
                ('unclosed_attr_less_than', b'<html><body><div title="<a"'),
                ('unclosed_tag_after_angle', b'<html><body><div title="<script>" data-x=')):
            with self.subTest(label=label):
                result = compare(f, prefix + f)
                self.assertEqual(result['outcome'], REFUSED)
                self.assertIn('footer_inside_unclosed_tag_or_less_than_sign',
                              result['context_b']['reasons'])

    def test_well_formed_angle_bracket_in_quoted_attribute_allows_footer(self):
        f = footer()
        payload = b'<html><body><div title="<script> and > angle">' + f
        context = inspect_payload_context(payload, SYNTHETIC_RULE)
        self.assertEqual(context['context_status'], 'recognized')

    def test_unclosed_foreign_content_refused_and_closed_allowed(self):
        f = footer()
        for label, prefix in (
                ('svg_open', b'<html><body><svg>'),
                ('math_open', b'<html><body><math>'),
                ('math_integration_open', b'<html><body><math><annotation-xml encoding="text/html"><div>'),
                ('svg_style_open', b'<html><body><svg><style>body{}')):
            with self.subTest(label=label):
                result = compare(f, prefix + f)
                self.assertEqual(result['outcome'], REFUSED)
                self.assertTrue(any('raw_text' in r or 'foreign_content' in r
                                    for r in result['context_b']['reasons']))
        for label, prefix in (
                ('svg_closed', b'<html><body><svg><path/></svg>'),
                ('math_closed', b'<html><body><math><mi>x</mi></math>'),
                ('svg_self_closing', b'<html><body><svg/>')):
            with self.subTest(label=label):
                context = inspect_payload_context(prefix + f, SYNTHETIC_RULE)
                self.assertEqual(context['context_status'], 'recognized')

    def test_rule_digit_length_constraints_refused(self):
        f = footer()
        for label, bad_footer, field_name in (
                ('us_short', footer(us='111111111'), 'us'),
                ('us_long', footer(us='11111111111'), 'us'),
                ('site_short', footer(site='7600106'), 's'),
                ('site_long', footer(site='760010611'), 's'),
                ('f_long', footer(f='12'), 'f'),
                ('t_short', footer(us='1111111111', t='222222222'), 't')):
            with self.subTest(label=label):
                context = inspect_payload_context(b'<html><body>' + bad_footer, SYNTHETIC_RULE)
                self.assertEqual(context['context_status'], 'refused')
                self.assertIn(f'field_length_constraint_failed:{field_name}',
                              context['reasons'])
                result = compare(f, bad_footer)
                self.assertEqual(result['outcome'], REFUSED)
        result = compare(f, b'<html><body>' + footer(us='111111111x'))
        self.assertEqual(result['outcome'], REFUSED)

    def test_rule_equal_field_relation_refused(self):
        f = footer()
        contradictory = footer(us='1111111111', t='2222222222')
        context = inspect_payload_context(contradictory, SYNTHETIC_RULE)
        self.assertEqual(context['context_status'], 'refused')
        self.assertIn('field_relation_constraint_failed:us=t', context['reasons'])
        result = compare(f, contradictory)
        self.assertEqual(result['outcome'], REFUSED)
        self.assertTrue(any('field_relation_constraint_failed:us=t' in reason
                            for reason in result['reasons']))

    def test_complete_rule_identity_digest_pins_all_fields(self):
        baseline = rule_identity_sha256(SYNTHETIC_RULE)
        self.assertEqual(len(baseline), 64)
        document = rule_identity_document(SYNTHETIC_RULE)
        self.assertEqual(document['schema'], 'geo59-footer-rule-identity-v1')
        self.assertEqual(document['field_digit_lengths'],
                         [['f', 1], ['s', 8], ['t', 10], ['us', 10]])
        self.assertEqual(document['equal_field_pairs'], [['t', 'us']])
        new_marker = b'<!-- synthetic footer marker v2 -->'
        variants = [
            replace(SYNTHETIC_RULE, rule_version='geo59-synthetic-footer-rule-v2'),
            replace(SYNTHETIC_RULE, masked_fields=('us', 'f')),
            replace(SYNTHETIC_RULE, field_digit_lengths=(
                ('us', 10), ('s', 8), ('t', 10), ('f', 2))),
            replace(SYNTHETIC_RULE, equal_field_pairs=()),
            replace(SYNTHETIC_RULE, token_shape_patterns=(
                rb'example\.invalid/visit\.gif\?us[0-9]+',)),
            replace(SYNTHETIC_RULE, marker=new_marker,
                    segments=(new_marker + SYNTHETIC_RULE.segments[0][len(SYNTHETIC_RULE.marker):],)
                    + SYNTHETIC_RULE.segments[1:]),
        ]
        for variant in variants:
            self.assertNotEqual(rule_identity_sha256(variant), baseline)
        context = inspect_payload_context(b'<html><body>' + footer(), SYNTHETIC_RULE)
        self.assertEqual(context['rule_identity_sha256'], baseline)
        result = compare(footer(), footer('2222222222', f='2'))
        self.assertEqual(result['rule_identity_sha256'], baseline)
        self.assertEqual(result['context_a']['rule_identity_sha256'], baseline)

    def test_rule_constraint_validation(self):
        baseline = rule_identity_sha256(SYNTHETIC_RULE)
        with self.assertRaises(ValueError):
            FooterRule('bad', SYNTHETIC_RULE.marker, SYNTHETIC_RULE.segments,
                       SYNTHETIC_RULE.field_names, SYNTHETIC_RULE.masked_fields,
                       SYNTHETIC_RULE.token_shape_patterns,
                       (('us', 10),), ())
        with self.assertRaises(ValueError):
            FooterRule('bad', SYNTHETIC_RULE.marker, SYNTHETIC_RULE.segments,
                       SYNTHETIC_RULE.field_names, SYNTHETIC_RULE.masked_fields,
                       SYNTHETIC_RULE.token_shape_patterns,
                       (('us', 10), ('s', 8), ('t', 10), ('f', 0)), ())
        with self.assertRaises(ValueError):
            FooterRule('bad', SYNTHETIC_RULE.marker, SYNTHETIC_RULE.segments,
                       SYNTHETIC_RULE.field_names, SYNTHETIC_RULE.masked_fields,
                       SYNTHETIC_RULE.token_shape_patterns,
                       (('us', 10), ('s', 8), ('t', 10), ('f', 1)),
                       (('us', 'us'),))
        rule = make_footer_rule(
            'geo59-synthetic-footer-rule-v1', SYNTHETIC_RULE.marker,
            [x.hex() for x in SYNTHETIC_RULE.segments],
            list(SYNTHETIC_RULE.field_names), list(SYNTHETIC_RULE.masked_fields),
            [x.decode('ascii') for x in SYNTHETIC_RULE.token_shape_patterns],
            {'us': 10, 's': 8, 't': 10, 'f': 1}, [['us', 't']])
        self.assertEqual(rule_identity_sha256(rule), baseline)

    def test_footer_inside_unclosed_tag_or_attribute_refused(self):
        a = b'<html><body><p>One</p></body></html>\n' + footer()
        b = b'<html><body><div title="' + footer()
        result = compare(a, b)
        self.assertEqual(result['outcome'], REFUSED)
        self.assertIn('footer_inside_unclosed_tag_or_less_than_sign',
                      result['context_b']['reasons'])

    def test_unexpected_extra_token_occurrence_ambiguous(self):
        a = b'<html><body><p>One</p></body></html>\n' + footer()
        b = (b'<html><body><p>One http://example.invalid/visit.gif?us222</p></body></html>\n' + footer())
        result = compare(a, b)
        self.assertEqual(result['outcome'], AMBIGUOUS)
        self.assertTrue(any('token_shape_occurrence_count' in r
                            for r in result['context_b']['reasons']))

    def test_identity_mismatch_refused_before_comparison(self):
        a = b'<html><body>x</body></html>\n' + footer()
        b = b'<html><body>x</body></html>\n' + footer('2222222222', f='2')
        result = compare(a, b, sha_b='0' * 64)
        self.assertEqual(result['outcome'], REFUSED)
        self.assertIn('identity_sha256_mismatch_b', result['reasons'])
        self.assertIsNone(result['context_a'])

    def test_encoding_and_c1_ambiguity_do_not_silently_equalise(self):
        same_body = b'<html><body><p>caf\xe9 \x92</p></body></html>\n'
        result = compare(same_body + footer('1111111111'), same_body + footer('2222222222', f='2'))
        self.assertEqual(result['outcome'], SCOPED_TOKEN_ONLY_EQUAL)
        c1 = b'<html><body><p>caf\xe9 \x92</p></body></html>\n'
        c2 = b'<html><body><p>caf\xe9 \x93</p></body></html>\n'
        result = compare(c1 + footer(), c2 + footer('2222222222', f='2'))
        self.assertEqual(result['outcome'], MEANINGFUL_DIFFERENCE)

    def test_original_bytes_and_fields_are_not_modified_or_erased(self):
        a = b'<html><body><p>Keep original</p></body></html>\r\n' + footer('1111111111')
        b = b'<html><body><p>Keep original</p></body></html>\r\n' + footer('9999999999', f='8')
        before_a, before_b = bytes(a), bytes(b)
        result = compare(a, b)
        self.assertEqual(a, before_a)
        self.assertEqual(b, before_b)
        self.assertTrue(result['unmasked_originals_preserved'])
        self.assertEqual(result['context_a']['field_values']['us'], '1111111111')
        self.assertEqual(result['context_b']['field_values']['f'], '8')
        self.assertTrue(inspect_payload_context(a, SYNTHETIC_RULE)['normalized_bytes'] is not None)

    def test_no_footer_pages_differ_meaningfully_not_token_equivalent(self):
        a = b'<html><body><p>Alpha</p></body></html>\n'
        b = b'<html><body><p>Beta</p></body></html>\n'
        result = compare(a, b)
        self.assertEqual(result['outcome'], MEANINGFUL_DIFFERENCE)
        self.assertEqual(result['context_a']['context_status'], 'absent')

    def test_rule_validation_and_explicit_rule_requirement(self):
        with self.assertRaises(ValueError):
            FooterRule('bad', b'marker', (b'no marker',), ('token',), (), (b'x',))
        with self.assertRaises(TypeError):
            compare_payloads(b'a', b'b', rule=None,
                             expected_sha256_a='a', expected_sha256_b='b',
                             expected_archive_digest_a='a', expected_archive_digest_b='b')


if __name__ == '__main__':
    unittest.main()

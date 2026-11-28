import copy
import io
import json
import unittest
from typing import Any, Dict, List, Tuple
from unittest.mock import patch

from mcp_auth_metadata_check.checks import Finding, check_bundle
from mcp_auth_metadata_check.cli import main
from mcp_auth_metadata_check.parse import BundleError, parse_bundle, read_input
from mcp_auth_metadata_check.report import render


def clean() -> Dict[str, Any]:
    with open('samples/clean.json', encoding='utf-8') as source:
        return json.load(source)


def findings(bundle: Dict[str, Any], check_id: str) -> List[Finding]:
    return [item for item in check_bundle(bundle) if item.check_id == check_id]


def run_cli(args: List[str], text: str = '') -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(args, io.StringIO(text), out, err)
    return code, out.getvalue(), err.getvalue()


class CheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.b = copy.deepcopy(clean())
        self.pr = self.b['protected_resource']['document']
        self.entry = self.b['authorization_servers'][0]
        self.doc = self.entry['document']

    def assert_count(self, kind: str, count: int) -> None:
        self.assertEqual(len(findings(self.b, kind)), count)

    def test_resource_matches_no_finding(self) -> None:
        self.assert_count('resource-mismatch', 0)
    def test_resource_missing(self) -> None:
        del self.pr['resource']; self.assert_count('resource-mismatch', 1)
    def test_resource_different_host(self) -> None:
        self.pr['resource'] = 'https://attacker.example/mcp'; self.assert_count('resource-mismatch', 1)
    def test_resource_trailing_slash_difference(self) -> None:
        self.pr['resource'] += '/'; self.assert_count('resource-mismatch', 1)
    def test_resource_not_a_string(self) -> None:
        self.pr['resource'] = None; self.assert_count('resource-mismatch', 1)
    def test_resource_case_difference(self) -> None:
        self.pr['resource'] = 'https://MCP.example.com/mcp'; self.assert_count('resource-mismatch', 1)
    def test_issuer_matches_no_finding(self) -> None:
        self.assert_count('issuer-mismatch', 0)
    def test_issuer_missing(self) -> None:
        del self.doc['issuer']; self.assert_count('issuer-mismatch', 1)
    def test_issuer_different_host(self) -> None:
        self.doc['issuer'] = 'https://attacker.example'; self.assert_count('issuer-mismatch', 1)
    def test_issuer_trailing_slash_only(self) -> None:
        self.doc['issuer'] += '/'; self.assert_count('issuer-mismatch', 1)
    def test_issuer_not_a_string(self) -> None:
        self.doc['issuer'] = 3; self.assert_count('issuer-mismatch', 1)
    def test_issuer_not_listed(self) -> None:
        self.entry['issuer_used'] = self.doc['issuer'] = 'https://other-auth.example.com'; self.assert_count('issuer-mismatch', 1)
    def test_issuer_listed_list_missing(self) -> None:
        del self.pr['authorization_servers']; self.assert_count('issuer-mismatch', 1)
    def test_issuer_listed_not_a_list(self) -> None:
        self.pr['authorization_servers'] = 'https://auth.example.com'; self.assert_count('issuer-mismatch', 1)
    def test_issuer_both_rules_fire_a_before_b(self) -> None:
        self.entry['issuer_used'] = 'https://other-auth.example.com'
        result = findings(self.b, 'issuer-mismatch')
        self.assertEqual(len(result), 2); self.assertIn('document.issuer', result[0].detail); self.assertIn('issuer_used is not listed', result[1].detail)
    def test_issuer_two_entries_reported_by_index(self) -> None:
        self.doc['issuer'] = 'https://attacker.example'; self.b['authorization_servers'].append(copy.deepcopy(self.entry))
        result = findings(self.b, 'issuer-mismatch'); self.assertEqual(len(result), 2)
        self.assertIn('[0]', result[0].detail); self.assertIn('[1]', result[1].detail)
    def test_pkce_s256_no_finding(self) -> None:
        self.assert_count('pkce-missing', 0)
    def test_pkce_s256_among_others_no_finding(self) -> None:
        self.doc['code_challenge_methods_supported'] = ['plain', 'S256']; self.assert_count('pkce-missing', 0)
    def test_pkce_missing_key(self) -> None:
        del self.doc['code_challenge_methods_supported']; self.assert_count('pkce-missing', 1)
    def test_pkce_plain_only(self) -> None:
        self.doc['code_challenge_methods_supported'] = ['plain']; self.assert_count('pkce-missing', 1)
    def test_pkce_empty_list(self) -> None:
        self.doc['code_challenge_methods_supported'] = []; self.assert_count('pkce-missing', 1)
    def test_pkce_not_a_list(self) -> None:
        self.doc['code_challenge_methods_supported'] = 'S256'; self.assert_count('pkce-missing', 1)
    def test_pkce_lowercase_s256_not_accepted(self) -> None:
        self.doc['code_challenge_methods_supported'] = ['s256']; self.assert_count('pkce-missing', 1)
    def test_endpoints_all_https_no_finding(self) -> None:
        self.assert_count('insecure-endpoint', 0)
    def test_insecure_mcp_server_url(self) -> None:
        self.b['mcp_server_url'] = 'http://mcp.example.com/mcp'; self.assert_count('insecure-endpoint', 1)
    def test_insecure_authorization_endpoint(self) -> None:
        self.doc['authorization_endpoint'] = 'http://auth.example.com'; self.assert_count('insecure-endpoint', 1)
    def test_insecure_token_endpoint(self) -> None:
        self.doc['token_endpoint'] = 'http://auth.example.com'; self.assert_count('insecure-endpoint', 1)
    def test_insecure_registration_endpoint(self) -> None:
        self.doc['registration_endpoint'] = 'http://auth.example.com'; self.assert_count('insecure-endpoint', 1)
    def test_insecure_jwks_uri(self) -> None:
        self.doc['jwks_uri'] = 'http://auth.example.com'; self.assert_count('insecure-endpoint', 1)
    def test_insecure_issuer_field(self) -> None:
        self.doc['issuer'] = 'http://auth.example.com'; self.assert_count('insecure-endpoint', 1)
    def test_insecure_absent_optional_fields_not_reported(self) -> None:
        for key in ('issuer', 'authorization_endpoint', 'token_endpoint', 'registration_endpoint', 'jwks_uri'):
            del self.doc[key]
        self.assert_count('insecure-endpoint', 0)
    def test_insecure_loopback_localhost_noted(self) -> None:
        self.doc['token_endpoint'] = 'http://localhost/token'; self.assertTrue(findings(self.b, 'insecure-endpoint')[0].detail.endswith(' (loopback)'))
    def test_insecure_loopback_127_noted(self) -> None:
        self.doc['token_endpoint'] = 'http://127.0.0.1/token'; self.assertTrue(findings(self.b, 'insecure-endpoint')[0].detail.endswith(' (loopback)'))
    def test_insecure_non_loopback_http_has_no_note(self) -> None:
        self.doc['token_endpoint'] = 'http://auth.example.com'; self.assertNotIn('loopback', findings(self.b, 'insecure-endpoint')[0].detail)
    def test_insecure_null_value_reported(self) -> None:
        self.doc['token_endpoint'] = None; self.assert_count('insecure-endpoint', 1)
    def test_insecure_number_value_reported(self) -> None:
        self.doc['token_endpoint'] = 42; self.assert_count('insecure-endpoint', 1)
    def test_insecure_https_without_host_reported(self) -> None:
        self.doc['token_endpoint'] = 'https:///token'; self.assert_count('insecure-endpoint', 1)
    def test_insecure_field_order(self) -> None:
        self.b['mcp_server_url'] = 'http://mcp.example.com'
        keys = ('issuer', 'authorization_endpoint', 'token_endpoint', 'registration_endpoint', 'jwks_uri')
        for key in keys: self.doc[key] = None
        result = findings(self.b, 'insecure-endpoint')
        self.assertEqual([x.detail.split(' is ')[0] for x in result], ['mcp_server_url'] + ['authorization_servers[0].document.' + k for k in keys])
    def test_findings_grouped_by_check_id_in_order(self) -> None:
        self.pr['resource'] = None; self.doc['issuer'] = None; del self.doc['code_challenge_methods_supported']
        self.assertEqual([x.check_id for x in check_bundle(self.b)], ['resource-mismatch', 'issuer-mismatch', 'pkce-missing', 'insecure-endpoint'])
    def test_empty_authorization_servers_is_valid(self) -> None:
        self.b['authorization_servers'] = []; self.assertEqual(check_bundle(parse_bundle(json.dumps(self.b))), [])
    def test_unknown_keys_ignored(self) -> None:
        self.b['unknown'] = {'x': 1}; self.assertEqual(check_bundle(parse_bundle(json.dumps(self.b))), [])
    def test_fetched_from_not_used(self) -> None:
        self.b['protected_resource']['fetched_from'] = None; self.entry['fetched_from'] = 'http://attacker.example'; self.assertEqual(check_bundle(self.b), [])


class ParseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.b = copy.deepcopy(clean())
    def invalid(self, value: Any) -> None:
        with self.assertRaises(BundleError): parse_bundle(json.dumps(value))
    def test_parse_clean_ok(self) -> None:
        self.assertEqual(parse_bundle(json.dumps(self.b)), self.b)
    def test_parse_invalid_json(self) -> None:
        with self.assertRaises(BundleError): parse_bundle('{')
    def test_parse_nan_rejected(self) -> None:
        with self.assertRaises(BundleError): parse_bundle('{"x": NaN}')
    def test_parse_infinity_rejected(self) -> None:
        with self.assertRaises(BundleError): parse_bundle('{"x": Infinity}')
    def test_parse_top_level_not_object(self) -> None:
        self.invalid([])
    def test_parse_missing_mcp_server_url(self) -> None:
        del self.b['mcp_server_url']; self.invalid(self.b)
    def test_parse_mcp_server_url_not_string(self) -> None:
        self.b['mcp_server_url'] = 5; self.invalid(self.b)
    def test_parse_missing_protected_resource(self) -> None:
        del self.b['protected_resource']; self.invalid(self.b)
    def test_parse_protected_resource_not_object(self) -> None:
        self.b['protected_resource'] = []; self.invalid(self.b)
    def test_parse_missing_resource_document(self) -> None:
        del self.b['protected_resource']['document']; self.invalid(self.b)
    def test_parse_missing_authorization_servers(self) -> None:
        del self.b['authorization_servers']; self.invalid(self.b)
    def test_parse_authorization_servers_not_list(self) -> None:
        self.b['authorization_servers'] = {}; self.invalid(self.b)
    def test_parse_entry_not_object(self) -> None:
        self.b['authorization_servers'] = [None]; self.invalid(self.b)
    def test_parse_entry_missing_issuer_used(self) -> None:
        del self.b['authorization_servers'][0]['issuer_used']; self.invalid(self.b)
    def test_parse_entry_missing_document(self) -> None:
        del self.b['authorization_servers'][0]['document']; self.invalid(self.b)
    def test_parse_duplicate_key_last_wins(self) -> None:
        text = json.dumps(self.b); text = text.replace('{', '{"mcp_server_url": "first", ', 1)
        self.assertEqual(parse_bundle(text)['mcp_server_url'], self.b['mcp_server_url'])
    def test_parse_deep_nesting_is_bundle_error(self) -> None:
        with self.assertRaises(BundleError): parse_bundle('[' * 2000 + ']' * 2000)
    def test_read_input_stdin(self) -> None:
        self.assertEqual(read_input('-', io.StringIO('hello')), 'hello')
    def test_read_input_bom_removed(self) -> None:
        self.assertEqual(read_input('x', io.StringIO(), lambda _: b'\xef\xbb\xbfhello'), 'hello')
    def test_read_input_not_utf8(self) -> None:
        with self.assertRaises(BundleError): read_input('x', io.StringIO(), lambda _: b'\xff')
    def test_read_input_too_large(self) -> None:
        with self.assertRaises(BundleError): read_input('x', io.StringIO(), lambda _: b'x' * 1048577)
        with self.assertRaises(BundleError): read_input('-', io.StringIO('é' * 524289))
    def test_read_input_exactly_1048576_bytes_ok(self) -> None:
        self.assertEqual(len(read_input('x', io.StringIO(), lambda _: b'x' * 1048576)), 1048576)
    def test_read_input_oserror(self) -> None:
        def fail(path: str) -> bytes:
            raise OSError('failure')
        with self.assertRaises(OSError): read_input('x', io.StringIO(), fail)


class ReportTests(unittest.TestCase):
    def test_render_no_findings(self) -> None:
        self.assertEqual(render([]), ('no findings\n', 0))
    def test_render_findings_exit_1(self) -> None:
        self.assertEqual(render([Finding('a', 'b')]), ('a: b\n', 1))
    def test_render_keeps_input_order(self) -> None:
        self.assertEqual(render([Finding('z', '1'), Finding('a', '2')]), ('z: 1\na: 2\n', 1))


class CliTests(unittest.TestCase):
    def sample(self, name: str, expected: str) -> None:
        self.assertEqual(run_cli(['samples/' + name + '.json']), (1, expected + '\n', ''))
    def test_cli_clean_exit_0(self) -> None:
        self.assertEqual(run_cli(['samples/clean.json']), (0, 'no findings\n', ''))
    def test_cli_resource_mismatch_exit_1(self) -> None:
        self.sample('resource-mismatch', 'resource-mismatch: protected_resource.document.resource is missing or is not identical to mcp_server_url (RFC 9728 section 3.3)')
    def test_cli_issuer_mismatch_exit_1(self) -> None:
        self.sample('issuer-mismatch', 'issuer-mismatch: authorization_servers[0].document.issuer is missing or is not identical to issuer_used (RFC 8414 section 3.3)')
    def test_cli_issuer_trailing_slash_exit_1(self) -> None:
        self.sample('issuer-trailing-slash', 'issuer-mismatch: authorization_servers[0].document.issuer is missing or is not identical to issuer_used (RFC 8414 section 3.3)')
    def test_cli_issuer_not_listed_exit_1(self) -> None:
        self.sample('issuer-not-listed', 'issuer-mismatch: authorization_servers[0].issuer_used is not listed in protected_resource.document.authorization_servers (RFC 9728)')
    def test_cli_pkce_missing_exit_1(self) -> None:
        self.sample('pkce-missing', 'pkce-missing: authorization_servers[0].document.code_challenge_methods_supported is missing or does not contain S256')
    def test_cli_insecure_endpoint_exit_1(self) -> None:
        self.sample('insecure-endpoint', 'insecure-endpoint: authorization_servers[0].document.token_endpoint is not an https URL')
    def test_cli_malformed_exit_2(self) -> None:
        self.assertEqual(run_cli(['samples/malformed.json'])[0], 2)
    def test_cli_stdin_dash_clean_exit_0(self) -> None:
        self.assertEqual(run_cli(['-'], json.dumps(clean())), (0, 'no findings\n', ''))
    def test_cli_stdin_dash_finding_exit_1(self) -> None:
        b = clean(); b['protected_resource']['document']['resource'] = 'https://attacker.example'
        self.assertEqual(run_cli(['-'], json.dumps(b))[0], 1)
    def test_cli_no_args(self) -> None:
        self.assertEqual(run_cli([])[0], 2)
    def test_cli_two_args(self) -> None:
        self.assertEqual(run_cli(['a', 'b'])[0], 2)
    def test_cli_dash_option_rejected(self) -> None:
        self.assertEqual(run_cli(['--help'])[0], 2)
    def test_cli_missing_file_exit_2(self) -> None:
        self.assertEqual(run_cli(['samples/does-not-exist.json'])[0], 2)
    def test_cli_directory_is_exit_2(self) -> None:
        self.assertEqual(run_cli(['samples'])[0], 2)
    def test_cli_empty_stdout_on_error(self) -> None:
        code, out, err = run_cli(['-'], '{'); self.assertEqual((code, out), (2, '')); self.assertTrue(err.startswith('error: ')); self.assertEqual(len(err.splitlines()), 1)
    def test_cli_error_does_not_echo_input(self) -> None:
        code, out, err = run_cli(['-'], '{ secret-marker'); self.assertEqual(code, 2); self.assertNotIn('secret-marker', out + err)
    def test_cli_oserror_exit_2(self) -> None:
        with patch('mcp_auth_metadata_check.cli.read_input', side_effect=OSError('failure')):
            code, out, err = run_cli(['file']); self.assertEqual(code, 2); self.assertEqual(out, ''); self.assertTrue(err.startswith('error: '))

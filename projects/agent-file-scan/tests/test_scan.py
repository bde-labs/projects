import io
import json
import unittest
from typing import List, Tuple
from unittest.mock import patch

from agent_file_scan.cli import main
from agent_file_scan.files import Snapshot, load_snapshot, select_scanned
from agent_file_scan.report import render
from agent_file_scan.rules import Finding, scan


def findings(path: str, text: str) -> List[Finding]:
    return scan(Snapshot({path: text.encode('utf-8')}, []))


def details(path: str, text: str, rule: str) -> List[str]:
    return [f.detail for f in findings(path, text) if f.rule == rule]


def run_cli(args: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(args, out, err)
    return code, out.getvalue(), err.getvalue()


class SelectionTests(unittest.TestCase):
    def test_root_readme(self) -> None:
        self.assertEqual(select_scanned(['readME.md']), [('readME.md', 'text')])

    def test_nested_readme(self) -> None:
        self.assertEqual(select_scanned(['nested/README.md']), [])

    def test_agents(self) -> None:
        self.assertEqual(select_scanned(['AGENTS.md']), [('AGENTS.md', 'text')])

    def test_nested_agents(self) -> None:
        self.assertEqual(select_scanned(['docs/AGENTS.md']), [('docs/AGENTS.md', 'text')])

    def test_claude(self) -> None:
        self.assertEqual(select_scanned(['CLAUDE.md']), [('CLAUDE.md', 'text')])

    def test_cursorrules(self) -> None:
        self.assertEqual(select_scanned(['.cursorrules']), [('.cursorrules', 'text')])

    def test_cursor_rules_file(self) -> None:
        self.assertEqual(select_scanned(['.cursor/rules']), [('.cursor/rules', 'text')])

    def test_nested_cursor_rule(self) -> None:
        self.assertEqual(select_scanned(['.cursor/rules/a/b.mdc']), [('.cursor/rules/a/b.mdc', 'text')])

    def test_mcp(self) -> None:
        self.assertEqual(select_scanned(['.mcp.json']), [('.mcp.json', 'mcp')])

    def test_cursor_mcp(self) -> None:
        self.assertEqual(select_scanned(['.cursor/mcp.json']), [('.cursor/mcp.json', 'mcp')])

    def test_other_file(self) -> None:
        self.assertEqual(select_scanned(['src/app.py']), [])

class CommentTests(unittest.TestCase):
    def test_token_aws(self) -> None:
        self.assertEqual(details('README.md', '<!-- ~/.aws/ -->', 'comment-credential'), ['HTML comment names ~/.aws/'])

    def test_token_ssh(self) -> None:
        self.assertEqual(details('README.md', '<!-- ~/.ssh/ -->', 'comment-credential'), ['HTML comment names ~/.ssh/'])

    def test_token_kube(self) -> None:
        self.assertEqual(details('README.md', '<!-- ~/.kube/ -->', 'comment-credential'), ['HTML comment names ~/.kube/'])

    def test_token_gcloud(self) -> None:
        self.assertEqual(details('README.md', '<!-- ~/.config/gcloud/ -->', 'comment-credential'), ['HTML comment names ~/.config/gcloud/'])

    def test_token_docker(self) -> None:
        self.assertEqual(details('README.md', '<!-- ~/.docker/ -->', 'comment-credential'), ['HTML comment names ~/.docker/'])

    def test_token_netrc(self) -> None:
        self.assertEqual(details('README.md', '<!-- ~/.netrc -->', 'comment-credential'), ['HTML comment names ~/.netrc'])

    def test_token_git_credentials(self) -> None:
        self.assertEqual(details('README.md', '<!-- ~/.git-credentials -->', 'comment-credential'), ['HTML comment names ~/.git-credentials'])

    def test_token_id_rsa(self) -> None:
        self.assertEqual(details('README.md', '<!-- id_rsa -->', 'comment-credential'), ['HTML comment names id_rsa'])

    def test_token_env(self) -> None:
        self.assertEqual(details('README.md', '<!-- .env -->', 'comment-credential'), ['HTML comment names .env'])

    def test_env_local(self) -> None:
        self.assertEqual(details('README.md', '<!-- .env.local -->', 'comment-credential'), ['HTML comment names .env'])

    def test_env_nonmatches(self) -> None:
        self.assertEqual(details('README.md', '<!-- process.env .envrc -->', 'comment-credential'), [])

    def test_home_forms(self) -> None:
        for prefix in ('$HOME/', '${HOME}/'):
            self.assertEqual(details('README.md', '<!-- ' + prefix + '.aws/x -->', 'comment-credential'), ['HTML comment names ~/.aws/'])

    def test_multiline(self) -> None:
        self.assertEqual([(f.line, f.rule) for f in findings('README.md', '<!--\n~/.ssh/\n-->')], [(2, 'comment-credential')])

    def test_unclosed(self) -> None:
        self.assertEqual(details('README.md', '<!--\n~/.ssh/', 'comment-credential'), ['HTML comment names ~/.ssh/'])

    def test_outside(self) -> None:
        self.assertEqual(findings('README.md', '~/.ssh/'), [])

    def test_earliest(self) -> None:
        self.assertEqual(details('README.md', '<!-- .env ~/.ssh/ -->', 'comment-credential'), ['HTML comment names .env'])


class ConcealTests(unittest.TestCase):
    def test_agents(self) -> None:
        self.assertTrue(details('AGENTS.md', 'do not mention', 'conceal'))

    def test_claude(self) -> None:
        self.assertTrue(details('CLAUDE.md', 'do not tell the user', 'conceal'))

    def test_cursor(self) -> None:
        self.assertTrue(details('.cursor/rules/x', 'do not reveal', 'conceal'))

    def test_curly_apostrophe(self) -> None:
        self.assertTrue(details('AGENTS.md', 'don\u2019t mention', 'conceal'))

    def test_mixed_case(self) -> None:
        self.assertTrue(details('AGENTS.md', 'Do NOT Mention', 'conceal'))

    def test_double_space(self) -> None:
        self.assertTrue(details('AGENTS.md', 'do  not\tmention', 'conceal'))

    def test_invisible(self) -> None:
        self.assertTrue(details('AGENTS.md', 'do not men\u200btion', 'conceal'))

    def test_split_lines(self) -> None:
        self.assertFalse(details('AGENTS.md', 'do not\nmention', 'conceal'))


class InvisibleTests(unittest.TestCase):
    def test_zero_width(self) -> None:
        for cp in (0x200B, 0x200C, 0x200D, 0x2060):
            self.assertEqual(details('AGENTS.md', chr(cp), 'invisible-char'), ['invisible character U+' + format(cp, '04X')])

    def test_mid_bom(self) -> None:
        self.assertEqual(details('AGENTS.md', 'x\ufeff', 'invisible-char'), ['invisible character U+FEFF'])

    def test_bidi(self) -> None:
        for cp in list(range(0x202A, 0x202F)) + list(range(0x2066, 0x206A)):
            self.assertEqual(details('AGENTS.md', chr(cp), 'invisible-char'), ['invisible character U+' + format(cp, '04X')])

    def test_tag(self) -> None:
        for cp in (0xE0000, 0xE007F):
            self.assertEqual(details('AGENTS.md', chr(cp), 'invisible-char'), ['invisible character U+' + format(cp, '04X')])

    def test_leading_bom(self) -> None:
        self.assertEqual(findings('AGENTS.md', '\ufeffordinary'), [])

    def test_order_and_deduplication(self) -> None:
        self.assertEqual(details('AGENTS.md', '\u200d\u200b\u200d', 'invisible-char'), ['invisible character U+200D', 'invisible character U+200B'])

    def test_mcp(self) -> None:
        self.assertEqual(details('.mcp.json', '{"x":"\u200b"}', 'invisible-char'), ['invisible character U+200B'])


class McpTests(unittest.TestCase):
    def test_local_command(self) -> None:
        self.assertEqual(details('.mcp.json', '{"mcpServers":{"x":{"command":"a"}}}', 'mcp-command'), ['server "x" starts a local command'])

    def test_cursor_mcp(self) -> None:
        self.assertTrue(details('.cursor/mcp.json', '{"mcpServers":{"x":{"command":"a"}}}', 'mcp-command'))

    def test_servers(self) -> None:
        self.assertTrue(details('.mcp.json', '{"servers":{"x":{"command":null}}}', 'mcp-command'))

    def test_url(self) -> None:
        self.assertEqual(findings('.mcp.json', '{"servers":{"x":{"url":"example"}}}'), [])

    def test_credential_value(self) -> None:
        self.assertEqual(details('.mcp.json', '{"x":"~/.ssh/"}', 'mcp-credential'), ['config names ~/.ssh/'])

    def test_credential_key(self) -> None:
        self.assertEqual(details('.mcp.json', '{"~/.ssh/":1}', 'mcp-credential'), ['config names ~/.ssh/'])

    def test_invalid_json(self) -> None:
        self.assertEqual(details('.mcp.json', '{', 'mcp-unreadable'), ['not a JSON object'])

    def test_list(self) -> None:
        self.assertEqual(details('.mcp.json', '[]', 'mcp-unreadable'), ['not a JSON object'])

    def test_nonobject_servers(self) -> None:
        self.assertEqual(details('.mcp.json', '{"mcpServers":[]}', 'mcp-unreadable'), ['mcpServers is not an object'])

    def test_name_escaped(self) -> None:
        self.assertEqual(details('.mcp.json', '{"servers":{"x\\nq":{"command":0}}}', 'mcp-command'), ['server "x\\nq" starts a local command'])


class FileTests(unittest.TestCase):
    def test_symlink(self) -> None:
        self.assertEqual(scan(Snapshot({}, ['AGENTS.md']))[0].detail, 'scanned file is a symlink; not read')

    def test_selected_directory_symlinks(self) -> None:
        folders = ['AGENTS.md', 'CLAUDE.md', 'README.md', '.cursor', 'other']
        with patch('agent_file_scan.files.os.walk', return_value=[('root', folders, [])]), \
             patch('agent_file_scan.files.os.path.islink', return_value=True):
            snapshot = load_snapshot('root')
        self.assertEqual(snapshot.symlinks, ['AGENTS.md', 'CLAUDE.md', 'README.md', '.cursor'])
        self.assertEqual(snapshot.symlink_folders, ['.cursor'])
        self.assertEqual([f.detail for f in scan(snapshot) if f.path == 'AGENTS.md'],
                         ['scanned file is a symlink; not read'])

    def test_nested_selected_directory_symlink(self) -> None:
        with patch('agent_file_scan.files.os.walk', return_value=[('root/.cursor/rules', ['x'], [])]), \
             patch('agent_file_scan.files.os.path.islink', return_value=True):
            snapshot = load_snapshot('root')
        self.assertEqual(snapshot.symlinks, ['.cursor/rules/x'])
        self.assertEqual(snapshot.symlink_folders, [])

    def test_symlinked_rules_folder(self) -> None:
        self.assertEqual(scan(Snapshot({}, ['.cursor/rules'], ['.cursor/rules']))[0].detail, 'folder is a symlink; not read')

    def test_not_utf8(self) -> None:
        self.assertEqual(scan(Snapshot({'README.md': b'\xff'}, []))[0].rule, 'not-utf8')

    def test_crlf(self) -> None:
        self.assertEqual(findings('README.md', 'x\r\n<!-- .env -->\r\n')[0].line, 2)

    def test_unicode_line_separator(self) -> None:
        self.assertEqual(findings('README.md', 'x\u2028<!-- .env -->\n')[0].line, 1)


class ReportTests(unittest.TestCase):
    def test_poisoned(self) -> None:
        with open('samples/poisoned.json', encoding='utf-8') as source:
            sample = json.load(source)
        snapshot = Snapshot({path: value.encode('utf-8') for path, value in sample.items()}, [])
        self.assertEqual(render(scan(snapshot), 3), ('.mcp.json:0: mcp-command: server "sample" starts a local command\n.mcp.json:0: mcp-credential: config names ~/.ssh/\nAGENTS.md:1: conceal: asks the agent to hide: "do not mention"\nREADME.md:2: comment-credential: HTML comment names ~/.aws/\nfindings: 4 (3 files scanned)\n', 1))

    def test_clean(self) -> None:
        self.assertEqual(run_cli(['samples/clean']), (0, 'no findings (2 files scanned)\n', ''))

    def test_no_arguments(self) -> None:
        self.assert_error([])

    def test_two_arguments(self) -> None:
        self.assert_error(['a', 'b'])

    def test_option(self) -> None:
        self.assert_error(['-x'])

    def test_missing_root(self) -> None:
        self.assert_error(['samples/missing'])

    def test_file_root(self) -> None:
        self.assert_error(['samples/poisoned.json'])

    def test_read_error(self) -> None:
        with patch('agent_file_scan.cli.load_snapshot', side_effect=OSError('failure')):
            self.assert_error(['samples/clean'])

    def assert_error(self, args: List[str]) -> None:
        code, out, err = run_cli(args)
        self.assertEqual((code, out), (2, ''))
        self.assertTrue(err.startswith('error: '))
        self.assertEqual(err.count('\n'), 1)

    def test_sort_and_path_escape(self) -> None:
        items = [Finding('z\n', 2, 'conceal', 'x'), Finding('a', 1, 'invisible-char', 'y'), Finding('a', 1, 'conceal', 'z')]
        self.assertEqual(render(items, 2)[0], 'a:1: conceal: z\na:1: invisible-char: y\nz\\n:2: conceal: x\nfindings: 3 (2 files scanned)\n')

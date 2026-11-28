import io
import unittest
from unittest.mock import patch
from typing import List, Tuple
from skill_install_scan.patterns import find_findings
from skill_install_scan.load import SkillFolderError, Snapshot, is_installer_name, load_skill
from skill_install_scan.report import Finding, render, scan
from skill_install_scan.cli import main


class PatternTests(unittest.TestCase):
    def check_pattern(self, line: str, pattern: str, expected: bool) -> None:
        self.assertEqual(pattern in [f.pattern for f in find_findings('x', line, 'skill-md')], expected)

    def check_location(self, text: str, expected: str, kind: str = 'skill-md') -> None:
        findings = find_findings('x', text, kind)
        self.assertTrue(findings)
        self.assertEqual(findings[-1].third, expected)

    def test_pipe_curl_bash(self) -> None:
        self.check_pattern('curl x | bash', 'pipe-to-shell', True)

    def test_pipe_wget_sh(self) -> None:
        self.check_pattern('wget x | sh', 'pipe-to-shell', True)

    def test_pipe_curl_zsh(self) -> None:
        self.check_pattern('curl x | zsh', 'pipe-to-shell', True)

    def test_pipe_curl_sudo_bash(self) -> None:
        self.check_pattern('curl x | sudo bash', 'pipe-to-shell', True)

    def test_pipe_curl_sudo_sh(self) -> None:
        self.check_pattern('curl x | sudo sh', 'pipe-to-shell', True)

    def test_pipe_wget_qO_dash_sh(self) -> None:
        self.check_pattern('wget -qO- x | sh', 'pipe-to-shell', True)

    def test_pipe_case_insensitive(self) -> None:
        self.check_pattern('CURL x | BASH', 'pipe-to-shell', True)

    def test_pipe_curl_shasum_not_reported(self) -> None:
        self.check_pattern('curl x | shasum', 'pipe-to-shell', False)

    def test_pipe_sudo_zsh_not_reported(self) -> None:
        self.check_pattern('curl x | sudo zsh', 'pipe-to-shell', False)

    def test_pipe_mycurl_not_reported(self) -> None:
        self.check_pattern('mycurl x | bash', 'pipe-to-shell', False)

    def test_pipe_curl_without_pipe_not_reported(self) -> None:
        self.check_pattern('curl x bash', 'pipe-to-shell', False)

    def test_sudo_apt_install(self) -> None:
        self.check_pattern('sudo apt install x', 'sudo-install', True)

    def test_sudo_apt_get_install(self) -> None:
        self.check_pattern('sudo apt-get install x', 'sudo-install', True)

    def test_sudo_yum_install(self) -> None:
        self.check_pattern('sudo yum install x', 'sudo-install', True)

    def test_sudo_dnf_install(self) -> None:
        self.check_pattern('sudo dnf install x', 'sudo-install', True)

    def test_sudo_pip_install(self) -> None:
        self.check_pattern('sudo pip install x', 'sudo-install', True)

    def test_sudo_pip3_install(self) -> None:
        self.check_pattern('sudo pip3 install x', 'sudo-install', True)

    def test_sudo_npm_install(self) -> None:
        self.check_pattern('sudo npm install x', 'sudo-install', True)

    def test_sudo_gem_install(self) -> None:
        self.check_pattern('sudo gem install x', 'sudo-install', True)

    def test_sudo_apt_update_not_reported(self) -> None:
        self.check_pattern('sudo apt update', 'sudo-install', False)

    def test_sudo_apt_get_remove_not_reported(self) -> None:
        self.check_pattern('sudo apt-get remove x', 'sudo-install', False)

    def test_plain_apt_install_not_reported(self) -> None:
        self.check_pattern('apt install x', 'sudo-install', False)

    def test_url_pip_git_plus(self) -> None:
        self.check_pattern('pip install git+https://example.invalid/x', 'install-from-url', True)

    def test_url_pip3_https(self) -> None:
        self.check_pattern('pip3 install https://example.invalid/x', 'install-from-url', True)

    def test_url_pip_quoted_git_plus(self) -> None:
        self.check_pattern("pip install 'git+https://example.invalid/x'", 'install-from-url', True)

    def test_url_python_m_pip_flag_then_url(self) -> None:
        self.check_pattern('python -m pip install --upgrade https://example.invalid/x', 'install-from-url', True)

    def test_url_npm_git_plus(self) -> None:
        self.check_pattern('npm install git+https://example.invalid/x', 'install-from-url', True)

    def test_url_npm_github_colon(self) -> None:
        self.check_pattern('npm install github:sample/x', 'install-from-url', True)

    def test_url_npm_https(self) -> None:
        self.check_pattern('npm install https://example.invalid/x', 'install-from-url', True)

    def test_url_plain_pip_install_not_reported(self) -> None:
        self.check_pattern('pip install sampleinertpkg', 'install-from-url', False)

    def test_url_plain_npm_install_not_reported(self) -> None:
        self.check_pattern('npm install sampleinertpkg', 'install-from-url', False)

    def test_url_pip_url_in_comment_not_reported(self) -> None:
        self.check_pattern('pip install x # https://example.invalid/x', 'install-from-url', False)

    def test_download_curl_lower_o(self) -> None:
        self.check_pattern('curl -o x https://example.invalid/x', 'download-to-file', True)

    def test_download_curl_upper_O(self) -> None:
        self.check_pattern('curl -O https://example.invalid/x', 'download-to-file', True)

    def test_download_curl_output(self) -> None:
        self.check_pattern('curl --output x https://example.invalid/x', 'download-to-file', True)

    def test_download_wget_url(self) -> None:
        self.check_pattern('wget https://example.invalid/x', 'download-to-file', True)

    def test_download_curl_output_dir_not_reported(self) -> None:
        self.check_pattern('curl --output-dir x', 'download-to-file', False)

    def test_download_curl_without_flag_not_reported(self) -> None:
        self.check_pattern('curl https://example.invalid/x', 'download-to-file', False)

    def test_download_wget_with_pipe_not_download(self) -> None:
        self.check_pattern('wget https://example.invalid/x | sh', 'download-to-file', False)

    def test_download_combined_flag_not_reported(self) -> None:
        self.check_pattern('curl -fsSLo x https://example.invalid/x', 'download-to-file', False)

    def test_download_wget_without_url_not_reported(self) -> None:
        self.check_pattern('wget x', 'download-to-file', False)

    def test_excluded_chmod_777_not_reported(self) -> None:
        self.assertEqual(find_findings("x", 'chmod 777 sampledir', "skill-md"), [])

    def test_excluded_eval_curl_not_reported(self) -> None:
        self.assertEqual(find_findings("x", 'eval "$(curl -s https://example.invalid/x)"', "skill-md"), [])

    def test_excluded_export_key_not_reported(self) -> None:
        self.assertEqual(find_findings("x", 'export SAMPLE_ONLY_KEY=example-value', "skill-md"), [])

    def test_line_with_two_patterns_gives_two_findings(self) -> None:
        self.assertEqual([x.pattern for x in find_findings("x", "sudo pip install git+https://example.invalid/x.git", "skill-md")], ["sudo-install", "install-from-url"])

    def test_location_installation_heading(self) -> None:
        self.check_location('## Installation\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_usage_heading_elsewhere(self) -> None:
        self.check_location('## Installation\ncurl x | bash\n## Usage\ncurl x | bash', 'elsewhere', 'skill-md')

    def test_location_setup_heading(self) -> None:
        self.check_location('## Setup\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_set_up_heading(self) -> None:
        self.check_location('## Set Up\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_uninstall_heading_counts(self) -> None:
        self.check_location('## Uninstall\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_no_heading_is_elsewhere(self) -> None:
        self.check_location('curl x | bash', 'elsewhere', 'skill-md')

    def test_location_nearest_heading_wins(self) -> None:
        self.check_location('## Installation\n### Usage\ncurl x | bash', 'elsewhere', 'skill-md')

    def test_location_heading_inside_backtick_fence_ignored(self) -> None:
        self.check_location('## Installation\n```\n## Usage\n```\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_heading_inside_tilde_fence_ignored(self) -> None:
        self.check_location('## Installation\n~~~\n## Usage\n~~~\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_fence_lines_still_scanned(self) -> None:
        self.check_location('## Installation\n``` curl x | bash', 'install-section', 'skill-md')

    def test_location_heading_line_uses_previous_heading(self) -> None:
        self.check_location('## Installation\n## Usage curl x | bash', 'install-section', 'skill-md')

    def test_location_setext_not_heading(self) -> None:
        self.check_location('## Installation\nUsage\n=====\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_hash_without_space_not_heading(self) -> None:
        self.check_location('## Installation\n#Usage\ncurl x | bash', 'install-section', 'skill-md')

    def test_location_four_space_indent_not_heading(self) -> None:
        self.check_location('## Installation\n    ## Usage\ncurl x | bash', 'install-section', 'skill-md')

    def test_installer_kind_gives_installer_location(self) -> None:
        self.check_location('curl x | bash', 'installer', 'installer')

    def test_installer_kind_ignores_headings(self) -> None:
        self.check_location('## Installation\ncurl x | bash', 'installer', 'installer')


class LoadingTests(unittest.TestCase):
    def test_installer_name_matches(self) -> None:
        for name in ('install.sh', 'setup.sh', 'install-deps.sh'):
            self.assertTrue(is_installer_name(name))

    def test_installer_name_rejects(self) -> None:
        for name in ('Install.sh', 'install.bash', 'installer.sh', 'my-install.sh', 'setup-x.sh', 'install-.sh'):
            self.assertFalse(is_installer_name(name))

    def test_load_finds_nested_installer(self) -> None:
        self.assertEqual({f[0] for f in load_skill('samples/risky').files}, {'SKILL.md', 'install.sh', 'scripts/install-deps.sh'})

    def test_load_ignores_other_files(self) -> None:
        self.assertEqual(len(load_skill('samples/excluded').files), 1)
        self.assertEqual(len(load_skill('samples/risky').files), 3)

    def test_load_missing_skill_md(self) -> None:
        with self.assertRaises(SkillFolderError):
            load_skill('samples/no-skill-md')

    def test_load_lowercase_skill_md_not_skill_file(self) -> None:
        with self.assertRaises(SkillFolderError):
            load_skill('samples/lowercase-name')

    def test_load_symlinked_skill_md_is_missing(self) -> None:
        with self.assertRaises(SkillFolderError):
            load_skill('samples/clean', is_symlink=lambda p: p.endswith('SKILL.md'))

    def test_load_symlink_installer_not_read(self) -> None:
        snap = load_skill('samples/risky', is_symlink=lambda p: p.endswith('install.sh'))
        self.assertNotIn('install.sh', [f[0] for f in snap.files])

    def test_load_symlink_dir_not_entered(self) -> None:
        snap = load_skill('samples/risky', is_symlink=lambda p: p.endswith('/scripts'))
        self.assertEqual(len(snap.files), 2)

    def test_load_bom_removed(self) -> None:
        self.assertEqual(load_skill('samples/clean', read_bytes=lambda p: b'\xef\xbb\xbfhello').files[0][2], 'hello')

    def test_load_not_utf8_note(self) -> None:
        self.assertEqual(load_skill('samples/clean', read_bytes=lambda p: b'\xff').notes, [Finding('SKILL.md', 0, 'not-scanned', 'not-utf8')])

    def test_load_too_large_note(self) -> None:
        self.assertEqual(load_skill('samples/clean', read_bytes=lambda p: b'x' * 1048577).notes, [Finding('SKILL.md', 0, 'not-scanned', 'too-large')])

    def test_load_exactly_1048576_bytes_is_read(self) -> None:
        self.assertEqual(len(load_skill('samples/clean', read_bytes=lambda p: b'x' * 1048576).files[0][2]), 1048576)

    def test_load_read_oserror(self) -> None:
        def fail(path: str) -> bytes:
            raise OSError('failure')
        with self.assertRaises(OSError):
            load_skill('samples/clean', read_bytes=fail)


class ReportTests(unittest.TestCase):
    def test_render_no_findings(self) -> None:
        self.assertEqual(render([]), ('no risky install instructions\n', 0))

    def test_render_findings_exit_1(self) -> None:
        self.assertEqual(render([Finding('x', 2, 'pipe-to-shell', 'elsewhere')]), ('x:2: pipe-to-shell: elsewhere\n', 1))

    def test_render_not_scanned_line(self) -> None:
        self.assertEqual(render([Finding('x', 0, 'not-scanned', 'too-large')]), ('x:0: not-scanned: too-large\n', 1))

    def test_render_sort_order(self) -> None:
        findings = [Finding('b', 1, 'sudo-install', 'installer'), Finding('a', 2, 'download-to-file', 'elsewhere'), Finding('a', 2, 'install-from-url', 'elsewhere'), Finding('a', 2, 'sudo-install', 'elsewhere'), Finding('a', 2, 'pipe-to-shell', 'elsewhere'), Finding('a', 2, 'not-scanned', 'too-large'), Finding('a', 1, 'sudo-install', 'elsewhere')]
        self.assertEqual(scan(Snapshot([], findings)), list(reversed(findings)))
        self.assertEqual(render(findings)[0].splitlines()[1], 'a:2: not-scanned: too-large')

    def test_render_path_control_char_escaped(self) -> None:
        self.assertEqual(render([Finding('x\ny', 1, 'pipe-to-shell', 'elsewhere')])[0], 'x\\ny:1: pipe-to-shell: elsewhere\n')

    def test_finding_has_no_line_text(self) -> None:
        self.assertEqual(Finding._fields, ('path', 'line', 'pattern', 'third'))


class CliTests(unittest.TestCase):
    def run_cli(self, args: List[str]) -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(args, out, err)
        return code, out.getvalue(), err.getvalue()

    def test_cli_clean_exit_0(self) -> None:
        self.assertEqual(self.run_cli(['samples/clean']), (0, 'no risky install instructions\n', ''))

    def test_cli_excluded_exit_0(self) -> None:
        self.assertEqual(self.run_cli(['samples/excluded']), (0, 'no risky install instructions\n', ''))

    def test_cli_risky_exit_1(self) -> None:
        expected = ('SKILL.md:5: pipe-to-shell: install-section\nSKILL.md:7: sudo-install: install-section\nSKILL.md:9: pipe-to-shell: elsewhere\nSKILL.md:10: install-from-url: elsewhere\nSKILL.md:11: download-to-file: elsewhere\ninstall.sh:3: pipe-to-shell: installer\nscripts/install-deps.sh:3: sudo-install: installer\n')
        self.assertEqual(self.run_cli(['samples/risky']), (1, expected, ''))

    def assert_error(self, args: List[str]) -> None:
        code, out, err = self.run_cli(args)
        self.assertEqual((code, out), (2, ''))
        self.assertTrue(err.startswith('error: '))
        self.assertEqual(len(err.splitlines()), 1)

    def test_cli_no_skill_md_exit_2(self) -> None:
        self.assert_error(['samples/no-skill-md'])

    def test_cli_lowercase_name_exit_2(self) -> None:
        self.assert_error(['samples/lowercase-name'])

    def test_cli_no_args(self) -> None:
        self.assert_error([])

    def test_cli_two_targets(self) -> None:
        self.assert_error(['samples/clean', 'samples/risky'])

    def test_cli_dash_target(self) -> None:
        self.assert_error(['-x'])

    def test_cli_missing_target(self) -> None:
        self.assert_error(['samples/missing'])

    def test_cli_target_is_file(self) -> None:
        self.assert_error(['samples/clean/SKILL.md'])

    def test_cli_empty_stdout_on_error(self) -> None:
        self.assert_error(['samples/no-skill-md'])

    def test_cli_oserror_exit_2(self) -> None:
        with patch('skill_install_scan.cli.load_skill', side_effect=OSError('failure')):
            self.assert_error(['samples/clean'])

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import ci_summary
import github_setup as setup
import workflow as w


def parse_issue_form_stdlib(text):
    """외부 YAML 패키지 없이 GitHub Issue Forms YAML 구조를 검증·파싱한다."""
    if '\t' in text:
        raise ValueError('YAML에 탭 문자를 사용할 수 없습니다.')
    lines = text.splitlines()
    data = {'labels': [], 'body': []}
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip() or line.lstrip().startswith('#'):
            idx += 1
            continue
        if line.startswith('name:'):
            data['name'] = line.split(':', 1)[1].strip()
            idx += 1
        elif line.startswith('description:'):
            data['description'] = line.split(':', 1)[1].strip()
            idx += 1
        elif line.startswith('labels:'):
            inline = line.split(':', 1)[1].strip()
            if inline.startswith('[') and inline.endswith(']'):
                items = [part.strip().strip('"\'') for part in inline[1:-1].split(',') if part.strip()]
                data['labels'].extend(items)
            idx += 1
            while idx < len(lines) and (lines[idx].startswith('  - ') or not lines[idx].strip()):
                if lines[idx].startswith('  - '):
                    data['labels'].append(lines[idx][4:].strip().strip('"\''))
                idx += 1
        elif line.startswith('body:'):
            idx += 1
            current = None
            section = None
            in_block = False
            block_indent = 0
            while idx < len(lines):
                raw = lines[idx]
                if not raw.strip():
                    idx += 1
                    continue
                indent = len(raw) - len(raw.lstrip(' '))
                if in_block:
                    if indent >= block_indent:
                        idx += 1
                        continue
                    in_block = False
                if indent == 0:
                    break
                stripped = raw.strip()
                if raw.startswith('  - '):
                    current = {'attributes': {}, 'validations': {}}
                    data['body'].append(current)
                    section = None
                    key, val = stripped[2:].split(':', 1)
                    current[key.strip()] = val.strip()
                elif current is not None and indent == 4:
                    if stripped.endswith(':'):
                        section = stripped[:-1].strip()
                    else:
                        section = None
                        key, val = stripped.split(':', 1)
                        current[key.strip()] = val.strip()
                elif current is not None and indent == 6 and section in ('attributes', 'validations'):
                    key, val = stripped.split(':', 1)
                    val = val.strip()
                    if val == '|':
                        in_block = True
                        block_indent = 8
                        current[section][key.strip()] = '|'
                    else:
                        current[section][key.strip()] = val
                idx += 1
        else:
            idx += 1
    return data


def extract_workflow_python_block(path):
    text = path.read_text(encoding='utf-8')
    match = re.search(r"python3 - <<'PY'\n(.*?)\n\s*PY\b", text, flags=re.DOTALL)
    if not match:
        raise AssertionError(f'Embedded python block not found in {path}')
    return textwrap.dedent(match.group(1))


class IssueFormsTemplateTests(unittest.TestCase):
    EXPECTED_FILES = ('ai-task.yml', 'bug-report.yml', 'task.yml')

    def test_repo_and_template_issue_forms_exist_and_match_identically(self):
        repo_dir = ROOT / '.github/ISSUE_TEMPLATE'
        tmpl_dir = ROOT / 'templates/.github/ISSUE_TEMPLATE'
        for name in self.EXPECTED_FILES:
            repo_file = repo_dir / name
            tmpl_file = tmpl_dir / name
            self.assertTrue(repo_file.is_file(), f'missing {repo_file}')
            self.assertTrue(tmpl_file.is_file(), f'missing {tmpl_file}')
            self.assertEqual(repo_file.read_text(encoding='utf-8'), tmpl_file.read_text(encoding='utf-8'))

    def test_yaml_issue_forms_structure_labels_and_required_fields(self):
        valid_types = {'markdown', 'textarea', 'input', 'dropdown', 'checkboxes'}
        parsed_by_name = {}
        for name in self.EXPECTED_FILES:
            raw = (ROOT / 'templates/.github/ISSUE_TEMPLATE' / name).read_text(encoding='utf-8')
            parsed = parse_issue_form_stdlib(raw)
            parsed_by_name[name] = parsed
            self.assertTrue(parsed.get('name'), f'{name}: name 누락')
            self.assertTrue(parsed.get('description'), f'{name}: description 누락')
            self.assertGreater(len(parsed['body']), 0, f'{name}: body 비어 있음')
            ids = []
            for item in parsed['body']:
                self.assertIn(item.get('type'), valid_types)
                if item['type'] != 'markdown':
                    item_id = item.get('id', '')
                    self.assertRegex(item_id, r'^[A-Za-z0-9_-]+$')
                    ids.append(item_id)
                    self.assertTrue(item['attributes'].get('label'), f'{name}:{item_id} label 누락')
            self.assertEqual(len(ids), len(set(ids)), f'{name}: 중복 id')

            # 로컬 환경에 PyYAML이 있으면 전체 YAML 파싱까지 교차 검증한다.
            try:
                import yaml
            except ImportError:
                yaml = None
            if yaml is not None:
                loaded = yaml.safe_load(raw)
                self.assertIsInstance(loaded, dict)
                self.assertEqual(loaded['name'], parsed['name'])
                self.assertEqual(len(loaded['body']), len(parsed['body']))

        ai_task = parsed_by_name['ai-task.yml']
        self.assertIn('status:ready', ai_task['labels'])
        ai_ids = [item['id'] for item in ai_task['body']]
        self.assertEqual(ai_ids, ['objective', 'acceptance_criteria', 'out_of_scope', 'verification', 'references'])

        bug_report = parsed_by_name['bug-report.yml']
        self.assertIn('bug', bug_report['labels'])
        self.assertIn('status:ready', bug_report['labels'])
        bug_ids = [item['id'] for item in bug_report['body']]
        self.assertEqual(bug_ids, ['reproduction', 'expected_vs_actual', 'impact_and_logs', 'acceptance_criteria'])

    def test_apply_templates_installs_all_issue_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'proj'
            lock = w.read_json(ROOT / 'upstreams.lock.json')
            w.apply_templates(target, 'owner/proj', lock, ROOT)
            for name in self.EXPECTED_FILES:
                self.assertTrue((target / '.github/ISSUE_TEMPLATE' / name).is_file())


class CiSummaryTests(unittest.TestCase):
    def test_render_summary_pass_includes_command_and_test_count(self):
        output = 'test_a (test_x.X.test_a) ... ok\n\n----------------------------------------------------------------------\nRan 12 tests in 0.042s\n\nOK\n'
        md = ci_summary.render_summary('단위 테스트', ['python3', '-m', 'unittest', 'discover', '-s', 'tests', '-v'], 0, output)
        self.assertIn('### ✅ 단위 테스트 — 통과', md)
        self.assertIn('Ran 12 tests in 0.042s — OK', md)
        self.assertIn('`python3 -m unittest discover -s tests -v`', md)

    def test_render_summary_unittest_failure_lists_failed_tests_tail_and_repro(self):
        output = (
            'test_ok (test_sample.SampleTests.test_ok) ... ok\n'
            'test_broken (test_sample.SampleTests.test_broken) ... FAIL\n'
            'test_crash (test_sample.SampleTests.test_crash) ... ERROR\n\n'
            '======================================================================\n'
            'FAIL: test_broken (test_sample.SampleTests.test_broken)\n'
            '----------------------------------------------------------------------\n'
            'Traceback (most recent call last):\n'
            '  File "tests/test_sample.py", line 10, in test_broken\n'
            '    self.assertEqual(1, 2)\n'
            'AssertionError: 1 != 2\n\n'
            '======================================================================\n'
            'ERROR: test_crash (test_sample.SampleTests.test_crash)\n'
            '----------------------------------------------------------------------\n'
            'RuntimeError: boom with ~~~~ fence\n\n'
            '----------------------------------------------------------------------\n'
            'Ran 3 tests in 0.015s\n\n'
            'FAILED (failures=1, errors=1)\n'
        )
        md = ci_summary.render_summary('단위 테스트', ['python3', '-m', 'unittest', 'discover', '-s', 'tests', '-v'], 1, output)
        self.assertIn('### ❌ 단위 테스트 — 실패 (exit 1)', md)
        self.assertIn('실패 테스트 (2건):', md)
        self.assertIn('`test_broken (test_sample.SampleTests.test_broken)`', md)
        self.assertIn('`test_crash (test_sample.SampleTests.test_crash)`', md)
        self.assertIn('재현 명령: `python3 -m unittest discover -s tests -v`', md)
        self.assertIn('개별 재현: `python3 -m unittest discover -s tests -k test_broken -v`', md)
        self.assertIn('AssertionError: 1 != 2', md)
        self.assertIn('~~~~~text', md)

    def test_render_summary_pytest_failure_extracts_nodeid(self):
        output = 'FAILED tests/test_api.py::test_login - assert 401 == 200\n1 failed in 0.2s\n'
        md = ci_summary.render_summary('pytest', ['pytest', '-q'], 1, output)
        self.assertIn('`tests/test_api.py::test_login`', md)
        self.assertIn('개별 재현: `pytest tests/test_api.py::test_login`', md)

    def test_cli_writes_step_summary_on_pass_fail_and_handles_unset_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / 'summary.md'
            env = dict(os.environ, GITHUB_STEP_SUMMARY=str(summary))
            ok = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/ci_summary.py'), '--name', '성공 검사', '--',
                 sys.executable, '-c', 'print("all good")'],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(ok.returncode, 0)
            self.assertIn('all good', ok.stdout)
            self.assertIn('### ✅ 성공 검사 — 통과', summary.read_text(encoding='utf-8'))

            fail = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/ci_summary.py'), '--name', '실패 검사', '--',
                 sys.executable, '-c', 'import sys; print("ERROR: test_x (mod.Cls)"); print("boom", file=sys.stderr); sys.exit(2)'],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(fail.returncode, 2)
            content = summary.read_text(encoding='utf-8')
            self.assertIn('### ❌ 실패 검사 — 실패 (exit 2)', content)
            self.assertIn('`test_x (mod.Cls)`', content)
            self.assertIn('boom', content)

            env_unset = {k: v for k, v in os.environ.items() if k != 'GITHUB_STEP_SUMMARY'}
            no_summary = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/ci_summary.py'), '--name', '요약 없음', '--',
                 sys.executable, '-c', 'print("ok")'],
                text=True, capture_output=True, env=env_unset,
            )
            self.assertEqual(no_summary.returncode, 0)

    def test_ci_workflows_preserve_required_job_names_and_emit_step_summary(self):
        ci_yml = (ROOT / '.github/workflows/ci.yml').read_text(encoding='utf-8')
        self.assertRegex(ci_yml, r'(?m)^  test:\s*$')
        self.assertIn('scripts/ci_summary.py', ci_yml)

        tmpl_path = ROOT / 'templates/.github/workflows/workflow-config.yml'
        tmpl_yml = tmpl_path.read_text(encoding='utf-8')
        self.assertRegex(tmpl_yml, r'(?m)^  configuration:\s*$')
        self.assertIn('GITHUB_STEP_SUMMARY', tmpl_yml)

        script = extract_workflow_python_block(tmpl_path)
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            gh_dir = workspace / '.github'
            gh_dir.mkdir()
            (gh_dir / 'project-setup.json').write_text(json.dumps({
                'schema': 1, 'repo': 'owner/app', 'repository_url': 'https://github.com/owner/app',
                'issue_url': 'https://github.com/owner/app/issues/1',
                'project_url': 'https://github.com/users/owner/projects/1',
                'project_number': 1, 'milestone_number': 1,
            }), encoding='utf-8')
            for name in ('workflow-state.json', 'upstreams.lock.json', 'start-check.json'):
                (gh_dir / name).write_text('{}', encoding='utf-8')

            summary = workspace / 'step-summary.md'
            env = dict(os.environ, GITHUB_REPOSITORY='owner/app', GITHUB_STEP_SUMMARY=str(summary))
            passed = subprocess.run([sys.executable, '-c', script], cwd=workspace, text=True, capture_output=True, env=env)
            self.assertEqual(passed.returncode, 0, passed.stderr)
            self.assertIn('### ✅ Workflow configuration — 통과', summary.read_text(encoding='utf-8'))

            # 구성 파일이 깨진 경우 실패 요약과 재현 명령을 기록하고 non-zero 종료한다.
            (gh_dir / 'start-check.json').write_text('{broken json', encoding='utf-8')
            summary.unlink()
            failed = subprocess.run([sys.executable, '-c', script], cwd=workspace, text=True, capture_output=True, env=env)
            self.assertNotEqual(failed.returncode, 0)
            fail_summary = summary.read_text(encoding='utf-8')
            self.assertIn('### ❌ Workflow configuration — 실패', fail_summary)
            self.assertIn('.github/start-check.json', fail_summary)
            self.assertIn('gon-workflow ready .', fail_summary)


class MasterProjectParsingAndDocsTests(unittest.TestCase):
    def test_parse_master_project_supports_number_owner_number_and_urls(self):
        self.assertIsNone(setup.parse_master_project(None, 'krdn'))
        self.assertIsNone(setup.parse_master_project('   ', 'krdn'))
        self.assertEqual(setup.parse_master_project('26', 'krdn'), ('krdn', 26))
        self.assertEqual(setup.parse_master_project('krdn/26', 'other'), ('krdn', 26))
        self.assertEqual(
            setup.parse_master_project('https://github.com/users/krdn/projects/26'),
            ('krdn', 26),
        )
        self.assertEqual(
            setup.parse_master_project('https://github.com/orgs/acme/projects/7/'),
            ('acme', 7),
        )
        for bad in ('0', '-5', 'abc', 'krdn/0', 'https://example.com/projects/26'):
            with self.subTest(spec=bad), self.assertRaisesRegex(ValueError, '마스터 프로젝트'):
                setup.parse_master_project(bad, 'krdn')

    def test_required_docs_document_master_queue_relations_defaults_and_ci_summary(self):
        doc_paths = [
            ROOT / 'skills/gon-github-workflow/SKILL.md',
            ROOT / 'templates/docs/WORKFLOW.md',
            ROOT / 'docs/WORKFLOW.md',
            ROOT / 'docs/operations.md',
            ROOT / 'README.md',
        ]
        required_tokens = [
            'Gon AI Work Queue',
            'PVT_kwHOAFQaJs4BwRMP',
            'sub_issues',
            'blocked_by',
            'delete_branch_on_merge',
            'has_wiki',
            'GITHUB_STEP_SUMMARY',
        ]
        for path in doc_paths:
            text = path.read_text(encoding='utf-8')
            for token in required_tokens:
                self.assertIn(token, text, f'{path.relative_to(ROOT)} missing {token}')


if __name__ == '__main__':
    unittest.main()

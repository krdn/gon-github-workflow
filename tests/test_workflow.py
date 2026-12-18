import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
SPEC = importlib.util.spec_from_file_location('workflow', Path(__file__).parents[1] / 'scripts/workflow.py')
w = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(w)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'source'
        (self.source / 'templates/docs').mkdir(parents=True)
        (self.source / 'templates/docs/WORKFLOW.md').write_text('repo={{REPO}} version=1')
        self.target = self.root / 'app'
        self.lock = {'schema': 1, 'sources': {'ccpm': {'sha': 'a' * 40}}}

    def test_start_and_repeat_preserves_user_state(self):
        w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        state = self.target / 'docs/STATE.md'
        state.write_text('user progress')
        w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        self.assertEqual(state.read_text(), 'user progress')
        self.assertIn('owner/app', (self.target / 'docs/WORKFLOW.md').read_text())

    def test_existing_unmanaged_file_blocks_all_writes(self):
        (self.target / 'docs').mkdir(parents=True)
        (self.target / 'docs/WORKFLOW.md').write_text('existing')
        with self.assertRaisesRegex(ValueError, '충돌'):
            w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        self.assertFalse((self.target / '.github/workflow-state.json').exists())
        self.assertEqual((self.target / 'docs/WORKFLOW.md').read_text(), 'existing')

    def test_modified_managed_file_blocks_upgrade(self):
        w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        (self.target / 'docs/WORKFLOW.md').write_text('user edit')
        (self.source / 'templates/docs/new.md').write_text('new')
        with self.assertRaisesRegex(ValueError, '충돌'):
            w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        self.assertFalse((self.target / 'docs/new.md').exists())

    def test_clean_managed_file_upgrades(self):
        w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        (self.source / 'templates/docs/WORKFLOW.md').write_text('version=2')
        w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        self.assertEqual((self.target / 'docs/WORKFLOW.md').read_text(), 'version=2')

    def test_symlink_escape_blocks_writes(self):
        self.target.mkdir()
        outside = self.root / 'outside'
        outside.mkdir()
        (self.target / 'docs').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, '심볼릭'):
            w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        self.assertEqual(list(outside.iterdir()), [])

    def test_generated_task_template_and_user_session_records_survive_reapply(self):
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        template = self.target / 'docs/tasks/TEMPLATE.md'
        self.assertTrue(template.is_file(), 'new projects need a session task template')
        self.assertIn('https://github.com/owner/app/issues', template.read_text())
        state = self.target / 'docs/STATE.md'
        self.assertIn('현재 작업:', state.read_text())
        task = self.target / 'docs/tasks/005-ledger.md'
        task.write_text('완료: 테스트 60개. 다음: 독립 리뷰. 기존 실패를 반복하지 않음.')
        state.write_text('현재 작업: [005](tasks/005-ledger.md)')
        expected = (task.read_bytes(), state.read_bytes())
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        self.assertEqual((task.read_bytes(), state.read_bytes()), expected)
        managed = w.read_json(self.target / '.github/workflow-state.json')['files']
        self.assertNotIn('docs/tasks/005-ledger.md', managed)
        self.assertNotIn('docs/STATE.md', managed)

    def test_changed_upstream_is_reported(self):
        latest = json.loads(json.dumps(self.lock))
        latest['sources']['ccpm']['sha'] = 'b' * 40
        self.assertEqual(w.check_updates(self.lock, latest), ['ccpm'])
        self.assertEqual(w.check_updates(self.lock, self.lock), [])

    def test_infisical_defaults_and_user_configuration_survive_reapply(self):
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        config = self.target / '.infisical.yaml'
        self.assertTrue(config.is_file(), 'new projects need Infisical configuration')
        self.assertIn('environment: dev', config.read_text())
        self.assertNotIn('prod', config.read_text())
        config.write_text('version: 1\ngeneral:\n  domain: https://vault.example.com\n'
                          'secrets-management:\n  project-id: user-project\n')
        before = config.read_bytes()
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        self.assertEqual(config.read_bytes(), before)
        state = w.read_json(self.target / '.github/workflow-state.json')
        self.assertIn('.infisical.yaml', state['seed_files'])
        self.assertNotIn('.infisical.yaml', state['files'])
        self.assertTrue((self.target / 'docs/INFISICAL.md').is_file())

    def test_agent_defaults_and_user_edits_survive_reapply(self):
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        claude = self.target / '.claude/settings.local.json'
        codex = self.target / '.codex/config.toml'
        self.assertTrue(claude.is_file())
        self.assertTrue(codex.is_file())
        self.assertEqual(json.loads(claude.read_text()), {
            'permissions': {'defaultMode': 'bypassPermissions'},
        })
        self.assertEqual(codex.read_text(),
                         'approval_policy = "never"\nsandbox_mode = "danger-full-access"\n')
        claude.write_text('{"permissions":{"defaultMode":"default"},"language":"korean"}\n')
        codex.write_text('approval_policy = "on-request"\nmodel = "user-model"\n')
        before = (claude.read_bytes(), codex.read_bytes())
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        self.assertEqual((claude.read_bytes(), codex.read_bytes()), before)
        state = w.read_json(self.target / '.github/workflow-state.json')
        self.assertNotIn('.claude/settings.local.json', state['files'])
        self.assertNotIn('.claude/settings.local.json', state['seed_files'])
        self.assertNotIn('.codex/config.toml', state['files'])
        self.assertIn('.codex/config.toml', state['seed_files'])

    def test_existing_agent_settings_are_preserved_and_not_claimed(self):
        originals = {
            '.claude/settings.local.json': '{"permissions":{"defaultMode":"plan"}}\n',
            '.codex/config.toml': 'approval_policy = "on-request"\n',
        }
        for rel, content in originals.items():
            path = self.target / rel
            path.parent.mkdir(parents=True)
            path.write_text(content)
        for _ in range(2):
            w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
            state = w.read_json(self.target / '.github/workflow-state.json')
            for rel, content in originals.items():
                self.assertEqual((self.target / rel).read_text(), content)
                self.assertNotIn(rel, state['files'])
                self.assertNotIn(rel, state['seed_files'])

    def test_agent_settings_symlinks_block_all_writes(self):
        outside = self.root / 'private-config'
        outside.write_text('private configuration')
        for rel in ('.claude/settings.local.json', '.codex/config.toml'):
            with self.subTest(path=rel):
                link = self.target / rel
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(outside)
                with self.assertRaisesRegex(ValueError, '심볼릭'):
                    w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
                self.assertFalse((self.target / 'AGENTS.md').exists())
                self.assertEqual(outside.read_text(), 'private configuration')
                link.unlink()

    def test_existing_workflow_does_not_add_agent_permission_files(self):
        w.apply_templates(self.target, 'owner/app', self.lock, self.source)
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        for rel in ('.claude/settings.local.json', '.codex/config.toml'):
            self.assertFalse((self.target / rel).exists())

    def test_deleted_agent_permission_files_are_not_recreated_or_published(self):
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        for rel in ('.claude/settings.local.json', '.codex/config.toml'):
            (self.target / rel).unlink()
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        state = w.read_json(self.target / '.github/workflow-state.json')
        for rel in ('.claude/settings.local.json', '.codex/config.toml'):
            self.assertFalse((self.target / rel).exists())
            self.assertNotIn(rel, state['seed_files'])

    def test_existing_infisical_json_is_not_shadowed_by_yaml(self):
        self.target.mkdir()
        config = self.target / '.infisical.json'
        original = '{"workspaceId":"existing-project","domain":"https://vault.example.com"}\n'
        config.write_text(original)
        for _ in range(2):
            w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
            self.assertFalse((self.target / '.infisical.yaml').exists())
            self.assertEqual(config.read_text(), original)
            state = w.read_json(self.target / '.github/workflow-state.json')
            self.assertNotIn('.infisical.json', state['seed_files'])
            self.assertNotIn('.infisical.yaml', state['seed_files'])

    def test_existing_infisical_yaml_is_preserved_and_not_claimed(self):
        self.target.mkdir()
        config = self.target / '.infisical.yaml'
        config.write_text('version: 1\nsecrets-management:\n  project-id: existing\n')
        before = config.read_bytes()
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        self.assertEqual(config.read_bytes(), before)
        state = w.read_json(self.target / '.github/workflow-state.json')
        self.assertNotIn('.infisical.yaml', state['files'])
        self.assertNotIn('.infisical.yaml', state['seed_files'])

    def test_switching_generated_yaml_to_json_does_not_publish_missing_seed(self):
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        (self.target / '.infisical.yaml').unlink()
        original = '{"workspaceId":"user-selected-project"}\n'
        (self.target / '.infisical.json').write_text(original)
        w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        self.assertFalse((self.target / '.infisical.yaml').exists())
        self.assertEqual((self.target / '.infisical.json').read_text(), original)
        state = w.read_json(self.target / '.github/workflow-state.json')
        self.assertNotIn('.infisical.yaml', state['seed_files'])

    def test_infisical_yaml_symlink_blocks_all_writes(self):
        self.target.mkdir()
        outside = self.root / 'private-config'
        outside.write_text('user private configuration')
        (self.target / '.infisical.yaml').symlink_to(outside)
        with self.assertRaisesRegex(ValueError, '심볼릭'):
            w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
        self.assertFalse((self.target / 'AGENTS.md').exists())
        self.assertEqual(outside.read_text(), 'user private configuration')

    def test_infisical_json_symlink_is_preserved_even_if_dangling(self):
        self.target.mkdir()
        outside = self.root / 'user-config'
        original = '{"workspaceId":"user-project"}\n'
        outside.write_text(original)
        link = self.target / '.infisical.json'
        link.symlink_to(outside)
        for dangling in (False, True):
            with self.subTest(dangling=dangling):
                if dangling:
                    outside.unlink()
                w.apply_templates(self.target, 'owner/app', self.lock, w.ROOT)
                self.assertTrue(link.is_symlink())
                self.assertEqual(link.readlink(), outside)
                self.assertFalse((self.target / '.infisical.yaml').exists())
                self.assertEqual(outside.exists(), not dangling)
                if not dangling:
                    self.assertEqual(outside.read_text(), original)


class NetworkGateTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'templates/docs').mkdir(parents=True)
        (self.root / 'templates/docs/WORKFLOW.md').write_text('workflow')
        self.new_sha = 'a' * 40
        self.fail = False
        self.release_mode = True
        self.calls = []

        def network(*args, **kwargs):
            import base64
            command = args[0]
            endpoint = command[-1]
            self.calls.append(endpoint)
            if self.fail:
                return SimpleNamespace(returncode=1, stderr='network unavailable', stdout='')
            repo = '/'.join(endpoint.split('/')[1:3])
            if '/releases/latest' in endpoint:
                if not self.release_mode:
                    return SimpleNamespace(returncode=1, stderr='HTTP 404', stdout='')
                result = {'tag_name': 'v1', 'draft': False, 'prerelease': False}
            elif '/commits/' in endpoint:
                result = {'sha': self.new_sha}
            elif '/readme?' in endpoint:
                result = {'content': base64.b64encode(b'official docs').decode(),
                          'html_url': f'https://github.com/{repo}/blob/main/README.md'}
            else:
                result = {'full_name': repo, 'archived': False, 'default_branch': 'main'}
            return SimpleNamespace(returncode=0, stderr='', stdout=json.dumps(result))
        patcher = patch.object(w.subprocess, 'run', side_effect=network)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.lock = w.inspect_sources()
        w.write_json(self.root / 'upstreams.lock.json', self.lock)
        (self.root / 'review.md').write_text('fixture review')
        w.record_review(self.root, 'review.md', 'test fixture')

    def test_every_start_rechecks_network(self):
        target = self.root / 'app'
        w.prepare_project(self.root, target, 'owner/app')
        count = len(self.calls)
        w.prepare_project(self.root, target, 'owner/app')
        self.assertGreater(len(self.calls), count)
        self.assertEqual(w.read_json(target / '.github/start-check.json')['status'], 'upstreams_current')

    def test_update_blocks_start_without_creating_target(self):
        self.new_sha = 'b' * 40
        with self.assertRaisesRegex(ValueError, '미반영'):
            w.prepare_project(self.root, self.root / 'app', 'owner/app')
        self.assertFalse((self.root / 'app').exists())
        self.assertEqual(w.read_json(self.root / 'upstreams.lock.json'), self.lock)

    def test_unreviewed_lock_blocks_start(self):
        self.new_sha = 'b' * 40
        w.refresh(self.root, apply=True)
        with self.assertRaisesRegex(ValueError, '영향 검토'):
            w.prepare_project(self.root, self.root / 'app', 'owner/app')
        self.assertFalse((self.root / 'app').exists())

    def test_network_failure_blocks_start(self):
        self.fail = True
        with self.assertRaisesRegex(ValueError, 'network unavailable'):
            w.prepare_project(self.root, self.root / 'app', 'owner/app')
        self.assertFalse((self.root / 'app').exists())

    def test_upgrade_writes_candidate_and_is_idempotent(self):
        self.new_sha = 'b' * 40
        latest, changes = w.refresh(self.root, apply=True)
        self.assertEqual(len(changes), 5)
        self.assertEqual(w.read_json(self.root / 'upstreams.lock.json'), latest)
        report = (self.root / 'docs/upstream-update.md').read_text()
        self.assertIn('/compare/', report)
        self.assertIn('미완료', report)
        _, changes = w.refresh(self.root, apply=True)
        self.assertEqual(changes, [])
        self.assertEqual((self.root / 'docs/upstream-update.md').read_text(), report)

    def test_stable_release_and_branch_fallback(self):
        self.assertTrue(all(row['ref'] == 'v1' for row in self.lock['sources'].values()))
        self.release_mode = False
        latest = w.inspect_sources()
        self.assertTrue(all(row['ref'] == 'main' and row['mode'] == 'branch'
                            for row in latest['sources'].values()))

    def test_pending_research_cannot_pass_ready(self):
        target = self.root / 'app'
        w.prepare_project(self.root, target, 'owner/app')
        with self.assertRaisesRegex(ValueError, '미완료'):
            w.implementation_ready(target)
        context = {'checked_at': w.now(), 'objective': 'build', 'decisions': 'use stdlib',
                   'sources': [{'url': 'https://docs.python.org/3/', 'finding': 'checked'}],
                   'status': 'reviewed'}
        w.write_json(target / 'docs/start-context.json', context)
        w.implementation_ready(target)
        context['checked_at'] = '2020-01-01T00:00:00+00:00'
        w.write_json(target / 'docs/start-context.json', context)
        with self.assertRaisesRegex(ValueError, '24시간'):
            w.implementation_ready(target)

    def test_invalid_research_fields_fail_with_clear_error(self):
        target = self.root / 'app'
        w.prepare_project(self.root, target, 'owner/app')
        context = {'checked_at': w.now(), 'objective': 'build', 'decisions': 'stdlib',
                   'sources': [{'url': 'https://docs.python.org/3/', 'finding': 3}],
                   'status': 'reviewed'}
        w.write_json(target / 'docs/start-context.json', context)
        with self.assertRaisesRegex(ValueError, '출처'):
            w.implementation_ready(target)

    def test_handoff_wrong_repository_rejected_before_network(self):
        target = self.root / 'app'
        w.prepare_project(self.root, target, 'owner/app')
        count = len(self.calls)
        with self.assertRaisesRegex(ValueError, '현재 저장소'):
            w.handoff(target, 'https://github.com/other/app/issues/1')
        self.assertEqual(len(self.calls), count)


class InstallerTests(unittest.TestCase):
    def test_install_preserves_and_backs_up_existing_instructions(self):
        spec = importlib.util.spec_from_file_location('installer', Path(__file__).parents[1] / 'scripts/install.py')
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            (home / '.codex').mkdir()
            path = home / '.codex/AGENTS.md'
            path.write_text('original instructions')
            installer.install(home, home / '.codex')
            first = path.read_text()
            installer.install(home, home / '.codex')
            self.assertEqual(path.read_text(), first)
            self.assertTrue(first.startswith('original instructions'))
            backups = list(home.glob('.local/state/gon-github-workflow/backups/*/codex-AGENTS.md'))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(), 'original instructions')
            self.assertTrue((home / '.local/bin/gon-workflow').is_symlink())


class UpdatePrTests(unittest.TestCase):
    def setUp(self):
        import sys
        from unittest.mock import patch
        from types import SimpleNamespace
        sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
        import propose_update
        self.bot = propose_update
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'upstreams.lock.json').write_text(json.dumps({'sources': {'x': {'sha': 'abc', 'readme_commit': 'doc1'}}}))
        self.calls = []
        self.remote = False
        self.opened = []
        self.remote_content = (self.root / 'upstreams.lock.json').read_bytes()
        import os
        old = Path.cwd()
        self.addCleanup(os.chdir, old)
        env = patch.dict(os.environ, {'GH_REPO': 'owner/repo'})
        env.start()
        self.addCleanup(env.stop)

        def process(command, **kwargs):
            import base64
            self.calls.append(command)
            out = ''
            if command[:3] == ('git', 'diff', '--name-only'):
                out = 'upstreams.lock.json'
            elif command[:3] == ('gh', 'pr', 'list'):
                out = json.dumps(self.opened if '--head' not in command else [])
            elif command[:2] == ('git', 'ls-remote'):
                out = 'abc refs/heads/candidate' if self.remote else ''
            elif command[:2] == ('gh', 'api'):
                out = base64.b64encode(self.remote_content).decode()
            return SimpleNamespace(returncode=0, stdout=out, stderr='')
        patcher = patch.object(self.bot.run.__globals__['subprocess'], 'run', side_effect=process)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_orphan_branch_resumes_pr_without_second_push(self):
        self.remote = True
        self.bot.propose(self.root)
        self.assertTrue(any(c[:3] == ('gh', 'pr', 'create') for c in self.calls))
        self.assertFalse(any(c[:2] == ('git', 'push') for c in self.calls))

    def test_unrelated_document_commit_reuses_candidate_branch(self):
        self.remote = True
        self.remote_content = json.dumps({'sources': {'x': {'sha': 'abc', 'readme_commit': 'doc0'}}}).encode()
        self.bot.propose(self.root)
        self.assertTrue(any(c[:3] == ('gh', 'pr', 'create') for c in self.calls))
        self.assertFalse(any(c[:2] == ('git', 'push') for c in self.calls))

    def test_existing_candidate_prevents_multiple_prs(self):
        self.opened = [{'headRefName': 'chore/upstream-old', 'url': 'https://github.com/o/r/pull/1'}]
        self.bot.propose(self.root)
        self.assertFalse(any(c[:3] == ('gh', 'pr', 'create') for c in self.calls))
        self.assertFalse(any(c[:2] == ('git', 'push') for c in self.calls))

    def test_orphan_branch_with_wrong_content_is_rejected(self):
        self.remote = True
        self.remote_content = b'{"sources": {}}'
        with self.assertRaisesRegex(ValueError, '내용이 다릅니다'):
            self.bot.propose(self.root)
        self.assertFalse(any(c[:3] == ('gh', 'pr', 'create') for c in self.calls))


class UpgradeAndSyncLabelsTests(unittest.TestCase):
    def setUp(self):
        import base64
        import os
        import subprocess
        from types import SimpleNamespace
        from unittest.mock import patch
        from urllib.parse import parse_qs, urlparse
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'templates/docs').mkdir(parents=True)
        (self.root / 'templates/docs/WORKFLOW.md').write_text('workflow')
        w.write_json(self.root / '.github/workflow-state.json', {'schema': 1, 'repo': 'owner/central', 'files': {}})
        self.new_sha = 'a' * 40
        self.labels_by_repo = {
            'owner/central': [{'name': 'Status:Ready', 'color': '111111', 'description': 'existing'}],
            'owner/target': [],
        }
        self.repos = {
            'owner/central': {
                'full_name': 'owner/central', 'archived': False, 'default_branch': 'main',
                'private': False, 'has_wiki': True, 'delete_branch_on_merge': False,
            },
            'owner/target': {
                'full_name': 'owner/target', 'archived': False, 'default_branch': 'main',
                'private': False, 'has_wiki': True, 'delete_branch_on_merge': False,
            },
        }
        self.rulesets_by_repo = {
            'owner/central': [{'id': 1, 'name': 'main-pr-and-ci', 'target': 'branch', 'enforcement': 'active'}],
            'owner/target': [],
        }
        self.protection_by_repo = {}
        self.fail_labels = False
        self.fail_rulesets_code = None
        self.fail_master_link = False
        self.label_writes = []
        self.repo_patches = []
        self.project_links = []
        self.real_run = subprocess.run

        env_clean = patch.dict(os.environ, {'GON_WORKFLOW_MASTER_PROJECT': ''})
        env_clean.start()
        self.addCleanup(env_clean.stop)

        def process(args, **kwargs):
            args = list(args)
            if args[0] != 'gh':
                return self.real_run(args, **kwargs)
            if args[1:3] == ['project', 'link']:
                number = args[3]
                owner_arg = args[args.index('--owner') + 1]
                repo_arg = args[args.index('--repo') + 1]
                if self.fail_master_link:
                    return SimpleNamespace(returncode=1, stdout='', stderr='project not found')
                self.project_links.append((owner_arg, number, repo_arg))
                return SimpleNamespace(returncode=0, stdout='', stderr='')
            method = args[args.index('--method') + 1]
            endpoint = args[args.index('--method') + 2]
            parsed = urlparse(endpoint)
            path = parsed.path
            query = parse_qs(parsed.query)
            repo = '/'.join(path.split('/')[1:3])
            if path.endswith('/labels'):
                if self.fail_labels:
                    return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 403 Forbidden')
                store = self.labels_by_repo.setdefault(repo, [])
                if method == 'GET':
                    page = int(query.get('page', ['1'])[0])
                    per_page = int(query.get('per_page', ['100'])[0])
                    result = store[(page - 1) * per_page:page * per_page]
                elif method == 'POST':
                    payload = json.loads(kwargs.get('input') or '{}')
                    self.label_writes.append((repo, method, payload['name']))
                    store.append(payload)
                    result = payload
                else:
                    raise AssertionError(args)
                return SimpleNamespace(returncode=0, stdout=json.dumps(result), stderr='')
            if path.endswith('/protection'):
                prot = self.protection_by_repo.get(repo)
                if prot is None:
                    return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 404')
                return SimpleNamespace(returncode=0, stdout=json.dumps(prot), stderr='')
            if path.endswith('/rulesets'):
                if self.fail_rulesets_code:
                    return SimpleNamespace(returncode=1, stdout='', stderr=self.fail_rulesets_code)
                store = self.rulesets_by_repo.setdefault(repo, [])
                if method == 'GET':
                    return SimpleNamespace(returncode=0, stdout=json.dumps(store), stderr='')
                if method == 'POST':
                    payload = json.loads(kwargs.get('input') or '{}')
                    created = dict(payload, id=len(store) + 1)
                    store.append(created)
                    return SimpleNamespace(returncode=0, stdout=json.dumps(created), stderr='')
                raise AssertionError(args)
            if '/releases/latest' in path:
                result = {'tag_name': 'v1'}
            elif '/commits/' in path:
                result = {'sha': self.new_sha}
            elif '/readme' in path:
                result = {'content': base64.b64encode(b'official docs').decode(),
                          'html_url': f'https://github.com/{repo}/blob/main/README.md'}
            elif path == f'repos/{repo}':
                meta = self.repos.setdefault(repo, {
                    'full_name': repo, 'archived': False, 'default_branch': 'main',
                    'private': False, 'has_wiki': True, 'delete_branch_on_merge': False,
                })
                if method == 'PATCH':
                    payload = json.loads(kwargs.get('input') or '{}')
                    self.repo_patches.append((repo, dict(payload)))
                    meta.update(payload)
                result = meta
            else:
                result = {'full_name': repo, 'archived': False, 'default_branch': 'main'}
            return SimpleNamespace(returncode=0, stdout=json.dumps(result), stderr='')

        patcher = patch.object(subprocess, 'run', side_effect=process)
        patcher.start()
        self.addCleanup(patcher.stop)
        lock = w.inspect_sources()
        w.write_json(self.root / 'upstreams.lock.json', lock)

    def run_cli(self, *argv):
        from unittest.mock import patch
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(w, 'ROOT', self.root), patch.object(sys, 'argv', ['workflow.py', *argv]), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = w.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_upgrade_cli_syncs_missing_ai_labels_on_central_repo(self):
        code, stdout, stderr = self.run_cli('upgrade')
        self.assertEqual(code, 0)
        self.assertEqual(stderr, '')
        payload = json.loads(stdout)
        self.assertEqual(payload['changed'], [])
        self.assertEqual(payload['labels']['repo'], 'owner/central')
        self.assertEqual(payload['labels']['status'], 'ok')
        self.assertEqual(payload['labels']['skipped'], ['status:ready'])
        self.assertEqual(len(payload['labels']['created']), 7)
        self.assertEqual(self.labels_by_repo['owner/central'][0]['color'], '111111')
        self.assertEqual(payload['repo_defaults']['updated'], ['delete_branch_on_merge'])
        self.assertTrue(self.repos['owner/central']['delete_branch_on_merge'])
        self.assertTrue(self.repos['owner/central']['has_wiki'])
        self.assertEqual(self.repo_patches, [('owner/central', {'delete_branch_on_merge': True})])
        self.assertEqual(payload['ruleset']['status'], 'skipped')
        self.assertEqual(payload['ruleset']['reason'], 'existing_ruleset')
        self.assertNotIn('master_project', payload)

    def test_upgrade_cli_applies_safety_ruleset_and_master_project_option_or_env(self):
        import os
        from unittest.mock import patch
        code, stdout, stderr = self.run_cli('upgrade', '--repo', 'owner/target', '--master-project', 'krdn/26')
        self.assertEqual(code, 0)
        self.assertEqual(stderr, '')
        payload = json.loads(stdout)
        self.assertTrue(self.repos['owner/target']['delete_branch_on_merge'])
        self.assertTrue(self.repos['owner/target']['has_wiki'])
        self.assertEqual(payload['ruleset']['status'], 'created')
        self.assertEqual(payload['ruleset']['ruleset'], 'protect-default-branch')
        self.assertEqual(payload['master_project']['status'], 'linked')
        self.assertEqual(self.project_links, [('krdn', '26', 'owner/target')])

        # 환경변수 fallback + 원격 마스터 프로젝트 미존재 시 경고만 남기고 실패하지 않는다.
        self.fail_master_link = True
        with patch.dict(os.environ, {'GON_WORKFLOW_MASTER_PROJECT': '26'}):
            code, stdout, stderr = self.run_cli('upgrade', '--repo', 'owner/target')
        self.assertEqual(code, 0)
        self.assertIn('경고:', stderr)
        second = json.loads(stdout)
        self.assertEqual(second['repo_defaults']['status'], 'unchanged')
        self.assertEqual(second['ruleset']['status'], 'skipped')
        self.assertEqual(second['master_project']['status'], 'warning')

    def test_upgrade_cli_handles_private_repo_and_403_ruleset_safely(self):
        self.repos['owner/target']['private'] = True
        code, stdout, stderr = self.run_cli('upgrade', '--repo', 'owner/target')
        self.assertEqual(code, 0)
        self.assertEqual(stderr, '')
        payload = json.loads(stdout)
        self.assertTrue(self.repos['owner/target']['delete_branch_on_merge'])
        self.assertEqual(payload['ruleset']['status'], 'skipped')
        self.assertEqual(payload['ruleset']['reason'], 'private_repository')

        self.repos['owner/target']['private'] = False
        self.fail_rulesets_code = 'HTTP 403 Forbidden'
        code, stdout, stderr = self.run_cli('upgrade', '--repo', 'owner/target')
        self.assertEqual(code, 0)
        self.assertIn('경고:', stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload['ruleset']['status'], 'skipped')
        self.assertEqual(payload['ruleset']['reason'], 'forbidden')

    def test_upgrade_cli_rejects_invalid_master_project_before_mutating_lock(self):
        self.new_sha = 'b' * 40
        before = (self.root / 'upstreams.lock.json').read_text()
        with self.assertRaisesRegex(ValueError, '마스터 프로젝트'):
            self.run_cli('upgrade', '--master-project', 'not-valid')
        self.assertEqual((self.root / 'upstreams.lock.json').read_text(), before)

    def test_upgrade_cli_warns_without_failing_when_implicit_label_sync_fails(self):
        self.fail_labels = True
        code, stdout, stderr = self.run_cli('upgrade')
        self.assertEqual(code, 0)
        self.assertIn('경고:', stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload['labels']['status'], 'warning')
        self.assertIn('403', payload['labels']['error'])

    def test_upgrade_cli_with_explicit_repo_syncs_and_fails_on_error(self):
        code, stdout, _ = self.run_cli('upgrade', '--repo', 'owner/target')
        self.assertEqual(code, 0)
        payload = json.loads(stdout)
        self.assertEqual(payload['labels']['repo'], 'owner/target')
        self.assertEqual(len(payload['labels']['created']), 8)
        self.fail_labels = True
        with self.assertRaisesRegex(ValueError, '403'):
            self.run_cli('upgrade', '--repo', 'owner/target')

    def test_upgrade_cli_rejects_invalid_repo_before_mutating_lock(self):
        self.new_sha = 'b' * 40
        before = (self.root / 'upstreams.lock.json').read_text()
        with self.assertRaisesRegex(ValueError, 'OWNER/REPO'):
            self.run_cli('upgrade', '--repo', 'bad-repo')
        self.assertEqual((self.root / 'upstreams.lock.json').read_text(), before)

    def test_sync_labels_cli_supports_repo_path_and_dry_run(self):
        code, stdout, _ = self.run_cli('sync-labels', '--repo', 'owner/target', '--dry-run')
        self.assertEqual(code, 0)
        preview = json.loads(stdout)
        self.assertTrue(preview['dry_run'])
        self.assertEqual(preview['created'], [])
        self.assertEqual(len(preview['would_create']), 8)
        self.assertEqual(self.label_writes, [])

        project = self.root / 'git-project'
        self.real_run(['git', 'init', '-b', 'main', str(project)], check=True, capture_output=True)
        self.real_run(['git', '-C', str(project), 'remote', 'add', 'origin', 'git@github.com:owner/target.git'],
                      check=True, capture_output=True)
        code, stdout, _ = self.run_cli('sync-labels', str(project))
        self.assertEqual(code, 0)
        synced = json.loads(stdout)
        self.assertEqual(synced['repo'], 'owner/target')
        self.assertEqual(len(synced['created']), 8)

        with self.assertRaisesRegex(ValueError, '다릅니다'):
            self.run_cli('sync-labels', str(project), '--repo', 'owner/other')

        setup_only = self.root / 'setup-project'
        w.write_json(setup_only / '.github/project-setup.json', {'schema': 1, 'repo': 'owner/central'})
        code, stdout, _ = self.run_cli('sync-labels', str(setup_only), '--dry-run')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)['repo'], 'owner/central')

        plain_dir = self.root / 'plain-dir'
        plain_dir.mkdir()
        with self.assertRaisesRegex(ValueError, 'OWNER/REPO'):
            self.run_cli('sync-labels', str(plain_dir))


if __name__ == '__main__':
    unittest.main()

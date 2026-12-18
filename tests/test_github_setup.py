import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import github_setup as setup
import workflow as w


class GitHubSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir='/tmp')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.target = self.root / 'app'
        self.bare = self.root / 'remote.git'
        self.real_run = subprocess.run
        self.real_run(['git', 'init', '--bare', str(self.bare)], check=True, capture_output=True)
        config = self.root / 'gitconfig'
        config.write_text(f'[url "{self.bare}"]\n    insteadOf = https://github.com/owner/app.git\n')
        env = patch.dict(os.environ, {
            'GIT_CONFIG_GLOBAL': str(config), 'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_AUTHOR_NAME': 'Test', 'GIT_AUTHOR_EMAIL': 'test@example.invalid',
            'GIT_COMMITTER_NAME': 'Test', 'GIT_COMMITTER_EMAIL': 'test@example.invalid',
        })
        env.start()
        self.addCleanup(env.stop)
        self.metadata = None
        self.milestones = []
        self.labels = []
        self.issues = []
        self.projects = []
        self.items = []
        self.calls = []
        self.fail_project = False
        self.fail_pr = False
        self.prs = []
        self.upstreams = {}
        self.issue_url = 'https://github.com/owner/app/issues/1'
        self.protection = None
        self.rulesets = []
        self.fail_protection = False
        self.fail_protection_code = 'HTTP 503'
        self.fail_rulesets = None
        self.fail_master_link = False
        self.corrupt_protection = False
        self.repo_patches = []
        self.project_links = []
        self.metadata_template = {'full_name': 'owner/app', 'archived': False,
                                  'clone_url': 'https://github.com/owner/app.git',
                                  'ssh_url': 'git@github.com:owner/app.git',
                                  'html_url': 'https://github.com/owner/app',
                                  'default_branch': 'main', 'has_issues': True,
                                  'has_discussions': False, 'has_wiki': True,
                                  'delete_branch_on_merge': False, 'private': True}
        env_clean = patch.dict(os.environ, {'GON_WORKFLOW_MASTER_PROJECT': ''})
        env_clean.start()
        self.addCleanup(env_clean.stop)
        intercept = patch.object(subprocess, 'run', side_effect=self.process)
        intercept.start()
        self.addCleanup(intercept.stop)

    def process(self, args, **kwargs):
        args = list(args)
        if args[0] != 'gh':
            return self.real_run(args, **kwargs)
        self.calls.append(args)
        result = None
        if args[1] == 'api':
            method = args[args.index('--method') + 1]
            endpoint = args[args.index('--method') + 2]
            payload = json.loads(kwargs.get('input') or '{}')
            upstream = next((row for row in self.upstreams.values()
                             if endpoint.startswith('repos/' + row['repo'])), None)
            if upstream:
                if '/releases/latest' in endpoint:
                    if upstream['mode'] == 'branch':
                        return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 404')
                    result = {'tag_name': upstream['ref']}
                elif '/commits/' in endpoint:
                    result = {'sha': upstream['sha']}
                elif '/readme?' in endpoint:
                    result = {'content': base64.b64encode(b'test upstream').decode(), 'html_url': 'https://example.invalid/README'}
                else:
                    result = {'full_name': upstream['repo'], 'archived': False, 'default_branch': 'main'}
            elif endpoint == 'repos/owner/app':
                if self.metadata is None:
                    return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 404')
                if method == 'PATCH':
                    self.repo_patches.append(dict(payload))
                    self.metadata.update(payload)
                result = self.metadata
            elif endpoint.endswith('/protection'):
                if self.fail_protection:
                    return SimpleNamespace(returncode=1, stdout='', stderr=self.fail_protection_code)
                if method == 'PUT':
                    self.protection = payload
                    for name in ('enforce_admins', 'allow_force_pushes', 'allow_deletions', 'required_conversation_resolution'):
                        self.protection[name] = {'enabled': payload[name]}
                    if self.corrupt_protection:
                        self.protection['enforce_admins'] = {'enabled': False}
                if self.protection is None:
                    return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 404')
                result = self.protection
            elif urlparse(endpoint).path == 'repos/owner/app/rulesets':
                if self.fail_rulesets:
                    return SimpleNamespace(returncode=1, stdout='', stderr=self.fail_rulesets)
                if method == 'GET':
                    result = self.rulesets
                elif method == 'POST':
                    created = dict(payload, id=len(self.rulesets) + 1)
                    self.rulesets.append(created)
                    result = created
                else:
                    raise AssertionError(args)
            else:
                resource = endpoint.split('/')[3].split('?')[0]
                target = {'milestones': self.milestones, 'labels': self.labels, 'issues': self.issues}[resource]
                if method == 'GET':
                    result = target
                    query = parse_qs(urlparse(endpoint).query)
                    if resource == 'issues' and query.get('labels'):
                        result = [row for row in target if query['labels'][0] in row.get('labels', [])]
                elif method == 'DELETE' and resource == 'labels':
                    name = unquote(urlparse(endpoint).path.rsplit('/', 1)[1]).lower()
                    target[:] = [row for row in target if row['name'].lower() != name]
                    return SimpleNamespace(returncode=0, stdout='', stderr='')
                else:
                    result = dict(payload, number=len(target) + 1)
                    if resource == 'issues': result['html_url'] = self.issue_url
                    target.append(result)
        elif args[1:3] == ['repo', 'create']:
            self.metadata = dict(self.metadata_template)
            self.metadata['private'] = '--private' in args
            result = None
        elif args[1:4] == ['config', 'get', 'git_protocol']:
            return SimpleNamespace(returncode=0, stdout='https', stderr='')
        elif args[1:3] == ['project', 'list']:
            result = {'projects': self.projects, 'totalCount': len(self.projects)}
        elif args[1:3] == ['project', 'create']:
            if self.fail_project:
                return SimpleNamespace(returncode=1, stdout='', stderr='network interrupted')
            result = {'number': 1, 'title': 'ggw-app', 'closed': False,
                      'url': 'https://github.com/users/owner/projects/1'}
            self.projects.append(result)
        elif args[1:3] == ['project', 'item-list']:
            result = {'items': self.items, 'totalCount': len(self.items)}
        elif args[1:3] == ['project', 'item-add']:
            self.items.append({'content': {'url': args[args.index('--url') + 1]}})
        elif args[1:3] == ['project', 'link']:
            number = args[3]
            owner_arg = args[args.index('--owner') + 1]
            repo_arg = args[args.index('--repo') + 1]
            if self.fail_master_link and number != '1':
                return SimpleNamespace(returncode=1, stdout='', stderr='project not found')
            self.project_links.append((owner_arg, number, repo_arg))
        elif args[1:3] == ['issue', 'view']:
            result = {'url': args[3], 'milestone': {'title': '첫 AI 작업', 'number': 1}}
        elif args[1:3] == ['pr', 'list']:
            result = self.prs
        elif args[1:3] == ['pr', 'create']:
            if self.fail_pr:
                return SimpleNamespace(returncode=1, stdout='', stderr='PR network interrupted')
            self.prs.append({'url': 'https://github.com/owner/app/pull/2', 'state': 'OPEN'})
            return SimpleNamespace(returncode=0, stdout=self.prs[0]['url'], stderr='')
        else:
            raise AssertionError(args)
        return SimpleNamespace(returncode=0, stdout=json.dumps(result) if result is not None else '', stderr='')

    def prepare(self):
        metadata = setup.preflight(self.target, 'owner/app')
        lock = w.read_json(w.ROOT / 'upstreams.lock.json')
        w.apply_templates(self.target, 'owner/app', lock)
        gate = self.target / '.github/start-check.json'
        if not gate.exists(): w.write_json(gate, {'status': 'upstreams_current', 'checked_at': w.now()})
        return metadata

    def test_real_git_initial_commit_push_and_idempotent_reuse(self):
        metadata = self.prepare()
        (self.target / '.env').write_text('SECRET=do-not-commit')
        (self.target / 'unrelated.txt').write_text('user file')
        setup.configure(self.target, 'owner/app', 'private', metadata)
        first = setup.git(self.target, 'rev-parse', 'HEAD')
        tracked = setup.git(self.target, 'ls-files').splitlines()
        self.assertIn('README.md', tracked)
        self.assertNotIn('.env', tracked)
        self.assertNotIn('unrelated.txt', tracked)
        self.assertEqual(w.read_json(self.target / 'docs/start-context.json')['status'], 'pending_research')
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertTrue(self.metadata['private'])
        self.assertEqual(setup.git(self.target, 'rev-parse', 'HEAD'), first)
        self.assertEqual([len(self.issues), len(self.milestones), len(self.projects), len(self.items)], [1, 1, 1, 1])
        setup.verify(self.target)

    def test_failed_project_creation_resumes_without_duplicate_issue(self):
        metadata = self.prepare()
        self.fail_project = True
        with self.assertRaisesRegex(ValueError, 'network interrupted'):
            setup.configure(self.target, 'owner/app', 'private', metadata)
        self.fail_project = False
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertEqual(len(self.issues), 1)
        self.assertEqual(len(self.milestones), 1)
        self.assertEqual(len(self.projects), 1)

    def test_wrong_origin_rejected_before_files_or_remote_mutation(self):
        self.target.mkdir()
        setup.git(self.target, 'init', '-b', 'main')
        setup.git(self.target, 'remote', 'add', 'origin', 'https://github.com/other/repo.git')
        with self.assertRaisesRegex(ValueError, 'origin'):
            setup.preflight(self.target, 'owner/app')
        self.assertEqual(self.calls, [])
        self.assertFalse((self.target / 'AGENTS.md').exists())

    def test_parent_repository_is_not_accidentally_committed(self):
        setup.git(self.root, 'init', '-b', 'main')
        with self.assertRaisesRegex(ValueError, '다른 Git 저장소'):
            setup.preflight(self.target, 'owner/app')
        self.assertEqual(self.calls, [])

    def test_empty_git_directory_in_parent_is_not_a_repository(self):
        (self.root / '.git').mkdir()
        self.assertIsNone(setup.preflight(self.target, 'owner/app'))

    def test_staged_user_change_is_preserved_and_blocks_setup(self):
        self.target.mkdir()
        setup.git(self.target, 'init', '-b', 'main')
        (self.target / 'private.txt').write_text('user data')
        setup.git(self.target, 'add', 'private.txt')
        with self.assertRaisesRegex(ValueError, '기존 Git 변경'):
            setup.preflight(self.target, 'owner/app')
        self.assertEqual(setup.git(self.target, 'diff', '--cached', '--name-only'), 'private.txt')
        self.assertEqual(self.calls, [])

    def test_configuration_ready_does_not_require_ai_research(self):
        with self.assertRaisesRegex(ValueError, 'GitHub 구성이 미완료'):
            setup.verify(self.target)
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        setup.verify(self.target)
        self.assertEqual(w.read_json(self.target / 'docs/start-context.json')['objective'], '')

    def test_new_repository_uses_github_default_branch(self):
        self.metadata_template['default_branch'] = 'trunk'
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertEqual(setup.git(self.target, 'branch', '--show-current'), 'trunk')
        self.prepare()

    def test_existing_repository_update_pr_resumes_and_is_reused(self):
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        main = setup.git(self.target, 'rev-parse', 'HEAD')
        (self.target / 'AGENTS.md').write_text('updated workflow')
        self.fail_pr = True
        with self.assertRaisesRegex(ValueError, 'PR network interrupted'):
            setup.publish(self.target, 'owner/app', 'main')
        branch = setup.git(self.target, 'branch', '--show-current')
        self.assertTrue(branch.startswith('chore/ggw-setup-'))
        self.fail_pr = False
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, '구성 변경 PR'):
                setup.preflight(self.target, 'owner/app')
        self.assertEqual(len(self.prs), 1)
        self.assertEqual(setup.git(self.target, 'rev-parse', 'main'), main)
        self.assertEqual(setup.git(self.target, 'status', '--porcelain'), '')
        self.prs[0]['state'] = 'MERGED'
        setup.git(self.target, 'merge', '--ff-only', branch)
        setup.git(self.target, 'push', 'origin', 'main')
        setup.git(self.target, 'branch', '-d', branch)
        setup.preflight(self.target, 'owner/app')

    def test_existing_local_feature_branch_is_not_pushed_to_new_default(self):
        self.target.mkdir()
        setup.git(self.target, 'init', '-b', 'feature-x')
        setup.git(self.target, 'commit', '--allow-empty', '-m', 'user work')
        before = setup.git(self.target, 'rev-parse', 'HEAD')
        metadata = self.prepare()
        with self.assertRaisesRegex(ValueError, '기본 브랜치'):
            setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertEqual(setup.git(self.target, 'rev-parse', 'HEAD'), before)
        self.assertEqual(setup.git(self.target, 'ls-remote', '--heads', 'origin'), '')

    def test_existing_untracked_personal_notes_are_not_published(self):
        (self.target / 'docs').mkdir(parents=True)
        (self.target / 'docs/STATE.md').write_text('personal notes')
        (self.target / 'docs/start-context.json').write_text('{"private":"user draft"}')
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        tracked = setup.git(self.target, 'ls-files').splitlines()
        self.assertNotIn('docs/STATE.md', tracked)
        self.assertNotIn('docs/start-context.json', tracked)
        self.assertEqual((self.target / 'docs/STATE.md').read_text(), 'personal notes')

    def test_existing_dependabot_configuration_is_preserved(self):
        (self.target / '.github').mkdir(parents=True)
        existing = 'version: 2\nupdates: []\n'
        (self.target / '.github/dependabot.yml').write_text(existing)
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertEqual((self.target / '.github/dependabot.yml').read_text(), existing)
        self.assertNotIn('.github/dependabot.yml', setup.git(self.target, 'ls-files').splitlines())

    def test_canonical_repository_case_does_not_break_configuration_verification(self):
        self.metadata_template['full_name'] = 'Owner/App'
        self.metadata_template['html_url'] = 'https://github.com/Owner/App'
        self.issue_url = 'https://github.com/Owner/App/issues/1'
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        setup.verify(self.target)

    def test_initial_commit_hook_failure_unstages_and_resumes(self):
        metadata = self.prepare()
        setup.git(self.target, 'init', '-b', 'main')
        hook = self.target / '.git/hooks/pre-commit'
        hook.write_text('#!/bin/sh\nexit 1\n')
        hook.chmod(0o755)
        with self.assertRaises(ValueError):
            setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertEqual(setup.git(self.target, 'diff', '--cached', '--name-only'), '')
        hook.write_text('#!/bin/sh\nexit 0\n')
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)

    def test_update_commit_failure_restores_branch_and_resumes_exact_files(self):
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        (self.target / 'AGENTS.md').write_text('updated configuration')
        hook = self.target / '.git/hooks/pre-commit'
        hook.write_text('#!/bin/sh\nexit 1\n')
        hook.chmod(0o755)
        with self.assertRaises(ValueError):
            setup.publish(self.target, 'owner/app', 'main')
        self.assertEqual(setup.git(self.target, 'diff', '--cached', '--name-only'), '')
        self.assertEqual(setup.git(self.target, 'branch', '--show-current'), 'main')
        hook.write_text('#!/bin/sh\nexit 0\n')
        setup.preflight(self.target, 'owner/app')
        with self.assertRaisesRegex(ValueError, '구성 변경 PR'):
            setup.publish(self.target, 'owner/app', 'main')

    def test_start_runs_upstream_gate_and_complete_setup_twice(self):
        standard = self.root / 'standard'
        shutil.copytree(w.ROOT / 'templates', standard / 'templates')
        lock = w.read_json(w.ROOT / 'upstreams.lock.json')
        for row in lock['sources'].values():
            row['readme_sha256'] = w.digest(b'test upstream')
        self.upstreams = lock['sources']
        w.write_json(standard / 'upstreams.lock.json', lock)
        (standard / 'review.md').write_text('test fixture review')
        w.write_json(standard / 'upstream-review.json', {
            'lock_sha256': w.lock_hash(lock), 'notes': 'review.md',
            'notes_sha256': w.digest(b'test fixture review'), 'reviewer': 'test fixture',
        })
        with patch.object(w, 'ROOT', standard), patch.object(sys, 'argv', [
                'gon-workflow', 'start', str(self.target), '--repo', 'owner/app']):
            self.assertEqual(w.main(), 0)
        self.assertFalse(self.metadata['private'])
        tracked = setup.git(self.target, 'ls-files').splitlines()
        self.assertIn('.infisical.yaml', tracked)
        self.assertIn('docs/INFISICAL.md', tracked)
        self.assertIn('.codex/config.toml', tracked)
        self.assertNotIn('.claude/settings.local.json', tracked)
        self.assertEqual(setup.git(self.target, 'check-ignore', '.claude/settings.local.json'),
                         '.claude/settings.local.json')
        self.assertEqual(setup.git(self.target, 'status', '--porcelain'), '')
        head = setup.git(self.target, 'rev-parse', 'HEAD')
        w.start(standard, self.target, 'owner/app')
        w.ready(self.target)
        self.assertEqual(setup.git(self.target, 'rev-parse', 'HEAD'), head)
        self.assertEqual(len(self.issues), 1)
        expected_ai = {row['name'] for row in w.read_json(w.ROOT / 'labels.json')['ai_standard_labels']}
        self.assertTrue(expected_ai.issubset({row['name'] for row in self.labels}))

    def test_globally_ignored_codex_config_does_not_block_publish_or_repeat(self):
        ignore = self.root / 'global-ignore'
        ignore.write_text('.codex/\n')
        self.real_run(['git', 'config', '--global', 'core.excludesFile', str(ignore)],
                      check=True, capture_output=True)
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertTrue((self.target / '.codex/config.toml').is_file())
        self.assertNotIn('.codex/config.toml', setup.git(self.target, 'ls-files').splitlines())
        head = setup.git(self.target, 'rev-parse', 'HEAD')
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertEqual(setup.git(self.target, 'rev-parse', 'HEAD'), head)

    def test_existing_gitignore_keeps_ignored_codex_config_local(self):
        self.target.mkdir()
        content = '.codex/\n.claude/settings.local.json\n'
        (self.target / '.gitignore').write_text(content)
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertEqual((self.target / '.gitignore').read_text(), content)
        self.assertTrue((self.target / '.codex/config.toml').is_file())
        self.assertNotIn('.codex/config.toml', setup.git(self.target, 'ls-files').splitlines())

    def test_new_public_repository_enables_discussions_and_main_protection(self):
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertTrue(self.metadata['delete_branch_on_merge'])
        self.assertTrue(self.metadata['has_discussions'])
        self.assertFalse(self.metadata['has_wiki'])
        self.assertEqual(self.protection['required_status_checks']['contexts'], ['configuration'])
        self.assertTrue(self.protection['enforce_admins']['enabled'])
        self.assertFalse(self.protection['allow_force_pushes']['enabled'])
        self.assertFalse(self.protection['allow_deletions']['enabled'])
        self.assertEqual(self.protection['required_pull_request_reviews']['required_approving_review_count'], 0)
        self.assertEqual(self.rulesets, [])

    def test_existing_repository_visibility_and_protection_are_preserved(self):
        self.metadata = dict(self.metadata_template)
        self.metadata['has_discussions'] = True
        self.metadata['has_wiki'] = True
        self.metadata['delete_branch_on_merge'] = False
        self.protection = {'custom_rule': 'do not overwrite'}
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertTrue(self.metadata['private'])
        self.assertTrue(self.metadata['has_wiki'])
        self.assertTrue(self.metadata['delete_branch_on_merge'])
        self.assertEqual(self.protection, {'custom_rule': 'do not overwrite'})
        self.assertEqual(self.repo_patches, [{'delete_branch_on_merge': True}])
        self.assertEqual(self.rulesets, [])

    def test_protection_failure_is_not_success_and_retry_reuses_resources(self):
        metadata = self.prepare()
        self.fail_protection = True
        with self.assertRaisesRegex(ValueError, '503'):
            setup.configure(self.target, 'owner/app', 'public', metadata)
        self.fail_protection = False
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertEqual([len(self.issues), len(self.milestones), len(self.projects)], [1, 1, 1])
        self.assertIsNotNone(self.protection)

    def test_mismatched_protection_readback_remains_failed_on_retry(self):
        self.corrupt_protection = True
        for _ in range(2):
            metadata = self.prepare()
            with self.assertRaisesRegex(ValueError, '보호 설정'):
                setup.configure(self.target, 'owner/app', 'public', metadata)

    def test_successful_default_cleanup_preserves_user_recreated_label_on_repeat(self):
        self.labels.append({'name': 'bug', 'color': 'd73a4a', 'description': 'default'})
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertFalse(any(row['name'] == 'bug' for row in self.labels))
        custom = {'name': 'bug', 'color': '123456', 'description': '사용자가 다시 만든 분류'}
        self.labels.append(custom)
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertIn(custom, self.labels)

    def test_legacy_creation_receipt_does_not_overwrite_repository_choices(self):
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        w.write_json(setup.receipt_file(self.target), {'created_repository': True})
        self.metadata.update(has_discussions=False, has_wiki=True, delete_branch_on_merge=False)
        self.protection = None
        self.labels.append({'name': 'bug', 'color': '123456', 'description': '기존 분류'})
        self.repo_patches.clear()
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertFalse(self.metadata['has_discussions'])
        self.assertTrue(self.metadata['has_wiki'])
        self.assertTrue(self.metadata['delete_branch_on_merge'])
        self.assertEqual(self.repo_patches, [{'delete_branch_on_merge': True}])
        self.assertIsNone(self.protection)
        self.assertEqual([row['name'] for row in self.rulesets], ['protect-default-branch'])
        self.assertTrue(any(row['name'] == 'bug' for row in self.labels))

    def test_recreated_remote_does_not_reuse_previous_settings_completion(self):
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.metadata = None
        self.labels[:] = [{'name': 'bug', 'color': 'd73a4a', 'description': 'default'}]
        self.issues.clear()
        self.milestones.clear()
        self.items.clear()
        self.protection = None
        setup.git(self.bare, 'update-ref', '-d', 'refs/heads/main')
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertTrue(self.metadata.get('delete_branch_on_merge'))
        self.assertTrue(self.metadata['has_discussions'])
        self.assertIsNotNone(self.protection)
        self.assertFalse(any(row['name'] == 'bug' for row in self.labels))

    def test_start_creates_ai_standard_labels_and_preserves_existing_ones(self):
        expected = {row['name']: row for row in w.read_json(w.ROOT / 'labels.json')['ai_standard_labels']}
        self.labels[:] = [
            {'name': 'Status:Blocked', 'color': '123456', 'description': '기존 차단'},
            {'name': 'PRIO:HIGH', 'color': '654321', 'description': '기존 높음'},
        ]
        self.metadata = dict(self.metadata_template)
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        by_lower = {row['name'].lower(): row for row in self.labels}
        for name, spec in expected.items():
            self.assertIn(name.lower(), by_lower)
            if name in ('status:blocked', 'prio:high'):
                continue
            self.assertEqual(by_lower[name.lower()]['color'], spec['color'])
            self.assertEqual(by_lower[name.lower()]['description'], spec['description'])
        self.assertEqual(by_lower['status:blocked']['name'], 'Status:Blocked')
        self.assertEqual(by_lower['status:blocked']['color'], '123456')
        self.assertEqual(by_lower['prio:high']['name'], 'PRIO:HIGH')
        self.assertEqual(by_lower['prio:high']['color'], '654321')
        self.assertFalse(any('--force' in call for call in self.calls))

    def test_new_repo_disables_empty_wiki_but_repeat_and_existing_preserve_wiki(self):
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertFalse(self.metadata['has_wiki'])
        self.assertTrue(self.metadata['delete_branch_on_merge'])
        self.assertTrue(self.metadata['has_discussions'])

        # 사용자가 이후 Wiki를 다시 켠 경우 재실행해도 보존된다.
        self.metadata['has_wiki'] = True
        self.repo_patches.clear()
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata)
        self.assertTrue(self.metadata['has_wiki'])
        self.assertEqual(self.repo_patches, [])

    def test_existing_public_repo_applies_safety_ruleset_only_when_unprotected(self):
        self.metadata = dict(self.metadata_template, private=False, has_wiki=True, delete_branch_on_merge=True)
        # tag ruleset만 있을 때는 기본 브랜치 안전 Ruleset을 적용한다.
        self.rulesets = [{'id': 99, 'name': 'protect-tags', 'target': 'tag', 'enforcement': 'active'}]
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertTrue(self.metadata['has_wiki'])
        self.assertEqual(self.repo_patches, [])
        created = [row for row in self.rulesets if row['name'] == 'protect-default-branch']
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]['conditions']['ref_name']['include'], ['refs/heads/main'])
        self.assertEqual(created[0]['rules'], [{'type': 'deletion'}, {'type': 'non_fast_forward'}])

    def test_existing_public_repo_with_existing_ruleset_is_not_overwritten(self):
        self.metadata = dict(self.metadata_template, private=False, has_wiki=True, delete_branch_on_merge=True)
        self.rulesets = [{'id': 10, 'name': 'main-pr-and-ci', 'target': 'branch', 'enforcement': 'active'}]
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'public', metadata)
        self.assertEqual([row['name'] for row in self.rulesets], ['main-pr-and-ci'])

    def test_configure_rulesets_skips_private_and_http_403_without_aborting(self):
        self.metadata = dict(self.metadata_template, private=True)
        private_res = setup.configure_rulesets('owner/app', metadata=self.metadata)
        self.assertEqual(private_res['status'], 'skipped')
        self.assertEqual(private_res['reason'], 'private_repository')

        self.metadata = dict(self.metadata_template, private=False)
        self.fail_rulesets = 'gh: Upgrade to GitHub Pro or make this repository public (HTTP 403)'
        forbidden_res = setup.configure_rulesets('owner/app', metadata=self.metadata)
        self.assertEqual(forbidden_res['status'], 'skipped')
        self.assertEqual(forbidden_res['reason'], 'forbidden')

        self.fail_rulesets = None
        self.fail_protection = True
        self.fail_protection_code = 'HTTP 403 Forbidden'
        prot_403 = setup.configure_rulesets('owner/app', metadata=self.metadata)
        self.assertEqual(prot_403['status'], 'skipped')
        self.assertEqual(prot_403['reason'], 'forbidden')

        self.fail_protection_code = 'HTTP 503'
        with self.assertRaisesRegex(ValueError, '503'):
            setup.configure_rulesets('owner/app', metadata=self.metadata)

    def test_master_project_linking_succeeds_and_warns_safely_on_missing_remote(self):
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata,
                        master_project='https://github.com/users/krdn/projects/26')
        self.assertIn(('krdn', '26', 'owner/app'), self.project_links)

        self.fail_master_link = True
        self.project_links.clear()
        metadata = self.prepare()
        setup.configure(self.target, 'owner/app', 'private', metadata, master_project='krdn/26')
        self.assertNotIn(('krdn', '26', 'owner/app'), self.project_links)
        self.assertIn(('owner', '1', 'owner/app'), self.project_links)

    def test_start_cli_master_project_flag_env_and_invalid_spec_guard(self):
        standard = self.root / 'standard'
        shutil.copytree(w.ROOT / 'templates', standard / 'templates')
        lock = w.read_json(w.ROOT / 'upstreams.lock.json')
        for row in lock['sources'].values():
            row['readme_sha256'] = w.digest(b'test upstream')
        self.upstreams = lock['sources']
        w.write_json(standard / 'upstreams.lock.json', lock)
        (standard / 'review.md').write_text('test fixture review')
        w.write_json(standard / 'upstream-review.json', {
            'lock_sha256': w.lock_hash(lock), 'notes': 'review.md',
            'notes_sha256': w.digest(b'test fixture review'), 'reviewer': 'test fixture',
        })
        with patch.object(w, 'ROOT', standard), patch.object(sys, 'argv', [
                'gon-workflow', 'start', str(self.target), '--repo', 'owner/app', '--master-project', 'bad']):
            with self.assertRaisesRegex(ValueError, '마스터 프로젝트'):
                w.main()
        self.assertFalse(self.target.exists())
        self.assertEqual(self.calls, [])

        with patch.object(w, 'ROOT', standard), \
                patch.dict(os.environ, {'GON_WORKFLOW_MASTER_PROJECT': 'krdn/26'}), \
                patch.object(sys, 'argv', ['gon-workflow', 'start', str(self.target), '--repo', 'owner/app']):
            self.assertEqual(w.main(), 0)
        self.assertIn(('krdn', '26', 'owner/app'), self.project_links)
        self.assertFalse(self.metadata['has_wiki'])
        self.assertTrue(self.metadata['delete_branch_on_merge'])


if __name__ == '__main__':
    unittest.main()

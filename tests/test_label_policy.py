import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import github_setup as setup


class LabelPolicyTests(unittest.TestCase):
    EXPECTED_AI_LABELS = {
        'status:ready': ('0e8a16', '바로 착수 가능한 대기 작업'),
        'status:in-progress': ('1d76db', '현재 진행 중 (세션 재개 최우선 대상)'),
        'status:in-review': ('5319e7', 'PR 생성 완료, 검토·머지 대기'),
        'status:blocked': ('b60205', '외부 요인·선행 작업으로 차단됨'),
        'prio:high': ('d93f0b', '최우선 처리 대상'),
        'prio:low': ('c2e0c6', '여유 시 처리할 백로그'),
        'followup': ('fbca04', '개발 중 분리한 후속 과제'),
        'needs-decision': ('e99695', '사용자 결정 필요'),
    }

    def setUp(self):
        self.labels = {
            'bug': {'name': 'bug', 'color': 'd73a4a', 'description': "Something isn't working"},
            'good first issue': {'name': 'good first issue', 'color': '7057ff', 'description': 'Good for newcomers'},
            'team:custom': {'name': 'team:custom', 'color': '000000', 'description': '보존할 분류'},
        }
        self.usage = {}
        self.writes = []
        self.commands = []
        self.fail_get = False
        self.fail_post_on = None
        self.fail_usage = False
        self.fail_delete = False
        patcher = patch('subprocess.run', side_effect=self.process)
        patcher.start()
        self.addCleanup(patcher.stop)

    def process(self, args, **kwargs):
        self.commands.append(list(args))
        method = args[args.index('--method') + 1]
        endpoint = args[args.index('--method') + 2]
        path = urlparse(endpoint).path
        query = parse_qs(urlparse(endpoint).query)
        payload = json.loads(kwargs.get('input') or '{}')
        if method != 'GET': self.writes.append((method, endpoint))
        if path.endswith('/issues'):
            self.assertEqual(query['state'], ['all'])
            if self.fail_usage:
                return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 503')
            result = self.usage.get(query['labels'][0], [])
        elif method == 'GET':
            if self.fail_get:
                return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 403 Forbidden')
            page = int(query.get('page', ['1'])[0])
            per_page = int(query.get('per_page', ['100'])[0])
            values = list(self.labels.values())
            result = values[(page - 1) * per_page:page * per_page]
        elif method == 'POST':
            if self.fail_post_on and payload['name'].lower() == self.fail_post_on.lower():
                return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 403 Forbidden')
            self.assertNotIn(payload['name'].lower(), self.labels)
            self.labels[payload['name'].lower()] = payload
            result = payload
        elif method == 'PATCH':
            key = unquote(path.rsplit('/', 1)[1]).lower()
            existing = self.labels.pop(key)
            existing.update(name=payload['new_name'], color=payload['color'], description=payload['description'])
            self.labels[existing['name'].lower()] = existing
            result = existing
        elif method == 'DELETE':
            if self.fail_delete:
                return SimpleNamespace(returncode=1, stdout='', stderr='HTTP 503')
            self.labels.pop(unquote(path.rsplit('/', 1)[1]).lower())
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        else:
            raise AssertionError(args)
        return SimpleNamespace(returncode=0, stdout=json.dumps(result), stderr='')

    def test_new_repository_removes_unused_defaults_and_preserves_custom_labels(self):
        setup.configure_labels('owner/app', remove_defaults=True)
        self.assertNotIn('bug', self.labels)
        self.assertNotIn('good first issue', self.labels)
        self.assertIn('type:bug', self.labels)
        self.assertIn('needs:input', self.labels)
        self.assertIn('team:custom', self.labels)
        for name, (color, description) in self.EXPECTED_AI_LABELS.items():
            self.assertEqual(self.labels[name], {'name': name, 'color': color, 'description': description})
        self.assertEqual(len(self.labels), 17)
        self.assertTrue(any('good%20first%20issue' in endpoint for method, endpoint in self.writes if method == 'DELETE'))

    def test_labels_used_on_closed_issues_and_pull_requests_are_preserved(self):
        self.usage = {'bug': [{'state': 'closed'}], 'good first issue': [{'state': 'closed', 'pull_request': {}}]}
        setup.configure_labels('owner/app', remove_defaults=True)
        self.assertIn('bug', self.labels)
        self.assertIn('good first issue', self.labels)
        self.assertFalse(any(method == 'DELETE' for method, _ in self.writes))

    def test_adopted_repository_does_not_delete_its_existing_defaults(self):
        setup.configure_labels('owner/app', remove_defaults=False)
        self.assertIn('bug', self.labels)
        self.assertFalse(any(method == 'DELETE' for method, _ in self.writes))

    def test_repeat_is_noop_and_standard_metadata_is_updated_in_place(self):
        self.labels['workflow:ai'] = {'name': 'Workflow:AI', 'color': 'ffffff', 'description': 'old'}
        setup.configure_labels('owner/app', remove_defaults=True)
        self.assertEqual(self.labels['workflow:ai']['name'], 'workflow:ai')
        self.assertNotEqual(self.labels['workflow:ai']['description'], 'old')
        self.writes.clear()
        setup.configure_labels('owner/app', remove_defaults=True)
        self.assertEqual(self.writes, [])

    def test_usage_query_failure_never_deletes_a_label(self):
        self.fail_usage = True
        with self.assertRaisesRegex(ValueError, '503'):
            setup.configure_labels('owner/app', remove_defaults=True)
        self.assertIn('bug', self.labels)
        self.assertFalse(any(method == 'DELETE' for method, _ in self.writes))

    def test_delete_failure_can_resume_without_duplicate_standard_labels(self):
        self.fail_delete = True
        with self.assertRaisesRegex(ValueError, '503'):
            setup.configure_labels('owner/app', remove_defaults=True)
        self.fail_delete = False
        setup.configure_labels('owner/app', remove_defaults=True)
        self.assertEqual(len(self.labels), 17)

    def test_sync_ai_labels_creates_only_missing_8_labels_with_exact_metadata(self):
        self.labels.clear()
        result = setup.sync_ai_labels('owner/app')
        self.assertEqual(result['repo'], 'owner/app')
        self.assertFalse(result['dry_run'])
        self.assertEqual(result['skipped'], [])
        self.assertEqual(set(result['created']), set(self.EXPECTED_AI_LABELS))
        self.assertEqual(len(self.labels), 8)
        for name, (color, description) in self.EXPECTED_AI_LABELS.items():
            self.assertEqual(self.labels[name], {'name': name, 'color': color, 'description': description})
        self.assertTrue(all(method == 'POST' for method, _ in self.writes))
        self.assertFalse(any('--force' in cmd for cmd in self.commands))

    def test_sync_ai_labels_skips_existing_case_insensitively_without_overwriting(self):
        self.labels = {
            'status:blocked': {'name': 'Status:Blocked', 'color': '111111', 'description': '기존 차단 설명'},
            'prio:high': {'name': 'PRIO:HIGH', 'color': '222222', 'description': '기존 우선순위'},
            'followup': {'name': 'FollowUp', 'color': '333333', 'description': ''},
            'custom': {'name': 'custom', 'color': '444444', 'description': '사용자 라벨'},
        }
        result = setup.sync_ai_labels('owner/app')
        self.assertEqual(set(result['skipped']), {'status:blocked', 'prio:high', 'followup'})
        self.assertEqual(set(result['created']), {
            'status:ready', 'status:in-progress', 'status:in-review', 'prio:low', 'needs-decision',
        })
        self.assertEqual(self.labels['status:blocked'],
                         {'name': 'Status:Blocked', 'color': '111111', 'description': '기존 차단 설명'})
        self.assertEqual(self.labels['prio:high'],
                         {'name': 'PRIO:HIGH', 'color': '222222', 'description': '기존 우선순위'})
        self.assertEqual(self.labels['followup'],
                         {'name': 'FollowUp', 'color': '333333', 'description': ''})
        self.assertEqual(self.labels['custom'],
                         {'name': 'custom', 'color': '444444', 'description': '사용자 라벨'})
        self.assertTrue(all(method == 'POST' for method, _ in self.writes))
        self.assertFalse(any(method in ('PATCH', 'DELETE') for method, _ in self.writes))
        self.assertFalse(any('--force' in cmd for cmd in self.commands))

    def test_configure_labels_never_overwrites_existing_ai_standard_labels(self):
        self.labels['status:blocked'] = {
            'name': 'Status:Blocked', 'color': 'abcdef', 'description': '사용자 정의 차단',
        }
        self.labels['needs-decision'] = {
            'name': 'Needs-Decision', 'color': '123456', 'description': '기존 결정 대기',
        }
        setup.configure_labels('owner/app', remove_defaults=False)
        self.assertEqual(self.labels['status:blocked'], {
            'name': 'Status:Blocked', 'color': 'abcdef', 'description': '사용자 정의 차단',
        })
        self.assertEqual(self.labels['needs-decision'], {
            'name': 'Needs-Decision', 'color': '123456', 'description': '기존 결정 대기',
        })
        self.assertFalse(any(
            method == 'PATCH' and ('status%3ablocked' in endpoint.lower() or 'needs-decision' in endpoint.lower())
            for method, endpoint in self.writes
        ))

    def test_sync_ai_labels_handles_paginated_existing_labels_across_pages(self):
        self.labels = {
            f'legacy-{i:03d}': {'name': f'legacy-{i:03d}', 'color': 'ededed', 'description': ''}
            for i in range(100)
        }
        self.labels['status:ready'] = {'name': 'STATUS:READY', 'color': '000000', 'description': 'page 2'}
        self.labels['status:in-progress'] = {'name': 'status:in-progress', 'color': '111111', 'description': 'page 2'}
        self.labels['needs-decision'] = {'name': 'Needs-Decision', 'color': '222222', 'description': 'page 2'}
        result = setup.sync_ai_labels('owner/app')
        get_endpoints = [cmd[cmd.index('--method') + 2] for cmd in self.commands if cmd[cmd.index('--method') + 1] == 'GET']
        self.assertEqual(len(get_endpoints), 2)
        self.assertIn('page=1', get_endpoints[0])
        self.assertIn('page=2', get_endpoints[1])
        self.assertEqual(set(result['skipped']), {'status:ready', 'status:in-progress', 'needs-decision'})
        self.assertEqual(set(result['created']), {
            'status:in-review', 'status:blocked', 'prio:high', 'prio:low', 'followup',
        })
        self.assertEqual(self.labels['status:ready']['color'], '000000')
        self.assertEqual(self.labels['needs-decision']['name'], 'Needs-Decision')

    def test_sync_ai_labels_handles_exact_100_label_page_boundary(self):
        self.labels = {
            f'legacy-{i:03d}': {'name': f'legacy-{i:03d}', 'color': 'ededed', 'description': ''}
            for i in range(99)
        }
        self.labels['followup'] = {'name': 'followup', 'color': '999999', 'description': 'boundary'}
        result = setup.sync_ai_labels('owner/app')
        get_endpoints = [cmd[cmd.index('--method') + 2] for cmd in self.commands if cmd[cmd.index('--method') + 1] == 'GET']
        self.assertEqual(len(get_endpoints), 2)
        self.assertEqual(result['skipped'], ['followup'])
        self.assertEqual(len(result['created']), 7)
        self.assertEqual(self.labels['followup']['color'], '999999')

    def test_sync_ai_labels_dry_run_performs_no_writes(self):
        self.labels = {'status:ready': {'name': 'status:ready', 'color': '0e8a16', 'description': 'ok'}}
        result = setup.sync_ai_labels('owner/app', dry_run=True)
        self.assertTrue(result['dry_run'])
        self.assertEqual(result['created'], [])
        self.assertEqual(result['skipped'], ['status:ready'])
        self.assertEqual(len(result['would_create']), 7)
        self.assertEqual(self.writes, [])

    def test_sync_ai_labels_errors_are_clear_and_resumable(self):
        with self.assertRaisesRegex(ValueError, 'OWNER/REPO'):
            setup.sync_ai_labels('invalid-repo')
        self.fail_get = True
        with self.assertRaisesRegex(ValueError, '기존 라벨 목록 조회 실패'):
            setup.sync_ai_labels('owner/app')
        self.fail_get = False
        self.fail_post_on = 'prio:high'
        with self.assertRaisesRegex(ValueError, 'AI 표준 라벨 생성 실패.*prio:high'):
            setup.sync_ai_labels('owner/app')
        self.fail_post_on = None
        result = setup.sync_ai_labels('owner/app')
        self.assertIn('prio:high', result['created'])
        self.assertIn('status:ready', result['skipped'])
        self.writes.clear()
        second = setup.sync_ai_labels('owner/app')
        self.assertEqual(second['created'], [])
        self.assertEqual(len(second['skipped']), 8)
        self.assertEqual(self.writes, [])

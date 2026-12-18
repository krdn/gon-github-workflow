#!/usr/bin/env python3
"""CI 명령을 실행하고 통과·실패 요약을 GITHUB_STEP_SUMMARY에 기록한다."""
import argparse
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

UNITTEST_FAIL_RE = re.compile(r'^(FAIL|ERROR):\s+(.+?)\s+\(([^)]+)\)\s*$')
PYTEST_FAIL_RE = re.compile(r'^FAILED\s+(\S+)(?:\s+-\s+.*)?$')
UNITTEST_RAN_RE = re.compile(r'^Ran\s+(\d+)\s+tests?\s+in\s+([0-9.]+s)\s*$')
UNITTEST_RESULT_RE = re.compile(r'^(OK(?:\s+\([^)]+\))?|FAILED\s+\([^)]+\))\s*$')
UNITTEST_DIVIDER_RE = re.compile(r'^={10,}$')


def parse_test_output(output):
    """테스트 출력에서 실행 요약과 실패 테스트 목록을 추출한다."""
    failures = []
    seen = set()
    ran_line = None
    result_line = None
    for raw in output.splitlines():
        line = raw.strip()
        match = UNITTEST_FAIL_RE.match(line)
        if match:
            kind, method, scope = match.groups()
            label = f'{method} ({scope})'
            if label not in seen:
                seen.add(label)
                failures.append({'runner': 'unittest', 'kind': kind, 'method': method,
                                 'scope': scope, 'label': label})
            continue
        match = PYTEST_FAIL_RE.match(line)
        if match:
            nodeid = match.group(1)
            if nodeid not in seen:
                seen.add(nodeid)
                failures.append({'runner': 'pytest', 'kind': 'FAILED', 'method': nodeid,
                                 'scope': '', 'label': nodeid})
            continue
        if UNITTEST_RAN_RE.match(line):
            ran_line = line
        elif UNITTEST_RESULT_RE.match(line):
            result_line = line
    summary_parts = [part for part in (ran_line, result_line) if part]
    return {
        'failures': failures,
        'summary_line': ' — '.join(summary_parts) if summary_parts else None,
    }


def extract_error_tail(output, *, tail_lines=40, max_chars=8000):
    """실패 원인을 빠르게 확인할 수 있도록 핵심 오류 tail을 추출한다."""
    lines = output.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return '(출력 없음)'
    divider_idx = next((idx for idx, line in enumerate(lines) if UNITTEST_DIVIDER_RE.match(line.strip())), None)
    relevant = lines[divider_idx:] if divider_idx is not None else lines
    if len(relevant) > tail_lines:
        relevant = relevant[-tail_lines:]
    text = '\n'.join(relevant)
    if len(text) > max_chars:
        text = '...(앞부분 생략)...\n' + text[-(max_chars - 20):]
    return text


def _markdown_fence(text):
    longest = 0
    for match in re.finditer(r'~+', text):
        longest = max(longest, len(match.group(0)))
    return '~' * max(4, longest + 1)


def suggest_repro_command(command, failures):
    """실패한 첫 테스트를 바로 재현할 수 있는 단축 명령을 생성한다."""
    if not failures:
        return None
    first = failures[0]
    if first['runner'] == 'unittest':
        method = first['method'].split()[0]
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', method):
            return None
        start_dir = 'tests'
        if '-s' in command:
            idx = command.index('-s')
            if idx + 1 < len(command):
                start_dir = command[idx + 1]
        return shlex.join(['python3', '-m', 'unittest', 'discover', '-s', start_dir, '-k', method, '-v'])
    if first['runner'] == 'pytest':
        return shlex.join(['pytest', first['method']])
    return None


def render_summary(name, command, exit_code, output, *, repro=None, tail_lines=40, max_chars=8000):
    """GITHUB_STEP_SUMMARY에 기록할 Markdown 요약을 렌더링한다."""
    repro_cmd = repro or shlex.join(command)
    parsed = parse_test_output(output)
    if exit_code == 0:
        non_empty = [line.strip() for line in output.splitlines() if line.strip()]
        result_text = parsed['summary_line'] or (non_empty[-1] if non_empty else '종료 코드 0')
        return '\n'.join([
            f'### ✅ {name} — 통과',
            '',
            f'- 명령: `{repro_cmd}`',
            f'- 결과: {result_text}',
            '',
            '',
        ])

    lines = [
        f'### ❌ {name} — 실패 (exit {exit_code})',
        '',
        f'- 재현 명령: `{repro_cmd}`',
    ]
    focused = suggest_repro_command(command, parsed['failures'])
    if focused and focused != repro_cmd:
        lines.append(f'- 개별 재현: `{focused}`')
    if parsed['summary_line']:
        lines.append(f'- 결과: {parsed["summary_line"]}')
    failures = parsed['failures']
    if failures:
        limit = 20
        lines.append(f'- 실패 테스트 ({len(failures)}건):')
        for item in failures[:limit]:
            lines.append(f'  - `{item["label"]}`')
        if len(failures) > limit:
            lines.append(f'  - ... 외 {len(failures) - limit}건')
    tail = extract_error_tail(output, tail_lines=tail_lines, max_chars=max_chars)
    fence = _markdown_fence(tail)
    lines.extend([
        f'- 핵심 오류 (tail {tail_lines}줄):',
        '',
        f'{fence}text',
        tail,
        fence,
        '',
        '',
    ])
    return '\n'.join(lines)


def run_and_summarize(name, command, *, summary_file=None, repro=None, tail_lines=40, max_chars=8000):
    """명령을 실행해 실시간으로 출력하고 요약을 summary_file에 추가한다."""
    if not command:
        raise ValueError('실행할 명령이 비어 있습니다.')
    chunks = []
    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors='replace',
        )
        assert process.stdout is not None
        for line in process.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            chunks.append(line)
        exit_code = process.wait()
    except OSError as error:
        message = f'{command[0]}: {error}\n'
        sys.stderr.write(message)
        chunks.append(message)
        exit_code = 127

    output = ''.join(chunks)
    markdown = render_summary(
        name, command, exit_code, output,
        repro=repro, tail_lines=tail_lines, max_chars=max_chars,
    )
    if summary_file:
        target = Path(summary_file)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('a', encoding='utf-8') as stream:
            stream.write(markdown)
    return exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', help='요약에 표시할 검사 이름')
    parser.add_argument('--repro', help='요약에 표시할 재현 명령 (미지정 시 실행 명령 사용)')
    parser.add_argument('--summary-file', default=os.environ.get('GITHUB_STEP_SUMMARY', ''),
                        help='요약을 추가할 파일 경로 (기본값: GITHUB_STEP_SUMMARY)')
    parser.add_argument('--tail-lines', type=int, default=40, help='실패 시 포함할 오류 tail 최대 줄 수')
    parser.add_argument('--max-chars', type=int, default=8000, help='실패 tail 최대 문자 수')
    parser.add_argument('command', nargs=argparse.REMAINDER, help='실행할 명령 (`--` 뒤에 전달)')
    args = parser.parse_args(argv)
    command = list(args.command)
    if command and command[0] == '--':
        command = command[1:]
    if not command:
        parser.error('실행할 명령을 `--` 뒤에 지정하세요.')
    name = args.name or shlex.join(command)
    return run_and_summarize(
        name,
        command,
        summary_file=args.summary_file or None,
        repro=args.repro,
        tail_lines=args.tail_lines,
        max_chars=args.max_chars,
    )


if __name__ == '__main__':
    sys.exit(main())

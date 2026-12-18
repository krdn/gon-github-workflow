---
name: gon-github-workflow
description: 새 대화에서 gon-workflow를 쓰는 저장소의 기존 GitHub 작업을 이어갈 때만 사용한다. 이슈와 작업 문서를 원격 기록과 대조해 다음 행동을 정한다.
---

# 새 대화에서 GitHub 작업 이어가기

1. 저장소의 `AGENTS.md`와 `docs/STATE.md`에서 사용자가 지정한 작업을 찾는다. 지정이 없으면 STATE의 현재 작업을 따른다. 작업 문서에 기준 이슈의 정확한 GitHub URL이 있는지 확인하고, 거기에 적힌 필수 자료부터 읽는다.
2. 저장소 루트에서 다음 명령으로 원격 기록을 확인한다. 실제 이슈 URL과 작업 파일 경로를 넣고, 별도 설계마다 `--plan <파일>`, 관련 PR마다 `--pr <URL>`을 붙인다.

   ```sh
   gon-workflow resume . --issue "$issue_url" --task "$task_file"
   ```

3. 결과의 이슈 상태와 선행 이슈 종료 사유, 관련 PR의 병합 상태·대상 커밋·CI를 작업 문서와 대조한다. 누락된 PR이나 비어 있는 CI는 직접 조회한다(`gh ... -R <owner/repo>` 또는 `gh api repos/<owner/repo>/...`로 저장소 명시). 완료 조건과 대조해 이미 끝난 일은 건너뛰고 승인된 범위의 다음 작업부터 진행한다.

기준 이슈가 이미 닫혔으면 종료 사유와 연결된 후속 이슈를 확인한다. 미커밋 변경이나 원격 SHA 차이로 검사가 멈추면 기존 작업을 보존하고 브랜치·커밋과 이슈·PR을 읽기 전용으로 대조한다. 확인한 사실과 남은 차이를 밝힌다. `resume`은 기록을 조회한다. 새 세션 생성, 사용자 수용, 거래·배포 승인은 각각 별도 근거로 확인한다.

## AI 표준 라벨 규약 (8개)

- 상태 (`status:*`, 이슈당 1개만 유지):
  - `status:ready` (`0e8a16`) — 바로 착수 가능한 대기 작업
  - `status:in-progress` (`1d76db`) — 현재 진행 중 (세션 재개 최우선 대상)
  - `status:in-review` (`5319e7`) — PR 생성 완료, 검토·머지 대기
  - `status:blocked` (`b60205`) — 외부 요인·선행 작업으로 차단됨
- 우선순위·분류:
  - `prio:high` (`d93f0b`) — 최우선 처리 대상
  - `prio:low` (`c2e0c6`) — 여유 시 처리할 백로그
  - `followup` (`fbca04`) — 개발 중 분리한 후속 과제
  - `needs-decision` (`e99695`) — 사용자 결정 필요
- **재개 시 확인**: `gh issue list -R <owner/repo> --state open`으로 `status:in-progress`(최우선) → `status:blocked`·`needs-decision` → `prio:high`·`followup` 순으로 진행 중·차단·결정 대기·후속 이슈를 함께 점검한다.
- **상태 전환**: 작업 단계가 바뀔 때 `status:*` 라벨은 상호 배타적으로 갱신한다(이전 `status:*`를 제거하고 새 `status:*` 하나만 유지).
- **누락 보충**: 저장소에 표준 라벨이 없으면 `gon-workflow sync-labels --repo <owner/repo>`로 보충한다. 직접 보충할 때도 기존 라벨 전체를 먼저 조회해 누락된 것만 생성하며, `--force`로 기존 라벨의 색상·설명을 덮어쓰거나 삭제하지 않는다.

## 통합 보드·관계·CI 요약 규약

- **전 저장소 통합 큐**: `Gon AI Work Queue` (#26, `PVT_kwHOAFQaJs4BwRMP`, `https://github.com/users/krdn/projects/26`, Status: `Todo / In Progress / In Review / Blocked / Done`, Priority: `High / Normal / Low`). `gon-workflow start`·`upgrade` 시 `--master-project` 또는 `GON_WORKFLOW_MASTER_PROJECT` 환경변수로 `gh project link`를 연결한다(미지정·원격 프로젝트 부재 시 경고만 남기고 건너뜀).
- **작업 분해·차단 추적**: 큰 작업 분할과 선행 차단은 GitHub 네이티브 `sub_issues`(`POST repos/<owner>/<repo>/issues/<parent>/sub_issues`)와 `blocked_by`(`POST repos/<owner>/<repo>/issues/<issue>/dependencies/blocked_by`) API를 우선 사용하고, `followup`·`status:blocked` 라벨과 함께 관리한다.
- **저장소 안전 기본값**: `start`·`upgrade`는 `delete_branch_on_merge: true`를 비파괴로 보장한다. 빈 Wiki 비활성화(`has_wiki: false`)는 `start`에서 새로 생성한 저장소에만 적용하며 기존 저장소의 Wiki는 보존한다. 공개 저장소에 기존 브랜치 보호/Ruleset이 전혀 없을 때만 `protect-default-branch`(`deletion`·`non_fast_forward`) 안전 Ruleset을 적용한다(비공개·HTTP 403은 경고 후 스킵, 기존 `main-pr-and-ci` 등 보호 규칙은 덮어쓰지 않음).
- **CI 실패 확인 우선 원칙**: CI가 실패하면 수천 줄 원시 로그를 긁기 전에 GitHub Actions Job Summary(`$GITHUB_STEP_SUMMARY`에 기록된 실패 테스트명·핵심 오류 tail·재현 명령)부터 확인한다.

# GitHub 개발 운영

기준 저장소: https://github.com/krdn/gon-github-workflow
표준 원본: https://github.com/krdn/gon-github-workflow

## 시작

`gon-workflow start . --repo krdn/gon-github-workflow`는 중앙 main을 갱신하고 원본 버전을 조회한다.
변경 후보가 있으면 중앙 저장소에서 `upgrade`, 영향 검토, 테스트, 독립 리뷰 기록(record-review), PR CI·merge를 먼저 완료한다.
인터넷 오류는 최신 확인 성공이 아니다. 오류를 해결한 뒤 다시 실행한다.

start가 Git 초기화, 원격 저장소, 첫 이슈·Milestone·Project 연결, 구성 커밋·푸시를 수행한다.
새 저장소는 기본 public이며 필요할 때 `--visibility private`을 지정할 수 있다. 기존 공개 범위는 보존한다.
`--master-project` 또는 `GON_WORKFLOW_MASTER_PROJECT` 환경변수를 지정하면 전 저장소 통합 큐(`Gon AI Work Queue` #26, `PVT_kwHOAFQaJs4BwRMP`) 등 마스터 Project를 `gh project link`로 함께 연결한다(미지정·원격 프로젝트 부재 시 경고만 남기고 건너뜀).
`gon-workflow ready .`로 원격 커밋과 연결을 확인한다. URL은 `.github/project-setup.json`에 있다.

AI 조사·계획·구현은 구성 완료 후 이 프로젝트에서 별도로 요청한다.
그때 `docs/start-context.json`에 목표, 공식 출처와 확인 내용, 기술 선택, 실제 checked_at을 기록한다.
status를 reviewed로 바꾸고 `gon-workflow implementation-ready .`로 24시간 이내 조사 기록을 확인한다.
이 검사는 출처의 진실성·기술 호환성·AI 실행 성공을 증명하지 않는다.
첫 이슈의 목표를 구체화하고, 큰 작업과 선행 차단은 GitHub 네이티브 `sub_issues`·`blocked_by` API를 우선 사용해 `followup`·`status:blocked` 라벨과 함께 관리한다.
이슈 작성에는 구조화된 YAML Issue Forms(`ai-task.yml`·`bug-report.yml`, 기존 `task.yml` 호환 유지)를 사용한다.
이슈에는 type:feature·type:bug·type:docs·type:research·type:maintenance 중 맞는 종류를 붙인다.
AI 작업 기억·재개에는 상호 배타 상태 라벨(`status:ready`·`status:in-progress`·`status:in-review`·`status:blocked`)과 `prio:high`·`prio:low`·`followup`·`needs-decision`을 함께 사용한다(`priority:high`·`needs:input`·`workflow:ai` 보조 라벨 병행 가능). 일반 진행 보기와 전 저장소 큐는 저장소 Project 및 `Gon AI Work Queue`(#26, `PVT_kwHOAFQaJs4BwRMP`)를 함께 활용한다.
`start`·`upgrade`는 원격 저장소에 `delete_branch_on_merge: true`를 비파괴로 적용한다. 신규 생성 저장소에는 빈 Wiki 비활성화(`has_wiki: false`)를 함께 적용해 문서를 `docs/`로 단일화하며, 기존 저장소의 Wiki는 보존한다.
새 공개 저장소의 main은 PR·configuration 검사·리뷰 대화 해결을 요구하며 강제 푸시·삭제를 차단한다. 기존 공개 저장소에 브랜치 보호·Ruleset이 전혀 없을 때는 `protect-default-branch`(`deletion`·`non_fast_forward`) 안전 Ruleset만 추가하며, 기존 `main-pr-and-ci` 등 보호/Ruleset은 덮어쓰지 않고 비공개 저장소·HTTP 403은 경고 후 건너뛴다.

## 비밀정보와 인프라 접근

기본 플랫폼은 **Infisical**이다. 앱·AI 키는 Secrets Management, 인증서는 Certificate Management, 권한 접근은 PAM을 사용한다.
[연결과 운영](INFISICAL.md)에 따라 인스턴스·프로젝트를 연결하고 최소 권한·환경 분리·OIDC를 적용한다.
생성된 `.infisical.yaml`은 연결 전 설정이며 기존 YAML/JSON과 사용자 수정은 보존한다. `ready`는 Infisical 실연결을 검사하지 않는다.

## GitHub 기록과 세션 시작

모든 계획된 설계·구현은 GitHub 이슈에 범위·완료 조건을 먼저 기록하고, 설계·작업 파일을 커밋·푸시해 원격 링크로 연결한다. 대화나 로컬 파일만을 작업 기준으로 삼지 않는다.
새 세션은 `gon-workflow resume <경로> --issue URL --task docs/tasks/N-task.md`로 원격 기록을 확인한다. 별도 설계는 `--plan`, 관련 PR은 `--pr`로 모두 지정한다. 같은 세션에서 계속할 때도 이슈·문서·검증 기록을 갱신한다.
필요한 추가 개선은 현재 목표와의 관계·완료 조건을 먼저 기록하고 범위 안에서 구현한다. 독립 기능은 후속 이슈로 분리한다. 이슈 등록은 거래·배포·삭제 등 별도 실행 승인을 뜻하지 않는다.

단순 질의에는 이슈를 만들지 않는다. 작은 변경은 기존 이슈의 체크리스트와 짧은 작업 기록을 재사용한다. 설계 PR은 후속 구현 이슈를 자동 종료하지 않는다.

```bash
gon-workflow resume . --issue https://github.com/krdn/gon-github-workflow/issues/N \
  --task docs/tasks/N-task.md --plan docs/plans/feature.md \
  --pr https://github.com/krdn/gon-github-workflow/pull/P
```

`--plan`·`--pr`은 반복 가능하다. 별도 설계가 없으면 작업 파일에 계획을 기록한다. 이슈와 작업 파일의 정확한 이슈 URL, STATE·작업·지정 설계의 로컬/커밋/원격 일치, native 선행 관계, 지정 PR/CI를 확인한다. 새 세션을 실제 생성하지 않는다. JSON의 미지정·빈 CI·실패를 성공으로 해석하지 않는다.

명령 성공은 기록 확인이다. 선행 이슈의 not_planned 종료·열린 상태, PR 미통합·head 불일치, CI 실패/대기, 사용자 승인·소유권을 판단한 뒤 해당 범위의 다음 행동을 정한다. CI 실패 수정은 같은 이슈로 진행할 수 있다. 문서의 충분성이나 지정하지 않은 PR까지 검사하지 않는다.

미커밋·미푸시·원격 불일치·조회 실패이면 자동 stash/삭제/재초기화하지 않는다. 소유권을 확인하고 변경을 보존한 뒤 기록을 갱신한다. clean 체크아웃에서 확인하는 경우 작업 중인 다른 worktree의 미커밋 변경은 별도로 보고한다. 검증 시각 이후의 변경도 착수 전에 확인한다.

## 작업

1. 이슈: 목표·수용 기준·범위·검증 방법을 기록한다.
2. 큰 기능: `docs/`에 명세와 계획을 쓰고 이슈에서 연결한다.
3. 버그: 재현 → 원인 → 수정 → 원래 증상 재검증을 구분한다.
4. 작업 브랜치와 PR에서 구현하고 CI·필요한 리뷰를 확인한다. CI 실패 시 원시 로그 전체를 긁기 전에 Actions Job Summary(`$GITHUB_STEP_SUMMARY`에 기록된 실패 테스트명·핵심 오류 tail·재현 명령)를 먼저 확인한다.
5. 배포: 프로젝트의 실제 Actions·Environment·Release 경로를 사용한다.
6. 마무리: 변경 SHA, 검사 결과, 이슈/PR/배포 링크와 다음 행동을 요약한다.

작은 수정에 전체 명세 절차를 강제하지 않는다. 앱 검증·배포 명령은 실제 스택에 맞게 구성한다.
동작하지 않은 배포 workflow나 빈 성공 job을 완료 증거로 삼지 않는다.

## 인수인계

`docs/STATE.md`는 12,000자 이내로 유지하고 상세 로그는 이슈·PR·Actions로 연결한다.
목표 / 확정 결정 / 완료·미완료 / 실패한 시도 / 검증 근거 / 다음 행동을 기록한다.
커밋·푸시한 뒤 `gon-workflow handoff . --issue https://github.com/krdn/gon-github-workflow/issues/N`으로 이슈에 전달한다.
선택 작업은 `--task docs/tasks/N-task.md`로 지정하고 `--dry-run`으로 게시 없이 확인한다.
명령은 Git·원격 파일·댓글 내용을 대조해 커밋 고정 링크를 전달한다. 세션을 생성하거나 실행하지 않는다.
작업 분할·선행 완료·사용자 수용·새 대화 전환 기준은 [생성 워크플로의 세션 절차](../templates/docs/WORKFLOW.md#세션별-작업과-재개)를 따른다.
다음 AI는 최신 원격 기록을 읽고 실제 코드·CI 상태를 확인한다. 요약만 믿고 완료를 선언하지 않는다.

## 업데이트와 복구

다음 신규 시작 또는 명시적인 표준 갱신 때 `start`를 다시 실행한다.
사용자가 수정한 관리 파일이 있으면 전체 적용을 중단한다. diff를 검토해 별도 PR에서 통합한다.
`workflow-state.json`의 해시만 고쳐 충돌을 숨기지 않는다.
이전 버전 복구는 적용 PR을 revert하고 해당 중앙 revision과 lock을 함께 복구한다.
오래된 원본을 사용하는 예외는 근거와 만료 조건을 이슈에 기록하며, 최신 확인으로 표시하지 않는다.

## 협업과 GitHub 기능

Buzz 에이전트: `ggw-<project>-<role>`, 채널: `ggw-<project>-<topic>`.
역할: coordinator, researcher, implementer, reviewer. 동일 파일 소유권을 겹치지 않는다.
설계 탐색은 Discussions, 확정 결정은 docs, 실행은 Issues, 상태는 Projects, 통합은 PR로 연결한다.
Buzz 응답은 이슈로 옮기고 생성 초안과 실제 저장·응답 확인을 구분한다.
Packages·Pages·배포는 제품에 해당할 때 구성하고, 미적용 사유는 `.github/project-management.md`에 남긴다.

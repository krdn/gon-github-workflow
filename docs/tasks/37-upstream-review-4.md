# 작업: 공통 upstream 4종 검토 및 잠금 갱신

기준 이슈: https://github.com/krdn/gon-github-workflow/issues/37

- 상태: 검증 대기 (직접 점검 완료, 독립 외부 리뷰 미완료로 `record-review` 미실행 · Draft PR 유지)
- 목표·완료 조건: `gon-workflow start`를 차단하는 미반영 upstream 4종(`claude-code-action`, `gh-aw`, `gsd-core`, `spec-kit`)의 공식 변경·호환성·보안 영향을 검토하고, 정식 절차(`upgrade` → 영향 검토 → 테스트 → 독립 리뷰 → `record-review` → `validate --reviewed`)로 최신 `main` 기준 Draft PR을 준비한다.
- 허용된 작업·제외 범위:
  - 허용: 4종 공식 근거 조사, 정식 `upgrade` 및 최소 반영, 격리 환경·단위 테스트 직접 점검, 검토용 Draft PR 개설 및 원격 CI 확인.
  - 제외: `main` 직접 변경·병합, 기존 초안 PR #29 임의 종료·수정·승인, 강제 푸시, 타 모델·제공자 자동 대체, `record-review` 형식 실행, 전역 설치본 교체, 외부 프로젝트 초기화.
- 선행 작업·의존관계: 기존 초안 [PR #29](https://github.com/krdn/gon-github-workflow/pull/29)는 2026-11-17 자동 생성된 2종(`claude-code-action` `cc98b3ae`, `spec-kit` `v1.4.1`) 후보로 `main`보다 뒤처져 있다. PR #29는 유지하고 본 Draft PR에서 관계를 명시한다.
- 이슈 / PR: [#37](https://github.com/krdn/gon-github-workflow/issues/37) / Draft PR (이 브랜치로 개설)
- 작업 브랜치 / 마지막 확인 SHA: `krdn/review-workflow-upstreams` (기준 `origin/main` `e618dc8`)

## 먼저 읽을 자료

- `docs/upstream-update.md` (4종 영향 검토 전문)
- `docs/review.md` (`2026-12-24 원본 갱신` 절)
- `upstreams.lock.json`, `upstream-review.json`
- `scripts/workflow.py` (`SOURCES`, `refresh`, `prepare_project`, `record_review`, `validate_review`)
- `bin/gon-workflow` (시작 시 중앙 `main` fast-forward 동작)

## 현재 결과

- 완료한 변경:
  - 변경 전 차단 재현 확인 (`check` exit 2, 격리 임시 경로 `prepare_project`에서 4종 미반영 차단).
  - 정식 `python3 -B scripts/workflow.py upgrade`로 `upstreams.lock.json`을 4종 최신 정식 릴리스·고정 SHA로 갱신 (`ccpm` 변경 없음, 중앙 저장소 라벨/기본설정/Ruleset 변경 없음).
  - 4종 각각의 공식 릴리스·compare·README diff와 권한·공급망·기본 동작 영향을 `docs/upstream-update.md`에 기록.
  - 직접 점검 결과와 독립 외부 리뷰 미완료·`record-review` 미실행·`validate --reviewed` 차단 상태를 `docs/review.md`에 기록.
- 검사 명령·결과:
  - `python3 -B -m unittest discover -s tests -v`: 122/122 PASS.
  - `python3 -B scripts/workflow.py check`: 종료코드 0 (`{"changed": []}`).
  - `python3 -B scripts/workflow.py validate`: 잠금 형식 검증 PASS.
  - `python3 -B scripts/workflow.py validate --reviewed`: 의도대로 FAIL (`원본 버전에 대한 영향 검토가 미완료입니다.`, `record-review` 미실행 상태).
  - 격리 임시 환경 검증: 미검토 차단, 리뷰 바인딩 시 실네트워크 `prepare_project` 초기화 성공, 사용자 설정 보존·관리 파일 충돌 차단, 4종 SHA/README 드리프트 검출 및 차단 모두 PASS.
  - 상대 링크 검사 및 `git diff --check` PASS.
- 미검증·남은 작업:
  - **차단 사유**: 기본 독립 외부 리뷰(`claude-opus-5-5`, high)가 구독·결제 상태 오류로 실패해 독립 리뷰 미완료. 타 모델·제공자 자동 대체 및 `record-review` 미실행.
  - 원격 선택 엔진(`claude-code-action`, `gh-aw`) 및 `gsd-core`/`spec-kit` 런타임 자체 실행은 본 저장소 검증 범위 밖.
  - 병합 후 중앙 `main` 동기화 필요.
- 실패·차단 원인과 반복하지 않을 시도:
  - `gh pr view` 기본 출력은 GitHub Projects (classic) 폐기 오류를 반환하므로 `--json` 또는 `gh api`를 사용한다.
  - 구독·결제 오류 상태의 기본 외부 리뷰어 재호출이나 타 제공자 자동 대체를 수행하지 않는다.
- 결정과 이유·보존할 사용자 변경:
  - 본 저장소는 5개 원본 실행기를 번들 설치하지 않으므로 `scripts/`·`templates/`·`skills/`·`.github/` 코드 수정 없이 lock과 검토 문서만 최소 반영한다.
  - 독립 리뷰 완료 전에는 `upstream-review.json`을 갱신하지 않아 CI의 `validate --reviewed` 게이트가 정상적으로 병합을 막도록 유지한다.

## 다음 행동

외부 리뷰 제공자 구독·결제 복구 또는 소유자의 명시적 리뷰 경로 결정 후 독립 외부 리뷰를 완료한다. 결과를 `docs/review.md`에 반영하고 `python3 scripts/workflow.py record-review --notes docs/review.md --reviewer "<실제 리뷰어>"`와 `python3 scripts/workflow.py validate --reviewed` 통과 및 원격 PR CI 녹색을 확인한 뒤 소유자 승인을 받아 `main`에 병합하고, PR #29 정리와 중앙 `main` 동기화(`git pull --ff-only origin main` 또는 clean 상태의 `gon-workflow start`)를 진행한다.

## 새 세션 시작 문구

> docs/STATE.md와 이 작업 파일을 읽고, 먼저 읽을 자료 및 관련 이슈·PR·CI를 확인해 다음 행동부터 이어가줘. 이전 대화와 전체 파일은 다시 읽지 말고, 필요한 부분만 추가로 확인해.

# 작업: 공통 upstream 4종 검토 및 잠금 갱신

기준 이슈: https://github.com/krdn/gon-github-workflow/issues/37

- 상태: 검증 완료 · 승인 대기 (독립 외부 리뷰 조건부 PASS 조건 해소, `record-review`·`validate --reviewed`·회귀·격리 검증 통과, Draft PR 유지)
- 목표·완료 조건: `gon-workflow start`를 차단하는 미반영 upstream 4종(`claude-code-action`, `gh-aw`, `gsd-core`, `spec-kit`)의 공식 변경·호환성·보안 영향을 검토하고, 정식 절차(`upgrade` → 영향 검토 → 테스트 → 독립 리뷰 → `record-review` → `validate --reviewed`)로 최신 `main` 기준 Draft PR을 준비한다.
- 허용된 작업·제외 범위:
  - 허용: 4종 공식 근거 조사, 정식 `upgrade` 및 최소 반영, 격리 환경·단위 테스트 검증, 지정 경로(`agy` 기본 포함 할당량) 독립 외부 리뷰, `record-review`·`validate --reviewed`, 검토용 Draft PR 갱신 및 원격 CI 확인.
  - 제외: `main` 직접 변경·병합, 초안 해제, 기존 초안 PR #29 임의 종료·수정·승인, 강제 푸시, 전역 설치본 교체, 외부 프로젝트 초기화.
- 선행 작업·의존관계: 기존 초안 [PR #29](https://github.com/krdn/gon-github-workflow/pull/29)는 2026-11-17 자동 생성된 2종(`claude-code-action` `cc98b3ae`, `spec-kit` `v1.4.1`) 후보로 `main`보다 뒤처져 있다. PR #29는 유지하고 [PR #38](https://github.com/krdn/gon-github-workflow/pull/38)에서 관계를 명시한다.
- 이슈 / PR: [#37](https://github.com/krdn/gon-github-workflow/issues/37) / [PR #38](https://github.com/krdn/gon-github-workflow/pull/38) (Draft)
- 작업 브랜치 / 확인 커밋: `krdn/review-workflow-upstreams` (기준 `origin/main` `e618dc8`, 초기 초안 커밋 `77cfbf1`, 리뷰 반영 커밋은 최신 원격 HEAD 참조)

## 먼저 읽을 자료

- `docs/upstream-update.md` (4종 영향 검토 전문 및 `.github/upstreams.lock.json` 검증 근거)
- `docs/review.md` (`2026-12-24 원본 갱신` 절 — 독립 외부 리뷰 판정·지적 처리·해시)
- `upstreams.lock.json`, `upstream-review.json`
- `scripts/workflow.py` (`SOURCES`, `refresh`, `prepare_project`, `record_review`, `validate_review`)
- `bin/gon-workflow` (시작 시 중앙 `main` fast-forward 동작)

## 현재 결과

- 완료한 변경:
  - 변경 전 차단 재현 확인 (`check` exit 2, 격리 임시 경로 `prepare_project`에서 4종 미반영 차단).
  - 정식 `python3 -B scripts/workflow.py upgrade`로 `upstreams.lock.json`을 4종 최신 정식 릴리스·고정 SHA로 갱신 (`ccpm` 변경 없음, 중앙 저장소 라벨/기본설정/Ruleset 변경 없음).
  - 4종 각각의 공식 릴리스·compare·README diff와 권한·공급망·기본 동작 영향을 `docs/upstream-update.md`에 기록.
  - 사용자 지정 `agy` CLI 기본 포함 할당량(`claude-opus-5-5-high`, `effort=high`, `--settings '{"useG1Credits":false}'`)으로 독립 외부 리뷰 수행 → **조건부 PASS**(코드 결함 없음). 조건 1건(`.github/upstreams.lock.json` 미참조 및 `.github/start-check.json` 해시 쌍 일치 확인)과 비차단 문서 지적을 반영해 `docs/upstream-update.md`·`docs/review.md`·`docs/STATE.md`·본 문서를 갱신.
  - 정식 `record-review`로 `upstream-review.json`을 최신 `upstreams.lock.json`·`docs/review.md`에 연결.
- 검사 명령·결과:
  - `python3 -B -m unittest discover -s tests -v`: 122/122 PASS.
  - `python3 -B scripts/workflow.py check`: 종료코드 0 (`{"changed": []}`).
  - `python3 -B scripts/workflow.py validate --reviewed`: PASS (`record-review` 후 통과).
  - 격리 임시 환경 검증: `record-review` 후 실네트워크 `prepare_project` 초기화 성공(`upstreams_current`, lock 일치, 템플릿 전체 생성), 사용자 설정 보존·관리 파일 충돌 차단, 4종 SHA/README 드리프트 검출 및 차단 모두 PASS.
  - 초기 초안(`77cfbf1`) 기준 `resume` 원격 대조 PASS 및 원격 CI [run 51575965027](https://github.com/krdn/gon-github-workflow/actions/runs/51575965027) (`단위 테스트` PASS, `원본 잠금·리뷰 검증`은 `record-review` 전이라 의도대로 FAIL). 최신 head CI 결과는 [PR #38](https://github.com/krdn/gon-github-workflow/pull/38)에서 확인.
  - 상대 링크 검사 및 `git diff --check` PASS.
- 미검증·남은 작업:
  - 원격 선택 엔진(`claude-code-action`, `gh-aw`) 및 `gsd-core`/`spec-kit` 런타임 자체 실행은 본 저장소 검증 범위 밖.
  - `docs/engines.md`에 `gh-aw` `v1.4.8` 기본 모델 라우팅 주의 문구를 추가할지 여부는 소유자 선택 사항으로 보류.
  - 소유자 검토·승인 후 `main` 병합, 오래된 초안 PR #29 정리, 병합 후 중앙 `main` 동기화 필요.
- 실패·차단 원인과 반복하지 않을 시도:
  - `gh pr view` 기본 출력은 GitHub Projects (classic) 폐기 오류를 반환하므로 `--json` 또는 `gh api`를 사용한다.
- 결정과 이유·보존할 사용자 변경:
  - 본 저장소는 5개 원본 실행기를 번들 설치하지 않으므로 `scripts/`·`templates/`·`skills/`·`.github/` 코드 수정 없이 lock과 검토 문서만 최소 반영한다.
  - `.github/upstreams.lock.json`은 초기 부트스트랩 사본으로 `.github/start-check.json`과 해시 쌍을 이루고 중앙 워크플로에서 읽지 않으므로 보존한다.

## 다음 행동

[PR #38](https://github.com/krdn/gon-github-workflow/pull/38)의 최신 head 원격 CI 전체 통과와 검토 근거를 소유자가 확인·승인하면 `main`에 병합한다. 병합 직후 오래된 초안 [PR #29](https://github.com/krdn/gon-github-workflow/pull/29)를 #38 참조로 정리하고, 중앙 `main` 체크아웃을 `git pull --ff-only origin main`(또는 clean 상태의 `gon-workflow start`)으로 동기화한 뒤 후속 작업을 재개한다.

## 새 세션 시작 문구

> docs/STATE.md와 이 작업 파일을 읽고, 먼저 읽을 자료 및 관련 이슈·PR·CI를 확인해 다음 행동부터 이어가줘. 이전 대화와 전체 파일은 다시 읽지 말고, 필요한 부분만 추가로 확인해.

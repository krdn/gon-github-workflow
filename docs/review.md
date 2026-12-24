# 최초 조합 검토

2026-11-12. 구현: Codex. 독립 리뷰 실제 반환 모델: `claude-opus-5-5`, effort high.
원본별 채택/제외는 [조합 분석](analysis.md)에 기록했다. 초기 버전 lock과 이 문서의 해시는 upstream-review.json으로 연결한다.

## 원본 영향

- CCPM: PRD/epic/issue 추적을 채택. 별도 `.claude/epics` 할 일 목록은 만들지 않는다.
- Spec Kit: 명세·검증·버그 단계 분리를 채택. 기존 도구의 전체 커맨드 설치는 제외한다.
- GSD Core: 새 저장소 경로와 STATE/CONTEXT의 지속적 맥락 개념을 채택. 문서 경로를 통합한다.
- gh-aw: AI 추론 작업과 결정적 CI/CD 분리를 채택. 원격 엔진은 인증/비용 조건이 있는 선택 항목이다.
- Claude Code Action: 이슈/PR 상호작용을 선택적 엔진 경로로 유지. gh-aw와 중복 트리거하지 않는다.

## 독립 리뷰 처리

- 수용: orphan 업데이트 브랜치에서 PR 생성 재개. 원격 lock 내용이 다르면 차단한다.
- 수용: 미검토 lock이 CI/start를 통과하지 못하도록 lock·검토 문서 해시를 연결한다.
- 수용: 업데이트 후보는 한 번에 하나만 열어 중복 PR 누적을 막는다.
- 수용: 최신 정식 릴리스는 GitHub latest API를 사용한다. 404만 기본 브랜치로 대체한다.
- 수용: README는 커밋에 고정해 가져오고 별도 문서 compare 근거를 남긴다.
- 수용: 전역 지침은 경계 블록만 갱신하며 이전 내용을 백업한다. UTF-8·임시 파일 교체를 사용한다.
- 수용: UTC Z 표기 지원, 입력 타입 오류 처리, 직접 실행 테스트 누락을 보완한다.
- 조건부 지적 해소: `.local/`와 `__pycache__/`는 이미 ignore 대상이다. 설치 후 wrapper 연속 실행으로 확인한다.
- 기각: GITHUB_TOKEN 생성 PR의 CI가 전혀 생성되지 않는다는 주장은 [현재 공식 정책](https://docs.github.com/en/actions/concepts/security/github_token)과 다르다. opened/synchronize/reopened는 승인 대기 실행을 생성한다. 승인 대기는 통과가 아니다.
- 의도적 제약: 최신 문서 변경·원본 갱신 시 시작을 차단한다. 빈번한 upstream 변경의 운영 비용을 운영 문서에 명시했다.
- 의도적 제약: 심볼릭 링크 대상과 템플릿 은퇴는 수동 마이그레이션으로 처리한다. handoff는 명시적 게시 명령이며 commit/push 확인은 실행 절차로 남긴다.

20개 테스트 통과. 외부 리뷰 후 수정분 검토와 실제 GitHub CI·설치 검증 근거는 이슈/PR에 이어 기록한다.

## 수정분 재검토

동일 `claude-opus-5-5` high가 수정분을 한 번 더 검토했다. 새로 지적한 후보 해시 문제를 수정했다.
README 본문과 무관한 커밋이 생겨도 의미가 같은 후보는 같은 브랜치로 재개한다. 회귀 테스트를 추가했다.
branch 모드는 동일 SHA로 README를 조회해 두 번 조회 사이의 시점 차이를 없앴다.
미검토 자동 보고서를 record-review의 근거로 사용하는 경로도 거부한다.
이전 END_MARKER 없는 설치 버전은 실제 배포한 적이 없으므로 마이그레이션 대상이 없다.
검토 파일 누락은 CLI 최상위 OSError/KeyError 처리로 실패 종료한다. CI에는 검토 파일·문서를 함께 커밋한다.
checkout SHA는 GitHub API의 actions/checkout v4 commit 조회 결과와 일치한다.
검토 기록은 사람·모델 판단의 추적 장치이며 그 판단의 진실성을 자동 증명하지 않는다.

## 2026-11-13 원본 갱신

[PR #14](https://github.com/krdn/gon-github-workflow/pull/14): Claude Code Action `v1`의 커밋 이동과 GSD Core `v1.21.0`을 반영한다.
[영향 검토](upstream-update.md)는 실행기 미설치 계약을 유지하며 템플릿·스크립트 수정이 필요 없다고 판단했다.

- 독립 리뷰 실제 반환 모델: `claude-opus-5-5`, effort high. 결과: PASS, 병합 차단 지적 없음.
- 기존 테스트: `python3 -B -m unittest discover -s tests -v`로 49개 통과.
- 최신 조회: `python3 -B scripts/workflow.py check` 결과 `changed: []`, 종료코드 0.
- lock 형식·문서 상대 링크·`git diff --check` 통과. 원본 5개의 README 본문 해시 불변을 직접 비교했다.
- 문서 스타일 검사: `evolve docs ste-lint --strict --changed refs/remotes/origin/main --added`는 기준 파일 부재로 실행 불가. 수동 문장 검토와 링크 검사를 수행했다.

리뷰의 낮은 우선순위 관찰은 다음과 같이 처리한다.
검토 게이트는 기존 계약대로 `docs/review.md` 한 파일의 해시를 묶는다. 영향 문서의 현재 해시는 아래에 별도로 기록한다.
Action의 명령 제한과 auto 검토는 샌드박스를 보장하지 않는다. 엔진 활성화 시 classifier 비용·모델 접근 권한도 확인한다.
이동하는 태그 때문에 시작 차단이 반복될 수 있는 정책은 이번 갱신에서 변경하지 않는다.

외부 리뷰는 제공된 자료를 검토했으며 원격 상태·테스트 실행을 독립 재실행하지 않았다.
GSD 판단은 공식 릴리스 설명과 변경 범위를 기준으로 하며 전체 원본 구현의 보안 감사를 뜻하지 않는다.
새 lock의 검토 기록을 갱신한 뒤 `validate --reviewed`가 통과했다.
실네트워크 `prepare_project`는 임시 폴더에 구성 파일을 생성했고, 시작 상태와 복사된 lock의 일치를 확인했다.
해당 PR 커밋의 CI는 [PR #14](https://github.com/krdn/gon-github-workflow/pull/14)의 검사 결과로 확인한다.
원본 엔진 실행과 `gon-stock02`의 실제 GitHub 생성은 이번 갱신의 검증 범위에 포함하지 않는다.

- 영향 문서 SHA-256: `03fb3582cd46e4b08e5041ab66d7b618360f36b9fad4b83bc59f8adc9f739926`
- 외부 리뷰 입력 SHA-256: `6c6153b77f23b4da5ec667b4aff2870d85839df6328c4b72a54cc638e24a6a57`


## 2026-11-14 원본 갱신

[PR #18](https://github.com/krdn/gon-github-workflow/pull/18)은 Claude Code Action `v1`을 `4d75e5f`에서 `f3b070c`로 갱신한다.
[영향 검토](upstream-update.md)는 현재 실행기 미설치 계약을 근거로 템플릿·스크립트 수정이 불필요하다고 판단했다.

- 독립 리뷰 실제 반환 모델: `claude-opus-5-5`, effort high. 결과: 조건부 PASS, 코드 결함 없음.
- 병합 조건: 최종 검토 문서 확정 → `record-review` → `validate --reviewed` 순서를 지키고 검토 JSON을 PR에 포함한다.
- 낮은 우선순위 지적 수용: 내부 동작 미검증 범위를 Claude Code와 SDK 모두로 명시하고 이전 보안 영향 검토 링크를 보존했다.
- 추가 근거: 아래 검색 결과는 원본 추적 선언 한 줄뿐이다. 공식 [문서 조회 커밋 비교](https://github.com/anthropics/claude-code-action/compare/4d75e5f390ee76b2e09c1980ecc99ff3a2e088c8...9fa68854da5fadef4ed3dce240325a0dfe251880)는 실행 SHA 뒤의 추가 커밋을 확인한다.
- `python3 -B -m unittest discover -s tests -v`: 50개 통과.
- `upgrade`와 `check`: 모두 `changed: []`. `validate`, README 본문 해시 5개 불변, 상대 링크와 `git diff --check` 확인도 통과했다.
- `evolve docs ste-lint --strict --changed refs/remotes/origin/main --added`: 기준 파일 `docs/conventions/ste100-writing.md` 부재로 실행 불가. 문장은 수동 검토했다.

```text
rg -n 'anthropics/claude-code-action|@anthropic-ai/claude-agent-sdk' scripts templates .github/workflows
scripts/workflow.py:22:    'claude-code-action': 'anthropics/claude-code-action',
```

독립 리뷰는 제공한 자료만 확인했으며 원격 조회와 테스트를 재실행하지 않았다.
리뷰 후 문구·링크 수정분은 직접 확인했다. 검토 기록을 확정한 뒤 해시 연결과 `validate --reviewed`를 실행한다.
실네트워크 프로젝트 준비 검사·PR CI·병합·설치·`gon-stock03` 시작 결과는 PR의 후속 검증 기록을 따른다.
Claude Code Action·SDK 자체 실행과 주식 프로젝트 기능은 검증하지 않았다.

- 영향 문서 SHA-256: `d6a5810c20d9e25d2919feab8ee9369bdab8f8a0400ce1ce76f265af3c1116cf`
- 외부 리뷰 입력 SHA-256: `1045e5240ff2223951657751b8cdae8117750ca7ca5e032dc6799f79d9517c32`
- 외부 리뷰 응답 SHA-256: `499d4c0f18a3bb7508e1823c0cf451154d42bf06841b0c976ee585fe3ced8c58`


## 2026-12-24 원본 갱신

[#37](https://github.com/krdn/gon-github-workflow/issues/37)과 [PR #38](https://github.com/krdn/gon-github-workflow/pull/38)은 시작 게이트를 차단하던 미반영 upstream 4종(`claude-code-action` `v1` `bbf0250c` / `v1.0.298`, `gh-aw` `v1.4.8`, `gsd-core` `v1.25.0`, `spec-kit` `v1.5.1`)을 검토해 `upstreams.lock.json`에 반영한다. `ccpm`은 커밋과 README 해시 모두 변경이 없다. 기존 오래된 2종 자동 초안 [PR #29](https://github.com/krdn/gon-github-workflow/pull/29)는 유지한 채 최신 `main`(`e618dc8`) 기준 별도 검토 초안 PR로 올린다.

[영향 검토](upstream-update.md)는 4종 모두 본 저장소의 실행·설치 경로가 없음을 코드 검색으로 확인하고, `scripts/`·`templates/`·`skills/`·`.github/` 수정 없이 잠금과 검토 문서만 최소 반영하기로 판단했다.

```text
git grep -n -E 'ccpm|spec-kit|gsd-core|gh-aw|claude-code-action|claude-agent-sdk|open-gsd|automazeio' -- scripts templates skills .github bin
scripts/workflow.py:19:    'ccpm': 'automazeio/ccpm',
scripts/workflow.py:20:    'spec-kit': 'github/spec-kit',
scripts/workflow.py:21:    'gsd-core': 'open-gsd/gsd-core',
scripts/workflow.py:22:    'gh-aw': 'github/gh-aw',
scripts/workflow.py:23:    'claude-code-action': 'anthropics/claude-code-action',
(초기 부트스트랩 소비자 잠금 사본 `.github/upstreams.lock.json`은 아래 조건 해소 절에서 별도 검증)
```

### 독립 외부 리뷰 및 지적 처리

- **실행 경로·모델**: 사용자 지정 `agy` CLI 기본 포함 할당량 경로(`--settings '{"useG1Credits":false}'`로 초과 크레딧 비활성화, 읽기 전용 독립 세션). 공식 `init` 메타데이터 반환 모델 `claude-opus-5-5-high`, `effort=high`, `status=SUCCESS` (`input_tokens=48539`, `output_tokens=10542`; 3p 주간 할당량 100%→99.1%, 5시간 99.2%→97.5%).
- **판정**: **조건부 PASS** — 확정된 코드·구현 결함 없음. `record-review` 전 조건 1건과 비차단 지적을 아래와 같이 처리했다.
  - **조건 해소 (`.github/upstreams.lock.json` 역할 및 참조 경로 확인)**: `git grep -n 'upstreams\.lock\.json' -- scripts templates skills .github bin tests`로 확인한 결과, 중앙 저장소의 모든 검증·갱신·소비 프로젝트 초기화(`check`, `upgrade`, `validate`, `record-review`, `validate_review`, `prepare_project`, `propose_update.py`, `.github/workflows/ci.yml`, `.github/workflows/upstreams.yml`)는 루트 `upstreams.lock.json`만 읽는다. `.github/upstreams.lock.json`은 최초 부트스트랩 소비자 사본으로 `.github/start-check.json`(`lock_sha256` `115b25a240e1a8fca82682d9a77b4a8c95918defb5f5c8d32614adc8030b3566`)과 해시 쌍이 일치하며, 소비자 프로젝트에 복사되지 않으므로 공급망 회귀가 없다. 이 근거를 [영향 검토](upstream-update.md)와 본 문서에 명시해 조건을 해소했다.
  - **비차단 수용 (문서 정합성·릴리스 근거·공개 안전성)**:
    - `gh-aw` `v1.2.2`~`v1.4.8` 사이의 prerelease 목록(`v1.2.3`·`v1.3.0`·`v1.3.1`·`v1.4.0`·`v1.4.1`·`v1.4.2`·`v1.4.4`·`v1.4.5`·`v1.4.6` prerelease, `v1.4.3`·`v1.4.7` 릴리스 없음)을 [영향 검토](upstream-update.md)에 보완했다.
    - `docs/STATE.md`와 [작업 파일](tasks/37-upstream-review-4.md)에 [PR #38](https://github.com/krdn/gon-github-workflow/pull/38) 링크와 최신 검증 기록(`resume`, 초기 CI [run 51575965027](https://github.com/krdn/gon-github-workflow/actions/runs/51575965027))을 반영하고, 표현을 "`record-review` 후"로 통일했다.
    - 이전 미완료 기록에 있던 외부 리뷰 제공자 계정 관련 표현을 제거했다.
  - **비차단 유지 (소유자 판단·기존 설계 범위)**:
    - `docs/engines.md`에 `gh-aw` `v1.4.8` 기본 모델 라우팅 주의 문구를 추가할지는 최소 변경 원칙에 따라 이번 갱신에서는 보류하고 소유자 판단에 맡긴다(`upstream-update.md`에는 기록 완료).
    - `claude-code-action`의 `readme_commit`이 실행 SHA보다 앞서는 점은 기존 추적 설계의 알려진 한계로 유지한다.
    - PR #38 병합 직후 오래된 초안 PR #29를 닫도록 인수인계 다음 행동에 명시한다.

### 직접 검증 결과

- 변경 전 차단 재현: `python3 -B scripts/workflow.py check` 종료코드 2(`["claude-code-action", "gh-aw", "gsd-core", "spec-kit"]`), 격리 임시 경로 `prepare_project`에서 동일 4종 미반영 차단 확인.
- 정식 갱신: `python3 -B scripts/workflow.py upgrade`로 `upstreams.lock.json` 갱신 확인(중앙 저장소 라벨·기본 설정·Ruleset 변경 없음).
- 단위 테스트: `python3 -B -m unittest discover -s tests -v` 122/122 통과.
- 변경 후 점검: `python3 -B scripts/workflow.py check` 종료코드 0(`changed: []`), `python3 -B scripts/workflow.py validate` 통과.
- 초기 초안 커밋(`77cfbf1`) 기준 `resume` 원격 대조 통과 및 원격 CI [run 51575965027](https://github.com/krdn/gon-github-workflow/actions/runs/51575965027)에서 `단위 테스트` 통과·`원본 잠금·리뷰 검증` 실패(`record-review` 미실행 상태) 확인.
- 격리 임시 환경 검증(실제 신규 GitHub 저장소 생성·공유 설정 변경 없음):
  - 미검토 잠금 상태에서 `prepare_project` 차단 확인.
  - `record-review` 후 실네트워크 `prepare_project` 성공(`upstreams_current`, 잠금 일치, 관리·시드 템플릿 전체 생성).
  - 기존 사용자 설정(`.infisical.yaml`, `docs/STATE.md`, `.claude/settings.local.json`, `.codex/config.toml`) 보존 및 관리 파일(`docs/WORKFLOW.md`) 수정 시 충돌 차단 유지.
  - 4종 각각의 SHA 및 README 해시 드리프트 검출과 실네트워크 `prepare_project` 차단 유지.
- 문서 상대 링크 검사 및 `git diff --check` 통과.
- 최종 문서를 확정한 뒤 `record-review`와 `validate --reviewed`를 실행하고, 최종 PR head의 원격 CI 전체 통과는 [PR #38](https://github.com/krdn/gon-github-workflow/pull/38)에서 확인한다.

### 한계

- 독립 외부 리뷰는 제공된 자료만 검토했으며 원격 릴리스 메타데이터와 테스트 실행을 독립 재실행하지 않았다. 리뷰 후 조건 해소 문서 수정분은 직접 검증으로 확인했다.
- `claude-code-action`, `gh-aw`, `gsd-core`, `spec-kit`의 실제 런타임 실행·컴파일 검증은 본 저장소 검증 범위에 포함하지 않는다.
- 영향 문서 SHA-256: `add35d5f45166167d3d195d1d8b3f0886f1dbdc2dddcb23294381c6a75a95008`
- 잠금 정규화 SHA-256(`lock_hash`): `364251e954a1c2bd2e7d8d8c0c389515186702bccdcaa60aa74af1748ea6d3ba`
- 외부 리뷰 입력 SHA-256: `6ef0c7302fa54175c2bc76fa797b431ac14b9b0d136f4022269fda4029bf56e6`
- 외부 리뷰 응답 SHA-256: `9aadbdf4a19bdb011e662d31b8fd06b6a0d6c7dc21fdff99227e3f0d4d292019`

# 원본 업데이트 검토

2026-12-24. 기준 이슈 [#37](https://github.com/krdn/gon-github-workflow/issues/37).
중앙 `main`(`e618dc8`)의 `upstreams.lock.json`과 최신 원본을 대조해, `gon-workflow start`를 차단하던 미반영 upstream 4종(`claude-code-action`, `gh-aw`, `gsd-core`, `spec-kit`)을 검토한다.
`ccpm`(`automazeio/ccpm`, `main` / `0bcfabb516913b6d484f20a8c9e449fae8e0c0ee`)은 커밋과 README 해시 모두 변경이 없다.

기존 열린 초안 [PR #29](https://github.com/krdn/gon-github-workflow/pull/29)는 2026-11-17 자동 생성된 2종 후보(`claude-code-action` `cc98b3ae`, `spec-kit` `v1.4.1`)이며 최신 `main`보다 뒤처져 있다. PR #29는 유지한 채 최신 `main` 기준 별도 검토 초안 PR에서 4종 전체의 최신 고정 참조를 반영한다. 기존 최신 확인·미검토 변경 차단 정책은 유지한다.

| 원본 | 이전 ref / SHA | 반영 후보 ref / SHA | README SHA-256 |
| --- | --- | --- | --- |
| `claude-code-action` (`anthropics/claude-code-action`) | `v1` / `f3b070c88125d33dbae5653df5f143101d4ea9dc` | `v1` (`v1.0.298`) / `bbf0250c9672175517039bce8e01e0ec1dfc7b23` | 불변 (`a381c473…`) |
| `gh-aw` (`github/gh-aw`) | `v1.2.2` / `399a445fe2d8926c616b54b1b82a16b5b2be4445` | `v1.4.8` / `8320375318b28229673a6b518c5208d774f7f30c` | 변경 (`d08b4d77…` → `f8702b9f…`) |
| `gsd-core` (`open-gsd/gsd-core`) | `v1.21.0` / `357508df233ccca0dcf4332b385d6bee9b113da9` | `v1.25.0` / `5365a9354b15c454167748b730aa17e7079d4d76` | 불변 (`66fe062e…`) |
| `spec-kit` (`github/spec-kit`) | `v1.4.0` / `0019fa14d12f45edabc2cc3176c9168a68bd0f97` | `v1.5.1` / `76b80b5f439b7413978c2b28c752a09f92918b3e` | 변경 (`076c7ae6…` → `b0ab9499…`) |

## 본 저장소의 공통 사용 경로

`scripts`, `templates`, `skills`, `.github`, `bin` 검색 결과 5개 원본은 `scripts/workflow.py`의 `SOURCES` 추적 선언과 lock 파일 외에 설치·실행·임포트 경로가 없다.
이 저장소는 원본 5개를 번들 설치하는 래퍼가 아니라, 개념 계약([조합 분석](analysis.md))과 선택적 원격 엔진 안내([원격 엔진 계약](engines.md))를 유지한다.

- **루트 `upstreams.lock.json`과 `.github/upstreams.lock.json`의 역할 구분**: `git grep -n 'upstreams\.lock\.json' -- scripts templates skills .github bin tests`로 확인한 결과, 중앙 저장소의 모든 검증·갱신·소비 프로젝트 초기화 경로(`check`, `upgrade`, `validate`, `record-review`, `validate_review`, `prepare_project`, `propose_update.py`, `.github/workflows/ci.yml`, `.github/workflows/upstreams.yml`)는 루트 `upstreams.lock.json`만 읽는다. `.github/upstreams.lock.json`은 최초 부트스트랩 시 생성된 소비자 형식 잠금 사본으로 `.github/start-check.json`(`lock_sha256` `115b25a2…`)과 해시 쌍을 이루며, 소비자 프로젝트에 복사되지 않고 중앙 워크플로에서도 읽지 않는다. 따라서 기존 PR #14·#18과 동일하게 `.github/upstreams.lock.json`을 보존해 `implementation-ready` 해시 쌍 정합성을 유지한다.

## 1. `claude-code-action` (`v1`: `f3b070c8` → `bbf0250c`, `v1.0.298`)

- **공식 변경 근거**: [비교 39커밋·81파일](https://github.com/anthropics/claude-code-action/compare/f3b070c88125d33dbae5653df5f143101d4ea9dc...bbf0250c9672175517039bce8e01e0ec1dfc7b23), [v1.0.298 릴리스](https://github.com/anthropics/claude-code-action/releases/tag/v1.0.298) (2026-12-12, `v1` 태그와 동일 SHA).
  - 실행 SHA 이후 기본 브랜치(`readme_commit` `a1c1ca95b1c7d4bc259239f197fef687e3c00ebf`)에 24개 추가 커밋이 있으나 README 본문 해시는 동일하다. 실행 코드 채택 범위는 잠긴 SHA `bbf0250c`까지로 한정한다.
- **사용 경로·호환성**: [원격 엔진 계약](engines.md)의 선택 항목이며 기본 템플릿·스크립트·워크플로에서 호출하지 않는다. 호환성 충돌 없음.
- **권한·공급망·기본 동작 영향**:
  - **기본 동작·권한**: 신규 입력 `allow_fork_prs`의 기본값이 `"false"`로 추가되어 fork PR 및 fork의 `workflow_run`을 체크아웃 전에 건너뛴다(#2094, #2114). 기존 `docs/engines.md`의 fork 제한 원칙과 일치한다.
  - **보안 강화**: 비쓰기 권한 작성자 PR에서 기본 브랜치의 `.gitattributes`·`AGENTS.md`·npm/Bun 설정·입력 지정 파일을 복원(#2020, #2059, #2088, #2099, #2132, #2139)하고, GitHub 렌더링 HTML 기반 프롬프트 생성(#2162), 승인 정책(#2155), `gh.sh` 플래그 검증(#2156), 취소 시 세션 종료·앱 토큰 폐기(#2112), `BUN_RUNTIME_TRANSPILER_CACHE_PATH=0`·`exec bun` 적용(#2058, #2060), 미사용 `prepare` 엔트리포인트 제거(#2097)가 포함됐다.
  - **공급망**: Claude Code `2.1.325` → `2.1.345`, `@anthropic-ai/claude-agent-sdk` `0.3.325` → `0.3.337`, `@actions/core` `^2.0.3`, `@actions/github` `^8.0.1`, `@modelcontextprotocol/sdk` `^1.32.0`, `zod` `^4.6.6`, `shell-quote` `1.9.0`으로 보안 권고 반영 의존성 갱신(#2131).
- **필요한 변경·한계**: lock 갱신 외 코드/템플릿 수정 불필요. 원격 Action·SDK 자체 런타임 동작은 본 저장소에서 실행 검증하지 않으므로, 개별 프로젝트에서 엔진을 활성화할 때 잠긴 전체 SHA로 권한·입출력을 별도 검증한다.

## 2. `gh-aw` (`v1.2.2` → `v1.4.8`)

- **공식 변경 근거**: [v1.4.8 릴리스](https://github.com/github/gh-aw/releases/tag/v1.4.8) (2026-12-05, `v1.2.2` 이후 첫 정식 릴리스; 중간 `v1.2.3`·`v1.3.0`·`v1.3.1`·`v1.4.0`·`v1.4.1`·`v1.4.2`·`v1.4.4`·`v1.4.5`·`v1.4.6`은 모두 prerelease이며 `v1.4.3`·`v1.4.7` 릴리스 없음, 이후 `v1.4.9`~`v1.4.15`·`v1.5.x`도 prerelease이므로 정책상 제외), [코드 비교](https://github.com/github/gh-aw/compare/399a445fe2d8926c616b54b1b82a16b5b2be4445...8320375318b28229673a6b518c5208d774f7f30c) (1,440커밋), [README 비교](https://github.com/github/gh-aw/compare/f955a95d385b8d6cb668cfc28fb6ea49b4d12845...d4ed343ec11f27faba4f1dd026eac6381c6ce49b).
  - README 본문 변경은 Quick Start의 `.github/aw/install.md` 안내 추가와 커뮤니티 기여자 목록 갱신뿐이며, `gh extension install github/gh-aw` 명령 구조는 유지된다.
- **사용 경로·호환성**: [원격 엔진 계약](engines.md)의 선택 항목이며 기본 템플릿·스크립트·워크플로에서 설치·실행하지 않는다. 기존 안내(`--pin <잠긴 ref>`, `gh aw compile`, lock workflow PR 포함, 읽기/쓰기 분리)와 충돌하지 않는다.
- **권한·공급망·기본 동작 영향** (`v1.2.3`~`v1.4.8` 누적 주요 변경):
  - **기본 동작·Breaking Changes**: Copilot 워크플로 기본 모델 라우팅이 `goal: cost`/`mode: auto`로 전환(`engine.model-routing: false`로 해제 가능), `goal: cost-speed` 제거, `repos`와 `allowed-repos` 동시 선언 거부, 프로젝트 모드 워크큐가 Projects API/`GH_AW_PROJECT_GITHUB_TOKEN` 대신 태스크 이슈(`<label>:<pool>`) 기반으로 전환, 비균등 cron 간격 거부, 네이티브 Jira/Linear/ADO 도구를 선언형 커넥터로 대체.
  - **권한·보안**: `pull_request_target`은 기본 동일 저장소 PR만 허용(`forks` 명시 필요), `merge-pull-request`는 보호 파일 변경 PR 기본 차단, MCP 워크플로 쓰기 도구 기본 비활성화, 심볼릭 링크·셸 인젝션 하드닝.
  - **공급망**: AWF·Copilot CLI 다운로드에 SHA-256 체크섬 핀 필수(`latest` 차단), Go 1.27.4 요구(GO-2026-6859 / CVE-2026-97054 대응).
- **필요한 변경·한계**: lock 갱신 외 코드/템플릿 수정 불필요. 개별 소비 프로젝트가 `gh-aw`를 선택 도입할 때는 `v1.4.8`의 기본 모델 라우팅·체크섬 핀·`pull_request_target` 기본 제한과 커넥터 스키마를 확인해야 하며, `gh-aw` 바이너리 컴파일·실행은 본 저장소 검증 범위 밖이다.

## 3. `gsd-core` (`v1.21.0` → `v1.25.0`)

- **공식 변경 근거**: [v1.22.0](https://github.com/open-gsd/gsd-core/releases/tag/v1.22.0)~[v1.25.0](https://github.com/open-gsd/gsd-core/releases/tag/v1.25.0) (2026-11-19~2026-12-12, 4개 정식 릴리스), [코드 비교](https://github.com/open-gsd/gsd-core/compare/357508df233ccca0dcf4332b385d6bee9b113da9...5365a9354b15c454167748b730aa17e7079d4d76) (444커밋).
  - README 본문 SHA-256은 이전과 동일(`66fe062e…`)하며 `readme_commit`만 이동했다.
- **사용 경로·호환성**: 본 저장소는 `@opengsd/gsd-core` 패키지를 설치하거나 `.planning/`을 생성하지 않고, 작은 `docs/STATE.md`와 세션 재개 개념만 채택한다([조합 분석](analysis.md)).
  - `v1.22.0`~`v1.25.0`에서 추가된 `STATE.md` 크기 경고(W031)·선택적 섹션 읽기·스킬 discovery 경고(W033: frontmatter `description` 누락 또는 500줄 초과 `SKILL.md`)는 본 저장소의 `docs/STATE.md` 12,000자 상한 및 간결한 `skills/gon-github-workflow/SKILL.md`(40줄, `description` 포함) 설계와 부합한다.
- **권한·공급망·기본 동작 영향**:
  - `ProjectContext` 경계 리팩터링, opt-in autopause/deep_verify/advisor_prefilter/cross_runtime_execution 추가, 심볼릭 링크 보존 설치/제거 수정, 능력(capability) 매니페스트의 `${PHASE_NUMBER}` 이스케이프 마이그레이션.
  - 보안: `secret-read` 가드(`flock -c`, subshell heredoc, `env -`, `${...}` 따옴표·치환, `grep`/`rg`/`jq`/`xargs`, `lean-ctx` 경로) 및 named-pipe DoS 방어 강화.
- **필요한 변경·한계**: lock 갱신 외 코드/템플릿 수정 불필요. GSD 런타임·훅 자체의 보안 감사는 본 검토 범위에 포함하지 않는다.

## 4. `spec-kit` (`v1.4.0` → `v1.5.1`)

- **공식 변경 근거**: [v1.4.1](https://github.com/github/spec-kit/releases/tag/v1.4.1)~[v1.5.1](https://github.com/github/spec-kit/releases/tag/v1.5.1) (2026-11-16~2026-12-15, 11개 정식 릴리스), [코드 비교](https://github.com/github/spec-kit/compare/0019fa14d12f45edabc2cc3176c9168a68bd0f97...76b80b5f439b7413978c2b28c752a09f92918b3e) (222커밋), [README 비교](https://github.com/github/spec-kit/compare/2ee2b1e8005905db05f5717300a469b3068b908f...571736d35db0f0611f2faf90bc0703f2eb632670).
  - README 본문 변경은 Windows PowerShell 7+ 요구 안내 추가와 "In the news" 링크 5건 갱신뿐이다.
- **사용 경로·호환성**: 본 저장소는 `specify-cli`나 Spec Kit PowerShell 스크립트를 설치·실행하지 않고, 명세·계획·버그 원인/수정/검증 분리 원칙만 채택한다. 본 CLI는 Python 3 표준 라이브러리·`gh`·Bash 기반이므로 Windows PowerShell 5.1 지원 중단 예고(`v1.5.0`/`v1.5.1`)의 영향을 받지 않는다.
- **권한·공급망·기본 동작 영향**: 커뮤니티 카탈로그(extensions/presets/workflows/bundles) 확장, 생성 스킬 버전 provenance 기록(`v1.4.2`), 워크플로 식·불리언·UTF-8/BOM 버그 수정, 구현 계획과 기능 명세 연결 보강. 권한·공급망 계약 파괴 없음.
- **필요한 변경·한계**: lock 갱신 외 코드/템플릿 수정 불필요. `specify-cli` 실행 검증은 본 저장소 범위 밖이다.

## 반영 범위 및 검증 요약

- **최소 반영**: 정식 `python3 scripts/workflow.py upgrade`로 `upstreams.lock.json`을 최신 4종 고정 참조로 갱신하고, 검토·작업·인수인계 문서와 `upstream-review.json`만 갱신한다. `scripts/`, `templates/`, `skills/`, `.github/` 코드는 호환성 영향이 없어 변경하지 않는다.
- **검증 및 독립 리뷰 상태**: 변경 전 차단 재현(`check` exit 2, 격리 `prepare_project` 차단)과 변경 후 해소(`check` exit 0, `record-review` 후 격리 `prepare_project` 성공·기존 사용자 설정 보존·미반영 변경 검출 유지), 전체 단위 테스트(`unittest` 122건), `validate --reviewed`, 상대 링크 및 `git diff --check`를 확인한다. 독립 외부 리뷰(`claude-opus-5-5-high`, effort `high`, `agy` 기본 포함 할당량·초과 크레딧 비활성화) 결과와 지적 처리는 [검토 기록](review.md)에 남기고 `upstream-review.json`으로 잠금과 연결한다.
- **로컬 CLI·원격 `main` 차이**: 전역 설치된 `gon-workflow`는 중앙 `main` 체크아웃을 참조한다. 본 초안 PR이 CI 통과·소유자 승인 후 `main`에 병합되기 전에는 전역 `gon-workflow start`/`check`가 기존 `main`(`e618dc8`) 기준으로 차단된다. 병합 후 `gon-workflow start`는 중앙 `main`이 clean 상태일 때 `origin/main`을 fast-forward 갱신하며, 수동 `check` 전에는 중앙 체크아웃을 `git pull --ff-only origin main`으로 동기화해야 한다.

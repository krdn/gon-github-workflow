# 작업 인수인계

- 현재 작업: [#37 공통 upstream 4종 검토 및 잠금 갱신](tasks/37-upstream-review-4.md), `krdn/review-workflow-upstreams`, [PR #38](https://github.com/krdn/gon-github-workflow/pull/38) (Draft).
- 필수 읽기: [작업 파일](tasks/37-upstream-review-4.md), [원본 업데이트 검토](upstream-update.md), [검토 기록](review.md), [#37](https://github.com/krdn/gon-github-workflow/issues/37)·[PR #38](https://github.com/krdn/gon-github-workflow/pull/38) 및 최신 CI.
- 상태: 4종 lock 갱신, 독립 외부 리뷰(`claude-opus-5-5-high` high, `agy` 기본 포함 할당량 · 조건부 PASS 조건 해소), `record-review`, `validate --reviewed`, 단위 테스트 122건, 격리 초기화·드리프트 검증 완료. 초안(Draft) 유지 및 소유자 승인 대기.
- 다음 행동: [PR #38](https://github.com/krdn/gon-github-workflow/pull/38) 최신 head CI 확인 및 소유자 승인 후 `main` 병합 → 오래된 초안 [PR #29](https://github.com/krdn/gon-github-workflow/pull/29) 정리 → 중앙 `main` 동기화(`git pull --ff-only origin main` 또는 clean 상태의 `gon-workflow start`).
- 범위: `claude-code-action`·`gh-aw`·`gsd-core`·`spec-kit` 4종 영향 검토 및 lock/검토 문서 최소 반영. 템플릿·스크립트 무변경, `main` 직접 변경·전역 설치본 교체 없음.

- 이전 완료: [#36](https://github.com/krdn/gon-github-workflow/pull/36) AI 개발 최적화 GitHub 기본설정·YAML 이슈 폼·CI 요약·마스터 보드 연동, [#35](https://github.com/krdn/gon-github-workflow/pull/35) AI 표준 라벨 비파괴 동기화, [#30](https://github.com/krdn/gon-github-workflow/issues/30) 전역 설치 지침 범위 명시, [#27](https://github.com/krdn/gon-github-workflow/issues/27)/[PR #28](https://github.com/krdn/gon-github-workflow/pull/28) GitHub 기준 세션 재개 검증, [#25](https://github.com/krdn/gon-github-workflow/issues/25)/[PR #26](https://github.com/krdn/gon-github-workflow/pull/26) 권한 기본값.

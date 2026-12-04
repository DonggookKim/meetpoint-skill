# MeetPoint 실행 경로 및 배포 프로세스

상태: 2026-12-03 Vercel Hobby 1차 서빙 확정. Cloudflare는 기존 배포 보존 및 대안. MCP Server를 유일한 사용자 실행 경로로 유지. 고정 입력 PoC #22 검증 완료, 범용 입력 및 전체 출력 #23 개발·검증 중. 기존 Skills-only 지원 정책은 폐기한다.

## 실행 경로
- MCP: 유일한 사용자 실행 경로. GPT는 입력 구조화, 실제 MCP Tool 호출, 웹 상권 근거 수집 및 결과 설명을 담당한다. 서버가 원본 엔진 실행과 필요한 내부 분할을 담당한다.
- 기존 Skills-only 사용자 배포, GPT Python Sandbox, Bundle 복원 및 하위 호환성 지원은 중단한다. 필요 시 역사적 Git Revision/Release에서 복원한다. MCP 실패 시 로컬 실행 또는 일반 추천으로 대체하지 않는다.
- 원본 Engine/Provider/Data Contract와 직접 CPython 실행은 서버 및 개발·회귀 테스트용으로 유지한다. 서버 staging 무결성 검증은 유지한다. 실제 MCP 설치 및 지원 계정은 검증이 필요하다.

## 정식 Remote 처리 단계 (구현 목표)
1. 사용자 요청을 기존 Phase 2 입력 계약으로 구조화. 첫 범위는 수도권 정적 Graph에 있는 지하철역 출발/지하철 이용. 모호한 역은 ID 확인; 다른 출발지나 교통수단을 임의로 대체하지 않는다.
2. 원격 Tool 1회 호출. 서버에서 입력 검증, 배포 시 검증된 원본 Graph/Catalog 참조, 원본 Origin/Distance/Target Provider 실행, A–D 탐색 및 공통 평가. 필요시 분할은 서버 내부 책임. B의 독립적 탐색 및 탐색 순서를 보존한다.
3. 원본 결과에 해당하는 구조화된 응답: 출발지, 비용 기준/가중치, 방법별 상태/사유/범위, 후보별 비용과 순위, 상세 경로, Meeting Region, commercial_search_plan, engine/dataset/request identity 및 ranking digest. 고정 PoC의 축약 projection을 일반 결과로 간주하지 않는다.
4. 상권 근거는 원본 검색 계획에 따라 별도 native web 검색으로 확보. 원본 attach_commercial 동작을 재사용하고 재계산/순위 혼합 금지. 증거 부재는 unknown으로 명시.
5. 실행 오류나 Tool 부재는 실제 실패로 명시. 엔진 미실행 시 일반 추천으로 대체하지 않는다. 정상 실행의 partial/unsupported 상태는 그대로 표시.

## 배포
- 원본 엔진/데이터는 한 곳에서 관리. Vercel/Cloudflare build에서 동일 Manifest 기반 19개 파일(현재 snapshot 기준)과 serving/common 공통 MCP 코드를 검증·staging. NetworkX와 immutable graph 모듈 초기화. 알고리즘 사전 계산/추가 분할은 필요성 실측 전 보류.
- PR CI 및 원본 CPython parity → Vercel 테스트 브랜치 build → 실제 배포 commit 확인 → HTTP 및 MCP smoke → High/Instant 실제 Plugin 검증 → 리뷰/승인 → 정식 배포 및 MCP Plugin 패키지 생성/버전 호환표/Quick Start 업데이트. 기존 Skills-only 패키징/복원 지원은 대상에서 제외한다.
- Vercel 및 기존 Worker는 main 브랜치를 배포 대상으로 사용한다. main 병합은 실제 배포를 유발할 수 있으므로 사전 CI와 리뷰를 거치고 배포 후 revision/HTTP/MCP 검증 및 rollback 경로를 확인한다. Free Plan은 변경하지 않는다.
- 일반 입력 공개 전 요청 스키마/크기 제한, 접근 정책, 민감한 입력 로그 최소화와 실패 처리 검증. PoC 고정 입력 공개 endpoint와 일반 입력 서비스는 별도 취급.

## 검증 기준
- HTTP: 04e87da, /split/prepared 5/5 (중앙값 318.13ms), 4 병렬 route + search 5/5 (538.33ms). 원본 ranking digest 일치. CPU 시간이 아니며 10ms 한도 준수는 미확인.
- MCP: df5e664, 고정 사당/야탑/왕십리/군자. High/Instant 명시 호출 및 일반 추천 테스트는 사용자 긍정 보고(공유 링크 원문 직접 조회 불가, 명시 호출은 이전 대화 요약 확인). 별도 실제 연결 Tool 호출: adjusted, nonce formal-process-verification-20261202, 659 targets, 4 route computations, A/C/D ok, B partial, cap 1354.2s, digest aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4. 실제 호출의 wall/CPU time은 미반환.
- 정식 acceptance: 임의 지원 역 조합과 기존 회귀 사례, raw/adjusted, 모호/미지원/실패 케이스, 원본 전체 결과(Region/상권 계획 포함) 일치. High/Instant 반복 및 일반 자연어 요청 검증, Free는 별도 검증. 현재 고정 PoC 성공을 일반 입력/전체 계정 지원으로 과장하지 않는다.
- #13은 정책 폐기에 따라 종료(not planned), #20은 MCP 실행 안정성 및 엔진 우회 방지로 전환. #19 탐색 품질 별도.

- ChatGPT 전송 계약: 일반 recommend는 response_detail=compact로 모든 A–D 순위/비용 및 전체 Commercial Search Plan을 중복 없이 반환한다. 명시적 full은 원본 전체 결과로 회귀 및 디버깅에 사용하며 요청마다 새 실행이다. 원본 Ranking Hash와 signed context는 투영 전 전체 결과 기준. 실제 클라이언트 수신 한계는 별도로 측정한다.

- Discovery and user-facing explanation: [MCP user experience policy](MCP_USER_EXPERIENCE.md) (#29/#30). L1/L2 required; L3 exploratory; changed-input L4 requires a fresh actual call, reselect app when necessary. Refresh client metadata after MCP deployment; portable package changes require separate update. Default ordinary explanation is independent of compact/full transport.

## 2026-12-03 결정
Vercel 서울 CPython: recommend CPU 72.997/92.011 ms (handler thread, n=2); Cloudflare 427 ms invocation CPU (n=1). Ranking hash 동일, High 및 Instant 명시 선택 성공(Instant 사용자 보고와 서버 성공 로그; 직접 nonce 조인은 불가). Vercel Hobby 우선, 카드 미등록, quota 보호는 보류. 기존 Cloudflare 10ms 최적화 보류. Commercial 서명 계약 이관은 #32 provenance 해결과 별개. Preview debug는 토큰 필수, Production은 닫힘. 실제 배포·서명 설정·High/Instant commercial 검증 후에만 정식 이관 완료 표시.

## Agensi 무료 Skill-only 실험 배포 예외

일반 사용자용 Vercel MCP 정책은 유지한다. 별도 Agensi preview에 한해 수도권 정적 지하철역 추천을 단일 임시 Python 파일에서 실행하는 Skill-only 패키징을 허용한다. 기존 bundle/chunk 복원이나 MCP 실패 fallback은 부활시키지 않는다. 공통 엔진·데이터·순위 검증을 재사용하며, 상권/실시간/유료 도구는 제외한다. CI 및 실제 대상 agent 검증 전에는 정식 지원으로 표시하지 않는다. [빌드 및 출시 검증](../serving/agensi/README.md).

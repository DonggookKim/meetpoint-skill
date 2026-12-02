# MeetPoint

**한국어** | [English](README_en.md)

여러 출발지에서 이동하는 사람들을 위해 공평하고 효율적인 약속 장소 후보 지역을 찾는 ChatGPT 플러그인이다. 기존 Skills-only 방식과 Cloudflare MCP 원격 실행 경로를 함께 개발한다.

**현재 버전: v0.2.0 — Phase 2 Provider 통합.** Target 중심 엔진, 6종 Provider, A–D 탐색, 모임 가능 영역 생성 및 ChatGPT 기본 웹 검색을 통한 상권 근거 수집을 통합했다. 개발 환경의 CI와 원본 Runtime 복원은 검증했으며, v0.2.0을 실제 설치한 웹·모바일 환경에서의 검증과 공개 플러그인 배포는 아직 완료하지 않았다.

## 실행 경로 (2026-12-02)

- **Standalone Skills-only:** 기존 v0.2.0 실행 경로.
- **Cloudflare MCP:** Instant 우선 원격 실행 경로로 채택. 고정 4역 PoC에서 실제 MCP 계산을 확인했으며, 임의 입력과 전체 추천 결과 지원은 아직 개발 대상이다. 기존 배포를 대체하지 않는다.

[실행 및 배포 프로세스](docs/EXECUTION_AND_RELEASE.md) · [Cloudflare PoC](serving/cloudflare/README.md) · [정식 지원 #23](https://github.com/DonggookKim/meetpoint-skill/issues/23)

## 주요 기능

- 여러 참가자의 출발지와 교통수단을 입력받고 원본 출발지를 보존한다.
- 물리적 지하철역 등의 도착 후보(Target)를 확보하고 비교 가능한 이동비용을 계산하거나 수집한다.
- 네 가지 탐색 알고리즘을 활용하여 공평한 약속 장소 후보를 찾고, 지원 여부와 탐색 범위를 명시한다.
- 선정된 Target 주변에 설정 가능한 직선 반경의 모임 가능 영역을 생성하고 Target ID를 기준으로 중복을 제거한다.
- 선정된 영역의 음식점, 카페 등 모임 목적에 맞는 시설 정보를 ChatGPT 기본 웹 검색으로 수집한다. 이동비용 순위와 상권 근거는 분리한다.

MeetPoint의 목적은 최적의 도착 후보를 선정하는 것이며, 자체 길찾기 엔진을 구축하는 것이 아니다. 기존 데이터와 라이브러리를 재사용하며 기존 Standalone 방식은 사용자 API Key, 별도 플러그인, MCP 서버, 호스팅 서비스, Work 모드 또는 사용자 측 CLI를 요구하지 않는다.

## 사용 예시

- "홍대입구역, 강남역, 정자역에서 지하철로 출발하는 세 사람의 약속 장소 후보를 추천해 줘."
- "서울역, 잠실역, 수원역에서 출발할 때 이동비용이 공평한 지역과 주변 음식점·카페 근거를 비교해 줘."
- 직접 지정한 도착 후보들을 직선거리로 비교하거나, 출처와 기준이 명확하고 상호 비교 가능한 이동경로 근거를 확보했을 때 이를 활용하여 비교한다.

추천 결과는 약속 장소 후보 지역이며, 검증된 실시간 이동경로, 예약 또는 최종 개별 시설 순위를 의미하지 않는다.

## 아키텍처

```text
사용자 입력
  -> Origin Provider + Target Provider
  -> Distance Provider / Graph Provider
  -> A–D Target 탐색 + 공통 Evaluation / Ranking
  -> Target 중복 제거
  -> Meeting Region Provider
  -> Commercial Area Provider
  -> 알고리즘별 후보 + 독립적인 상권 근거
```

| Provider | 책임 | 초기 구현체 |
| --- | --- | --- |
| Origin | 원본 출발지 및 교통망 접근 거점 정의 | DirectOriginProvider |
| Target | 탐색 대상 후보 집합 확보 | StationTargetProvider, CustomTargetProvider |
| Distance | 비교 가능한 이동비용 제공 | GeometryProvider, EvidenceProvider, GraphDistanceProvider |
| Graph | 교통망, 가중치 및 Target 매핑 제공 | StaticTransitGraphProvider |
| Meeting Region | 선정된 Target 주변의 공간적 경계 정의 | TargetBufferProvider (S1) |
| Commercial Area | 출처가 명시된 상권 관측 정보 및 근거 확보 상태 | WebCommercialAreaProvider |

Data Contract, Catalog, Ranking, Orchestrator 및 Runtime 복원은 Provider의 책임과 구분한다. Station Catalog는 공통 데이터 집합이며, 물리적 역과 노선별 Graph Node는 서로 다른 개념이다. 역이 아닌 원본 출발지를 임의로 가까운 역으로 대체하지 않는다.

자세한 내용은 [Phase 2 아키텍처](docs/PHASE2_ARCHITECTURE.md) 및 [Runtime 입력 규약](skills/meetpoint/references/input.md)을 참고한다.

## 탐색 및 평가

| 알고리즘 | Phase 2 동작 방식 |
| --- | --- |
| A — 전수 탐색 (Exhaustive) | 주어진 유한 Target Catalog의 모든 후보를 평가 |
| B — 계층 탐색 (Hierarchical) | 논리적 평가 예산 내에서 공간적으로 분할한 후보 집합을 독립적으로 세분화하여 탐색 |
| C — 공통 도달 가능 영역 (Reachability intersection) | 모든 참가자의 이동비용 제한을 만족하는 이산 Target 탐색 |
| D — 교통망 Graph 탐색 (Transport graph) | 기존 최단 경로 계산 결과를 이용하여 Graph에서 공통 도달 가능한 Target 집합 탐색 |

A/B/D는 공통 평균비용 상한을 사용한다. 기본값은 초기 표본에서 확인한 최소 평균비용에 20%의 허용 여유를 더한 값이며, 명시적 상한 지정과 전수 탐색 결과에 기반한 사후 Benchmark도 지원한다. 모든 참가자의 비용을 확보한 적격 후보를 모집단 표준편차, 평균, 최대 이동비용, 안정적인 Target ID 순으로 정렬한다. C는 별도의 도달 가능 비용 제한을 사용한다. 거리(m)와 시간(s) 또는 서로 호환되지 않는 시간 기준은 혼합하지 않는다.

알고리즘 간에 동일한 Cache와 NetworkX 최단 경로 계산 결과를 재사용할 수 있다. B는 A보다 먼저 실행되며 후보 탐색 과정에서 A의 전수 평가 결과를 참조하지 않는다. 초기 표본 수(32개), 총 평가 예산(256개), Recall은 실험 단계다. A와 D의 결과는 동일할 수 있다. 지원하지 않는 알고리즘은 명시적으로 표시한다. 연속적인 Isochrone이나 정의된 탐색 범위 밖의 전역 최적해를 보장하지 않는다.

| 실행 방식 | A | B | C | D |
| --- | --- | --- | --- | --- |
| Phase 2 수도권 지하철 Graph | 지원 | 예산 제한 | 지원 | 지원 |
| Phase 2 Custom Target + Geometry | 지원 | 예산 제한 | 지원 | 미지원 |
| Phase 2 고정된 웹 검색 이동경로 근거 | 근거에 따라 지원 | 미지원 | 근거에 따라 지원 | 미지원 |
| 기존 Geometry 격자 탐색 | 지원 | 지원 | 지원 | 미지원 |
| 기존 고정 웹 검색 근거 | 근거에 따라 지원 | 미지원 | 근거에 따라 지원 | 미지원 |
| 기존 6개 역 지하철 데모 | 미지원 | 미지원 | 지원 | 지원 |

자세한 내용은 [유한 Target 탐색](docs/TARGET_SEARCH.md), [Distance Contract](docs/DISTANCE_CONTRACT.md) 및 [탐색 알고리즘 연구](docs/REGION_SEARCH.md)를 참고한다.

## 교통망 데이터 및 제한사항

수도권 지하철 Snapshot은 [subway-etl](https://github.com/minseok852/subway-etl)의 upstream commit `94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a`를 출처로 한다. 노선별 역 Node 801개, 방향성 Edge 1,900개, 노선 25개 및 잠정 물리적 역 집합 659개를 포함한다. 데이터는 반기(6월·12월) 단위 갱신을 목표로 한다. NetworkX의 multi-source Dijkstra를 활용하여 참가자마다 최단 경로를 한 번씩 계산한다.

- `raw`: 원본 Graph Edge 가중치를 그대로 사용한다.
- `adjusted` (기본값): 일반 환승에 포함된 주관적 180초 페널티를 제거한다. 그 외 추정 주행시간, 환승 도보 및 대기시간은 유지하며, 동일 승강장 환승의 가중치는 변경하지 않는다.
- 두 가중치 모두 실험용 정적 Graph 비용이며 현재의 실제 출발지부터 도착지까지의 이동시간이 아니다. 최초 탑승 대기, 출발지 접근 및 도착 후 이동, 운행 변경과 실시간 지연은 모델링하지 않는다.
- Graph 모드는 현재 지원되는 역이 명시된 지하철 출발지만 지원한다. 다른 출발지나 교통수단에는 호환 가능한 실제 웹 검색 근거 또는 별도의 직선거리 분석을 사용하며, 이동시간을 임의로 추정하지 않는다.

자세한 내용은 [Snapshot 출처 및 제한사항](data/transit/kr-seoul/README.md)을 참고한다.

## Meeting Region 및 Commercial Area

S1은 Target 중심의 설정 가능한 직선 반경 500m를 사용한다(실제 도보거리 500m가 아니다). 동일 Target은 중복 제거하고 모든 알고리즘의 선정 이력과 순위를 유지한다. S2–S5는 향후 개발 범위다.

Orchestrator는 제한된 상권 검색 계획을 생성한다(기본값: 중복 제거된 영역 중 8개). ChatGPT는 선정된 영역만 웹 검색하고 동일한 검색 결과를 재사용하며, 출처가 명시된 관측 정보를 원본 Python 엔진에 전달한다. Python에서 직접 HTTP를 호출하지 않으며 운영용 상권 데이터를 번들에 포함하지 않는다. 근거 확보 상태는 `ok`, `partial`, `unknown`으로 구분한다. 검증되지 않은 좌표를 영역 내부라고 단정하지 않으며, 검색 결과 수를 전체 시설 수로 해석하지 않는다. 상권 가중치, 적합성 평가 및 개별 시설까지의 이동비용 재평가 정책은 아직 확정하지 않았다.

자세한 내용은 [Meeting Region](docs/MEETING_REGIONS.md) 및 [Commercial Area 근거](docs/COMMERCIAL_AREAS.md)를 참고한다.

## 설치 및 Runtime

개인 플러그인 설치용 ZIP은 루트에 `plugin.json`과 `skills/meetpoint/SKILL.md`가 위치하도록 구성하며 Skill 스크립트, Asset, Reference 및 생성된 무결성 검증용 Bundle을 포함한다. 일반 GitHub 소스 코드 압축파일이 아닌, 빌드된 플러그인 Artifact를 다운로드하여 사용한다. 개발자용 패키징 명령은 다음과 같다.

```bash
python tools/build_runtime_manifest.py --check
python -m unittest discover -s tests -v
mkdir -p dist/meetpoint
cp -a plugin.json skills dist/meetpoint/
find dist/meetpoint -type d -name __pycache__ -prune -exec rm -rf {} +
python tools/build_runtime_bundle.py --output-dir dist/meetpoint/skills/meetpoint/references
(cd dist/meetpoint && zip -r ../meetpoint.zip plugin.json skills)
```

개발 테스트에는 Python과 NetworkX가 필요하지만 최종 사용자가 이 명령을 실행할 필요는 없다. 설치된 파일이 ChatGPT 기본 Python 실행 환경에 직접 마운트되지 않을 수 있으므로 기본적으로 [무결성 검증을 포함한 압축 Bundle 복원](skills/meetpoint/references/runtime-bundle-restore.md)을 사용하고, 디버깅 시에는 [원본 파일 직접 복원](skills/meetpoint/references/runtime-restore.md)을 사용한다. Manifest와 선택한 Profile을 검증해야 하며, 원본 알고리즘을 임의로 재작성하여 대체하지 않는다. Graph Runtime은 기본 Python 실행 환경에서 NetworkX를 사용할 수 있어야 한다.

## 검증 Baseline

Phase 2 통합 Stacked PR(#14–#18)은 기존 기능 회귀, Graph 시나리오, 구조화된 오류, Custom Target Fixture, Raw 및 Bundle 복원을 포함한 개발 테스트 61개를 통과했다. [통합 CI](https://github.com/DonggookKim/meetpoint-skill/actions/runs/46608142800)와 [패키징 CI](https://github.com/DonggookKim/meetpoint-skill/actions/runs/46608132835)는 Preview 검증 기준을 기록한 결과이며, 정식 버전 설치 환경 검증은 별도다.

| 시나리오 | A/D 1위 Target | B Top-5 Recall | A/D 완전한 비용 확보 | B 평가 수 |
| --- | --- | --- | --- | --- |
| 홍대입구 / 강남 / 정자 (raw) | 옥수 | 60% | 659/659 | 256 |
| 홍대입구 / 강남 / 정자 (adjusted) | 옥수 | 60% | 659/659 | 256 |
| 서울 / 잠실 / 수원 (adjusted) | 과천 | 100% | 659/659 | 256 |

위 결과는 Benchmark 모드에서 계산한 정적 Graph 비용에 기반하며 실제 이동시간 추정치가 아니다. 각 시나리오에서 최단 경로 계산 결과 3개를 재사용한다. B의 논리적 평가 횟수 감소가 동일한 비율의 길찾기 성능 향상을 의미하지는 않는다.

## 향후 개발 계획

- [#19 — Target 탐색 품질 지속 개선](https://github.com/DonggookKim/meetpoint-skill/issues/19): 후보 탐색, 공통 평가 기준 개선, 전수 탐색 대비 품질 및 비용 Benchmark.
- [#13 — Runtime 실행 성능](https://github.com/DonggookKim/meetpoint-skill/issues/13): Cold Start Bundle 전달 및 Instant/Free 호환성 개선. Provider 개발과 별도로 진행한다.
- 일반 ChatGPT 웹·모바일에 설치한 v0.2.0을 검증한다. High를 기준으로 개발하고 Instant에서의 안정성을 개선하며 Free 환경은 별도로 검증한다.
- Catalog와 Provider 지원 범위, 접근 거점 기반 이동경로를 확장한다. S2–S5 및 임의 가중치에 의존하지 않는 근거 기반 상권 적합성 평가를 연구한다.
- [#1 — 대안 탐색 알고리즘 연구](https://github.com/DonggookKim/meetpoint-skill/issues/1): Benchmark 근거로 필요성이 확인될 때까지 보류한다.

## 연구 참고자료

[Distance Provider 연구](docs/DISTANCE_PROVIDERS.md) 및 [탐색 알고리즘 후보](docs/REGION_SEARCH.md)에서 Halfway, rendezvous-mcp, r5py, Mapbox Agent Skills 등을 포함한 기존 조사 내용을 확인할 수 있다. 외부 프로젝트는 연구 참고자료이며 필수 Runtime 의존성이 아니다.

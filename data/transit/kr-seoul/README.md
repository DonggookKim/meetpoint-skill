# 수도권 철도 역사 정보 — 사전 확보용 스냅샷

## 출처 및 이용 조건

- 직접 획득한 파일: [subway-etl / output/station_nodes.csv](https://github.com/minseok852/subway-etl/blob/94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a/output/station_nodes.csv), upstream commit `94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a` (2026-08-21 UTC).
- Upstream Git blob SHA-1: `5a9b95f13632b7351815df20ca7829c1603603d8`. CSV를 변경하지 않고 반입한다.
- 원본 제공기관 자료를 가공한 **2차 데이터**이며, 최신 공식 원본을 직접 다운로드한 파일이 아니다.
- [Upstream 이용 조건](https://github.com/minseok852/subway-etl/blob/94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a/LICENSE): 산출물은 공공누리 제1유형 출처표시 조건에 따라 재배포 가능. 코드의 MIT 라이선스와 구별한다.

> 본 저작물은 서울교통공사와 행정안전부에서 공공누리 제1유형으로 개방한 서울 도시철도 열차운행시각표, 전국도시철도역사정보 표준데이터, 전국도시철도노선정보 표준데이터, 서울교통공사 역간거리 및 소요시간, 서울교통공사 환승역거리 소요시간 정보를 이용하여 minseok852/subway-etl에서 가공한 역사 노드 자료입니다. 원본은 공공데이터포털 및 서울열린데이터광장에서 제공됩니다.

원본 참조: [국가철도공단 전국도시철도역사정보](https://www.data.go.kr/data/15013205/standard.do), [노선정보](https://www.data.go.kr/data/15013203/standard.do), [열차운행시각표](https://www.data.go.kr/data/15098251/fileData.do), [역간거리 및 소요시간](https://data.seoul.go.kr/dataList/OA-12034/F/1/datasetView.do), [환승역거리 소요시간](https://data.seoul.go.kr/dataList/OA-13290/F/1/datasetView.do). GTX-A 일부 좌표는 운영사 자료, 타 노선 좌표 및 Wikidata(CC0)를 사용했다는 [upstream 기록](https://github.com/minseok852/subway-etl/blob/94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a/etl/manual_edges.py)이 있다.

## 범위 및 검증

- 801개 역-노선 행, 25개 노선. 물리적 역 801개라는 의미는 아니다.
- 열: id, station_name, line_key, tier, station_code, timetable_code, lat, lon. 코드는 문자열로 보존한다.
- 반입 시 행 수, 8개 필드, 고유 id, 고유 (line_key, station_code), 필수 역명/코드, 유효한 위경도 범위를 확인했다. 전체 역사 위치의 독립 교차검증은 미수행.
- Upstream id는 스냅샷 내부 대리키이므로 안정적인 Target ID로 사용하지 않는다. 이름만으로 동명이역을 병합하지 않으며, 물리적 환승역 매핑을 추후 검증한다.
- GTX-A 좌표 중 근사값이 존재하며 개통·개명·폐역·운영 상태의 현재성은 확인되지 않았다. 2026-08-21은 upstream 파일 커밋일이지 모든 레코드의 관측 기준일이 아니다.
- 출처 페이지는 확인했지만 2026-12-01 공식 원본 직접 다운로드는 실행 환경 DNS 오류로 실패했다. 최신성 검증 전까지 임시 초기 스냅샷으로 취급한다.
- 이동시간 간선도 초기 PoC용으로 원본 그대로 반입한다. 추정 간선과 환승 심리 페널티가 포함되어 있어 실제 이동시간으로 사용하지 않는다.
- 이 데이터는 개발용 사전 확보 자료이며 아직 Skill 실행 패키지에 포함하지 않는다. Station Target Provider 및 Graph Provider 개발 시 검증된 정규화 결과를 assets로 승격하고 runtime manifest를 갱신한다. 기존 신분당선 fixture 및 엔진 동작은 변경하지 않는다.

## 반기 갱신 정책

- 매년 6월 및 12월에 원본 제공기관 신규 버전을 확인한다. 공식 원본 직접 확보를 우선한다.
- 원본/스냅샷의 출처 URL, 이용조건, 자료 기준일(미확인 시 unknown), 다운로드일 및 해시를 기록한다.
- 역·노선 추가/삭제/이름 변경, 좌표 이동, 코드 충돌, 결측치, 환승 매핑, 영업 상태를 비교하고 변경 내역을 별도 PR로 검토한다.
- 신규 자료가 없으면 기존 데이터를 유지하고 확인일 및 결과만 기록한다. 미검증 자료를 자동 승격하지 않는다.
- 상권 데이터는 저장하지 않으며 계속 웹 검색으로 동적 획득한다.

## Graph PoC

- [station_edges.csv](https://github.com/minseok852/subway-etl/blob/94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a/output/station_edges.csv): 방향성 간선 1,900개, upstream blob `8946b9476077532e89f22cd00c31ccbe651cb2a1`. 동일 upstream 버전의 노드와 함께 보관한다.
- RIDE 및 TRANSFER, 초 단위 비용, 원본 출처 분류를 보존한다. upstream은 첫 탑승 대기시간, 급행, 실시간 운행 등을 모델링하지 않는다.
- 일반 환승 가중치에는 주관적 180초 페널티가 포함되어 있다. SHARED 환승에는 페널티가 없다. 원본과 해당 페널티만 차감한 결과를 독립 비교한다. 차감 후에도 추정 주행·도보·대기시간은 남으므로 실제 이동시간이라고 표시하지 않는다.
- 개발용 `tools/probe_subway_etl.py`는 NetworkX의 multi_source_dijkstra를 재사용하며, 원본 두 파일의 Git blob SHA-1을 검증한다. 실행은 개발 검증용으로만 제한하고 Skill 런타임에는 신규 의존성을 도입하지 않는다.
- 같은 이름과 환승 연결을 모두 만족하는 노드만 임시 물리 Target으로 묶는다. 최종 환승역 식별 규칙과 안정 ID는 별도 설계한다.

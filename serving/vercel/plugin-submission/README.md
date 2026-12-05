# MeetPoint: OpenAI 공개 심사 준비

이 디렉터리는 [OpenAI With MCP 제출 안내](https://developers.openai.com/plugins/deploy/submission)에 맞춘
공개 심사용 ZIP을 생성한다. 기존 Vercel PoC의 설치 설정, 서버, 엔진 및 순위 로직은
변경하지 않는다. Agensi ZIP과도 별개다. 첫 공개 범위는 **수도권 지하철역 간 약속 지역**이며
실시간 경로·음식점 검색·예약을 공개 기능으로 약속하지 않는다. 현재 서비스에 추가 도구가
노출되면 포털에서 모든 도구를 검토하며, 확인 없이 등록 범위를 넓히지 않는다.

## 공개 페이지 및 도메인 검증

기존 Flask 앱에 `/about`, `/support`, `/privacy`, `/terms`를 추가한다.
영문·한국어 기본 안내이며 추가 계정, DB, 추적 스크립트, 입력 폼은 없다.
기존 `/`, `/ping`, `/mcp`와 인증 설정은 변경하지 않는다.

- Production HTTPS 호스트의 위 경로를 각각 제출용 URL로 사용한다.
- 개인정보처리방침·이용약관은 검토 초안이다. 확인된 게시자/운영자, 시행일,
  비공개 개인정보 문의 채널, Vercel 실제 로그 보존·삭제 조건, 수탁/국외 처리 여부를
  확정한 후 초안 표시를 제거한다. GitHub Issues는 공개 기술 지원 전용이다.
- 출처 및 데이터별 이용 조건 확인은 별도 출시 게이트다. 현재 페이지는 기본 출처만 안내한다.
- 포털 발급 도메인 검증 문자열은 Vercel **Production** 환경 변수
  `MEETPOINT_OPENAI_APPS_CHALLENGE`에 정확히 설정하고 배포한다.
  `/.well-known/openai-apps-challenge`는 설정 시 평문 값 그대로, 미설정/잘못된 값이면 404를 반환한다.
  토큰을 저장소, ZIP, 로그에 넣지 않는다.
- 공개 페이지를 로그아웃 상태에서 확인하고 포털의 Verify Domain을 실행한다.
- 페이지 단독 테스트: `python3 -m unittest discover -s serving/vercel -p test_public_pages.py -v`.

## 개인정보처리방침 검토 근거 (2026-12-05)

- 유사 서비스: [Senaro stateless calculator](https://senaro.ai/mcp-privacy.html),
  [Safrow Labs MCP apps](https://safrow.com/mcp/privacy-policy),
  [Byway travel MCP](https://www.byway.travel/legal/mcp-policies),
  [MCP Tool](https://mcp-tool.com/privacy),
  [MetricDuck](https://www.metricduck.com/mcp/privacy).
  문구를 복제하지 않고 입력·로그·클라이언트·권리행사 구분만 참고했다.
- 기준: [OpenAI App Developer Terms](https://openai.com/policies/developer-apps-terms/),
  [Security & Privacy](https://developers.openai.com/plugins/guides/security-privacy),
  [MCP review](https://developers.openai.com/plugins/deploy/app-review),
  [MCP metadata reference](https://developers.openai.com/plugins/reference),
  [개인정보 보호법](https://www.law.go.kr/법령/개인정보보호법),
  [개인정보위 작성지침 목록 (2026.4.)](https://pipc.go.kr/np/cop/bbs/selectBoardList.do?bbsId=BS217).
- 코드 기준: `serving/vercel/app.py`, `serving/common/mcp_probe.py`,
  `recommend.py`, `commercial_mcp.py`. 자체 DB·요청 이력 저장 없음;
  요청/응답 전문 기록 의도 없음, 기술 로그와 상권 문맥(1시간 유효)은 구분.
  클라이언트의 선택적 _meta는 도착할 수 있지만 현재 도구 실행에 사용/저장하지 않음.
  오류·디버그·호스팅 로그의 실제 동작을 출시 대상 버전으로 재검증.
- 호스팅: [Runtime Logs](https://vercel.com/docs/logs/runtime) Hobby 1시간,
  [Tracing](https://vercel.com/changelog/vercel-tracing-is-now-generally-available)
  Hobby trace 3일(해당 기능 사용 여부 미확인),
  [Privacy Notice](https://vercel.com/legal/privacy-notice),
  [Terms](https://vercel.com/legal/terms), [DPA](https://vercel.com/legal/dpa).
  서울 실행 리전만으로 국외 처리 부재를 보장하지 않음.
  DPA는 Enterprise 적용 문구가 있으므로 Hobby 계약 및 적용 근거를 확인할 것.
- 출시 전 확정: 실제 운영자/개인정보 문의 담당 및 비공개 연락처, 시행일,
  법적 처리 근거, 실제 Vercel 계층별 데이터·로그 보존·삭제·수탁/국외 이전 조건
  (해당 시 국가, 수신자 및 연락처, 정보 항목, 시기·방법, 목적·보유기간,
  법적 근거, 거부 방법·영향), 개인정보 문의 처리와 보존 기준,
  지원 대상 연령 및 아동 관련 의무가 적용되는지, 최종 공개 도구 입력·출력·로그 대조.
  문의 채널이 생기면 문의 내용·연락처 처리와 보유기간도 명시한다.
  별도 개인정보 저장 시스템은 추가하지 않는다. 초안은 법률 검토 및 사실 확인 후 확정.

## ZIP 빌드

승인된 게시자 이름, 공개 HTTPS 페이지 네 곳, 실제 녹화 URL, 정사각형 PNG 아이콘을 준비한다.
지원 페이지에는 실제 문의 방법을 넣고, 개인정보처리방침에는 서버 및 호스팅 로그에서 실제로
수집·이용·공유·보존·삭제하는 내용을 확인한 뒤 적는다. 로컬 빌더는 입력 형식을 확인하지만
페이지의 실제 공개 상태나 내용까지 판정하지 않는다. 각 링크를 로그아웃 상태로 열어 확인한다.
선택한 게시자와 출시 국가도 제출 전에 확정한다. `--country`를 생략하면 국가를 ZIP에서 지정하지 않는다.

```sh
python3 serving/vercel/plugin-submission/build.py \
  --version "$RELEASE_VERSION" --publisher "$VERIFIED_PUBLISHER" \
  --website "$PUBLIC_WEBSITE_URL" --support "$PUBLIC_SUPPORT_URL" \
  --privacy "$PUBLIC_PRIVACY_URL" --terms "$PUBLIC_TERMS_URL" \
  --demo "$REVIEW_VIDEO_URL" --icon "$APPROVED_ICON_PATH" \
  --output meetpoint-openai-submission.zip
python3 -m zipfile -l meetpoint-openai-submission.zip
python3 -m unittest discover -s serving/vercel/plugin-submission -p 'test_*.py' -v
```

최종 ZIP은 루트에 `plugin.json`, `mcp.json`, `assets/icon.png`만 담는다.
`mcp.json`은 현재 Vercel PoC의 주소/전송 방식을 재사용한다. 검증 토큰, 인증 헤더,
개인 설치용 앱 바인딩, 포털이 발급한 연결 정보는 ZIP에 넣지 않는다.
빌더는 기존 출력 파일을 덮어쓰지 않는다.

## 심사 케이스와 데모

[`plugin.template.json`](plugin.template.json)에 자연어 사용자 프롬프트로 정상 5건, 제한 3건을
넣었다. **제출 대상 배포에서 8건 모두 아직 미실행**이다. 배포 리비전을 고정하고 각 케이스의
실제 호출명·인자·결과, 미호출 여부, 확인 결과를 기록한다. 추천 성공을 주장할 때에는
응답과 도구 결과를 대조하고, 새 검증에서의 Source Commit·Request ID·Ranking SHA-256은
별도 증빙에 보존한다. 이전 Dot 실행은 회귀 기준이지 제출 버전의 증거가 아니다.

녹화에서는 새 개발용 채팅을 열어 정상 5건과 제한 3건을 순서대로 보여준다. 후속 입력 케이스는
기준 출발지 네 곳을 같은 채팅에서 먼저 질의하고, 출발역 하나만 바꿔 새 계산을 확인한다.
실제 결과가 읽히도록 녹화하고 토큰, 다른 채팅과 계정 정보는 화면에 노출하지 않는다.
공개 또는 심사자가 로그인 없이 재생 가능한 권한으로 호스팅한 뒤 링크를 검사한다.

## 포털과 공개 전 체크리스트

- [ ] 게시자·출시 국가를 확정하고 소개·지원·개인정보처리방침·이용약관 페이지와 아이콘을 확인.
- [ ] 제출 대상 Vercel 배포 버전에서 5+3 케이스를 실행하고 실제 데모 녹화 링크를 확인.
- [ ] 최종 ZIP 빌드·검사. 포털에서 **With MCP**로 초안을 만들고 메타데이터 가져오기 확인.
- [ ] 포털에 표시된 호스트의 `/.well-known/openai-apps-challenge`에 발급 문자열만
  HTTPS 평문으로 제공해 소유권 확인. 개발용 Vercel Preview는 사용하지 않음.
- [ ] 운영 MCP 연결·스캔 성공 확인. 이 프로필은 비인증 읽기 전용 연결을 전제로
  한다. 운영에서 익명 접근이 승인되어 실제로 작동하는지 먼저 확인하고, 보호된 서버를
  비인증으로 표시하거나 bearer/API key를 ZIP에 쓰지 않는다. 포털은 bearer 입력을
  제공하지 않으므로 별도 인증이 필요하면 지원되는 OAuth 경로를 따로 준비.
- [ ] 스캔에서 실제 노출된 전 도구의 `readOnlyHint`, `openWorldHint`, `destructiveHint`
  부울 값이 동작과 일치하는지 확인. 추가 상권 도구가 표시되면 실제 동작과 설명 및
  심사 범위를 먼저 대조하고, 검증하지 않은 상권 기능은 공개 설명에 넣지 않음.
- [ ] 공개 가능 상태와 심사 제출·승인·게시를 별도로 확인. 게시 후 Free에서 검색 가능 여부와
  실제 `recommend` 호출을 독립적으로 검증하고, 모바일의 자연어 호출도 별도로 점검.

이 PR은 준비 코드와 리뷰 초안이며 포털 업로드, 제출, 배포, 운영 설정 변경을 수행하지 않는다.

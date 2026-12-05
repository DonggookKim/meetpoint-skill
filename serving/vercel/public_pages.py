"""Minimal, static listing pages. No analytics, forms or user storage."""
import os
from flask import Blueprint, Response

public_pages = Blueprint("public_pages", __name__)
REPO = "https://github.com/DonggookKim/meetpoint-skill"
ISSUES = REPO + "/issues"

STYLE = """
body{font-family:system-ui,sans-serif;line-height:1.65;max-width:760px;margin:0 auto;
padding:24px;color:#172033;background:#fff;overflow-wrap:anywhere}
nav{display:flex;flex-wrap:wrap;gap:16px;border-bottom:1px solid #ddd;padding-bottom:16px}
a{color:#175b9d}h1{font-size:2rem}h2{font-size:1.2rem;margin-top:28px}
.notice{border-left:3px solid #a16207;padding:8px 12px;background:#fff8e5}
footer{margin-top:32px;border-top:1px solid #ddd;padding-top:12px;font-size:.9rem}
@media(prefers-color-scheme:dark){body{background:#131820;color:#eef2f7}
a{color:#9acaff}.notice{background:#342b1a}}
"""

def page(title, body):
    # Only developer-authored constants are interpolated, never request input.
    html = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | MeetPoint</title><style>{STYLE}</style></head><body>
<nav aria-label="MeetPoint"><a href="/about">MeetPoint</a>
<a href="/support">지원 / Support</a><a href="/privacy">개인정보 / Privacy</a>
<a href="/terms">약관 / Terms</a></nav><main><h1>{title}</h1>
{body}</main><footer><a href="{REPO}">GitHub · MeetPoint</a></footer></body></html>"""
    return Response(html, content_type="text/html; charset=utf-8", headers={
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    })


@public_pages.get("/about")
def about():
    return page("MeetPoint", """
<p>여러 사람이 각자의 출발역에서 지하철로 이동할 때 이동 부담이 고른 약속 지역을 추천합니다.</p>
<p lang="en">Find meeting areas that balance estimated subway travel times for people starting from different stations.</p>
<h2>지원 범위 / Scope</h2>
<p>수도권 지하철역에서 출발하는 2~30명, 전원 지하철 이용을 기준으로 후보 역과 예상 이동비용을 비교합니다. 실시간 길찾기, 최초 탑승 대기시간, 역까지의 접근 및 도착 후 이동은 반영하지 않습니다. 식당 예약이나 결제를 제공하지 않습니다.</p>
<p lang="en">Supports 2–30 participants starting at stations in the Seoul metropolitan subway network. Estimates are based on static graph costs, not live or door-to-door directions. No bookings or payments.</p>
<h2>데이터 / Data</h2>
<p>수도권 교통망 자료는 <a href="https://github.com/minseok852/subway-etl">subway-etl</a>에서 가공한 공공데이터를 기반으로 합니다. 원천은 서울교통공사 등 공공기관이며, 기본 산출물은 공공누리 제1유형 출처표시 조건을 따릅니다. 운영사 자료와 추정값을 포함할 수 있습니다. 실제 출처와 적용 범위는 <a href="https://github.com/DonggookKim/meetpoint-skill/tree/main/data/transit">데이터 기록</a>을 참고하세요.</p>
<p lang="en">The network is derived from public transit datasets processed by subway-etl, with estimated costs. See the linked source records for provenance and limitations.</p>
""")


@public_pages.get("/support")
def support():
    return page("지원 / Support", f"""
<p>오류 신고, 기능 제안 및 사용 관련 문의는 <a href="{ISSUES}">MeetPoint GitHub Issues</a>에서 접수합니다.</p>
<p>오류를 재현할 수 있는 최소 정보만 제공해 주세요. 공개 이슈에 실제 거주지, 개인 식별 정보, 채팅 전문, 토큰 등을 올리지 마세요.</p>
<p class="notice">개인정보 관련 비공개 문의 채널은 공개 출시 전에 확정할 예정입니다. 현재 공개 이슈에는 개인정보를 적지 마세요.</p>
<p lang="en">Use GitHub Issues for general support, bugs and suggestions. Issues are public; do not post personal details, full conversations or credentials. A private privacy-request contact will be confirmed before public launch.</p>
""")


@public_pages.get("/privacy")
def privacy():
    return page("개인정보처리방침 / Privacy policy", """
<p class="notice">검토 초안 / Review draft · 2026-12-05. 시행일, 개인정보처리자 및 비공개 연락처, 법적 처리 근거와 호스팅 처리·국외 이전 조건은 공개 출시 전에 확정합니다. This draft is not yet in force; the controller, private contact, effective date, legal bases and hosting/transfer arrangements must be confirmed before release.</p>
<p>MeetPoint는 별도 회원가입 없이 여러 출발역의 예상 지하철 이동비용을 비교하는 무상태 계산 서비스입니다. 이용자의 입력과 추천 결과를 자체 데이터베이스에 보관하지 않습니다. 이 방침은 MeetPoint MCP 및 자체 안내 페이지에 적용됩니다.</p>
<p lang="en">MeetPoint is a stateless service for comparing estimated subway travel costs from several origin stations, without a separate user account. It does not maintain its own database of user inputs or recommendations. This notice covers the MeetPoint MCP service and its own information pages.</p>
<h2>1. 처리하는 정보와 목적 / Data and purposes</h2>
<ul>
<li>추천 계산: 출발역 이름 또는 역 식별자, 요청 내 참가자 식별자, 이동수단 및 계산 옵션. 선택적으로 출발지 좌표, 모임 목적·시설 분류, 검증용 식별자 등을 처리할 수 있습니다.</li>
<li>상권 기능(사용 가능한 경우): 후보 지역의 검색 계획과 클라이언트가 전달한 검색어, 시설 정보, 출처 URL, 좌표 및 서명된 상권 문맥을 처리합니다. 이 기능은 예약·결제 기능이 아닙니다.</li>
<li>프로토콜 및 접속: MCP 요청 식별자와 HTTP 요청 정보를 통신·응답 처리에 사용합니다. ChatGPT 등 클라이언트가 사용자·세션 식별용 메타데이터, 언어, 대략적 위치 등을 추가로 전달할 수 있으나, 현재 MeetPoint는 이러한 선택적 클라이언트 메타데이터를 추천, 사용자 추적 또는 자체 저장에 이용하지 않습니다.</li>
<li>운영: 도구·메서드, 요청 ID, 결과 해시, 처리 시간, 성공·오류 상태 및 배포 버전 등을 장애 확인과 운영에 사용합니다.</li>
</ul>
<p>이름, 이메일, 전화번호, 실제 주소, 결제정보, 고유식별정보, 민감정보 또는 대화 전문은 추천에 요구하지 않습니다. 출발역 및 좌표도 다른 정보와 결합하면 개인을 식별할 수 있으므로 필요한 역 정보만 제공하고 자유 입력란에 개인정보를 넣지 마세요.</p>
<div lang="en">
<ul>
<li>Calculation: origin station names or IDs, request-local participant IDs, travel modes and calculation options; optionally origin coordinates, meeting purpose, facility categories and diagnostic identifiers.</li>
<li>Commercial context, when available: regional search plans, client-supplied queries, venue details, source URLs, coordinates and signed context. This is not a booking or payment service.</li>
<li>Protocol and connection: MCP request identifiers and HTTP request information are handled to communicate and respond. Clients such as ChatGPT may also transmit user/session identifiers, locale or approximate location; the current application does not use optional client metadata for recommendations, tracking or its own storage.</li>
<li>Operations: tool/method names, request IDs, result hashes, timings, success/error status and deployment revision for service diagnostics.</li>
</ul>
<p>Recommendations do not require names, emails, phone numbers, home addresses, payment data, government identifiers, sensitive information or full chat histories. Station and coordinate information can identify someone in combination with other data; provide only necessary station details and avoid personal data in free-text fields.</p>
</div>
<h2>2. 보유 및 파기 / Retention and disposal</h2>
<p>MeetPoint는 요청을 처리하는 동안 필요한 입력을 메모리에서 사용하고, 결과를 요청한 MCP 클라이언트로 반환합니다. 자체 계정 DB, 요청·응답 이력 DB 또는 사용자별 세션 저장 기능은 없습니다. 요청 처리 이후 입력과 추천 결과를 자체 영구 저장소에 기록하지 않습니다. 상권 기능의 서명된 문맥은 클라이언트에 반환되며 서버에 세션으로 저장되지 않습니다. 현재 토큰 유효기간은 1시간이며, 이는 클라이언트의 보관 기간을 뜻하지 않습니다.</p>
<p>애플리케이션은 요청·응답 전문과 인증 토큰을 의도적으로 로그에 기록하지 않습니다. 운영 기술 로그는 Vercel을 통해 처리됩니다. Vercel 공식 문서상 Hobby Runtime Logs의 조회·보존 기간은 1시간입니다. 이는 호스팅 계층의 모든 접속 기록, 추적 정보 또는 보안 기록의 파기 시점을 보장하지 않습니다. 실제 프로젝트의 추적·로그 전달 설정 및 기타 기록의 보존·삭제 조건은 출시 전 확인합니다.</p>
<p lang="en">Inputs are used in memory to compute results and returned to the requesting MCP client. MeetPoint has no account, request/response history or per-user session database and does not persist inputs or recommendations in its own storage after processing. Signed commercial context is returned to the client, not stored as a server session. Its current one-hour validity does not determine client retention. The application does not intentionally log complete request/response bodies or authentication tokens. Operational logs are handled through Vercel. Its published Hobby Runtime Logs retention is one hour; this is not a guarantee for all platform access records, traces or security data. Actual project tracing, log forwarding and other retention/deletion settings remain to be verified before launch.</p>
<h2>3. 제3자 처리 및 국외 이전 / Providers and international transfers</h2>
<p>Vercel Inc.의 호스팅 환경에서 MCP 요청과 안내 페이지를 처리합니다. 서버 실행 지역은 서울(icn1)로 설정되어 있으나, 글로벌 네트워크, 기술 로그, 지원 및 보안 처리가 모두 국내에서만 이루어진다는 의미는 아닙니다. 실제 국외 이전 여부, 이전되는 정보·국가·수신자·시기 및 방법, 목적·보유 기간, 법적 근거와 거부 방법 및 영향을 확인하여 필요한 경우 공개 출시 전에 이 방침에 명시합니다. Hobby 플랜에 적용되는 계약 조건 역시 확인 대상입니다.</p>
<p>추천 결과는 요청한 ChatGPT 등 MCP 클라이언트로 반환됩니다. 이용자의 대화·계정과 클라이언트가 수행하는 별도 웹 검색은 해당 제공자의 정책에 따라 처리됩니다. MeetPoint는 이를 자체적으로 보관하거나 삭제할 수 없습니다. 지원을 위해 외부 GitHub 링크를 열거나 문의를 게시하는 경우에는 GitHub의 정책이 적용되며 공개 이슈에 개인정보를 입력하지 마세요.</p>
<p>MeetPoint는 이용자 정보를 광고주나 데이터 중개업자에게 판매하거나 광고 목적으로 제공하지 않으며, 서비스 제공에 필요한 처리 외의 제3자 제공을 목적으로 하지 않습니다. 법령상 요구되는 적법한 공개는 예외가 될 수 있습니다.</p>
<p lang="en">Vercel Inc. hosts the MCP service and information pages. Function execution is configured for Seoul (icn1); this does not guarantee that global network, logging, support or security processing remains in Korea. Before launch, the operator must confirm applicable Hobby terms and actual international transfers, including data, countries, recipients, timing and method, purpose, retention, legal basis and refusal options/consequences, and disclose these where required. Results are returned to the requesting MCP client. Conversations, accounts and separate client web searches are governed by the respective providers; MeetPoint cannot retain or delete their records on their behalf. GitHub's policy applies when you follow its support links or post an issue. Do not post personal details publicly. MeetPoint does not sell user data or disclose it for advertising or data brokerage. Legally required disclosures may apply.</p>
<p><a href="https://vercel.com/legal/privacy-notice">Vercel Privacy Notice</a> · <a href="https://openai.com/policies/kr-privacy-policy/">OpenAI Privacy Policy (Korea)</a> · <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub Privacy Statement</a></p>
<h2>4. 추적·학습 및 안전조치 / Tracking, training and safeguards</h2>
<p>MeetPoint 자체 MCP와 안내 페이지는 사용자 추적 쿠키, 광고 추적, 분석 스크립트 또는 사용자 프로파일을 구현하지 않습니다. 이용자 입력과 추천 결과를 자체 AI 학습이나 사용자 행동 분석용으로 축적하지 않습니다. HTTPS 통신, 입력 검증, 요청 크기 제한, 운영 비밀의 환경변수 관리 및 요청 본문을 기록하지 않는 로깅 설계를 적용합니다. 외부 플랫폼의 자체 처리 및 학습 설정은 해당 플랫폼에서 확인해야 합니다.</p>
<p lang="en">The MeetPoint MCP and its own information pages do not implement tracking cookies, ad trackers, analytics scripts or user profiles. MeetPoint does not accumulate user inputs or results for its own AI training or behavioral analytics. Safeguards include HTTPS, input validation, request size limits, environment-managed operational secrets and logging designed to exclude raw request bodies. External platform processing and training controls are separate.</p>
<h2>5. 권리 행사 및 문의 / Rights and contact</h2>
<p>선택 정보는 제공하지 않아도 됩니다. 필수 출발역 정보가 없으면 추천을 계산할 수 없습니다. 이용자는 도구 사용을 중단하고, 관련 법령에 따라 개인정보 열람·정정·삭제·처리정지 및 해당하는 경우 동의 철회 등 권리를 행사할 수 있습니다. 자체 저장된 사용자 이력이 없더라도 운영 기록이나 문의 자료 등 실제로 보유하는 정보가 있다면 그 범위에서 요청을 검토합니다. 이용자 또는 적법한 대리인의 권리 행사를 위해 필요한 최소 정보만 확인하며, 법령상 제한이 있는 경우 그 사유를 안내합니다.</p>
<p>ChatGPT에 보관된 정보는 ChatGPT의 개인정보 설정과 권리 행사 절차를 이용하세요. MeetPoint 개인정보처리자 및 비공개 권리 행사 연락처는 출시 전 확정합니다. 공개 <a href="/support">지원 페이지</a>에는 일반 기술 문의만 남기고 개인정보를 게시하지 마세요.</p>
<p>국내 개인정보 침해 상담은 <a href="https://privacy.kisa.or.kr/">개인정보침해신고센터</a>(118), 분쟁조정은 <a href="https://www.kopico.go.kr/">개인정보분쟁조정위원회</a>(1833-6972)를 이용할 수 있습니다.</p>
<p lang="en">Optional fields can be omitted; without required origin stations the calculation cannot proceed. You may stop using the tool and exercise applicable rights to access, correct, delete or restrict processing and withdraw consent where relevant. Even without a user history database, we will consider requests against information actually held, such as operational records or support correspondence, using only information necessary to verify the requester or authorized representative and explaining any legal limitations. Use ChatGPT privacy controls for records held by ChatGPT. The MeetPoint controller and private rights-request contact must be finalized before launch; public support is for technical inquiries only. In Korea, contact the KISA privacy reporting center (118) or the Personal Information Dispute Mediation Committee (1833-6972) for assistance.</p>
<h2>6. 변경 / Changes</h2>
<p>처리하는 정보, 목적, 저장 방식 또는 제공자가 변경되면 관련 법령에 따라 방침을 갱신하고 시행일과 변경 내용을 안내합니다.</p>
<p lang="en">If processing, purposes, storage or providers change, this notice will be updated with its effective date and changes communicated as required by applicable law.</p>
""")


@public_pages.get("/terms")
def terms():
    return page("서비스 이용약관 / Terms of service", """
<p class="notice">공개 출시 전 검토 초안 / Pre-release draft. 운영자 및 시행일은 공개 출시 전에 확정합니다.</p>
<h2>서비스 / Service</h2>
<p>MeetPoint는 약속 지역 선택을 돕는 참고용 계산 서비스입니다. 지원되는 지하철역의 정적 교통망 비용을 비교하며 실시간 운행, 실제 도착시간, 시설 운영 상태 또는 예약 가능 여부를 보장하지 않습니다.</p>
<p lang="en">MeetPoint provides informational meeting-area estimates, not live navigation, guaranteed arrival times, venue availability or reservations.</p>
<h2>이용 / Acceptable use</h2>
<p>필요한 출발역과 계산 조건만 제공하고 타인의 개인정보를 불필요하게 입력하지 마세요. 서비스를 방해하거나 악용하거나 접근 제한을 우회하지 마세요.</p>
<p lang="en">Provide only necessary trip inputs. Do not unnecessarily disclose others' personal information, abuse the service or bypass access restrictions.</p>
<h2>제한 / Limitations</h2>
<p>데이터와 기능은 변경될 수 있으며 점검, 오류 또는 호스팅 제한으로 서비스를 이용하지 못할 수 있습니다. 중요한 일정에는 실제 운행 정보를 별도로 확인하고 최종 장소와 이동 방법은 사용자가 결정합니다. 관련 법령상 보장되는 권리는 제한하지 않습니다.</p>
<p lang="en">Data and features may change and availability may be interrupted. Check actual transit information for important trips and make your own final travel decisions. Nothing here limits mandatory statutory rights.</p>
<p><a href="/support">지원 / Support</a> · <a href="/privacy">개인정보처리방침 / Privacy policy</a></p>
""")


@public_pages.get("/.well-known/openai-apps-challenge")
def openai_challenge():
    token = os.getenv("MEETPOINT_OPENAI_APPS_CHALLENGE", "")
    # Serve the exact portal-issued value, never a default or a different secret.
    # The operator sets the variable in Production only.
    if not token or len(token) > 4096 or any(not 33 <= ord(c) <= 126 for c in token):
        return Response("Not found", status=404, content_type="text/plain; charset=utf-8",
                        headers={"Cache-Control": "no-store"})
    return Response(token, content_type="text/plain; charset=utf-8",
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

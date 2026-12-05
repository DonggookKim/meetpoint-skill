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
<p class="notice">공개 출시 전 검토 초안 / Pre-release draft. 운영자 신원, 비공개 문의 채널 및 호스팅 로그의 보존·처리 조건은 출시 전 확인 후 확정합니다.</p>
<h2>처리 정보 및 목적 / Data and purpose</h2>
<p>MeetPoint는 별도 회원가입을 요구하지 않습니다. 추천 계산에 출발역, 요청 내부 참가자 ID, 이동수단, 계산 옵션을 사용합니다. 현재 MCP 규약은 선택적으로 좌표, 모임 목적 및 상권 검색 근거도 받을 수 있습니다. 이름, 이메일, 전화번호, 계정 ID 또는 전체 대화를 요구하지 않습니다. 출발역이나 좌표가 개인과 연결되면 개인정보가 될 수 있으므로 필요한 정보만 제공하세요.</p>
<p lang="en">The service requires no separate account. It processes origin stations, request-local participant IDs, travel modes and calculation options. The existing MCP interface can also receive optional coordinates, meeting purpose and commercial-search evidence. Names, emails, phone numbers, account identifiers and full chats are not required.</p>
<h2>저장 및 로그 / Storage and logs</h2>
<p>요청 데이터는 계산을 위해 처리됩니다. 현재 애플리케이션에는 사용자 계정 DB나 요청 본문을 영구 저장하는 기능이 없으며, 애플리케이션 로그에 요청 본문이나 인증 토큰을 직접 기록하지 않습니다. 장애 확인을 위해 요청 ID, 결과 해시, 도구명, 처리시간 및 상태 등의 기술 로그를 기록합니다. Vercel 호스팅 계층은 접속·운영 정보를 별도로 처리할 수 있습니다. 호스팅 로그의 실제 보존 기간 및 삭제 가능 범위는 공개 출시 전 확인합니다.</p>
<p lang="en">Request data is processed to calculate results; there is no application account database or intentional persistent request-body storage. Application logs contain technical diagnostics such as request IDs, result hashes, tool names, processing time and status, not raw request bodies or authentication tokens. Vercel may separately process connection and operational metadata. Hosting retention and deletion arrangements are pending verification.</p>
<h2>제공 및 수탁 / Recipients</h2>
<p>ChatGPT에서 전달한 도구 인자를 Vercel에서 실행하고 계산 결과를 ChatGPT로 돌려줍니다. ChatGPT 또는 사용자가 수행하는 외부 검색과 각 플랫폼의 처리는 해당 플랫폼 정책에 따릅니다. MeetPoint는 광고 추적, 개인정보 판매 또는 사용자 프로파일링 기능을 구현하지 않습니다.</p>
<p lang="en">Tool inputs are processed on Vercel and results returned to ChatGPT. Platform processing and external searches initiated by ChatGPT or users are governed by the relevant providers. MeetPoint does not implement ad tracking, personal-data sales or user profiling.</p>
<p><a href="https://vercel.com/legal/privacy-policy">Vercel Privacy Policy</a> · <a href="https://openai.com/policies/privacy-policy/">OpenAI Privacy Policy</a></p>
<h2>선택 및 권리 / User controls</h2>
<p>선택 정보는 제공하지 않아도 되며 사용자는 도구 사용을 중단할 수 있습니다. ChatGPT에 저장된 대화·계정 정보는 ChatGPT 설정에서 관리합니다. MeetPoint 관련 열람·정정·삭제 등 문의 방법은 공개 출시 전에 비공개 연락처와 함께 확정합니다. <a href="/support">지원 페이지</a>의 공개 이슈에는 개인정보를 올리지 마세요.</p>
<p lang="en">You may omit optional inputs or stop using the tool. Manage ChatGPT conversations and account data through ChatGPT settings. A private channel for MeetPoint privacy requests will be confirmed before launch; do not disclose personal data in public issues.</p>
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

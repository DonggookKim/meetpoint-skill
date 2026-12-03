---
name: meetpoint-seoul-subway-meetup
description: Calculate fair and efficient meetup areas for 2–30 people departing from Seoul metropolitan subway stations using the actual offline MeetPoint engine. 수도권 지하철 약속 장소, 중간 지점, 이동시간 균형 추천.
version: "0.1.0"
---

# MeetPoint: Seoul Subway Meetup Planner

Free offline station-only edition. Use for multiple people travelling by Seoul-area subway. No live directions, driving, walking-only, mixed modes, restaurant/venue lookup, web search, paid tools or external MeetPoint MCP.

## Execute
1. Extract explicit origin station names and travel mode; ask for missing or ambiguous identities. Preserve participant order, including repeated stations. Never replace an origin with a guessed nearby station. For non-transit or mixed requests explain that this edition does not support them.
2. Use the provided `scripts/meetpoint.py` unchanged as one temporary UTF-8 file. Python 3.10+ with an already available NetworkX 3.x is required. Pass JSON on stdin or as one process argument (use safe argument APIs, not interpolated shell commands). No adjacent files, network access, package installation, code rewriting, or external services are needed. Example JSON:

```json
{"origins":[{"id":"A","station":"사당역","mode":"transit"},{"id":"B","station":"야탑역","mode":"transit"},{"id":"C","station":"왕십리역","mode":"transit"},{"id":"D","station":"군자역","mode":"transit"}],"graph_weight":"adjusted"}
```

Use adjusted by default; raw only when explicitly requested. On any changed origin or supported travel option execute the script again with the new inputs. If no Python tool, missing dependency, missing file, malformed response, nonzero exit, or status other than ok, explain the actual limitation; do not fabricate or substitute a recommendation. For station_ambiguous ask the user to distinguish the candidates and pass the exact station_target_id. For unknown stations do not substitute.

## Present results
- Use only the actual successful JSON. Compare distinct station regions from the returned method shortlists, preserving each method's order and noting partial search when relevant.
- Show each participant's estimated travel minutes (costs in origin order, seconds divided by 60), mean and maximum, and explain the balance. A/D prioritize fairness under a shared mean cap; B is bounded hierarchical search; C ranks fairness within a maximum-time threshold, not guaranteed minimum maximum. Do not describe the first result as necessarily fastest for everyone.
- State that times are static estimates from a pinned rail snapshot, excluding first boarding wait, access and egress; current schedules/operating conditions are not verified. No venue quality or live commercial information is available. Show dataset/version and ranking hash only when useful or requested.
- Respond in the user's language. Example: "사당역, 야탑역, 왕십리역, 군자역에서 모두 지하철로 가는데 공평한 약속 지역을 추천해 줘." / "홍대입구역으로 출발지를 바꿔 다시 계산해 줘."

Do not claim that the script ran if actual execution could not be verified.

# Meeting Region Provider (Phase 2 C)

S1 TargetBufferProvider reuses MeetingRegion contract. The boundary is represented analytically by a WGS84 center and a configurable haversine straight-line radius (default 500 m), not a walking catchment, inferred commercial polygon or actual pedestrian route. Containment compares haversine distance to the radius. Region identity includes the target and radius.

After A–D ranking, deduplicate the shortlist by target ID only. Preserve every method/rank membership and the original target and shared travel evaluation. Overlapping but different targets remain separate; no geometry merge or combined ranking. This union is intended for subsequent commercial evidence collection. S2–S5 remain deferred.

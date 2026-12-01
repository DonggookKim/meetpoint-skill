"""Phase 2 provider contracts; explicit origin, target and evidence semantics."""
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Protocol, Sequence, Tuple

from core import Point, Origin, Cost, ProviderCapabilities


class ProviderError(ValueError):
    """Stable machine-readable error without breaking ValueError callers."""

    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.details = details

    def as_dict(self):
        return {"status": "error", "code": self.code, "reason": str(self),
                "details": self.details}


@dataclass(frozen=True)
class AccessPoint:
    point: Point
    cost: Optional[Cost] = None
    graph_node_ids: Tuple[str, ...] = ()


@dataclass(frozen=True)
class ResolvedOrigin:
    origin: Origin
    access_points: Tuple[AccessPoint, ...] = ()
    station_target_id: Optional[str] = None


@dataclass(frozen=True)
class Target:
    target_id: str
    type: str
    name: str
    point: Point
    source: Mapping[str, Any] = field(default_factory=dict)
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.target_id or not self.type or not self.name:
            raise ValueError("target identity required")
        if self.target_id != self.point.id:
            raise ValueError("target and point identity mismatch")
        self.point.xy


@dataclass(frozen=True)
class TargetCatalog:
    targets: Tuple[Target, ...]
    source: Mapping[str, Any] = field(default_factory=dict)
    scope: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        ids = [target.target_id for target in self.targets]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("nonempty unique target catalog required")


@dataclass(frozen=True)
class MeetingRegion:
    region_id: str
    target_id: str
    provider: str
    boundary: Mapping[str, Any]


@dataclass(frozen=True)
class CommercialEvidence:
    region_id: str
    provider: str
    status: str
    observations: Tuple[Mapping[str, Any], ...] = ()
    sources: Tuple[str, ...] = ()
    assessment: str = "unknown"
    coverage: Mapping[str, Any] = field(default_factory=dict)
    evidence_kind: str = "web"
    purpose: str = "general meeting"


class OriginProvider(Protocol):
    def resolve(self, origins: Sequence[Origin],
                selectors: Optional[Mapping[str, str]] = None) -> Sequence[ResolvedOrigin]: ...


class TargetProvider(Protocol):
    def discover(self) -> TargetCatalog: ...


class DistanceProvider(Protocol):
    unit: str
    name: str
    capabilities: ProviderCapabilities

    def cost(self, origin: Origin, target: Point) -> Cost: ...


class GraphProvider(Protocol):
    def load(self) -> Any: ...


class MeetingRegionProvider(Protocol):
    def build(self, target: Target) -> MeetingRegion: ...


class CommercialAreaProvider(Protocol):
    def evaluate(self, region: MeetingRegion) -> CommercialEvidence: ...

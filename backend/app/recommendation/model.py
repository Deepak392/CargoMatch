"""Plain data types for matching. No database or LLM imports (BR-01)."""
from dataclasses import dataclass, field
from datetime import date

YES, NO, UNKNOWN = 'yes', 'no', 'unknown'


def tri_and(values):
    """'no' if any no; else 'unknown' if any unknown; else 'yes'. Empty -> 'yes'."""
    values = list(values)
    if NO in values:
        return NO
    return UNKNOWN if UNKNOWN in values else YES


def tri_or(values):
    """'yes' if any yes; else 'unknown' if any unknown; else 'no'. Empty -> 'unknown' (no evidence)."""
    values = list(values)
    if not values:
        return UNKNOWN
    if YES in values:
        return YES
    return UNKNOWN if UNKNOWN in values else NO


@dataclass(frozen=True)
class Shipment:
    shipment_id: str
    cargo_category: str
    quantity: int
    total_weight_kg: float
    dimensions_cm: tuple[float, float, float]
    pickup_locality_id: str
    destination_locality_id: str
    required_capabilities: tuple[str, ...] = ()
    preferred_capabilities: tuple[str, ...] = ()

    @classmethod
    def from_snapshot(cls, shipment_id, s):
        return cls(shipment_id, s['cargo_category'], s['quantity'], float(s['total_weight_kg']),
                   tuple(float(x) for x in s['dimensions_cm']), s['pickup_locality_id'],
                   s['destination_locality_id'], tuple(sorted(s['required_capabilities'])),
                   tuple(sorted(s['preferred_capabilities'])))


@dataclass(frozen=True)
class ProviderFacts:
    provider_id: str
    name: str
    record_status: str
    data_status: str
    base_locality_id: str | None
    cargo: tuple[dict, ...] = ()
    capabilities: tuple[dict, ...] = ()
    areas: tuple[dict, ...] = ()
    vehicles: tuple[dict, ...] = ()
    routes: tuple[dict, ...] = ()


@dataclass(frozen=True)
class Context:
    as_of: date
    locality_zone: dict  # locality_id -> zone_id
    stale_after_days: int = 180
    # Graph corroboration per provider ({pid: {'capabilities': {code: [chunk_ids]}, 'cargo': {code: [...]}}}),
    # or None when the graph is unavailable -> the factor is dropped and the run is marked degraded.
    graph: dict | None = None
    locality_city: dict = field(default_factory=dict)

    def intercity_pair(self, shipment):
        origin = self.locality_city.get(shipment.pickup_locality_id)
        destination = self.locality_city.get(shipment.destination_locality_id)
        return (origin, destination) if origin and destination and origin != destination else None


@dataclass
class Check:
    """One hard-constraint check: result is yes/no/unknown, reason set when not yes."""
    name: str
    result: str
    reason: str | None = None
    fact_refs: list[str] = field(default_factory=list)

"""Versioned ranking configuration (FR-REC-09). Weights are starting hypotheses to be evaluated,
not claims of optimality. Changing any value requires a new VERSION."""

VERSION = 'rank-v1'

WEIGHTS = {
    'capability_fit': 0.35,
    'vehicle_suitability': 0.20,
    'geographic_fit': 0.20,
    'cargo_compatibility': 0.10,
    'graph_corroboration': 0.15,   # Phase 5; unavailable until the graph is synced
}

# Evidence strength by data_status (used only for soft scoring; hard checks need fresh yes).
STATUS_WEIGHT = {'provider_supplied': 0.85, 'source_listed': 0.70, 'synthetic': 0.70, 'stale': 0.30}

UNKNOWN_SOFT_VALUE = 0.25      # unknown vehicle attribute in a soft preference
LOCALITY_COVERAGE = 1.0        # endpoint covered by an explicit locality entry
ZONE_COVERAGE = 0.8            # endpoint covered only through its zone
BANDS = ((75, 'Strong'), (50, 'Good'), (0, 'Partial'))
STRATEGIES = ('B0', 'B1', 'HYBRID')

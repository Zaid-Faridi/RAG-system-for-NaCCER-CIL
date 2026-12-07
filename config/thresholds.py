"""Scoring thresholds and weights."""

# Scoring weights for aggregation - S&T-FIRST Evaluation Criteria
WEIGHTS = {
    "technical": 0.15,        # Technical Feasibility (15%)
    "potential_impact": 0.15,  # Potential Impact (15%)
    "novelty": 0.15,          # Novelty (15%)
    "commercialization": 0.40, # Commercialization Strategy (40%)
    "team": 0.15,             # Team (15%)
}

# Decision thresholds
DECISION_THRESHOLDS = {
    "approve": 0.75,
    "review": 0.50,
    "reject": 0.30,
}

# Novelty thresholds
NOVELTY_THRESHOLD = 0.30  # Below this = duplicate
SIMILARITY_THRESHOLD = 0.70  # Above this = similar/duplicate
EXACT_DUPLICATE_THRESHOLD = 0.85  # Above this = likely exact duplicate


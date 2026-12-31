import numpy as np


PORTFOLIO_PERIODS = 3

# Ordering used by environment.ShippingCompany.orderVesselFn.
PORTFOLIO_OPTIONS = (
    "VLSFO",
    "VLSFO LNG-ready",
    "VLSFO methanol-ready",
    "VLSFO ammonia-ready",
    "LNG DF",
    "LNG DF methanol-ready",
    "LNG DF ammonia-ready",
    "Methanol DF",
    "Ammonia DF",
)

NUM_PORTFOLIO_OPTIONS = len(PORTFOLIO_OPTIONS)

LEGACY_4_TO_9 = (0, 4, 7, 8)
LEGACY_7_TO_9 = (0, 4, 1, 7, 2, 8, 3)


def normalize_portfolio(portfolio, periods=PORTFOLIO_PERIODS):
    """Return a periods x 9 share matrix.

    Accepted input rows can be fractions summing to 1 or percentages summing to
    100. Legacy 4-option and 7-option rows are expanded into the canonical
    9-option ordering so older experiment scripts remain runnable.
    """
    values = np.asarray(portfolio, dtype=float)
    if values.ndim == 1:
        values = np.tile(values, (periods, 1))
    if values.ndim != 2:
        raise ValueError("Portfolio must be a 1D or 2D numeric array.")

    if values.shape[0] != periods:
        raise ValueError(f"Portfolio must have {periods} periods, got {values.shape[0]}.")

    values = _expand_legacy_options(values)
    if np.any(values < 0):
        raise ValueError("Portfolio shares must be non-negative.")

    row_sums = values.sum(axis=1, keepdims=True)
    if np.any(row_sums <= 0):
        raise ValueError("Each portfolio period must contain at least one positive share.")

    values = np.where(row_sums > 1.5, values / 100.0, values)
    row_sums = values.sum(axis=1, keepdims=True)
    return values / row_sums


def random_portfolio(rng=None, periods=PORTFOLIO_PERIODS):
    rng = rng or np.random.default_rng()
    values = rng.random((periods, NUM_PORTFOLIO_OPTIONS))
    return normalize_portfolio(values, periods=periods)


def portfolio_slug(portfolio):
    normalized = normalize_portfolio(portfolio)
    parts = []
    for row in normalized:
        parts.append("-".join(f"{value:.3f}" for value in row))
    return "__".join(parts)


def format_portfolio(portfolio):
    normalized = normalize_portfolio(portfolio)
    lines = []
    for period_index, row in enumerate(normalized, start=1):
        entries = [
            f"{name}: {value * 100:.1f}%"
            for name, value in zip(PORTFOLIO_OPTIONS, row)
            if value > 0.0005
        ]
        lines.append(f"Period {period_index}: " + ", ".join(entries))
    return "\n".join(lines)


def _expand_legacy_options(values):
    if values.shape[1] == NUM_PORTFOLIO_OPTIONS:
        return values

    if values.shape[1] == 4:
        expanded = np.zeros((values.shape[0], NUM_PORTFOLIO_OPTIONS))
        expanded[:, LEGACY_4_TO_9] = values
        return expanded

    if values.shape[1] == 7:
        expanded = np.zeros((values.shape[0], NUM_PORTFOLIO_OPTIONS))
        expanded[:, LEGACY_7_TO_9] = values
        return expanded

    raise ValueError(
        "Portfolio rows must have 9 canonical options, or legacy 4/7 option rows."
    )

import csv
from functools import lru_cache

from paths import parameter_file


GFS_BASELINE = 93.3
GFS_REGULATION_START_YEAR = 2028
GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR = 2040
GFS_REFERENCE_EXTRAPOLATE_ANCHOR_YEAR = 2035
GFS_STEADY_POST_2035_START_YEAR = 2035
GFS_STEADY_2040_REDUCTION = (0.74, 0.62)
GFS_STEADY_2050_REDUCTION = (0.86, 0.78)
GFS_POLICY_OPTIONS = (
    {
        "id": "steady_tightening",
        "label": "Steady tightening (default)",
        "ambition_factor": 1.00,
        "description": "Regulation follows a slightly moderated reference path, then keeps tightening slowly after 2040.",
    },
    {
        "id": "accelerated_tightening",
        "label": "Accelerated tightening",
        "ambition_factor": 1.20,
        "description": "Regulation becomes stricter than the reference path and continues tightening after 2040.",
    },
    {
        "id": "freeze_targets",
        "label": "Freeze targets",
        "ambition_factor": 1.00,
        "description": "Regulation stops tightening and keeps the current target values.",
    },
)
GFS_POLICY_BY_ID = {option["id"]: option for option in GFS_POLICY_OPTIONS}


@lru_cache(maxsize=1)
def gfs_policy_metadata(start_year=2026, end_year=2050):
    options = []
    for option in GFS_POLICY_OPTIONS:
        path = []
        for year in range(start_year, end_year + 1):
            direct_reduction, base_reduction = scenario_reduction_rates_for_year(
                year,
                option["id"],
            )
            direct, base = gfs_targets(
                direct_reduction,
                base_reduction,
                option["id"],
                regulated=year >= GFS_REGULATION_START_YEAR,
            )
            path.append(
                {
                    "year": year,
                    "direct_target": direct,
                    "base_target": base,
                }
            )
        options.append({**option, "path": path})
    return options


def reference_reduction_rates_for_year(year):
    reference_rates = _reference_reduction_rates()
    if year in reference_rates:
        return reference_rates[year]

    latest_year = max(reference_rates)
    if year > latest_year:
        return reference_rates[latest_year]

    earliest_year = min(reference_rates)
    return reference_rates[earliest_year]


def scenario_reduction_rates_for_year(year, scenario_id):
    if scenario_id == "accelerated_tightening":
        return _extrapolated_reduction_rates_for_year(year)
    return _steady_reduction_rates_for_year(year)


def _steady_reduction_rates_for_year(year):
    reference_rates = _reference_reduction_rates()
    if year <= GFS_STEADY_POST_2035_START_YEAR:
        return reference_reduction_rates_for_year(year)

    start_direct, start_base = reference_rates[GFS_STEADY_POST_2035_START_YEAR]
    if year <= GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR:
        return _interpolate_pair(
            GFS_STEADY_POST_2035_START_YEAR,
            (start_direct, start_base),
            GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR,
            GFS_STEADY_2040_REDUCTION,
            year,
        )

    if year <= 2050:
        return _interpolate_pair(
            GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR,
            GFS_STEADY_2040_REDUCTION,
            2050,
            GFS_STEADY_2050_REDUCTION,
            year,
        )

    return GFS_STEADY_2050_REDUCTION


def _extrapolated_reduction_rates_for_year(year):
    reference_rates = _reference_reduction_rates()
    if year <= GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR:
        return reference_rates[year]

    anchor_direct, anchor_base = reference_rates[GFS_REFERENCE_EXTRAPOLATE_ANCHOR_YEAR]
    start_direct, start_base = reference_rates[GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR]
    span = GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR - GFS_REFERENCE_EXTRAPOLATE_ANCHOR_YEAR
    extra_years = year - GFS_REFERENCE_EXTRAPOLATE_FROM_YEAR
    direct_step = (start_direct - anchor_direct) / span
    base_step = (start_base - anchor_base) / span
    return start_direct + direct_step * extra_years, start_base + base_step * extra_years


def _interpolate_pair(start_year, start_pair, end_year, end_pair, year):
    if end_year == start_year:
        return end_pair
    progress = (year - start_year) / (end_year - start_year)
    progress = min(1.0, max(0.0, progress))
    return (
        start_pair[0] + (end_pair[0] - start_pair[0]) * progress,
        start_pair[1] + (end_pair[1] - start_pair[1]) * progress,
    )


def gfs_targets(direct_reduction, base_reduction, scenario_id, regulated=True):
    if not regulated:
        return None, None
    option = GFS_POLICY_BY_ID.get(scenario_id)
    if option is None:
        raise ValueError(f"Unsupported regulation pathway: {scenario_id}")
    factor = option["ambition_factor"]
    direct = GFS_BASELINE * (1 - min(0.98, direct_reduction * factor))
    base = GFS_BASELINE * (1 - min(0.98, base_reduction * factor))
    return float(direct), float(base)


def gfs_round_for_year(year, scenarios_by_round):
    if year <= 2035:
        return None
    if year <= 2040:
        return 2030
    if 2040 in scenarios_by_round:
        return 2040
    return 2030


def gfs_scenario_for_year(year, scenarios_by_round):
    round_year = gfs_round_for_year(year, scenarios_by_round)
    if round_year is None:
        return "steady_tightening"
    return scenarios_by_round.get(round_year, "steady_tightening")


def gfs_freeze_start_year(year, scenarios_by_round):
    round_year = gfs_round_for_year(year, scenarios_by_round)
    if round_year == 2030:
        return 2035
    if round_year == 2040:
        return 2040
    return None


def _reference_reduction_rates():
    rows = {}
    with parameter_file("gfsReq1.csv").open(newline="", encoding="utf_8") as handle:
        for row in csv.DictReader(handle):
            year = int(row["Year"])
            rows[year] = (float(row["GFS1"]), float(row["GFS2"]))
    return rows

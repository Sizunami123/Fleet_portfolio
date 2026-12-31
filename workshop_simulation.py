import numpy as np
import numpy_financial as npf

import mainSingle as single
from environment import const, index
from portfolio import NUM_PORTFOLIO_OPTIONS, normalize_portfolio
from workshop_store import ROUND_YEARS


DEFAULT_SEED = 996


def build_portfolio_from_submissions(participant_id, submissions):
    rows = []
    latest = _default_portfolio_row()
    by_year = {
        item["round_year"]: item["portfolio_row"]
        for item in submissions
        if item["participant_id"] == participant_id
    }

    for year in ROUND_YEARS:
        if year in by_year:
            latest = by_year[year]
        rows.append(latest)

    return normalize_portfolio(rows)


def run_multiplayer_simulation(
    participants,
    submissions,
    seed=DEFAULT_SEED,
    end_year=None,
    group_gfs_paths=None,
):
    if not participants:
        return []

    raw_results = []
    for participant in participants:
        portfolio = build_portfolio_from_submissions(participant["id"], submissions)
        gfs_scenarios = _participant_gfs_scenarios(
            participant.get("group_id"),
            group_gfs_paths or {},
        )
        _, database = single.mainSingleFn(
            portfolio,
            seed,
            gfs_scenarios=gfs_scenarios,
        )
        database = _slice_database(database, end_year)
        baseline_profit = float(npf.npv(const["rateDiscount"], database[:, index["profit"]]))
        raw_results.append(
            {
                "participant_id": participant["id"],
                "participant_name": participant["name"],
                "group_id": participant.get("group_id"),
                "portfolio": portfolio.tolist(),
                "database": database,
                "baseline_profit": baseline_profit,
                "gfs_scenarios": gfs_scenarios,
            }
        )

    annual_externality = _annual_externality(raw_results)
    results = []
    for raw in raw_results:
        database = raw["database"]
        compliance_cost = float(
            np.sum(
                database[:, index["fee1"]]
                + database[:, index["fee2"]]
                - database[:, index["rebate"]]
            )
        )
        ghg = float(np.sum(database[:, index["ghg"]]))
        results.append(
            {
                "participant_id": raw["participant_id"],
                "participant_name": raw["participant_name"],
                "profit": raw["baseline_profit"],
                "baseline_profit": raw["baseline_profit"],
                "external_carbon_tax": 0.0,
                "gfs_compliance_cost": compliance_cost,
                "ghg": ghg,
                "portfolio": raw["portfolio"],
                "gfs_scenarios": raw["gfs_scenarios"],
                "display_start_year": int(database[0, index["yearCurrent"]]),
                "display_end_year": int(database[-1, index["yearCurrent"]]),
                "annual": _annual_summary(database),
                "annual_externality": annual_externality,
            }
        )

    return sorted(results, key=lambda item: item["profit"], reverse=True)


def _slice_database(database, end_year):
    if end_year is None:
        return database
    visible = database[database[:, index["yearCurrent"]] <= end_year]
    if len(visible) == 0:
        raise ValueError(f"No simulation years are visible through {end_year}.")
    return visible


def _annual_externality(raw_results):
    years = raw_results[0]["database"][:, index["yearCurrent"]].astype(int)
    baseline_total_ghg = sum(item["database"][0, index["ghg"]] for item in raw_results)
    annual_externality = []

    for year_index, year in enumerate(years):
        participant_ghg = np.array(
            [item["database"][year_index, index["ghg"]] for item in raw_results],
            dtype=float,
        )
        total_ghg = float(np.sum(participant_ghg))
        target = _target_ghg(year, baseline_total_ghg)

        annual_externality.append(
            {
                "year": int(year),
                "total_ghg": total_ghg,
                "target_ghg": float(target),
                "excess_ghg": float(max(0.0, total_ghg - target)),
                "tax_pool": 0.0,
            }
        )

    return annual_externality


def _participant_gfs_scenarios(group_id, group_gfs_paths):
    if group_id is None:
        return {}
    return {
        round_year: paths[group_id]
        for round_year, paths in group_gfs_paths.items()
        if group_id in paths
    }


def _target_ghg(year, baseline_total_ghg):
    if year <= 2030:
        rate = _linear_rate(year, int(const["yearInitial"]), 2030, 1.0, const["rateGhg2030"])
    elif year <= 2040:
        rate = _linear_rate(year, 2030, 2040, const["rateGhg2030"], const["rateGhg2040"])
    else:
        rate = _linear_rate(year, 2040, int(const["yearFinal"]), const["rateGhg2040"], const["rateGhg2050"])
    return baseline_total_ghg * rate


def _linear_rate(year, start_year, end_year, start_rate, end_rate):
    if end_year == start_year:
        return end_rate
    progress = (year - start_year) / (end_year - start_year)
    progress = min(1.0, max(0.0, progress))
    return start_rate + (end_rate - start_rate) * progress


def _annual_summary(database):
    rows = []
    for row_index, row in enumerate(database):
        fleet_total = sum(
            row[index[key]]
            for key in ("numVesselVlsfo", "numVesselLng", "numVesselCh3oh", "numVesselNh3")
        )
        compliance_cost = row[index["fee1"]] + row[index["fee2"]] - row[index["rebate"]]
        rows.append(
            {
                "year": int(row[index["yearCurrent"]]),
                "profit": float(row[index["profit"]]),
                "adjusted_profit": float(row[index["profit"]]),
                "external_carbon_tax": 0.0,
                "ghg": float(row[index["ghg"]]),
                "sales": float(row[index["sales"]]),
                "cost_fuel": float(row[index["costFuel"]]),
                "cost_vessel": float(row[index["costVessel"]]),
                "cost_variable": float(row[index["costVariable"]]),
                "cost_other": float(row[index["costOther"]]),
                "cost_total": float(row[index["costTotal"]]),
                "compliance_cost": float(compliance_cost),
                "fee1": float(row[index["fee1"]]),
                "fee2": float(row[index["fee2"]]),
                "rebate": float(row[index["rebate"]]),
                "supply": float(row[index["supply"]]),
                "supply_market": float(row[index["supplyMarket"]]),
                "demand": float(row[index["demand"]]),
                "rate_freight": float(row[index["rateFreight"]]),
                "price_fuel_vlsfo": float(row[index["priceFuelVlsfo"]]),
                "price_fuel_lng": float(row[index["priceFuelLng"]]),
                "price_fuel_methanol": float(row[index["priceFuelCh3oh"]]),
                "price_fuel_ammonia": float(row[index["priceFuelNh3"]]),
                "num_vessel_vlsfo": float(row[index["numVesselVlsfo"]]),
                "num_vessel_lng": float(row[index["numVesselLng"]]),
                "num_vessel_methanol": float(row[index["numVesselCh3oh"]]),
                "num_vessel_ammonia": float(row[index["numVesselNh3"]]),
                "fleet_share_vlsfo": _share(row[index["numVesselVlsfo"]], fleet_total),
                "fleet_share_lng": _share(row[index["numVesselLng"]], fleet_total),
                "fleet_share_methanol": _share(row[index["numVesselCh3oh"]], fleet_total),
                "fleet_share_ammonia": _share(row[index["numVesselNh3"]], fleet_total),
                "num_new_vessel_vlsfo": float(row[index["numVesselVlsfoNew"]]),
                "num_new_vessel_lng": float(row[index["numVesselLngNew"]]),
                "num_new_vessel_methanol": float(row[index["numVesselCh3ohNew"]]),
                "num_new_vessel_ammonia": float(row[index["numVesselNh3New"]]),
                "gfs_direct_target": float(row[index["gfsReq1"]])
                if not np.isnan(row[index["gfsReq1"]])
                else None,
                "gfs_base_target": float(row[index["gfsReq2"]])
                if not np.isnan(row[index["gfsReq2"]])
                else None,
                "gfi_vlsfo": float(row[index["gfsAttVlsfo"]]),
                "gfi_lng": float(row[index["gfsAttLng"]]),
                "gfi_methanol": float(row[index["gfsAttCh3oh"]]),
                "gfi_ammonia": float(row[index["gfsAttNh3"]]),
            }
        )
    return rows


def _share(value, total):
    if total <= 0:
        return 0.0
    return float(value / total)


def _default_portfolio_row():
    row = np.zeros(NUM_PORTFOLIO_OPTIONS, dtype=float)
    row[0] = 1.0
    return row.tolist()

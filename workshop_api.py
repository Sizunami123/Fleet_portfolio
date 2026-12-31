import random
from typing import List, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from gfs_policy import gfs_policy_metadata
from portfolio import NUM_PORTFOLIO_OPTIONS, PORTFOLIO_OPTIONS, normalize_portfolio
from workshop_simulation import run_multiplayer_simulation
from workshop_store import GFS_DISCUSSION_ROUNDS, ROUND_YEARS, WorkshopStore


app = FastAPI(title="Fleet Portfolio Workshop API")
store = WorkshopStore()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateSessionRequest(BaseModel):
    title: str = "Fleet Portfolio Workshop"
    language: Literal["en", "ja"] = "en"
    simulation_seed: Optional[int] = Field(default=None, ge=1, le=2_147_483_647)


class JoinSessionRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class OpenRoundRequest(BaseModel):
    round_year: int


class SubmitPortfolioRequest(BaseModel):
    participant_id: int
    portfolio_row: List[float] = Field(min_length=NUM_PORTFOLIO_OPTIONS)


class SimulateRequest(BaseModel):
    seed: Optional[int] = Field(default=None, ge=1, le=2_147_483_647)


class ResultsPublicRequest(BaseModel):
    results_public: bool


class ReportPublicRequest(BaseModel):
    report_public: bool


class ReportEmissionsPublicRequest(BaseModel):
    report_emissions_public: bool


class DebugParticipantCountRequest(BaseModel):
    count: int = Field(ge=0, le=9)


class GroupCountRequest(BaseModel):
    count: int = Field(ge=0, le=20)


class ParticipantGroupRequest(BaseModel):
    group_id: Optional[int] = None


class GfsPathProposalRequest(BaseModel):
    participant_id: int
    scenario_id: Literal[
        "steady_tightening",
        "accelerated_tightening",
        "freeze_targets",
    ]


class GfsPathVoteRequest(BaseModel):
    participant_id: int
    vote: Literal[
        "steady_tightening",
        "accelerated_tightening",
        "freeze_targets",
    ]


DEBUG_PARTICIPANT_STRATEGIES = (
    ("Oil-fuel operator", ((10, 0, 0, 0),) * 3),
    ("Gas-fuel operator", ((0, 10, 0, 0),) * 3),
    ("Methanol operator", ((0, 0, 10, 0),) * 3),
    ("Ammonia operator", ((0, 0, 0, 10),) * 3),
    ("Balanced operator A", ((2, 3, 2, 3),) * 3),
    ("Balanced operator B", ((3, 2, 3, 2),) * 3),
)

STAGE_END_YEARS = {
    2026: 2030,
    2030: 2040,
    2040: 2050,
}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/metadata")
def metadata():
    return {
        "round_years": ROUND_YEARS,
        "portfolio_options": PORTFOLIO_OPTIONS,
        "num_portfolio_options": NUM_PORTFOLIO_OPTIONS,
        "gfs_policy_options": gfs_policy_metadata(),
    }


@app.post("/sessions")
def create_session(payload: CreateSessionRequest):
    return store.create_session(
        title=payload.title,
        language=payload.language,
        simulation_seed=payload.simulation_seed,
    )


@app.get("/sessions")
def list_sessions():
    return store.list_active_sessions()


@app.get("/sessions/{code}")
def get_session_state(code: str):
    try:
        session = store.require_session_by_code(code)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return participant_visible_state(store.get_state(session["id"]))


def participant_visible_state(state):
    session = state["session"]
    if session["results_public"] or (
        session["report_public"] and session["report_emissions_public"]
    ):
        return state
    visible = dict(state)
    visible["results"] = []
    return visible


@app.get("/presenter/sessions")
def list_presenter_sessions():
    return store.list_sessions()


@app.delete("/presenter/sessions")
def delete_all_presenter_sessions():
    return store.delete_all_sessions()


@app.get("/presenter/sessions/{session_id}")
def get_presenter_session_state(session_id: int):
    try:
        return store.get_state(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/presenter/sessions/{session_id}")
def delete_presenter_session(session_id: int):
    try:
        return store.delete_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/sessions/{code}/join")
def join_session(code: str, payload: JoinSessionRequest):
    try:
        participant = store.join_session(code, payload.name)
        session = store.require_session_by_code(code)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"session": session, "participant": participant}


@app.post("/presenter/sessions/{session_id}/open-round")
def open_round(session_id: int, payload: OpenRoundRequest):
    try:
        return store.open_round(session_id, payload.round_year)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/lock-round")
def lock_round(session_id: int):
    try:
        return store.lock_round(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/results-public")
def set_results_public(session_id: int, payload: ResultsPublicRequest):
    try:
        return store.set_results_public(session_id, payload.results_public)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/report-public")
def set_report_public(session_id: int, payload: ReportPublicRequest):
    try:
        return store.set_report_public(session_id, payload.report_public)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/report-emissions-public")
def set_report_emissions_public(session_id: int, payload: ReportEmissionsPublicRequest):
    try:
        return store.set_report_emissions_public(
            session_id,
            payload.report_emissions_public,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/sessions/{code}/gfs-path/propose")
def propose_gfs_path(code: str, payload: GfsPathProposalRequest):
    try:
        session = store.require_session_by_code(code)
        return store.propose_group_gfs_path(
            session["id"],
            payload.participant_id,
            session["current_round"],
            payload.scenario_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/sessions/{code}/gfs-path/vote")
def vote_gfs_path(code: str, payload: GfsPathVoteRequest):
    try:
        session = store.require_session_by_code(code)
        return store.vote_group_gfs_path(
            session["id"],
            payload.participant_id,
            session["current_round"],
            payload.vote,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/debug-participants")
def add_debug_participants(session_id: int):
    return set_debug_participant_count(session_id, DebugParticipantCountRequest(count=9))


@app.post("/presenter/sessions/{session_id}/debug-participants/count")
def set_debug_participant_count(session_id: int, payload: DebugParticipantCountRequest):
    try:
        rng = random.Random(f"fleet-debug-{session_id}")
        random_rows = tuple(tuple(rng.random() for _ in range(4)) for _ in ROUND_YEARS)
        strategies = (
            *DEBUG_PARTICIPANT_STRATEGIES,
            ("Exploratory operator", random_rows),
            ("Policy expert", ((10, 0, 0, 0), (5, 0, 0, 5), (0, 0, 0, 10))),
            ("Pragmatic operator", ((10, 0, 0, 0), (8, 0, 0, 2), (7, 0, 0, 3))),
        )
        participant_portfolios = [
            {
                "name": name,
                "portfolio": normalize_portfolio(rows).tolist(),
            }
            for name, rows in strategies[:payload.count]
        ]
        return store.set_debug_participant_count(session_id, participant_portfolios)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/groups/count")
def set_group_count(session_id: int, payload: GroupCountRequest):
    try:
        return store.set_group_count(session_id, payload.count)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/participants/{participant_id}/group")
def assign_participant_group(
    session_id: int,
    participant_id: int,
    payload: ParticipantGroupRequest,
):
    try:
        return store.assign_participant_group(session_id, participant_id, payload.group_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/sessions/{code}/submit")
def submit_portfolio(code: str, payload: SubmitPortfolioRequest):
    try:
        session = store.require_session_by_code(code)
        if session["status"] != "round_open":
            raise ValueError("The current round is not open for submissions.")
        round_year = session["current_round"]
        normalized_row = normalize_portfolio([payload.portfolio_row] * 3)[0].tolist()
        return store.submit_portfolio_row(
            session["id"],
            payload.participant_id,
            round_year,
            normalized_row,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/presenter/sessions/{session_id}/simulate")
def simulate(session_id: int, payload: SimulateRequest):
    try:
        state = store.get_state(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    participants = state["participants"]
    submissions = state["submissions"]
    current_round = state["session"]["current_round"]
    if not participants:
        raise HTTPException(status_code=400, detail="No participants joined.")
    if current_round not in STAGE_END_YEARS:
        raise HTTPException(status_code=400, detail="Open and lock a round before simulation.")
    if state["session"]["status"] != "round_locked":
        raise HTTPException(status_code=400, detail="Lock the current round before simulation.")
    missing_submissions = store.missing_submission_names(session_id, current_round)
    if missing_submissions:
        raise HTTPException(
            status_code=400,
            detail=(
                "Cannot run simulation. Missing strategy submissions: "
                + ", ".join(missing_submissions)
            ),
        )

    stage_end_year = STAGE_END_YEARS[current_round]
    try:
        group_gfs_paths = {
            round_year: store.approved_gfs_paths_for_round(session_id, round_year)
            for round_year in GFS_DISCUSSION_ROUNDS
            if round_year <= current_round
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    simulation_seed = store.ensure_session_seed(session_id, payload.seed)
    results = run_multiplayer_simulation(
        participants,
        submissions,
        seed=simulation_seed,
        end_year=stage_end_year,
        group_gfs_paths=group_gfs_paths,
    )
    saved_results = store.save_simulation_results(session_id, results)
    final = current_round == ROUND_YEARS[-1]
    state = store.set_results_status(session_id, final=final)
    state["results"] = saved_results
    return state

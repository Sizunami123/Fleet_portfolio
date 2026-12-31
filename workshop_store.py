import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from gfs_policy import GFS_POLICY_BY_ID, GFS_POLICY_OPTIONS, gfs_policy_metadata
from paths import WORKSHOP_DB


ROUND_YEARS = (2026, 2030, 2040)
GFS_DISCUSSION_ROUNDS = (2030, 2040)
DEFAULT_SIMULATION_SEED = 996
MAX_PARTICIPANTS = 20
GROUP_SIZE_MIN = 3
GROUP_SIZE_TARGET = 4
GROUP_SIZE_MAX = 5
GFS_POLICY_IDS = tuple(option["id"] for option in GFS_POLICY_OPTIONS)
GFS_POLICY_INDEX = {scenario_id: index for index, scenario_id in enumerate(GFS_POLICY_IDS)}
LEGACY_DEBUG_PARTICIPANT_NAMES = {
    "vlsfo-lover": "Oil-fuel operator",
    "gas-fuel-lover": "Gas-fuel operator",
    "methanol-lover": "Methanol operator",
    "ammonia-lover": "Ammonia operator",
    "neutral A": "Balanced operator A",
    "neutral B": "Balanced operator B",
    "Random": "Exploratory operator",
    "Knowitall": "Policy expert",
    "realist": "Pragmatic operator",
}
DEBUG_GFS_PREFERRED_PATHS = {
    "Oil-fuel operator": {
        2030: "freeze_targets",
        2040: "freeze_targets",
    },
    "Gas-fuel operator": {
        2030: "steady_tightening",
        2040: "steady_tightening",
    },
    "Methanol operator": {
        2030: "accelerated_tightening",
        2040: "accelerated_tightening",
    },
    "Ammonia operator": {
        2030: "accelerated_tightening",
        2040: "accelerated_tightening",
    },
    "Balanced operator A": {
        2030: "steady_tightening",
        2040: "steady_tightening",
    },
    "Balanced operator B": {
        2030: "steady_tightening",
        2040: "steady_tightening",
    },
    "Exploratory operator": {
        2030: "accelerated_tightening",
        2040: "freeze_targets",
    },
    "Policy expert": {
        2030: "accelerated_tightening",
        2040: "accelerated_tightening",
    },
    "Pragmatic operator": {
        2030: "steady_tightening",
        2040: "accelerated_tightening",
    },
}
DEBUG_GFS_ACCEPTED_PATHS = {
    "Oil-fuel operator": {
        2030: {"freeze_targets", "steady_tightening"},
        2040: {"freeze_targets", "steady_tightening"},
    },
    "Gas-fuel operator": {
        2030: {"freeze_targets", "steady_tightening"},
        2040: {"freeze_targets", "steady_tightening"},
    },
    "Methanol operator": {
        2030: {"steady_tightening", "accelerated_tightening"},
        2040: {"steady_tightening", "accelerated_tightening"},
    },
    "Ammonia operator": {
        2030: {"accelerated_tightening"},
        2040: {"accelerated_tightening"},
    },
    "Balanced operator A": {
        2030: {"freeze_targets", "steady_tightening", "accelerated_tightening"},
        2040: {"freeze_targets", "steady_tightening", "accelerated_tightening"},
    },
    "Balanced operator B": {
        2030: {"freeze_targets", "steady_tightening", "accelerated_tightening"},
        2040: {"freeze_targets", "steady_tightening", "accelerated_tightening"},
    },
    "Exploratory operator": {
        2030: {"steady_tightening", "accelerated_tightening"},
        2040: {"freeze_targets", "steady_tightening"},
    },
    "Policy expert": {
        2030: {"steady_tightening", "accelerated_tightening"},
        2040: {"accelerated_tightening"},
    },
    "Pragmatic operator": {
        2030: {"freeze_targets", "steady_tightening", "accelerated_tightening"},
        2040: {"steady_tightening", "accelerated_tightening"},
    },
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def _target_group_sizes(participant_count):
    if participant_count < GROUP_SIZE_MIN:
        return []

    for group_size in (GROUP_SIZE_TARGET, GROUP_SIZE_MAX, GROUP_SIZE_MIN):
        if participant_count % group_size == 0:
            return [group_size] * (participant_count // group_size)

    min_groups = _ceil_div(participant_count, GROUP_SIZE_MAX)
    max_groups = participant_count // GROUP_SIZE_MIN
    ideal_groups = round(participant_count / GROUP_SIZE_TARGET)
    group_count = min(max(ideal_groups, min_groups), max_groups)

    base_size = participant_count // group_count
    extra = participant_count % group_count
    return [
        base_size + (1 if index < extra else 0)
        for index in range(group_count)
    ]


def _ceil_div(value, divisor):
    return -(-value // divisor)


def _group_name(index):
    return f"Group {chr(ord('A') + index)}"


def _next_round_after(round_year):
    if round_year is None:
        return ROUND_YEARS[0]
    try:
        index = ROUND_YEARS.index(round_year)
    except ValueError:
        return None
    if index + 1 >= len(ROUND_YEARS):
        return None
    return ROUND_YEARS[index + 1]


class WorkshopStore:
    def __init__(self, db_path=WORKSHOP_DB):
        self.db_path = db_path
        self.init_db()

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_round INTEGER,
                    language TEXT NOT NULL DEFAULT 'en',
                    results_public INTEGER NOT NULL DEFAULT 1,
                    report_public INTEGER NOT NULL DEFAULT 0,
                    report_emissions_public INTEGER NOT NULL DEFAULT 0,
                    simulation_seed INTEGER,
                    manual_groups INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS participants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    group_id INTEGER,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    is_debug INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(session_id, name),
                    FOREIGN KEY(session_id) REFERENCES sessions(id),
                    FOREIGN KEY(group_id) REFERENCES groups(id)
                );

                CREATE TABLE IF NOT EXISTS groups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(session_id, position),
                    FOREIGN KEY(session_id) REFERENCES sessions(id)
                );

                CREATE TABLE IF NOT EXISTS submissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    participant_id INTEGER NOT NULL,
                    round_year INTEGER NOT NULL,
                    portfolio_row_json TEXT NOT NULL,
                    submitted_at TEXT NOT NULL,
                    UNIQUE(session_id, participant_id, round_year),
                    FOREIGN KEY(session_id) REFERENCES sessions(id),
                    FOREIGN KEY(participant_id) REFERENCES participants(id)
                );

                CREATE TABLE IF NOT EXISTS simulation_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    participant_id INTEGER NOT NULL,
                    profit REAL NOT NULL,
                    baseline_profit REAL NOT NULL,
                    external_carbon_tax REAL NOT NULL,
                    ghg REAL NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(session_id, participant_id),
                    FOREIGN KEY(session_id) REFERENCES sessions(id),
                    FOREIGN KEY(participant_id) REFERENCES participants(id)
                );

                CREATE TABLE IF NOT EXISTS group_carbon_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    group_id INTEGER NOT NULL,
                    round_year INTEGER NOT NULL,
                    proposed_price REAL NOT NULL,
                    proposed_scenario TEXT,
                    proposed_by_participant_id INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    approved_price REAL,
                    approved_scenario TEXT,
                    approved_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(session_id, group_id, round_year),
                    FOREIGN KEY(session_id) REFERENCES sessions(id),
                    FOREIGN KEY(group_id) REFERENCES groups(id),
                    FOREIGN KEY(proposed_by_participant_id) REFERENCES participants(id)
                );

                CREATE TABLE IF NOT EXISTS group_carbon_votes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id INTEGER NOT NULL,
                    participant_id INTEGER NOT NULL,
                    vote TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(rule_id, participant_id),
                    FOREIGN KEY(rule_id) REFERENCES group_carbon_rules(id),
                    FOREIGN KEY(participant_id) REFERENCES participants(id)
                );
                """
            )
            columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(sessions)").fetchall()
            }
            if "results_public" not in columns:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN results_public INTEGER NOT NULL DEFAULT 1"
                )
            if "report_public" not in columns:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN report_public INTEGER NOT NULL DEFAULT 0"
                )
            if "report_emissions_public" not in columns:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN report_emissions_public INTEGER NOT NULL DEFAULT 0"
                )
            if "simulation_seed" not in columns:
                conn.execute("ALTER TABLE sessions ADD COLUMN simulation_seed INTEGER")
            if "manual_groups" not in columns:
                conn.execute(
                    "ALTER TABLE sessions ADD COLUMN manual_groups INTEGER NOT NULL DEFAULT 0"
                )
            participant_columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(participants)").fetchall()
            }
            if "group_id" not in participant_columns:
                conn.execute("ALTER TABLE participants ADD COLUMN group_id INTEGER")
            if "is_debug" not in participant_columns:
                conn.execute(
                    "ALTER TABLE participants ADD COLUMN is_debug INTEGER NOT NULL DEFAULT 0"
                )
            for old_name, new_name in LEGACY_DEBUG_PARTICIPANT_NAMES.items():
                conn.execute(
                    """
                    UPDATE participants
                    SET name = ?
                    WHERE name = ?
                      AND NOT EXISTS (
                        SELECT 1
                        FROM participants AS existing
                        WHERE existing.session_id = participants.session_id
                          AND existing.name = ?
                      )
                    """,
                    (new_name, old_name, new_name),
                )
                conn.execute(
                    """
                    UPDATE simulation_results
                    SET result_json = REPLACE(
                        result_json,
                        ?,
                        ?
                    )
                    WHERE result_json LIKE ?
                    """,
                    (
                        f'"participant_name": "{old_name}"',
                        f'"participant_name": "{new_name}"',
                        f'%"participant_name": "{old_name}"%',
                    ),
                )
            rule_columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(group_carbon_rules)").fetchall()
            }
            if "proposed_scenario" not in rule_columns:
                conn.execute("ALTER TABLE group_carbon_rules ADD COLUMN proposed_scenario TEXT")
            if "approved_scenario" not in rule_columns:
                conn.execute("ALTER TABLE group_carbon_rules ADD COLUMN approved_scenario TEXT")
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET proposed_scenario = CASE CAST(proposed_price AS INTEGER)
                    WHEN 0 THEN 'freeze_targets'
                    WHEN 100 THEN 'freeze_targets'
                    WHEN 200 THEN 'steady_tightening'
                    WHEN 380 THEN 'accelerated_tightening'
                    WHEN 500 THEN 'accelerated_tightening'
                END
                WHERE proposed_scenario IS NULL
                """
            )
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET approved_scenario = CASE CAST(approved_price AS INTEGER)
                    WHEN 0 THEN 'freeze_targets'
                    WHEN 100 THEN 'freeze_targets'
                    WHEN 200 THEN 'steady_tightening'
                    WHEN 380 THEN 'accelerated_tightening'
                    WHEN 500 THEN 'accelerated_tightening'
                END
                WHERE approved_scenario IS NULL AND status = 'approved'
                """
            )
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET proposed_scenario = CASE proposed_scenario
                    WHEN 'very_relaxed' THEN 'freeze_targets'
                    WHEN 'relaxed' THEN 'freeze_targets'
                    WHEN 'reference' THEN 'steady_tightening'
                    WHEN 'ambitious' THEN 'accelerated_tightening'
                    WHEN 'strict' THEN 'accelerated_tightening'
                    ELSE proposed_scenario
                END
                WHERE proposed_scenario IN ('very_relaxed', 'relaxed', 'reference', 'ambitious', 'strict')
                """
            )
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET approved_scenario = CASE approved_scenario
                    WHEN 'very_relaxed' THEN 'freeze_targets'
                    WHEN 'relaxed' THEN 'freeze_targets'
                    WHEN 'reference' THEN 'steady_tightening'
                    WHEN 'ambitious' THEN 'accelerated_tightening'
                    WHEN 'strict' THEN 'accelerated_tightening'
                    ELSE approved_scenario
                END
                WHERE approved_scenario IN ('very_relaxed', 'relaxed', 'reference', 'ambitious', 'strict')
                """
            )

            debug_names = tuple(DEBUG_GFS_ACCEPTED_PATHS) + tuple(LEGACY_DEBUG_PARTICIPANT_NAMES)
            placeholders = ",".join("?" for _ in debug_names)
            conn.execute(
                f"""
                UPDATE participants
                SET is_debug = 1
                WHERE name IN ({placeholders})
                  AND id IN (
                    SELECT participant_id
                    FROM submissions
                    GROUP BY participant_id
                    HAVING COUNT(DISTINCT round_year) = ?
                  )
                """,
                (*debug_names, len(ROUND_YEARS)),
            )

    def create_session(self, title="Fleet Portfolio Workshop", language="en", simulation_seed=None):
        now = utc_now()
        if simulation_seed is None:
            simulation_seed = DEFAULT_SIMULATION_SEED
        with self.connect() as conn:
            for _ in range(10):
                code = secrets.token_hex(3).upper()
                try:
                    cursor = conn.execute(
                        """
                        INSERT INTO sessions
                            (code, title, status, current_round, language, results_public, report_public,
                             report_emissions_public,
                             simulation_seed, manual_groups, created_at, updated_at)
                        VALUES (?, ?, 'lobby', NULL, ?, 1, 0, 0, ?, 0, ?, ?)
                        """,
                        (code, title, language, simulation_seed, now, now),
                    )
                    session_id = cursor.lastrowid
                    conn.commit()
                    return self.get_session_by_id(session_id)
                except sqlite3.IntegrityError:
                    continue
        raise RuntimeError("Could not allocate a unique session code.")

    def get_session_by_id(self, session_id):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return dict(row) if row else None

    def get_session_by_code(self, code):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE code = ?", (code.upper(),)).fetchone()
            return dict(row) if row else None

    def list_active_sessions(self, limit=12, active_hours=48):
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=active_hours)).isoformat()
        return self.list_sessions(limit=limit, updated_after=cutoff, include_final=False)

    def list_sessions(self, limit=100, updated_after=None, include_final=True):
        filters = []
        params = []
        if not include_final:
            filters.append("sessions.status != 'final_results'")
        if updated_after is not None:
            filters.append("sessions.updated_at >= ?")
            params.append(updated_after)
        where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
        limit_clause = "LIMIT ?" if limit is not None else ""
        if limit is not None:
            params.append(limit)

        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    sessions.*,
                    COUNT(DISTINCT participants.id) AS participant_count,
                    COUNT(DISTINCT groups.id) AS group_count,
                    COUNT(DISTINCT submissions.id) AS submission_count,
                    COUNT(DISTINCT simulation_results.id) AS result_count
                FROM sessions
                LEFT JOIN participants ON participants.session_id = sessions.id
                LEFT JOIN groups ON groups.session_id = sessions.id
                LEFT JOIN submissions ON submissions.session_id = sessions.id
                LEFT JOIN simulation_results ON simulation_results.session_id = sessions.id
                {where_clause}
                GROUP BY sessions.id
                ORDER BY sessions.updated_at DESC
                {limit_clause}
                """,
                params,
            ).fetchall()
            return [dict(row) for row in rows]

    def require_session(self, session_id):
        session = self.get_session_by_id(session_id)
        if not session:
            raise KeyError(f"Session not found: {session_id}")
        return session

    def require_session_by_code(self, code):
        session = self.get_session_by_code(code)
        if not session:
            raise KeyError(f"Session not found: {code}")
        return session

    def ensure_session_seed(self, session_id, seed=None):
        session = self.require_session(session_id)
        if seed is None:
            seed = session.get("simulation_seed")
        if seed is None:
            seed = DEFAULT_SIMULATION_SEED

        with self.connect() as conn:
            conn.execute(
                "UPDATE sessions SET simulation_seed = ?, updated_at = ? WHERE id = ?",
                (seed, utc_now(), session_id),
            )
            conn.commit()
        return seed

    def delete_session(self, session_id):
        self.require_session(session_id)
        with self.connect() as conn:
            conn.execute(
                """
                DELETE FROM group_carbon_votes
                WHERE rule_id IN (
                    SELECT id FROM group_carbon_rules WHERE session_id = ?
                )
                """,
                (session_id,),
            )
            conn.execute("DELETE FROM group_carbon_rules WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM simulation_results WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM submissions WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM participants WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM groups WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
        return {"deleted": True, "session_id": session_id}

    def delete_all_sessions(self):
        with self.connect() as conn:
            session_ids = [
                row["id"]
                for row in conn.execute("SELECT id FROM sessions").fetchall()
            ]
            conn.execute(
                """
                DELETE FROM group_carbon_votes
                WHERE rule_id IN (
                    SELECT id FROM group_carbon_rules
                )
                """
            )
            conn.execute("DELETE FROM group_carbon_rules")
            conn.execute("DELETE FROM simulation_results")
            conn.execute("DELETE FROM submissions")
            conn.execute("DELETE FROM participants")
            conn.execute("DELETE FROM groups")
            conn.execute("DELETE FROM sessions")
            conn.commit()
        return {"deleted": len(session_ids), "session_ids": session_ids}

    def join_session(self, code, name):
        session = self.require_session_by_code(code)
        if session["status"] != "lobby" or session["current_round"] is not None:
            raise ValueError("Joining is closed after the workshop starts.")
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Username is required.")
        participants = self.list_participants(session["id"])
        if len(participants) >= MAX_PARTICIPANTS:
            raise ValueError("Session is full.")
        if self._participant_exists(session["id"], clean_name):
            raise ValueError("Username is already in this room.")

        now = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                    INSERT INTO participants
                        (session_id, group_id, name, status, created_at, updated_at)
                    VALUES (?, NULL, ?, 'joined', ?, ?)
                    """,
                    (session["id"], clean_name, now, now),
            )
            participant_id = cursor.lastrowid
        self.rebalance_groups(session["id"])
        return self.get_participant(participant_id)

    def seed_participants_with_submissions(self, session_id, participant_portfolios):
        return self.set_debug_participant_count(session_id, participant_portfolios)

    def set_debug_participant_count(self, session_id, participant_portfolios):
        session = self.require_session(session_id)
        if session["status"] != "lobby" or session["current_round"] is not None:
            raise ValueError("Debug participants can only be adjusted before any round starts.")

        desired_names = [item["name"].strip() for item in participant_portfolios]
        if len(desired_names) != len(set(desired_names)):
            raise ValueError("Debug participant names must be unique.")

        participants = self.list_participants(session_id)
        real_participants = [participant for participant in participants if not participant["is_debug"]]
        if len(real_participants) + len(desired_names) > MAX_PARTICIPANTS:
            raise ValueError("Session does not have enough room for debug participants.")

        now = utc_now()
        with self.connect() as conn:
            name_conflicts = conn.execute(
                """
                SELECT name
                FROM participants
                WHERE session_id = ? AND is_debug = 0
                """,
                (session_id,),
            ).fetchall()
            conflicting_names = {
                row["name"]
                for row in name_conflicts
                if row["name"] in desired_names
            }
            if conflicting_names:
                raise ValueError(
                    "Real participant names conflict with the debug cohort: "
                    + ", ".join(sorted(conflicting_names))
                )

            existing_debug = conn.execute(
                """
                SELECT id, name
                FROM participants
                WHERE session_id = ? AND is_debug = 1
                ORDER BY id
                """,
                (session_id,),
            ).fetchall()
            removed_ids = [
                row["id"]
                for row in existing_debug
                if row["name"] not in desired_names
            ]
            if removed_ids:
                placeholders = ",".join("?" for _ in removed_ids)
                rule_ids = [
                    row["id"]
                    for row in conn.execute(
                        f"""
                        SELECT id
                        FROM group_carbon_rules
                        WHERE session_id = ?
                          AND proposed_by_participant_id IN ({placeholders})
                        """,
                        (session_id, *removed_ids),
                    ).fetchall()
                ]
                if rule_ids:
                    rule_placeholders = ",".join("?" for _ in rule_ids)
                    conn.execute(
                        f"DELETE FROM group_carbon_votes WHERE rule_id IN ({rule_placeholders})",
                        rule_ids,
                    )
                    conn.execute(
                        f"DELETE FROM group_carbon_rules WHERE id IN ({rule_placeholders})",
                        rule_ids,
                    )
                conn.execute(
                    f"DELETE FROM group_carbon_votes WHERE participant_id IN ({placeholders})",
                    removed_ids,
                )
                conn.execute(
                    f"DELETE FROM simulation_results WHERE participant_id IN ({placeholders})",
                    removed_ids,
                )
                conn.execute(
                    f"DELETE FROM submissions WHERE participant_id IN ({placeholders})",
                    removed_ids,
                )
                conn.execute(
                    f"DELETE FROM participants WHERE id IN ({placeholders})",
                    removed_ids,
                )

            for item in participant_portfolios:
                name = item["name"].strip()
                try:
                    cursor = conn.execute(
                        """
                        INSERT INTO participants
                            (session_id, group_id, name, status, is_debug, created_at, updated_at)
                        VALUES (?, NULL, ?, 'submitted', 1, ?, ?)
                        """,
                        (session_id, name, now, now),
                    )
                    participant_id = cursor.lastrowid
                except sqlite3.IntegrityError:
                    row = conn.execute(
                        "SELECT id FROM participants WHERE session_id = ? AND name = ?",
                        (session_id, name),
                    ).fetchone()
                    participant_id = row["id"]
                    conn.execute(
                        """
                        UPDATE participants
                        SET status = 'submitted', is_debug = 1, updated_at = ?
                        WHERE id = ? AND session_id = ?
                        """,
                        (now, participant_id, session_id),
                    )

                for round_year, portfolio_row in zip(ROUND_YEARS, item["portfolio"]):
                    conn.execute(
                        """
                        INSERT INTO submissions
                            (session_id, participant_id, round_year, portfolio_row_json, submitted_at)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(session_id, participant_id, round_year)
                        DO UPDATE SET portfolio_row_json = excluded.portfolio_row_json,
                                      submitted_at = excluded.submitted_at
                        """,
                        (
                            session_id,
                            participant_id,
                            round_year,
                            json.dumps(portfolio_row),
                            now,
                        ),
                    )

            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )

        self.rebalance_groups(session_id)
        return self.get_state(session_id)

    def _participant_exists(self, session_id, name):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM participants WHERE session_id = ? AND name = ?",
                (session_id, name),
            ).fetchone()
        return row is not None

    def get_participant(self, participant_id):
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT p.*, g.name AS group_name, g.position AS group_position
                FROM participants p
                LEFT JOIN groups g ON g.id = p.group_id
                WHERE p.id = ?
                """,
                (participant_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_participants(self, session_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, g.name AS group_name, g.position AS group_position
                FROM participants p
                LEFT JOIN groups g ON g.id = p.group_id
                WHERE p.session_id = ?
                ORDER BY p.id
                """,
                (session_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_groups(self, session_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT g.*, COUNT(p.id) AS member_count
                FROM groups g
                LEFT JOIN participants p ON p.group_id = g.id
                WHERE g.session_id = ?
                GROUP BY g.id
                ORDER BY g.position
                """,
                (session_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def rebalance_groups(self, session_id):
        session = self.require_session(session_id)
        if session["status"] != "lobby" or session["current_round"] is not None:
            return
        if session.get("manual_groups"):
            return

        participants = self.list_participants(session_id)
        target_sizes = _target_group_sizes(len(participants))
        now = utc_now()
        with self.connect() as conn:
            if not target_sizes:
                conn.execute(
                    "UPDATE participants SET group_id = NULL, updated_at = ? WHERE session_id = ?",
                    (now, session_id),
                )
                conn.execute("DELETE FROM groups WHERE session_id = ?", (session_id,))
                return

            groups = self._ensure_group_count(conn, session_id, len(target_sizes), now)
            participant_index = 0
            for group, size in zip(groups, target_sizes):
                for participant in participants[participant_index:participant_index + size]:
                    conn.execute(
                        """
                        UPDATE participants
                        SET group_id = ?, updated_at = ?
                        WHERE id = ? AND session_id = ?
                        """,
                        (group["id"], now, participant["id"], session_id),
                    )
                participant_index += size
            conn.execute(
                """
                UPDATE participants
                SET group_id = NULL, updated_at = ?
                WHERE session_id = ? AND id NOT IN ({})
                """.format(",".join("?" for _ in participants)),
                (now, session_id, *[participant["id"] for participant in participants]),
            )

    def _ensure_group_count(self, conn, session_id, count, now):
        rows = conn.execute(
            "SELECT * FROM groups WHERE session_id = ? ORDER BY position",
            (session_id,),
        ).fetchall()
        existing = [dict(row) for row in rows]

        for position in range(len(existing), count):
            conn.execute(
                """
                INSERT INTO groups (session_id, name, position, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, _group_name(position), position + 1, now, now),
            )

        conn.execute(
            "DELETE FROM groups WHERE session_id = ? AND position > ?",
            (session_id, count),
        )
        rows = conn.execute(
            "SELECT * FROM groups WHERE session_id = ? ORDER BY position",
            (session_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def set_group_count(self, session_id, count):
        session = self.require_session(session_id)
        if session["status"] != "lobby" or session["current_round"] is not None:
            raise ValueError("Groups can only be adjusted before any round starts.")
        if count < 0 or count > MAX_PARTICIPANTS:
            raise ValueError("Unsupported group count.")

        now = utc_now()
        with self.connect() as conn:
            self._ensure_group_count(conn, session_id, count, now)
            valid_group_ids = {
                row["id"]
                for row in conn.execute(
                    "SELECT id FROM groups WHERE session_id = ?",
                    (session_id,),
                ).fetchall()
            }
            if valid_group_ids:
                placeholders = ",".join("?" for _ in valid_group_ids)
                conn.execute(
                    f"""
                    UPDATE participants
                    SET group_id = NULL, updated_at = ?
                    WHERE session_id = ? AND group_id IS NOT NULL
                      AND group_id NOT IN ({placeholders})
                    """,
                    (now, session_id, *valid_group_ids),
                )
            else:
                conn.execute(
                    "UPDATE participants SET group_id = NULL, updated_at = ? WHERE session_id = ?",
                    (now, session_id),
                )
            conn.execute(
                "UPDATE sessions SET manual_groups = 1, updated_at = ? WHERE id = ?",
                (now, session_id),
            )
        return self.get_state(session_id)

    def assign_participant_group(self, session_id, participant_id, group_id):
        session = self.require_session(session_id)
        if session["status"] != "lobby" or session["current_round"] is not None:
            raise ValueError("Participants can only be reassigned before any round starts.")

        now = utc_now()
        with self.connect() as conn:
            participant = conn.execute(
                "SELECT id FROM participants WHERE id = ? AND session_id = ?",
                (participant_id, session_id),
            ).fetchone()
            if not participant:
                raise ValueError("Participant is not in this session.")
            if group_id is not None:
                group = conn.execute(
                    "SELECT id FROM groups WHERE id = ? AND session_id = ?",
                    (group_id, session_id),
                ).fetchone()
                if not group:
                    raise ValueError("Group is not in this session.")
            conn.execute(
                """
                UPDATE participants
                SET group_id = ?, updated_at = ?
                WHERE id = ? AND session_id = ?
                """,
                (group_id, now, participant_id, session_id),
            )
            conn.execute(
                "UPDATE sessions SET manual_groups = 1, updated_at = ? WHERE id = ?",
                (now, session_id),
            )
        return self.get_state(session_id)

    def open_round(self, session_id, round_year):
        if round_year not in ROUND_YEARS:
            raise ValueError(f"Unsupported round year: {round_year}")
        session = self.require_session(session_id)
        expected_round = _next_round_after(session["current_round"])
        if session["current_round"] is None:
            if session["status"] != "lobby":
                raise ValueError("The first round can only be opened from the lobby.")
        elif session["status"] != "round_results":
            raise ValueError("Run simulation for the current round before opening the next round.")
        if expected_round is None:
            raise ValueError("All rounds are already complete.")
        if round_year != expected_round:
            raise ValueError(f"Open Round {expected_round} next.")
        participants = self.list_participants(session_id)
        if not participants:
            raise ValueError("Add at least one participant before opening a round.")
        unassigned = [participant["name"] for participant in participants if participant["group_id"] is None]
        if unassigned:
            raise ValueError(
                "Assign every participant to a table before opening a round: "
                + ", ".join(unassigned)
            )
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET status = 'round_open',
                    current_round = ?,
                    results_public = 0,
                    report_public = 0,
                    report_emissions_public = 0,
                    updated_at = ?
                WHERE id = ?
                """,
                (round_year, now, session_id),
            )
            conn.execute(
                """
                UPDATE participants
                SET status = 'answering', updated_at = ?
                WHERE session_id = ?
                """,
                (now, session_id),
            )
        return self.get_state(session_id)

    def lock_round(self, session_id):
        session = self.require_session(session_id)
        if session["status"] != "round_open" or session["current_round"] not in ROUND_YEARS:
            raise ValueError("Only an open round can be locked.")
        missing_submissions = self.missing_submission_names(
            session_id,
            session["current_round"],
        )
        if missing_submissions:
            raise ValueError(
                "Round cannot be locked. Missing strategy submissions: "
                + ", ".join(missing_submissions)
            )
        if session["current_round"] in GFS_DISCUSSION_ROUNDS:
            try:
                self.approved_gfs_paths_for_round(session_id, session["current_round"])
            except ValueError as exc:
                raise ValueError(f"Round cannot be locked. {exc}") from exc

        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "UPDATE sessions SET status = 'round_locked', updated_at = ? WHERE id = ?",
                (now, session_id),
            )
        return self.get_state(session_id)

    def missing_submission_names(self, session_id, round_year):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT p.name
                FROM participants p
                LEFT JOIN submissions s
                  ON s.participant_id = p.id
                 AND s.session_id = p.session_id
                 AND s.round_year = ?
                WHERE p.session_id = ?
                  AND s.id IS NULL
                ORDER BY p.id
                """,
                (round_year, session_id),
            ).fetchall()
        return [row["name"] for row in rows]

    def set_results_status(self, session_id, final=False):
        now = utc_now()
        status = "final_results" if final else "round_results"
        with self.connect() as conn:
            conn.execute(
                "UPDATE sessions SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, session_id),
            )
        return self.get_state(session_id)

    def set_results_public(self, session_id, results_public):
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "UPDATE sessions SET results_public = ?, updated_at = ? WHERE id = ?",
                (1 if results_public else 0, now, session_id),
            )
        return self.get_state(session_id)

    def set_report_public(self, session_id, report_public):
        session = self.require_session(session_id)
        now = utc_now()
        with self.connect() as conn:
            emissions_public = 0 if not report_public else session["report_emissions_public"]
            conn.execute(
                """
                UPDATE sessions
                SET report_public = ?,
                    report_emissions_public = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (1 if report_public else 0, emissions_public, now, session_id),
            )
        return self.get_state(session_id)

    def set_report_emissions_public(self, session_id, report_emissions_public):
        session = self.require_session(session_id)
        if report_emissions_public and not session["report_public"]:
            raise ValueError("Open the report before opening the emissions section.")
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "UPDATE sessions SET report_emissions_public = ?, updated_at = ? WHERE id = ?",
                (1 if report_emissions_public else 0, now, session_id),
            )
        return self.get_state(session_id)

    def propose_group_gfs_path(self, session_id, participant_id, round_year, scenario_id):
        session = self.require_session(session_id)
        self._validate_gfs_rule_change(session, round_year, scenario_id)
        now = utc_now()
        scenario_index = GFS_POLICY_INDEX[scenario_id]

        with self.connect() as conn:
            participant = self._require_group_member(conn, session_id, participant_id)
            if participant["is_debug"]:
                raise ValueError("Auto participants cannot vote on regulation pathways.")
            existing = conn.execute(
                """
                SELECT id
                FROM group_carbon_rules
                WHERE session_id = ? AND group_id = ? AND round_year = ?
                """,
                (session_id, participant["group_id"], round_year),
            ).fetchone()
            if existing:
                rule_id = existing["id"]
                conn.execute(
                    """
                    UPDATE group_carbon_rules
                    SET proposed_price = ?, proposed_scenario = ?,
                        proposed_by_participant_id = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (scenario_index, scenario_id, participant_id, now, rule_id),
                )
            else:
                cursor = conn.execute(
                    """
                    INSERT INTO group_carbon_rules
                        (session_id, group_id, round_year, proposed_price, proposed_scenario,
                         proposed_by_participant_id, status, approved_price, approved_scenario,
                         approved_at, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'voting', NULL, NULL, NULL, ?, ?)
                    """,
                    (
                        session_id,
                        participant["group_id"],
                        round_year,
                        scenario_index,
                        scenario_id,
                        participant_id,
                        now,
                        now,
                    ),
                )
                rule_id = cursor.lastrowid

            self._upsert_gfs_vote(
                conn,
                rule_id,
                participant_id,
                scenario_id,
                now,
            )
            self._refresh_gfs_rule_status(conn, rule_id, now)

        return self.get_state(session_id)

    def auto_propose_debug_gfs_paths(self, session_id, round_year):
        session = self.require_session(session_id)
        if session["status"] != "round_open" or session["current_round"] != round_year:
            raise ValueError("Debug regulation proposals are available only while the current round is open.")

        groups = self.list_groups(session_id)
        participants = self.list_participants(session_id)
        members_by_group = {}
        for participant in participants:
            if participant["group_id"] is not None:
                members_by_group.setdefault(participant["group_id"], []).append(participant)

        for group in groups:
            if self._gfs_rule_exists(session_id, group["id"], round_year):
                continue
            debug_members = [
                member
                for member in members_by_group.get(group["id"], [])
                if member["is_debug"] and self._preferred_gfs_path(member, round_year) is not None
            ]
            if not debug_members:
                continue

            first_member = debug_members[0]
            state = self.propose_group_gfs_path(
                session_id,
                first_member["id"],
                round_year,
                self._preferred_gfs_path(first_member, round_year),
            )
            if self._gfs_rule_approved(state, group["id"], round_year):
                continue
            if len(debug_members) < 2:
                continue

            second_member = debug_members[1]
            self.propose_group_gfs_path(
                session_id,
                second_member["id"],
                round_year,
                self._preferred_gfs_path(second_member, round_year),
            )

    def vote_group_gfs_path(self, session_id, participant_id, round_year, vote):
        if vote not in GFS_POLICY_BY_ID:
            raise ValueError(f"Unsupported regulation pathway: {vote}")
        session = self.require_session(session_id)
        if session["status"] != "round_open" or session["current_round"] != round_year:
            raise ValueError("Regulation pathway voting is available only while the current round is open.")
        now = utc_now()

        with self.connect() as conn:
            participant = self._require_group_member(conn, session_id, participant_id)
            if participant["is_debug"]:
                raise ValueError("Auto participants cannot vote on regulation pathways.")
            rule = conn.execute(
                """
                SELECT *
                FROM group_carbon_rules
                WHERE session_id = ? AND group_id = ? AND round_year = ?
                """,
                (session_id, participant["group_id"], round_year),
            ).fetchone()
            if not rule:
                raise ValueError("Your group does not have a regulation pathway proposal yet.")

            self._upsert_gfs_vote(conn, rule["id"], participant_id, vote, now)
            self._refresh_gfs_rule_status(conn, rule["id"], now)

        return self.get_state(session_id)

    def list_gfs_rules(self, session_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT r.*, g.name AS group_name, g.position AS group_position,
                       p.name AS proposed_by_name
                FROM group_carbon_rules r
                JOIN groups g ON g.id = r.group_id
                JOIN participants p ON p.id = r.proposed_by_participant_id
                WHERE r.session_id = ? AND r.proposed_scenario IS NOT NULL
                GROUP BY r.id
                ORDER BY r.round_year, g.position
                """,
                (session_id,),
            ).fetchall()
            rules = [dict(row) for row in rows]
            votes = conn.execute(
                """
                SELECT v.*, p.name AS participant_name
                FROM group_carbon_votes v
                JOIN group_carbon_rules r ON r.id = v.rule_id
                JOIN participants p ON p.id = v.participant_id
                WHERE r.session_id = ? AND r.proposed_scenario IS NOT NULL
                  AND p.is_debug = 0
                ORDER BY v.rule_id, p.id
                """,
                (session_id,),
            ).fetchall()

        votes_by_rule = {}
        for row in votes:
            item = dict(row)
            votes_by_rule.setdefault(item["rule_id"], []).append(item)
        for rule in rules:
            active_scenario = rule["approved_scenario"] or rule["proposed_scenario"]
            normalized_votes = []
            for vote in votes_by_rule.get(rule["id"], []):
                if vote["vote"] in GFS_POLICY_BY_ID:
                    normalized_votes.append(vote)
                elif vote["vote"] == "accept":
                    normalized_votes.append({**vote, "vote": active_scenario})
            rule["votes"] = normalized_votes
            scenario_counts = {
                scenario_id: sum(1 for vote in normalized_votes if vote["vote"] == scenario_id)
                for scenario_id in GFS_POLICY_IDS
            }
            rule["scenario_counts"] = scenario_counts
            rule["accept_count"] = int(scenario_counts.get(active_scenario, 0))
            rule["reject_count"] = 0
        return rules

    def approved_gfs_paths_for_round(self, session_id, round_year):
        groups = self.list_groups(session_id)
        if not groups:
            return {}

        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT group_id, approved_scenario
                FROM group_carbon_rules
                WHERE session_id = ? AND round_year = ? AND status = 'approved'
                  AND approved_scenario IS NOT NULL
                """,
                (session_id, round_year),
            ).fetchall()
        scenarios = {row["group_id"]: row["approved_scenario"] for row in rows}
        participants = self.list_participants(session_id)
        real_member_counts = {}
        for participant in participants:
            if participant["group_id"] is not None and not participant["is_debug"]:
                real_member_counts[participant["group_id"]] = (
                    real_member_counts.get(participant["group_id"], 0) + 1
                )
        for group in groups:
            if group["id"] not in scenarios and real_member_counts.get(group["id"], 0) == 0:
                scenarios[group["id"]] = "steady_tightening"
        missing = [group["name"] for group in groups if group["id"] not in scenarios]
        if missing:
            raise ValueError("Regulation pathway is not approved for: " + ", ".join(missing))
        return scenarios

    def _validate_gfs_rule_change(self, session, round_year, scenario_id):
        if session["status"] != "round_open" or session["current_round"] != round_year:
            raise ValueError("Regulation pathway negotiation is available only while the current round is open.")
        if round_year not in GFS_DISCUSSION_ROUNDS:
            raise ValueError("Regulation pathway negotiation opens after the first round.")
        if scenario_id not in GFS_POLICY_BY_ID:
            raise ValueError(f"Unsupported regulation pathway: {scenario_id}")

    def _require_group_member(self, conn, session_id, participant_id):
        participant = conn.execute(
            """
            SELECT *
            FROM participants
            WHERE id = ? AND session_id = ?
            """,
            (participant_id, session_id),
        ).fetchone()
        if not participant:
            raise ValueError("Participant is not in this session.")
        if participant["group_id"] is None:
            raise ValueError("Participant is not assigned to a group.")
        return participant

    def _gfs_rule_exists(self, session_id, group_id, round_year):
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT 1
                FROM group_carbon_rules
                WHERE session_id = ? AND group_id = ? AND round_year = ?
                """,
                (session_id, group_id, round_year),
            ).fetchone()
        return row is not None

    def _gfs_rule_approved(self, state, group_id, round_year):
        return any(
            rule["group_id"] == group_id
            and rule["round_year"] == round_year
            and rule["status"] == "approved"
            for rule in state["gfs_rules"]
        )

    def _upsert_gfs_vote(self, conn, rule_id, participant_id, vote, now):
        conn.execute(
            """
            INSERT INTO group_carbon_votes
                (rule_id, participant_id, vote, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(rule_id, participant_id)
            DO UPDATE SET vote = excluded.vote,
                          updated_at = excluded.updated_at
            """,
            (rule_id, participant_id, vote, now, now),
        )

    def _gfs_vote_for_participant(self, participant, round_year, scenario_id, default):
        if not participant["is_debug"]:
            return default
        accepted_paths = DEBUG_GFS_ACCEPTED_PATHS.get(participant["name"], {}).get(round_year)
        if accepted_paths is None:
            return default
        return "accept" if scenario_id in accepted_paths else "reject"

    def _preferred_gfs_path(self, participant, round_year):
        if not participant["is_debug"]:
            return None
        return DEBUG_GFS_PREFERRED_PATHS.get(participant["name"], {}).get(round_year)

    def _refresh_gfs_rule_status(self, conn, rule_id, now):
        rule = conn.execute(
            "SELECT * FROM group_carbon_rules WHERE id = ?",
            (rule_id,),
        ).fetchone()
        member_count = conn.execute(
            "SELECT COUNT(*) AS count FROM participants WHERE group_id = ? AND is_debug = 0",
            (rule["group_id"],),
        ).fetchone()["count"]
        vote_rows = conn.execute(
            """
            SELECT v.vote, COUNT(*) AS count
            FROM group_carbon_votes v
            JOIN participants p ON p.id = v.participant_id
            WHERE v.rule_id = ? AND p.is_debug = 0
            GROUP BY v.vote
            """,
            (rule_id,),
        ).fetchall()
        counts = {
            row["vote"]: row["count"]
            for row in vote_rows
            if row["vote"] in GFS_POLICY_BY_ID
        }
        legacy_accept_count = sum(
            row["count"]
            for row in vote_rows
            if row["vote"] == "accept" and rule["proposed_scenario"] in GFS_POLICY_BY_ID
        )
        if legacy_accept_count:
            counts[rule["proposed_scenario"]] = counts.get(rule["proposed_scenario"], 0) + legacy_accept_count
        vote_count = sum(counts.values())
        leading_scenario = max(
            GFS_POLICY_IDS,
            key=lambda scenario_id: (counts.get(scenario_id, 0), -GFS_POLICY_INDEX[scenario_id]),
        )
        leading_count = counts.get(leading_scenario, 0)
        leading_index = GFS_POLICY_INDEX[leading_scenario]
        if member_count == 0:
            fallback_index = GFS_POLICY_INDEX["steady_tightening"]
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET status = 'approved', proposed_price = ?, proposed_scenario = ?,
                    approved_price = ?,
                    approved_scenario = 'steady_tightening',
                    approved_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (leading_index, leading_scenario, fallback_index, now, now, rule_id),
            )
        elif leading_count == member_count and vote_count == member_count:
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET status = 'approved', proposed_price = ?, proposed_scenario = ?,
                    approved_price = ?, approved_scenario = ?,
                    approved_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (leading_index, leading_scenario, leading_index, leading_scenario, now, now, rule_id),
            )
        elif vote_count >= member_count:
            fallback_index = GFS_POLICY_INDEX["steady_tightening"]
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET status = 'approved', proposed_price = ?, proposed_scenario = ?,
                    approved_price = ?,
                    approved_scenario = 'steady_tightening',
                    approved_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (leading_index, leading_scenario, fallback_index, now, now, rule_id),
            )
        else:
            conn.execute(
                """
                UPDATE group_carbon_rules
                SET status = 'voting', proposed_price = ?, proposed_scenario = ?,
                    approved_price = NULL,
                    approved_scenario = NULL,
                    approved_at = NULL, updated_at = ?
                WHERE id = ?
                """,
                (leading_index, leading_scenario, now, rule_id),
            )

    def submit_portfolio_row(self, session_id, participant_id, round_year, portfolio_row):
        if round_year not in ROUND_YEARS:
            raise ValueError(f"Unsupported round year: {round_year}")
        now = utc_now()
        payload = json.dumps(portfolio_row)
        with self.connect() as conn:
            participant = conn.execute(
                "SELECT id FROM participants WHERE id = ? AND session_id = ?",
                (participant_id, session_id),
            ).fetchone()
            if not participant:
                raise ValueError("Participant is not in this session.")
            conn.execute(
                """
                INSERT INTO submissions
                    (session_id, participant_id, round_year, portfolio_row_json, submitted_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(session_id, participant_id, round_year)
                DO UPDATE SET portfolio_row_json = excluded.portfolio_row_json,
                              submitted_at = excluded.submitted_at
                """,
                (session_id, participant_id, round_year, payload, now),
            )
            conn.execute(
                """
                UPDATE participants
                SET status = 'submitted', updated_at = ?
                WHERE id = ? AND session_id = ?
                """,
                (now, participant_id, session_id),
            )
        return self.get_state(session_id)

    def list_submissions(self, session_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT s.*, p.name AS participant_name
                FROM submissions s
                JOIN participants p ON p.id = s.participant_id
                WHERE s.session_id = ?
                ORDER BY s.participant_id, s.round_year
                """,
                (session_id,),
            ).fetchall()
        submissions = []
        for row in rows:
            item = dict(row)
            item["portfolio_row"] = json.loads(item.pop("portfolio_row_json"))
            submissions.append(item)
        return submissions

    def save_simulation_results(self, session_id, results):
        now = utc_now()
        with self.connect() as conn:
            for result in results:
                conn.execute(
                    """
                    INSERT INTO simulation_results
                        (session_id, participant_id, profit, baseline_profit,
                         external_carbon_tax, ghg, result_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(session_id, participant_id)
                    DO UPDATE SET profit = excluded.profit,
                                  baseline_profit = excluded.baseline_profit,
                                  external_carbon_tax = excluded.external_carbon_tax,
                                  ghg = excluded.ghg,
                                  result_json = excluded.result_json,
                                  created_at = excluded.created_at
                    """,
                    (
                        session_id,
                        result["participant_id"],
                        result["profit"],
                        result["baseline_profit"],
                        result["external_carbon_tax"],
                        result["ghg"],
                        json.dumps(result),
                        now,
                    ),
                )
        return self.list_results(session_id)

    def list_results(self, session_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT r.*, p.name AS participant_name
                FROM simulation_results r
                JOIN participants p ON p.id = r.participant_id
                WHERE r.session_id = ?
                ORDER BY r.profit DESC
                """,
                (session_id,),
            ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["result"] = json.loads(item.pop("result_json"))
            results.append(item)
        return results

    def get_state(self, session_id):
        session = self.require_session(session_id)
        if session["status"] == "lobby" and session["current_round"] is None:
            self.rebalance_groups(session_id)
            session = self.require_session(session_id)
        participants = self.list_participants(session_id)
        groups = self.list_groups(session_id)
        gfs_rules = self.list_gfs_rules(session_id)
        submissions = self.list_submissions(session_id)
        results = self.list_results(session_id)

        current_round = session["current_round"]
        submitted_ids = {
            item["participant_id"]
            for item in submissions
            if current_round is not None and item["round_year"] == current_round
        }
        progress = {
            "total": len(participants),
            "submitted": len(submitted_ids),
            "answering": max(0, len(participants) - len(submitted_ids)),
        }

        return {
            "session": session,
            "groups": groups,
            "gfs_rules": gfs_rules,
            "gfs_policy_options": gfs_policy_metadata(),
            "participants": participants,
            "submissions": submissions,
            "results": results,
            "progress": progress,
            "round_years": ROUND_YEARS,
        }

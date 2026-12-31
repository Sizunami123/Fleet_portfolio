import tempfile
import unittest

from environment import Regulator
from gfs_policy import gfs_policy_metadata
from workshop_simulation import build_portfolio_from_submissions, run_multiplayer_simulation
from workshop_store import ROUND_YEARS, WorkshopStore


class WorkshopSimulationTest(unittest.TestCase):
    def test_round_submissions_map_to_three_model_periods(self):
        submissions = [
            {"participant_id": 1, "round_year": 2026, "portfolio_row": [1, 0, 0, 0, 0, 0, 0, 0, 0]},
            {"participant_id": 1, "round_year": 2030, "portfolio_row": [0, 0, 0, 0, 1, 0, 0, 0, 0]},
            {"participant_id": 1, "round_year": 2040, "portfolio_row": [0, 0, 0, 0, 0, 0, 0, 1, 0]},
        ]

        portfolio = build_portfolio_from_submissions(1, submissions)

        self.assertEqual(portfolio[0].tolist(), [1, 0, 0, 0, 0, 0, 0, 0, 0])
        self.assertEqual(portfolio[1].tolist(), [0, 0, 0, 0, 1, 0, 0, 0, 0])
        self.assertEqual(portfolio[2].tolist(), [0, 0, 0, 0, 0, 0, 0, 1, 0])


class WorkshopStoreTest(unittest.TestCase):
    def test_session_seed_can_be_fixed_or_generated(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")

            fixed = store.create_session(simulation_seed=12345)
            generated = store.create_session()

            self.assertEqual(fixed["simulation_seed"], 12345)
            self.assertIsInstance(generated["simulation_seed"], int)
            self.assertGreaterEqual(generated["simulation_seed"], 1)
            self.assertLessEqual(generated["simulation_seed"], 2_147_483_647)

    def test_join_requires_non_empty_unique_username(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()

            with self.assertRaisesRegex(ValueError, "Username is required"):
                store.join_session(session["code"], "   ")

            participant = store.join_session(session["code"], " Mira ")
            self.assertEqual(participant["name"], "Mira")

            with self.assertRaisesRegex(ValueError, "Username is already"):
                store.join_session(session["code"], "Mira")

    def test_join_closes_after_workshop_starts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            participants = [
                store.join_session(session["code"], name)
                for name in ("A", "B", "C")
            ]
            self.assertEqual(len(participants), 3)

            store.open_round(session["id"], 2026)

            with self.assertRaisesRegex(ValueError, "Joining is closed"):
                store.join_session(session["code"], "Late participant")

    def test_gfs_path_changes_direct_and_base_targets_together(self):
        reference = Regulator({2030: "steady_tightening"})
        strict = Regulator({2030: "accelerated_tightening"})

        fixed_direct, fixed_base = strict.gfsReqFn(2035)
        reference_direct, reference_base = reference.gfsReqFn(2036)
        strict_direct, strict_base = strict.gfsReqFn(2036)

        self.assertEqual(fixed_direct, Regulator({}).gfsReqFn(2035)[0])
        self.assertEqual(fixed_base, Regulator({}).gfsReqFn(2035)[1])
        self.assertLess(strict_direct, reference_direct)
        self.assertLess(strict_base, reference_base)
        self.assertLess(strict_direct, strict_base)

    def test_long_term_policy_preview_tightens_steady_slowly_after_2040(self):
        options = {option["id"]: option for option in gfs_policy_metadata()}

        steady = {point["year"]: point for point in options["steady_tightening"]["path"]}
        accelerated = {point["year"]: point for point in options["accelerated_tightening"]["path"]}

        self.assertLess(steady[2050]["direct_target"], steady[2040]["direct_target"])
        self.assertLess(steady[2050]["base_target"], steady[2040]["base_target"])
        self.assertGreater(steady[2040]["direct_target"], accelerated[2040]["direct_target"])
        self.assertGreater(steady[2040]["base_target"], accelerated[2040]["base_target"])
        self.assertLessEqual(accelerated[2050]["direct_target"], steady[2050]["direct_target"])
        self.assertLessEqual(accelerated[2050]["base_target"], steady[2050]["base_target"])

    def test_same_seed_gives_same_fuel_prices_for_all_participants(self):
        participants = [
            {"id": 1, "name": "A", "group_id": 1},
            {"id": 2, "name": "B", "group_id": 1},
        ]
        submissions = [
            {
                "participant_id": 1,
                "round_year": 2026,
                "portfolio_row": [1, 0, 0, 0, 0, 0, 0, 0, 0],
            },
            {
                "participant_id": 2,
                "round_year": 2026,
                "portfolio_row": [0, 0, 0, 0, 1, 0, 0, 0, 0],
            },
        ]

        results = run_multiplayer_simulation(participants, submissions, seed=12345, end_year=2030)

        a_prices = [
            (
                row["price_fuel_vlsfo"],
                row["price_fuel_lng"],
                row["price_fuel_methanol"],
                row["price_fuel_ammonia"],
            )
            for row in results[0]["annual"]
        ]
        b_prices = [
            (
                row["price_fuel_vlsfo"],
                row["price_fuel_lng"],
                row["price_fuel_methanol"],
                row["price_fuel_ammonia"],
            )
            for row in results[1]["annual"]
        ]
        self.assertEqual(a_prices, b_prices)

    def test_freeze_targets_hold_start_year_values(self):
        freeze = Regulator({2030: "freeze_targets"})

        direct_2035, base_2035 = freeze.gfsReqFn(2035)
        direct_2036, base_2036 = freeze.gfsReqFn(2036)
        direct_2040, base_2040 = freeze.gfsReqFn(2040)
        direct_2050, base_2050 = freeze.gfsReqFn(2050)

        self.assertEqual(direct_2036, direct_2035)
        self.assertEqual(base_2036, base_2035)
        self.assertEqual(direct_2040, direct_2035)
        self.assertEqual(base_2040, base_2035)
        self.assertEqual(direct_2050, direct_2035)
        self.assertEqual(base_2050, base_2035)

    def test_2040_regulation_choice_starts_after_2040(self):
        prior_accelerated = Regulator({2030: "accelerated_tightening"})
        phase_three_freeze = Regulator({
            2030: "accelerated_tightening",
            2040: "freeze_targets",
        })
        phase_three_steady = Regulator({
            2030: "accelerated_tightening",
            2040: "steady_tightening",
        })

        self.assertEqual(
            phase_three_freeze.gfsReqFn(2040),
            prior_accelerated.gfsReqFn(2040),
        )
        self.assertEqual(
            phase_three_steady.gfsReqFn(2040),
            prior_accelerated.gfsReqFn(2040),
        )
        self.assertEqual(
            phase_three_freeze.gfsReqFn(2041),
            prior_accelerated.gfsReqFn(2040),
        )
        self.assertNotEqual(
            phase_three_steady.gfsReqFn(2041),
            prior_accelerated.gfsReqFn(2040),
        )

    def test_first_round_locks_without_gfs_then_later_round_requires_approval(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            participants = [
                store.join_session(session["code"], name)
                for name in ("A", "B", "C")
            ]
            store.open_round(session["id"], 2026)
            self._submit_all_for_round(store, session["id"], 2026)
            state = store.lock_round(session["id"])

            self.assertEqual(state["session"]["status"], "round_locked")

            store.set_results_status(session["id"])
            store.open_round(session["id"], 2030)
            self._submit_all_for_round(store, session["id"], 2030)
            with self.assertRaisesRegex(ValueError, "Regulation pathway is not approved for: Group A"):
                store.lock_round(session["id"])

            store.propose_group_gfs_path(
                session["id"],
                participants[0]["id"],
                2030,
                "steady_tightening",
            )
            store.vote_group_gfs_path(session["id"], participants[1]["id"], 2030, "steady_tightening")
            store.vote_group_gfs_path(session["id"], participants[2]["id"], 2030, "steady_tightening")
            state = store.lock_round(session["id"])

            self.assertEqual(state["session"]["status"], "round_locked")

    def test_rounds_must_open_in_sequence_after_results(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            for name in ("A", "B", "C"):
                store.join_session(session["code"], name)

            with self.assertRaisesRegex(ValueError, "Open Round 2026 next"):
                store.open_round(session["id"], 2030)

            store.open_round(session["id"], 2026)
            with self.assertRaisesRegex(ValueError, "Run simulation"):
                store.open_round(session["id"], 2030)

            self._submit_all_for_round(store, session["id"], 2026)
            store.lock_round(session["id"])
            with self.assertRaisesRegex(ValueError, "Run simulation"):
                store.open_round(session["id"], 2030)

            store.set_results_status(session["id"])
            state = store.open_round(session["id"], 2030)
            self.assertEqual(state["session"]["current_round"], 2030)

    def test_round_cannot_lock_until_all_participants_submit_strategy(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            participants = [
                store.join_session(session["code"], name)
                for name in ("A", "B", "C")
            ]

            store.open_round(session["id"], 2026)
            for participant in participants[:2]:
                store.submit_portfolio_row(
                    session["id"],
                    participant["id"],
                    2026,
                    [1, 0, 0, 0, 0, 0, 0, 0, 0],
                )

            with self.assertRaisesRegex(ValueError, "Missing strategy submissions: C"):
                store.lock_round(session["id"])

    def test_public_result_views_reset_when_next_round_opens(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            for name in ("A", "B", "C"):
                store.join_session(session["code"], name)

            store.open_round(session["id"], 2026)
            self._submit_all_for_round(store, session["id"], 2026)
            store.set_results_status(session["id"])
            store.set_results_public(session["id"], True)
            store.set_report_public(session["id"], True)
            store.set_report_emissions_public(session["id"], True)
            state = store.open_round(session["id"], 2030)

            self.assertEqual(state["session"]["status"], "round_open")
            self.assertEqual(state["session"]["results_public"], 0)
            self.assertEqual(state["session"]["report_public"], 0)
            self.assertEqual(state["session"]["report_emissions_public"], 0)

    def test_report_emissions_lock_requires_report_lock_and_resets_with_it(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()

            with self.assertRaisesRegex(ValueError, "Open the report before opening"):
                store.set_report_emissions_public(session["id"], True)

            state = store.set_report_public(session["id"], True)
            self.assertEqual(state["session"]["report_public"], 1)
            self.assertEqual(state["session"]["report_emissions_public"], 0)

            state = store.set_report_emissions_public(session["id"], True)
            self.assertEqual(state["session"]["report_emissions_public"], 1)

            state = store.set_report_public(session["id"], False)
            self.assertEqual(state["session"]["report_public"], 0)
            self.assertEqual(state["session"]["report_emissions_public"], 0)

    def test_round_requires_participants_assigned_to_tables(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            empty_session = store.create_session()
            with self.assertRaisesRegex(ValueError, "Add at least one participant"):
                store.open_round(empty_session["id"], 2026)

            session = store.create_session()
            participant = store.join_session(session["code"], "A")
            store.set_group_count(session["id"], 1)
            with self.assertRaisesRegex(ValueError, "Assign every participant"):
                store.open_round(session["id"], 2026)

            state = store.assign_participant_group(
                session["id"],
                participant["id"],
                store.list_groups(session["id"])[0]["id"],
            )
            self.assertEqual(state["participants"][0]["group_name"], "Group A")
            state = store.open_round(session["id"], 2026)
            self.assertEqual(state["session"]["status"], "round_open")

    def test_submission_participant_must_belong_to_session(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session_a = store.create_session()
            session_b = store.create_session()
            participant_a = store.join_session(session_a["code"], "A")
            participant_b = store.join_session(session_b["code"], "B")
            state = store.set_group_count(session_a["id"], 1)
            store.assign_participant_group(session_a["id"], participant_a["id"], state["groups"][0]["id"])
            store.open_round(session_a["id"], 2026)

            with self.assertRaisesRegex(ValueError, "Participant is not in this session"):
                store.submit_portfolio_row(
                    session_a["id"],
                    participant_b["id"],
                    2026,
                    [1, 0, 0, 0, 0, 0, 0, 0, 0],
                )

    def test_debug_participants_do_not_auto_vote_on_regulation_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            self._seed_debug_participants(store, session["id"])
            state = self._advance_to_round(store, session["id"], 2030)

            self.assertEqual(state["gfs_rules"], [])
            participants = store.list_participants(session["id"])
            oil_operator = next(item for item in participants if item["name"] == "Oil-fuel operator")
            with self.assertRaisesRegex(ValueError, "Auto participants cannot vote"):
                store.propose_group_gfs_path(
                    session["id"],
                    oil_operator["id"],
                    2030,
                    "accelerated_tightening",
                )
            state = store.lock_round(session["id"])
            self.assertEqual(state["session"]["status"], "round_locked")

    def test_failed_gfs_vote_falls_back_to_steady_tightening(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            participants = [
                store.join_session(session["code"], name)
                for name in ("A", "B", "C")
            ]
            self._advance_to_round(store, session["id"], 2030)
            store.propose_group_gfs_path(
                session["id"],
                participants[0]["id"],
                2030,
                "accelerated_tightening",
            )
            store.vote_group_gfs_path(session["id"], participants[1]["id"], 2030, "freeze_targets")
            state = store.vote_group_gfs_path(session["id"], participants[2]["id"], 2030, "steady_tightening")

            rule = self._gfs_rule(state, 2030, "Group A")
            self.assertEqual(rule["status"], "approved")
            self.assertEqual(rule["proposed_scenario"], "steady_tightening")
            self.assertEqual(rule["approved_scenario"], "steady_tightening")

    def test_debug_participant_count_can_change_from_zero_to_nine_before_round(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            real_participant = store.join_session(session["code"], "Real participant")
            names = (
                "Oil-fuel operator",
                "Gas-fuel operator",
                "Methanol operator",
                "Ammonia operator",
                "Balanced operator A",
                "Balanced operator B",
                "Exploratory operator",
                "Policy expert",
                "Pragmatic operator",
            )
            portfolios = [
                {
                    "name": name,
                    "portfolio": [[1, 0, 0, 0] for _ in ROUND_YEARS],
                }
                for name in names
            ]

            state = store.set_debug_participant_count(session["id"], portfolios)
            self.assertEqual(sum(item["is_debug"] for item in state["participants"]), 9)
            self.assertEqual(len(state["participants"]), 10)

            state = store.set_debug_participant_count(session["id"], portfolios[:3])
            self.assertEqual(
                [item["name"] for item in state["participants"] if item["is_debug"]],
                list(names[:3]),
            )
            self.assertEqual(len(state["submissions"]), 3 * len(ROUND_YEARS))
            self.assertIsNotNone(store.get_participant(real_participant["id"]))

            state = store.set_debug_participant_count(session["id"], [])
            self.assertEqual(sum(item["is_debug"] for item in state["participants"]), 0)
            self.assertEqual([item["name"] for item in state["participants"]], ["Real participant"])
            self.assertEqual(state["submissions"], [])

            state = store.set_group_count(session["id"], 1)
            store.assign_participant_group(
                session["id"],
                real_participant["id"],
                state["groups"][0]["id"],
            )
            store.open_round(session["id"], 2026)
            with self.assertRaisesRegex(ValueError, "before any round starts"):
                store.set_debug_participant_count(session["id"], portfolios[:1])

    def test_presenter_can_create_tables_and_assign_participants_before_round(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            session = store.create_session()
            participants = [
                store.join_session(session["code"], name)
                for name in ("A", "B", "C", "D")
            ]

            state = store.set_group_count(session["id"], 2)
            self.assertEqual([group["name"] for group in state["groups"]], ["Group A", "Group B"])

            group_a, group_b = state["groups"]
            store.assign_participant_group(session["id"], participants[0]["id"], group_a["id"])
            state = store.assign_participant_group(session["id"], participants[1]["id"], group_b["id"])

            assigned = {
                item["name"]: item["group_name"]
                for item in state["participants"]
                if item["name"] in {"A", "B"}
            }
            self.assertEqual(assigned, {"A": "Group A", "B": "Group B"})

            store.open_round(session["id"], 2026)
            with self.assertRaisesRegex(ValueError, "before any round starts"):
                store.assign_participant_group(session["id"], participants[2]["id"], group_a["id"])

    def test_presenter_room_registry_tracks_and_clears_all_sessions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = WorkshopStore(f"{tmpdir}/workshop.sqlite3")
            first = store.create_session(title="Morning rehearsal")
            second = store.create_session(title="Afternoon rehearsal")
            store.join_session(first["code"], "A")
            store.join_session(second["code"], "B")
            store.join_session(second["code"], "C")

            rooms = store.list_sessions()
            by_code = {room["code"]: room for room in rooms}

            self.assertEqual(set(by_code), {first["code"], second["code"]})
            self.assertEqual(by_code[first["code"]]["participant_count"], 1)
            self.assertEqual(by_code[second["code"]]["participant_count"], 2)

            deleted = store.delete_all_sessions()

            self.assertEqual(set(deleted["session_ids"]), {first["id"], second["id"]})
            self.assertEqual(deleted["deleted"], 2)
            self.assertEqual(store.list_sessions(), [])

    def _seed_debug_participants(self, store, session_id):
        names = (
            "Oil-fuel operator",
            "Gas-fuel operator",
            "Methanol operator",
            "Ammonia operator",
            "Balanced operator A",
            "Balanced operator B",
            "Exploratory operator",
            "Policy expert",
            "Pragmatic operator",
        )
        portfolios = [
            {
                "name": name,
                "portfolio": [[1, 0, 0, 0] for _ in ROUND_YEARS],
            }
            for name in names
        ]
        store.seed_participants_with_submissions(session_id, portfolios)

    def _advance_to_round(self, store, session_id, round_year):
        if round_year == 2026:
            return store.open_round(session_id, 2026)
        store.open_round(session_id, 2026)
        self._submit_all_for_round(store, session_id, 2026)
        store.lock_round(session_id)
        store.set_results_status(session_id)
        if round_year == 2030:
            return store.open_round(session_id, 2030)
        store.open_round(session_id, 2030)
        self._submit_all_for_round(store, session_id, 2030)
        store.lock_round(session_id)
        store.set_results_status(session_id)
        return store.open_round(session_id, round_year)

    def _submit_all_for_round(self, store, session_id, round_year):
        existing = {
            item["participant_id"]
            for item in store.list_submissions(session_id)
            if item["round_year"] == round_year
        }
        for participant in store.list_participants(session_id):
            if participant["id"] in existing:
                continue
            store.submit_portfolio_row(
                session_id,
                participant["id"],
                round_year,
                [1, 0, 0, 0, 0, 0, 0, 0, 0],
            )

    def _gfs_rule(self, state, round_year, group_name):
        return next(
            rule
            for rule in state["gfs_rules"]
            if rule["round_year"] == round_year and rule["group_name"] == group_name
        )


if __name__ == "__main__":
    unittest.main()

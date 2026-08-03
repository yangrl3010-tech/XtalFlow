import unittest

from app.domain import (
    DecisionStatus,
    SourceType,
    WorkflowError,
    build_demo_workflow,
)


class XtalFlowWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = build_demo_workflow()
        self.package = self.workflow.compile_demo_meeting()

    def _approve_valid_package(self):
        self.workflow.update_package(
            self.package.id,
            {
                "duration_hours": 4,
                "temperature_c": 70,
                "resolve_temperature_conflict": True,
                "confirm_risk": True,
            },
            actor="expert_001",
        )
        self.workflow.submit_review(self.package.id, actor="owner_001")
        return self.workflow.approve(self.package.id, actor="expert_001")

    def test_compile_preserves_evidence_and_finds_blockers(self):
        self.assertEqual(self.package.status, DecisionStatus.DRAFT)
        self.assertIn("missing_duration", self.package.blocker_codes)
        self.assertIn("temperature_conflict", self.package.blocker_codes)
        self.assertIn("unconfirmed_high_risk", self.package.blocker_codes)
        self.assertTrue(self.package.fields["temperature_c"].evidence_ids)
        self.assertEqual(
            self.package.fields["ai_solvent_suggestion"].source_type,
            SourceType.AI_SUGGESTION,
        )

    def test_approval_is_blocked_until_all_issues_are_resolved(self):
        self.workflow.submit_review(self.package.id, actor="owner_001")
        with self.assertRaisesRegex(WorkflowError, "阻断项"):
            self.workflow.approve(self.package.id, actor="expert_001")

    def test_approved_version_is_frozen_and_edit_creates_new_version(self):
        approved = self._approve_valid_package()
        self.assertTrue(approved.is_frozen)
        self.assertEqual(approved.status, DecisionStatus.APPROVED)

        revised = self.workflow.update_package(
            approved.id,
            {"duration_hours": 6},
            actor="expert_001",
        )
        self.assertNotEqual(revised.id, approved.id)
        self.assertEqual(revised.version, approved.version + 1)
        self.assertEqual(revised.parent_version_id, approved.id)
        self.assertEqual(revised.status, DecisionStatus.DRAFT)
        self.assertEqual(approved.fields["duration_hours"].value, 4)

    def test_multiple_revisions_receive_unique_monotonic_versions(self):
        approved = self._approve_valid_package()
        first_revision = self.workflow.update_package(
            approved.id, {"duration_hours": 5}, actor="expert_001"
        )
        second_revision = self.workflow.update_package(
            approved.id, {"duration_hours": 6}, actor="expert_001"
        )
        self.assertEqual(first_revision.version, 2)
        self.assertEqual(second_revision.version, 3)

    def test_manual_supplement_is_not_mislabeled_as_meeting_evidence(self):
        self.workflow.update_package(
            self.package.id, {"duration_hours": 4}, actor="expert_001"
        )
        duration = self.package.fields["duration_hours"]
        self.assertEqual(duration.source_type, SourceType.HUMAN_INPUT)
        self.assertTrue(duration.human_confirmed)

    def test_experiment_request_excludes_unaccepted_ai_suggestion(self):
        approved = self._approve_valid_package()
        request = self.workflow.compile_experiment_request(approved.id)
        self.assertNotIn("ai_solvent_suggestion", request["condition_matrix"][0])
        self.assertEqual(request["decision_package"]["version"], approved.version)
        self.assertTrue(request["evidence_refs"])
        unique_conditions = {
            (
                item["temperature"]["value"],
                item["duration"]["value"],
                item["solvent_ref"],
                item["catalyst_ref"],
            )
            for item in request["condition_matrix"]
        }
        self.assertEqual(len(unique_conditions), 8)

    def test_unapproved_package_cannot_be_submitted(self):
        with self.assertRaisesRegex(WorkflowError, "批准"):
            self.workflow.submit_experiment(self.package.id)

    def test_submit_and_callback_are_idempotent_and_create_one_knowledge_card(self):
        approved = self._approve_valid_package()
        first_run = self.workflow.submit_experiment(approved.id)
        repeated_run = self.workflow.submit_experiment(approved.id)
        self.assertEqual(first_run.id, repeated_run.id)

        self.workflow.advance_run(first_run.id)
        result = self.workflow.advance_run(first_run.id)
        repeated_result = self.workflow.handle_result_callback(
            first_run.id, result.callback_event_id
        )
        self.assertTrue(repeated_result.duplicate)
        self.assertEqual(len(self.workflow.knowledge_cards), 1)
        self.assertEqual(
            self.workflow.knowledge_cards[0].best_condition_id,
            "C05",
        )

    def test_result_callback_requires_running_state_and_terminal_state_is_closed(self):
        approved = self._approve_valid_package()
        run = self.workflow.submit_experiment(approved.id)
        with self.assertRaisesRegex(WorkflowError, "运行中"):
            self.workflow.handle_result_callback(run.id, "evt_too_early")

        self.workflow.advance_run(run.id)
        self.workflow.handle_result_callback(run.id, "evt_result")
        with self.assertRaisesRegex(WorkflowError, "终态"):
            self.workflow.handle_result_callback(run.id, "evt_after_terminal")

    def test_reject_requires_designated_approver(self):
        self.workflow.submit_review(self.package.id, actor="owner_001")
        with self.assertRaisesRegex(WorkflowError, "审批人"):
            self.workflow.reject(
                self.package.id, actor="viewer_001", reason="越权驳回"
            )

    def test_knowledge_search_returns_lineage_and_evidence(self):
        approved = self._approve_valid_package()
        run = self.workflow.submit_experiment(approved.id)
        self.workflow.advance_run(run.id)
        self.workflow.advance_run(run.id)

        results = self.workflow.search_knowledge("最佳 条件")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].run_id, run.id)
        self.assertEqual(results[0].decision_package_id, approved.id)
        self.assertTrue(results[0].evidence_refs)


if __name__ == "__main__":
    unittest.main()

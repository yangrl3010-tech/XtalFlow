from __future__ import annotations

import copy
import hashlib
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkflowError(ValueError):
    """A user-correctable workflow violation."""


class SourceType(str, Enum):
    MEETING = "meeting"
    HISTORICAL_CASE = "historical_case"
    AI_SUGGESTION = "ai_suggestion"
    HUMAN_INPUT = "human_input"


class DecisionStatus(str, Enum):
    DRAFT = "draft"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL_FAILED = "partial_failed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL_FAILED = "partial_failed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TranscriptSegment:
    id: str
    speaker: str
    start_time: int
    end_time: int
    text: str


@dataclass
class MeetingSource:
    id: str
    title: str
    project_id: str
    source_type: str
    participants: list[str]
    transcript_segments: list[TranscriptSegment]
    content_hash: str


@dataclass
class EvidenceSpan:
    id: str
    meeting_id: str
    segment_id: str
    speaker: str
    start_time: int
    end_time: int
    quote: str


@dataclass
class SourcedValue:
    value: Any
    source_type: SourceType
    confidence: float
    evidence_ids: list[str] = field(default_factory=list)
    human_confirmed: bool = False


@dataclass
class ValidationIssue:
    code: str
    message: str
    severity: str = "blocker"


@dataclass
class ApprovalRecord:
    action: str
    actor: str
    created_at: str
    reason: str | None = None


@dataclass
class DecisionPackage:
    id: str
    stable_id: str
    meeting_id: str
    version: int
    parent_version_id: str | None
    template_id: str
    status: DecisionStatus
    fields: dict[str, SourcedValue]
    risks: list[dict[str, Any]]
    temperature_conflict_resolved: bool = False
    validation_issues: list[ValidationIssue] = field(default_factory=list)
    approvals: list[ApprovalRecord] = field(default_factory=list)
    is_frozen: bool = False
    owner_id: str = "owner_001"
    approver_ids: list[str] = field(default_factory=lambda: ["expert_001"])
    created_at: str = field(default_factory=_now)

    @property
    def blocker_codes(self) -> list[str]:
        return [
            issue.code
            for issue in self.validation_issues
            if issue.severity == "blocker"
        ]


@dataclass
class ExperimentRun:
    id: str
    package_id: str
    idempotency_key: str
    status: RunStatus
    request: dict[str, Any]
    created_at: str = field(default_factory=_now)
    results: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class CallbackOutcome:
    callback_event_id: str
    duplicate: bool
    run_id: str


@dataclass
class KnowledgeCard:
    id: str
    title: str
    summary: str
    run_id: str
    decision_package_id: str
    best_condition_id: str
    failed_condition_ids: list[str]
    evidence_refs: list[str]
    tags: list[str]
    created_at: str = field(default_factory=_now)


class XtalFlowWorkflow:
    def __init__(self, meeting: MeetingSource, evidence: list[EvidenceSpan]):
        self.meeting = meeting
        self.evidence = {item.id: item for item in evidence}
        self.packages: dict[str, DecisionPackage] = {}
        self.runs: dict[str, ExperimentRun] = {}
        self.runs_by_idempotency_key: dict[str, str] = {}
        self.processed_callback_events: set[str] = set()
        self.knowledge_cards: list[KnowledgeCard] = []
        self.audit_events: list[dict[str, Any]] = []

    def _audit(self, action: str, actor: str, object_id: str, **details: Any) -> None:
        self.audit_events.append(
            {
                "id": _id("audit"),
                "action": action,
                "actor": actor,
                "object_id": object_id,
                "created_at": _now(),
                "details": details,
            }
        )

    def compile_demo_meeting(self) -> DecisionPackage:
        existing = next(
            (p for p in self.packages.values() if p.meeting_id == self.meeting.id),
            None,
        )
        if existing:
            return existing

        package = DecisionPackage(
            id=_id("dpv"),
            stable_id="dp_demo_001",
            meeting_id=self.meeting.id,
            version=1,
            parent_version_id=None,
            template_id="synthesis_condition_screening_v1",
            status=DecisionStatus.DRAFT,
            fields={
                "objective": SourcedValue(
                    "筛选提高目标产物相对响应的反应条件",
                    SourceType.MEETING,
                    0.98,
                    ["ev_objective"],
                ),
                "hypothesis": SourcedValue(
                    "催化剂与温度组合是本轮主要影响因素",
                    SourceType.MEETING,
                    0.91,
                    ["ev_conditions"],
                ),
                "sample_refs": SourcedValue(
                    ["SAMPLE-A", "SAMPLE-B"],
                    SourceType.MEETING,
                    0.99,
                    ["ev_conditions"],
                ),
                "temperature_c": SourcedValue(
                    [60, 80],
                    SourceType.MEETING,
                    0.86,
                    ["ev_temp_a", "ev_temp_b"],
                ),
                "duration_hours": SourcedValue(
                    None,
                    SourceType.MEETING,
                    0.0,
                    [],
                ),
                "catalyst_ref": SourcedValue(
                    "CAT-01",
                    SourceType.MEETING,
                    0.96,
                    ["ev_conditions"],
                ),
                "solvent_ref": SourcedValue(
                    "SOLVENT-01",
                    SourceType.MEETING,
                    0.96,
                    ["ev_conditions"],
                ),
                "success_threshold": SourcedValue(
                    80,
                    SourceType.MEETING,
                    0.95,
                    ["ev_objective"],
                ),
                "ai_solvent_suggestion": SourcedValue(
                    "SOLVENT-02",
                    SourceType.AI_SUGGESTION,
                    0.62,
                    [],
                ),
            },
            risks=[
                {
                    "id": "risk_001",
                    "level": "high",
                    "description": "高温条件必须采用模板定义的安全上限",
                    "mitigation": "温度不超过100 °C并由专家确认",
                    "confirmed": False,
                    "evidence_ids": ["ev_risk"],
                }
            ],
        )
        self._validate(package)
        self.packages[package.id] = package
        self._audit("compiled", "system", package.id, model_mode="offline_demo")
        return package

    def _validate(self, package: DecisionPackage) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        duration = package.fields["duration_hours"].value
        if duration is None:
            issues.append(
                ValidationIssue("missing_duration", "缺少反应时间及单位")
            )
        elif not isinstance(duration, (int, float)) or duration <= 0 or duration > 72:
            issues.append(
                ValidationIssue("duration_out_of_range", "反应时间必须在0–72小时内")
            )

        temperature = package.fields["temperature_c"].value
        if not package.temperature_conflict_resolved:
            issues.append(
                ValidationIssue(
                    "temperature_conflict",
                    "两位专家对温度范围意见冲突，必须人工裁决",
                )
            )
        elif not isinstance(temperature, (int, float)) or not 0 <= temperature <= 100:
            issues.append(
                ValidationIssue(
                    "temperature_out_of_range", "温度必须在模板允许的0–100 °C内"
                )
            )

        if any(
            risk["level"] == "high" and not risk["confirmed"]
            for risk in package.risks
        ):
            issues.append(
                ValidationIssue(
                    "unconfirmed_high_risk", "高风险项尚未由实验专家确认"
                )
            )

        for required in (
            "objective",
            "sample_refs",
            "catalyst_ref",
            "solvent_ref",
            "success_threshold",
        ):
            value = package.fields[required]
            if value.value in (None, "", []):
                issues.append(
                    ValidationIssue(
                        f"missing_{required}", f"缺少必填字段：{required}"
                    )
                )
            elif not value.evidence_ids:
                issues.append(
                    ValidationIssue(
                        f"missing_evidence_{required}",
                        f"关键字段缺少会议证据：{required}",
                    )
                )

        package.validation_issues = issues
        return issues

    def update_package(
        self, package_id: str, changes: dict[str, Any], actor: str
    ) -> DecisionPackage:
        package = self._package(package_id)
        if package.is_frozen:
            revised = copy.deepcopy(package)
            revised.id = _id("dpv")
            revised.parent_version_id = package.id
            revised.version = (
                max(
                    candidate.version
                    for candidate in self.packages.values()
                    if candidate.stable_id == package.stable_id
                )
                + 1
            )
            revised.status = DecisionStatus.DRAFT
            revised.is_frozen = False
            revised.approvals = []
            revised.created_at = _now()
            package = revised
            self.packages[package.id] = package
        elif package.status not in (DecisionStatus.DRAFT, DecisionStatus.NEEDS_REVIEW):
            raise WorkflowError("只有草稿、待审或已批准版本可以发起修改")

        if "duration_hours" in changes:
            package.fields["duration_hours"] = SourcedValue(
                changes["duration_hours"],
                SourceType.HUMAN_INPUT,
                1.0,
                [],
                human_confirmed=True,
            )
        if "temperature_c" in changes:
            package.fields["temperature_c"] = SourcedValue(
                changes["temperature_c"],
                SourceType.HUMAN_INPUT,
                1.0,
                package.fields["temperature_c"].evidence_ids,
                human_confirmed=True,
            )
        if changes.get("resolve_temperature_conflict"):
            package.temperature_conflict_resolved = True
        if changes.get("confirm_risk"):
            for risk in package.risks:
                if risk["level"] == "high":
                    risk["confirmed"] = True
                    risk["confirmed_by"] = actor
                    risk["confirmed_at"] = _now()
        if changes.get("accept_ai_solvent_suggestion"):
            suggestion = package.fields["ai_solvent_suggestion"]
            package.fields["solvent_ref"] = SourcedValue(
                suggestion.value,
                SourceType.HUMAN_INPUT,
                suggestion.confidence,
                suggestion.evidence_ids,
                human_confirmed=True,
            )

        self._validate(package)
        self._audit("updated", actor, package.id, changes=list(changes))
        return package

    def submit_review(self, package_id: str, actor: str) -> DecisionPackage:
        package = self._package(package_id)
        if package.status != DecisionStatus.DRAFT:
            raise WorkflowError("只有草稿可以提交审查")
        self._validate(package)
        package.status = DecisionStatus.NEEDS_REVIEW
        self._audit("submitted_review", actor, package.id)
        return package

    def approve(self, package_id: str, actor: str) -> DecisionPackage:
        package = self._package(package_id)
        if package.status != DecisionStatus.NEEDS_REVIEW:
            raise WorkflowError("只有待审版本可以批准")
        if actor not in package.approver_ids and actor != "demo_admin":
            raise WorkflowError("当前用户不是指定审批人")
        self._validate(package)
        if package.blocker_codes:
            raise WorkflowError(
                f"仍有{len(package.blocker_codes)}个阻断项，不能批准"
            )
        package.status = DecisionStatus.APPROVED
        package.is_frozen = True
        package.approvals.append(ApprovalRecord("approved", actor, _now()))
        self._audit("approved", actor, package.id)
        return package

    def reject(
        self, package_id: str, actor: str, reason: str = "需要重新讨论"
    ) -> DecisionPackage:
        package = self._package(package_id)
        if package.status != DecisionStatus.NEEDS_REVIEW:
            raise WorkflowError("只有待审版本可以驳回")
        if actor not in package.approver_ids and actor != "demo_admin":
            raise WorkflowError("当前用户不是指定审批人")
        package.status = DecisionStatus.REJECTED
        package.approvals.append(
            ApprovalRecord("rejected", actor, _now(), reason=reason)
        )
        self._audit("rejected", actor, package.id, reason=reason)
        return package

    def compile_experiment_request(self, package_id: str) -> dict[str, Any]:
        package = self._package(package_id)
        if package.status != DecisionStatus.APPROVED or not package.is_frozen:
            raise WorkflowError("只有已批准并冻结的版本才能编译实验请求")
        self._validate(package)
        if package.blocker_codes:
            raise WorkflowError("批准版本存在阻断项")

        temperature = float(package.fields["temperature_c"].value)
        duration = float(package.fields["duration_hours"].value)
        condition_matrix = []
        for index, offset in enumerate(
            (-15, -10, -5, 0, 5, 10, 15, 20), start=1
        ):
            condition_matrix.append(
                {
                    "condition_id": f"C{index:02d}",
                    "temperature": {
                        "value": max(0, min(100, temperature + offset)),
                        "unit": "°C",
                    },
                    "duration": {"value": duration, "unit": "h"},
                    "solvent_ref": package.fields["solvent_ref"].value,
                    "catalyst_ref": package.fields["catalyst_ref"].value,
                }
            )

        evidence_refs = sorted(
            {
                evidence_id
                for key, sourced in package.fields.items()
                if key != "ai_solvent_suggestion"
                and sourced.source_type != SourceType.AI_SUGGESTION
                for evidence_id in sourced.evidence_ids
            }
        )
        key_material = (
            f"{package.stable_id}:{package.version}:{package.template_id}:"
            f"{temperature}:{duration}:{package.fields['solvent_ref'].value}"
        )
        idempotency_key = hashlib.sha256(key_material.encode()).hexdigest()[:24]
        return {
            "schema_version": "1.0",
            "request_id": f"req_{package.stable_id}_v{package.version}",
            "idempotency_key": idempotency_key,
            "template_id": package.template_id,
            "project_id": self.meeting.project_id,
            "decision_package": {
                "id": package.id,
                "stable_id": package.stable_id,
                "version": package.version,
            },
            "objective": package.fields["objective"].value,
            "sample_refs": package.fields["sample_refs"].value,
            "condition_matrix": condition_matrix,
            "fixed_constraints": {
                "reaction_volume": {"value": 2, "unit": "mL"},
                "max_temperature": {"value": 100, "unit": "°C"},
            },
            "success_criteria": [
                {
                    "metric": "relative_product_response",
                    "operator": ">=",
                    "threshold": package.fields["success_threshold"].value,
                    "unit": "%",
                }
            ],
            "risk_confirmations": [
                {
                    "risk_id": risk["id"],
                    "confirmed_by": risk.get("confirmed_by"),
                    "confirmed_at": risk.get("confirmed_at"),
                }
                for risk in package.risks
                if risk["confirmed"]
            ],
            "approval": {
                "approved_by": [
                    record.actor
                    for record in package.approvals
                    if record.action == "approved"
                ],
                "approved_at": package.approvals[-1].created_at,
            },
            "evidence_refs": evidence_refs,
        }

    def submit_experiment(self, package_id: str) -> ExperimentRun:
        package = self._package(package_id)
        if package.status not in (
            DecisionStatus.APPROVED,
            DecisionStatus.QUEUED,
            DecisionStatus.RUNNING,
            DecisionStatus.PARTIAL_FAILED,
            DecisionStatus.SUCCEEDED,
        ):
            raise WorkflowError("实验方案尚未批准，不能提交")
        request = self.compile_experiment_request(package_id) if package.status == DecisionStatus.APPROVED else None
        if request is None:
            existing = next(
                (run for run in self.runs.values() if run.package_id == package_id),
                None,
            )
            if existing:
                return existing
            raise WorkflowError("批准版本缺少实验请求")

        key = request["idempotency_key"]
        if key in self.runs_by_idempotency_key:
            return self.runs[self.runs_by_idempotency_key[key]]

        run = ExperimentRun(
            id=_id("run"),
            package_id=package.id,
            idempotency_key=key,
            status=RunStatus.QUEUED,
            request=request,
        )
        self.runs[run.id] = run
        self.runs_by_idempotency_key[key] = run.id
        package.status = DecisionStatus.QUEUED
        self._audit("experiment_submitted", "system", package.id, run_id=run.id)
        return run

    def advance_run(self, run_id: str) -> ExperimentRun | CallbackOutcome:
        run = self._run(run_id)
        package = self._package(run.package_id)
        if run.status == RunStatus.QUEUED:
            run.status = RunStatus.RUNNING
            package.status = DecisionStatus.RUNNING
            self._audit("experiment_running", "mock_xtalpi", run.id)
            return run
        if run.status == RunStatus.RUNNING:
            event_id = f"evt_{run.id}_result"
            return self.handle_result_callback(run.id, event_id)
        raise WorkflowError("实验已处于终态，不能继续推进")

    def handle_result_callback(
        self, run_id: str, callback_event_id: str
    ) -> CallbackOutcome:
        run = self._run(run_id)
        if callback_event_id in self.processed_callback_events:
            return CallbackOutcome(callback_event_id, True, run.id)
        if run.status == RunStatus.QUEUED:
            raise WorkflowError("只有运行中的实验才能接收结果")
        if run.status != RunStatus.RUNNING:
            raise WorkflowError("实验已处于终态，不能接收新的结果回调")

        responses = [61, 68, 72, 79, 91, 74, 66]
        run.results = [
            {
                "condition_id": f"C{index:02d}",
                "status": "succeeded",
                "relative_product_response": response,
                "unit": "%",
            }
            for index, response in enumerate(responses, start=1)
        ]
        run.results.append(
            {
                "condition_id": "C08",
                "status": "failed",
                "error_code": "ANALYTICAL_SIGNAL_LOW",
                "reason": "分析信号不足",
            }
        )
        run.status = RunStatus.PARTIAL_FAILED
        package = self._package(run.package_id)
        package.status = DecisionStatus.PARTIAL_FAILED
        self._create_knowledge_card(run, package)
        self.processed_callback_events.add(callback_event_id)
        self._audit("result_received", "mock_xtalpi", run.id, event_id=callback_event_id)
        return CallbackOutcome(callback_event_id, False, run.id)

    def _create_knowledge_card(
        self, run: ExperimentRun, package: DecisionPackage
    ) -> KnowledgeCard:
        existing = next(
            (card for card in self.knowledge_cards if card.run_id == run.id), None
        )
        if existing:
            return existing
        successful = [
            item for item in run.results if item["status"] == "succeeded"
        ]
        best = max(successful, key=lambda item: item["relative_product_response"])
        evidence_refs = run.request["evidence_refs"]
        card = KnowledgeCard(
            id=_id("kc"),
            title="合成条件筛选：C05为本轮最佳条件",
            summary=(
                f"{best['condition_id']}的相对产物响应为"
                f"{best['relative_product_response']}%；C08因分析信号不足失败。"
            ),
            run_id=run.id,
            decision_package_id=package.id,
            best_condition_id=best["condition_id"],
            failed_condition_ids=[
                item["condition_id"]
                for item in run.results
                if item["status"] == "failed"
            ],
            evidence_refs=evidence_refs,
            tags=["合成条件筛选", "最佳条件", "部分失败"],
        )
        self.knowledge_cards.append(card)
        self._audit("knowledge_card_created", "system", card.id, run_id=run.id)
        return card

    def search_knowledge(self, query: str) -> list[KnowledgeCard]:
        terms = [term.lower() for term in query.split() if term.strip()]
        if not terms:
            return list(self.knowledge_cards)
        results = []
        for card in self.knowledge_cards:
            haystack = " ".join(
                [card.title, card.summary, *card.tags, card.best_condition_id]
            ).lower()
            if any(term in haystack for term in terms):
                results.append(card)
        return results

    def _package(self, package_id: str) -> DecisionPackage:
        try:
            return self.packages[package_id]
        except KeyError as exc:
            raise WorkflowError("决策包不存在") from exc

    def _run(self, run_id: str) -> ExperimentRun:
        try:
            return self.runs[run_id]
        except KeyError as exc:
            raise WorkflowError("实验批次不存在") from exc

    def snapshot(self) -> dict[str, Any]:
        package_snapshots = []
        for package in self.packages.values():
            serialized = asdict(package)
            serialized["blocker_codes"] = package.blocker_codes
            package_snapshots.append(serialized)
        return {
            "meeting": asdict(self.meeting),
            "evidence": [asdict(item) for item in self.evidence.values()],
            "packages": package_snapshots,
            "runs": [asdict(item) for item in self.runs.values()],
            "knowledge_cards": [asdict(item) for item in self.knowledge_cards],
            "audit_events": self.audit_events,
        }


def build_demo_workflow() -> XtalFlowWorkflow:
    segments = [
        TranscriptSegment(
            "seg_001",
            "项目负责人",
            40,
            82,
            "本轮目标是筛选提高目标产物相对响应的反应条件，达到80%视为成功。",
        ),
        TranscriptSegment(
            "seg_002",
            "化学专家A",
            130,
            185,
            "使用SAMPLE-A和SAMPLE-B，先看CAT-01与SOLVENT-01的组合。",
        ),
        TranscriptSegment(
            "seg_003",
            "实验工程师",
            275,
            330,
            "采用2 mL合成条件筛选模板，温度上限是100摄氏度。",
        ),
        TranscriptSegment(
            "seg_004",
            "化学专家A",
            380,
            410,
            "我建议先以60摄氏度为中心展开条件。",
        ),
        TranscriptSegment(
            "seg_005",
            "化学专家B",
            425,
            455,
            "我认为主条件至少应该到80摄氏度，需要负责人裁决。",
        ),
        TranscriptSegment(
            "seg_006",
            "安全负责人",
            555,
            610,
            "高温条件必须受模板安全上限约束，并由实验专家确认。",
        ),
    ]
    content = "\n".join(segment.text for segment in segments)
    meeting = MeetingSource(
        id="meeting_demo_001",
        title="候选化合物合成条件筛选讨论会",
        project_id="project_demo",
        source_type="preset",
        participants=["项目负责人", "化学专家A", "化学专家B", "实验工程师", "安全负责人"],
        transcript_segments=segments,
        content_hash=hashlib.sha256(content.encode()).hexdigest(),
    )
    evidence = [
        EvidenceSpan(
            "ev_objective",
            meeting.id,
            "seg_001",
            "项目负责人",
            40,
            82,
            segments[0].text,
        ),
        EvidenceSpan(
            "ev_conditions",
            meeting.id,
            "seg_002",
            "化学专家A",
            130,
            185,
            segments[1].text,
        ),
        EvidenceSpan(
            "ev_template",
            meeting.id,
            "seg_003",
            "实验工程师",
            275,
            330,
            segments[2].text,
        ),
        EvidenceSpan(
            "ev_temp_a",
            meeting.id,
            "seg_004",
            "化学专家A",
            380,
            410,
            segments[3].text,
        ),
        EvidenceSpan(
            "ev_temp_b",
            meeting.id,
            "seg_005",
            "化学专家B",
            425,
            455,
            segments[4].text,
        ),
        EvidenceSpan(
            "ev_risk",
            meeting.id,
            "seg_006",
            "安全负责人",
            555,
            610,
            segments[5].text,
        ),
    ]
    return XtalFlowWorkflow(meeting, evidence)

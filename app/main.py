from __future__ import annotations

from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.domain import WorkflowError, XtalFlowWorkflow, build_demo_workflow


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="XtalFlow",
    description="会议驱动的研发决策与知识治理中枢",
    version="0.1.0",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

workflow: XtalFlowWorkflow = build_demo_workflow()

DEMO_USERS = {
    "demo_admin",
    "viewer_001",
    "owner_001",
    "expert_001",
    "lab_001",
}


def _allowed_roles(method: str, path: str) -> set[str]:
    if method == "GET" and path in {
        "/api/demo",
        "/api/knowledge/search",
    }:
        return DEMO_USERS
    if path == "/api/demo/reset":
        return {"demo_admin"}
    if path == "/api/audit":
        return {"demo_admin"}
    if path.startswith("/api/meetings/") and path.endswith("/compile"):
        return {"owner_001", "demo_admin"}
    if path.startswith("/api/decision-packages/"):
        if method == "PATCH" or path.endswith(("/validate", "/approve", "/reject")):
            return {"expert_001", "demo_admin"}
        if path.endswith("/submit-review"):
            return {"owner_001", "demo_admin"}
        if path.endswith("/experiment-request"):
            return {"expert_001", "lab_001", "demo_admin"}
        if path.endswith("/experiments"):
            return {"lab_001", "demo_admin"}
    if path.startswith("/api/experiments/"):
        if method == "GET":
            return DEMO_USERS
        return {"lab_001", "demo_admin"}
    return {"demo_admin"}


@app.middleware("http")
async def demo_identity_guard(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path != "/api/health":
        demo_user = request.headers.get("X-Demo-User")
        if demo_user not in DEMO_USERS:
            return JSONResponse(
                status_code=401,
                content={"detail": "缺少有效的演示身份"},
            )
        if demo_user not in _allowed_roles(request.method, request.url.path):
            return JSONResponse(
                status_code=403,
                content={"detail": "当前演示角色无权执行此操作"},
            )
        request.state.demo_user = demo_user
    return await call_next(request)


class PackageChanges(BaseModel):
    duration_hours: float | None = None
    temperature_c: float | None = None
    resolve_temperature_conflict: bool = False
    confirm_risk: bool = False
    accept_ai_solvent_suggestion: bool = False


class RejectBody(BaseModel):
    reason: str = "需要重新讨论"


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        result = {key: _jsonable(item) for key, item in asdict(value).items()}
        if hasattr(value, "blocker_codes"):
            result["blocker_codes"] = value.blocker_codes
        return result
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    return value


@app.exception_handler(WorkflowError)
async def workflow_error_handler(
    _request: Request, exc: WorkflowError
) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.get("/", response_class=HTMLResponse)
async def home() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "xtalflow"}


@app.post("/api/demo/reset")
async def reset_demo() -> dict[str, Any]:
    global workflow
    workflow = build_demo_workflow()
    return _jsonable(workflow.snapshot())


@app.get("/api/demo")
async def demo_snapshot() -> dict[str, Any]:
    return _jsonable(workflow.snapshot())


@app.post("/api/meetings/{meeting_id}/compile")
async def compile_meeting(meeting_id: str) -> dict[str, Any]:
    if meeting_id != workflow.meeting.id:
        raise WorkflowError("会议不存在")
    return _jsonable(workflow.compile_demo_meeting())


@app.patch("/api/decision-packages/{package_id}")
async def update_package(
    package_id: str, changes: PackageChanges, request: Request
) -> dict[str, Any]:
    payload = changes.model_dump(exclude_none=True)
    return _jsonable(
        workflow.update_package(package_id, payload, actor=request.state.demo_user)
    )


@app.post("/api/decision-packages/{package_id}/validate")
async def validate_package(package_id: str) -> dict[str, Any]:
    package = workflow._package(package_id)
    workflow._validate(package)
    return _jsonable(package)


@app.post("/api/decision-packages/{package_id}/submit-review")
async def submit_review(package_id: str, request: Request) -> dict[str, Any]:
    return _jsonable(
        workflow.submit_review(package_id, actor=request.state.demo_user)
    )


@app.post("/api/decision-packages/{package_id}/approve")
async def approve_package(package_id: str, request: Request) -> dict[str, Any]:
    return _jsonable(
        workflow.approve(package_id, actor=request.state.demo_user)
    )


@app.post("/api/decision-packages/{package_id}/reject")
async def reject_package(
    package_id: str, body: RejectBody, request: Request
) -> dict[str, Any]:
    return _jsonable(
        workflow.reject(
            package_id,
            actor=request.state.demo_user,
            reason=body.reason,
        )
    )


@app.get("/api/decision-packages/{package_id}/experiment-request")
async def get_experiment_request(package_id: str) -> dict[str, Any]:
    return workflow.compile_experiment_request(package_id)


@app.post("/api/decision-packages/{package_id}/experiments")
async def submit_experiment(package_id: str) -> dict[str, Any]:
    return _jsonable(workflow.submit_experiment(package_id))


@app.post("/api/experiments/{run_id}/advance")
async def advance_experiment(run_id: str) -> dict[str, Any]:
    return _jsonable(workflow.advance_run(run_id))


@app.get("/api/experiments/{run_id}")
async def get_experiment(run_id: str) -> dict[str, Any]:
    return _jsonable(workflow._run(run_id))


@app.get("/api/knowledge/search")
async def search_knowledge(q: str = Query(default="")) -> list[dict[str, Any]]:
    return _jsonable(workflow.search_knowledge(q))


@app.get("/api/audit")
async def get_audit_events() -> list[dict[str, Any]]:
    return _jsonable(workflow.audit_events)

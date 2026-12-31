"""WorkflowFlow API routes."""

from __future__ import annotations

from fastapi import APIRouter

from invoicetruth.workflowflow.api.routes import (
    approvals,
    dashboard,
    definitions,
    delegations,
    designer,
    executions,
    tasks,
    triggers,
)

workflowflow_router = APIRouter(prefix="/api/v1/workflowflow", tags=["workflowflow"])

workflowflow_router.include_router(definitions.router, prefix="/definitions", tags=["definitions"])
workflowflow_router.include_router(designer.router, prefix="/designer", tags=["designer"])
workflowflow_router.include_router(triggers.router, prefix="/triggers", tags=["triggers"])
workflowflow_router.include_router(executions.router, prefix="/executions", tags=["executions"])
workflowflow_router.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
workflowflow_router.include_router(approvals.router, prefix="/approvals", tags=["approvals"])
workflowflow_router.include_router(delegations.router, prefix="/delegations", tags=["delegations"])
workflowflow_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])

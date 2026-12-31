"""Add WorkflowFlow tables for business workflow automation.

P13-003 — Workflow Database Schema & Migration

Implements the complete workflow automation domain:
- Workflow definitions & versioning
- Visual workflow designer (nodes, transitions, conditions)
- Event-driven triggers
- Workflow execution & step tracking
- Task management & assignments
- Approval engine with multi-strategy support
- Delegation & escalation management
- SLA deadlines & reminders
- Event processing & audit trail
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0023_workflowflow"
down_revision = "0022_paymatch_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # STEP 1: Core tables with no dependencies (except each other)
    # =========================================================================
    
    # workflow_definitions
    op.create_table(
        "workflow_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(64), nullable=True),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("current_version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_template", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("template_source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_definitions_org", ondelete="CASCADE"),
        sa.CheckConstraint("status IN ('draft','published','active','paused','archived')", name="ck_workflow_definitions_status"),
    )
    op.create_index("ix_workflow_definitions_org_id", "workflow_definitions", ["organization_id"])
    op.create_index("ix_workflow_definitions_status", "workflow_definitions", ["status"])
    op.create_index("ix_workflow_definitions_category", "workflow_definitions", ["category"])
    op.create_index("ix_workflow_definitions_is_template", "workflow_definitions", ["is_template"])
    op.create_index("uq_workflow_definitions_org_code", "workflow_definitions", ["organization_id", "code"], unique=True, postgresql_where=sa.text("is_deleted = FALSE"))

    # workflow_versions
    op.create_table(
        "workflow_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("definition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("definition_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="published"),
        sa.Column("published_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("config_overrides", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("status IN ('published','active','paused','archived','superseded')", name="ck_workflow_versions_status"),
        sa.CheckConstraint("version_number >= 1", name="ck_workflow_versions_number_positive"),
    )
    op.create_index("ix_workflow_versions_definition_id", "workflow_versions", ["definition_id"])
    op.create_index("ix_workflow_versions_status", "workflow_versions", ["status"])
    op.create_index("ix_workflow_versions_published_at", "workflow_versions", ["published_at"])
    op.create_unique_constraint("uq_workflow_versions_definition_version", "workflow_versions", ["definition_id", "version_number"])

    # Add circular FKs between definitions and versions
    op.create_foreign_key("fk_workflow_definitions_current_version", "workflow_definitions", "workflow_versions", ["current_version_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_workflow_definitions_template_source", "workflow_definitions", "workflow_definitions", ["template_source_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_workflow_definitions_creator", "workflow_definitions", "users", ["created_by_user_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_workflow_definitions_updater", "workflow_definitions", "users", ["updated_by_user_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_workflow_versions_definition", "workflow_versions", "workflow_definitions", ["definition_id"], ["id"], ondelete="CASCADE")
    op.create_foreign_key("fk_workflow_versions_publisher", "workflow_versions", "users", ["published_by_user_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_workflow_versions_activator", "workflow_versions", "users", ["activated_by_user_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_workflow_versions_archiver", "workflow_versions", "users", ["archived_by_user_id"], ["id"], ondelete="SET NULL")

    # =========================================================================
    # STEP 2: Designer tables (depend on workflow_versions)
    # =========================================================================

    op.create_table(
        "workflow_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_key", sa.String(64), nullable=False),
        sa.Column("node_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("position_x", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("position_y", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ui_color", sa.String(7), nullable=True),
        sa.Column("ui_icon", sa.String(64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["version_id"], ["workflow_versions.id"], name="fk_workflow_nodes_version", ondelete="CASCADE"),
        sa.CheckConstraint("node_type IN ('start','end','task','approval','condition','branch','assignment','notification','delay','escalation','human_review')", name="ck_workflow_nodes_type"),
    )
    op.create_index("ix_workflow_nodes_version_id", "workflow_nodes", ["version_id"])
    op.create_index("ix_workflow_nodes_type", "workflow_nodes", ["node_type"])
    op.create_unique_constraint("uq_workflow_nodes_version_key", "workflow_nodes", ["version_id", "node_key"])

    op.create_table(
        "workflow_conditions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("condition_key", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("expression", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["version_id"], ["workflow_versions.id"], name="fk_workflow_conditions_version", ondelete="CASCADE"),
    )
    op.create_index("ix_workflow_conditions_version_id", "workflow_conditions", ["version_id"])
    op.create_unique_constraint("uq_workflow_conditions_version_key", "workflow_conditions", ["version_id", "condition_key"])

    op.create_table(
        "workflow_transitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_node_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("condition_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("label", sa.String(128), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["version_id"], ["workflow_versions.id"], name="fk_workflow_transitions_version", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["from_node_id"], ["workflow_nodes.id"], name="fk_workflow_transitions_from_node", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["to_node_id"], ["workflow_nodes.id"], name="fk_workflow_transitions_to_node", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["condition_id"], ["workflow_conditions.id"], name="fk_workflow_transitions_condition", ondelete="SET NULL"),
        sa.CheckConstraint("from_node_id != to_node_id", name="ck_workflow_transitions_no_self"),
    )
    op.create_index("ix_workflow_transitions_version_id", "workflow_transitions", ["version_id"])
    op.create_index("ix_workflow_transitions_from_node", "workflow_transitions", ["from_node_id"])
    op.create_index("ix_workflow_transitions_to_node", "workflow_transitions", ["to_node_id"])

    op.create_table(
        "workflow_triggers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("definition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_source", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(128), nullable=False),
        sa.Column("filter_config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("initial_context_template", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("idempotency_key_template", sa.String(256), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["definition_id"], ["workflow_definitions.id"], name="fk_workflow_triggers_definition", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_workflow_triggers_creator", ondelete="RESTRICT"),
    )
    op.create_index("ix_workflow_triggers_definition_id", "workflow_triggers", ["definition_id"])
    op.create_index("ix_workflow_triggers_source_type", "workflow_triggers", ["event_source", "event_type"])
    op.create_index("ix_workflow_triggers_active", "workflow_triggers", ["is_active"])
    op.create_unique_constraint("uq_workflow_triggers_definition_source_type", "workflow_triggers", ["definition_id", "event_source", "event_type"])

    # =========================================================================
    # STEP 3: Execution tables (depend on workflow_versions)
    # =========================================================================

    op.create_table(
        "workflow_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("current_node_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("context", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("idempotency_key", sa.String(256), nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.Column("trigger_event_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("trigger_source", sa.String(64), nullable=True),
        sa.Column("started_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_class", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("failed_step_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("parent_execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_executions_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["workflow_versions.id"], name="fk_workflow_executions_version", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["started_by_user_id"], ["users.id"], name="fk_workflow_executions_starter", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["parent_execution_id"], ["workflow_executions.id"], name="fk_workflow_executions_parent", ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('pending','running','paused','awaiting_approval','awaiting_task','escalated','completed','cancelled','failed')", name="ck_workflow_executions_status"),
        sa.CheckConstraint("retry_count >= 0 AND retry_count <= max_retries", name="ck_workflow_executions_retry_count"),
    )
    op.create_index("ix_workflow_executions_org_id", "workflow_executions", ["organization_id"])
    op.create_index("ix_workflow_executions_version_id", "workflow_executions", ["version_id"])
    op.create_index("ix_workflow_executions_status", "workflow_executions", ["status"])
    op.create_index("ix_workflow_executions_correlation_id", "workflow_executions", ["correlation_id"])
    op.create_index("ix_workflow_executions_started_at", "workflow_executions", ["started_at"])
    op.create_index("ix_workflow_executions_org_status_started", "workflow_executions", ["organization_id", "status", "started_at"])
    op.create_index("uq_workflow_executions_org_idempotency", "workflow_executions", ["organization_id", "idempotency_key"], unique=True, postgresql_where=sa.text("idempotency_key IS NOT NULL AND is_deleted = FALSE"))

    op.create_table(
        "workflow_execution_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_key", sa.String(64), nullable=False),
        sa.Column("node_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("input_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("output_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_class", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("entered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_workflow_execution_steps_execution", ondelete="CASCADE"),
        sa.CheckConstraint("status IN ('pending','running','completed','failed','skipped','cancelled')", name="ck_workflow_execution_steps_status"),
        sa.CheckConstraint("attempt_number >= 1", name="ck_workflow_execution_steps_attempt_positive"),
    )
    op.create_index("ix_workflow_execution_steps_execution_id", "workflow_execution_steps", ["execution_id"])
    op.create_index("ix_workflow_execution_steps_node_key", "workflow_execution_steps", ["node_key"])
    op.create_index("ix_workflow_execution_steps_status", "workflow_execution_steps", ["status"])

    # =========================================================================
    # STEP 4: Task tables (depend on workflow_executions)
    # =========================================================================

    op.create_table(
        "workflow_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("node_key", sa.String(64), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("task_type", sa.String(32), nullable=False, server_default="general"),
        sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("assignee_type", sa.String(32), nullable=False, server_default="unassigned"),
        sa.Column("assignee_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assignee_role", sa.String(64), nullable=True),
        sa.Column("assignee_team", sa.String(128), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("business_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_response_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_resolution_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("related_entity_type", sa.String(64), nullable=True),
        sa.Column("related_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("completed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completion_outcome", sa.String(64), nullable=True),
        sa.Column("completion_notes", sa.Text(), nullable=True),
        sa.Column("depends_on_task_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("parent_task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_tasks_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_workflow_tasks_execution", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["step_id"], ["workflow_execution_steps.id"], name="fk_workflow_tasks_step", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assignee_user_id"], ["users.id"], name="fk_workflow_tasks_assignee", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["completed_by_user_id"], ["users.id"], name="fk_workflow_tasks_completer", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["parent_task_id"], ["workflow_tasks.id"], name="fk_workflow_tasks_parent", ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('open','assigned','in_progress','waiting','blocked','completed','cancelled','overdue')", name="ck_workflow_tasks_status"),
        sa.CheckConstraint("priority IN ('low','normal','high','urgent')", name="ck_workflow_tasks_priority"),
        sa.CheckConstraint("assignee_type IN ('unassigned','user','role','team','queue')", name="ck_workflow_tasks_assignee_type"),
    )
    op.create_index("ix_workflow_tasks_org_id", "workflow_tasks", ["organization_id"])
    op.create_index("ix_workflow_tasks_execution_id", "workflow_tasks", ["execution_id"])
    op.create_index("ix_workflow_tasks_assignee_user_id", "workflow_tasks", ["assignee_user_id"])
    op.create_index("ix_workflow_tasks_status", "workflow_tasks", ["status"])
    op.create_index("ix_workflow_tasks_priority", "workflow_tasks", ["priority"])
    op.create_index("ix_workflow_tasks_due_at", "workflow_tasks", ["due_at"])
    op.create_index("ix_workflow_tasks_related_entity", "workflow_tasks", ["related_entity_type", "related_entity_id"])
    op.create_index("ix_workflow_tasks_parent_id", "workflow_tasks", ["parent_task_id"])

    # =========================================================================
    # STEP 4: Approval requests (depend on workflow_executions, workflow_tasks)
    # =========================================================================

    op.create_table(
        "approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("node_key", sa.String(64), nullable=False),
        sa.Column("stage", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("strategy", sa.String(32), nullable=False, server_default="all_required"),
        sa.Column("required_approver_user_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("required_approver_roles", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("quorum_count", sa.Integer(), nullable=True),
        sa.Column("eligible_approver_user_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("related_entity_type", sa.String(64), nullable=True),
        sa.Column("related_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("request_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("final_decision", sa.String(32), nullable=True),
        sa.Column("escalated", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_approval_requests_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_approval_requests_execution", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_approval_requests_task", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["decided_by_user_id"], ["users.id"], name="fk_approval_requests_decider", ondelete="SET NULL"),
        sa.CheckConstraint("strategy IN ('first_valid','all_required','majority','quorum','designated')", name="ck_approval_requests_strategy"),
        sa.CheckConstraint("status IN ('pending','in_progress','approved','rejected','changes_requested','cancelled','expired')", name="ck_approval_requests_status"),
        sa.CheckConstraint("stage >= 1", name="ck_approval_requests_stage_positive"),
        sa.CheckConstraint("quorum_count IS NULL OR quorum_count >= 1", name="ck_approval_requests_quorum_positive"),
    )
    op.create_index("ix_approval_requests_org_id", "approval_requests", ["organization_id"])
    op.create_index("ix_approval_requests_execution_id", "approval_requests", ["execution_id"])
    op.create_index("ix_approval_requests_task_id", "approval_requests", ["task_id"])
    op.create_index("ix_approval_requests_status", "approval_requests", ["status"])
    op.create_index("ix_approval_requests_due_at", "approval_requests", ["due_at"])

    # =========================================================================
    # STEP 5: Delegation tables (needed before approval_decisions)
    # =========================================================================

    op.create_table(
        "workflow_delegations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("delegator_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("delegate_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scope", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_delegations_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["delegator_user_id"], ["users.id"], name="fk_workflow_delegations_delegator", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["delegate_user_id"], ["users.id"], name="fk_workflow_delegations_delegate", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["revoked_by_user_id"], ["users.id"], name="fk_workflow_delegations_revoker", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], name="fk_workflow_delegations_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("status IN ('active','expired','revoked')", name="ck_workflow_delegations_status"),
        sa.CheckConstraint("delegator_user_id != delegate_user_id", name="ck_workflow_delegations_no_self"),
        sa.CheckConstraint("starts_at < ends_at", name="ck_workflow_delegations_time_bounds"),
    )
    op.create_index("ix_workflow_delegations_org_id", "workflow_delegations", ["organization_id"])
    op.create_index("ix_workflow_delegations_delegator_id", "workflow_delegations", ["delegator_user_id"])
    op.create_index("ix_workflow_delegations_delegate_id", "workflow_delegations", ["delegate_user_id"])
    op.create_index("ix_workflow_delegations_status", "workflow_delegations", ["status"])
    op.create_index("ix_workflow_delegations_time_range", "workflow_delegations", ["starts_at", "ends_at"])

    # =========================================================================
    # STEP 6: Approval decisions (depend on approval_requests, workflow_delegations)
    # =========================================================================

    op.create_table(
        "approval_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("delegation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("acted_on_behalf_of_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("decision_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["request_id"], ["approval_requests.id"], name="fk_approval_decisions_request", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_approval_decisions_user", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["delegation_id"], ["workflow_delegations.id"], name="fk_approval_decisions_delegation", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["acted_on_behalf_of_user_id"], ["users.id"], name="fk_approval_decisions_on_behalf", ondelete="SET NULL"),
        sa.CheckConstraint("decision IN ('approve','reject','request_changes')", name="ck_approval_decisions_decision"),
    )
    op.create_index("ix_approval_decisions_request_id", "approval_decisions", ["request_id"])
    op.create_index("ix_approval_decisions_user_id", "approval_decisions", ["user_id"])
    op.create_index("ix_approval_decisions_decision", "approval_decisions", ["decision"])
    op.create_unique_constraint("uq_approval_decisions_request_user", "approval_decisions", ["request_id", "user_id"])

    # =========================================================================
    # STEP 6: Escalation, Deadline, Reminder tables (depend on tasks, approvals, delegations)
    # =========================================================================

    op.create_table(
        "workflow_escalations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approval_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("trigger_type", sa.String(64), nullable=False),
        sa.Column("escalated_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("escalated_to_role", sa.String(64), nullable=True),
        sa.Column("action_taken", sa.String(64), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_escalations_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_workflow_escalations_execution", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_workflow_escalations_task", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["approval_request_id"], ["approval_requests.id"], name="fk_workflow_escalations_approval", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["escalated_to_user_id"], ["users.id"], name="fk_workflow_escalations_escalated_to", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], name="fk_workflow_escalations_resolver", ondelete="SET NULL"),
        sa.CheckConstraint("trigger_type IN ('deadline_breach','high_priority','high_value','critical_discrepancy','inactivity','execution_failure')", name="ck_workflow_escalations_trigger"),
        sa.CheckConstraint("action_taken IN ('notified_supervisor','reassigned','priority_increased','additional_review','management_escalation')", name="ck_workflow_escalations_action"),
    )
    op.create_index("ix_workflow_escalations_org_id", "workflow_escalations", ["organization_id"])
    op.create_index("ix_workflow_escalations_execution_id", "workflow_escalations", ["execution_id"])
    op.create_index("ix_workflow_escalations_task_id", "workflow_escalations", ["task_id"])
    op.create_index("ix_workflow_escalations_approval_id", "workflow_escalations", ["approval_request_id"])
    op.create_index("ix_workflow_escalations_trigger", "workflow_escalations", ["trigger_type"])
    op.create_index("ix_workflow_escalations_resolved", "workflow_escalations", ["resolved"])
    op.create_index("ix_workflow_escalations_created_at", "workflow_escalations", ["created_at"])

    op.create_table(
        "workflow_deadlines",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approval_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deadline_type", sa.String(64), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("business_deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
        sa.Column("business_hours_config_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_breached", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("breached_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_reason", sa.Text(), nullable=True),
        sa.Column("total_paused_duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_deadlines_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_workflow_deadlines_execution", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_workflow_deadlines_task", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["approval_request_id"], ["approval_requests.id"], name="fk_workflow_deadlines_approval", ondelete="CASCADE"),
        sa.CheckConstraint("deadline_type IN ('task_due','approval_due','sla_response','sla_resolution','workflow_timeout')", name="ck_workflow_deadlines_type"),
    )
    op.create_index("ix_workflow_deadlines_org_id", "workflow_deadlines", ["organization_id"])
    op.create_index("ix_workflow_deadlines_execution_id", "workflow_deadlines", ["execution_id"])
    op.create_index("ix_workflow_deadlines_task_id", "workflow_deadlines", ["task_id"])
    op.create_index("ix_workflow_deadlines_approval_id", "workflow_deadlines", ["approval_request_id"])
    op.create_index("ix_workflow_deadlines_deadline_at", "workflow_deadlines", ["deadline_at"])
    op.create_index("ix_workflow_deadlines_breached", "workflow_deadlines", ["is_breached"])

    op.create_table(
        "workflow_reminders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approval_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reminder_type", sa.String(64), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(256), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="scheduled"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suppressed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suppression_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_reminders_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_workflow_reminders_execution", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_workflow_reminders_task", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["approval_request_id"], ["approval_requests.id"], name="fk_workflow_reminders_approval", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_workflow_reminders_user", ondelete="RESTRICT"),
        sa.CheckConstraint("reminder_type IN ('upcoming_deadline','overdue','approval_pending','escalation_warning')", name="ck_workflow_reminders_type"),
        sa.CheckConstraint("status IN ('scheduled','sent','suppressed','cancelled')", name="ck_workflow_reminders_status"),
    )
    op.create_index("ix_workflow_reminders_org_id", "workflow_reminders", ["organization_id"])
    op.create_index("ix_workflow_reminders_scheduled_at", "workflow_reminders", ["scheduled_at"])
    op.create_index("ix_workflow_reminders_status", "workflow_reminders", ["status"])
    op.create_index("ix_workflow_reminders_user_id", "workflow_reminders", ["user_id"])
    op.create_unique_constraint("uq_workflow_reminders_idempotency", "workflow_reminders", ["idempotency_key"])

    # =========================================================================
    # STEP 7: Task assignment & collaboration tables
    # =========================================================================

    op.create_table(
        "workflow_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assignment_type", sa.String(32), nullable=False),
        sa.Column("assigned_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_role", sa.String(64), nullable=True),
        sa.Column("assigned_team", sa.String(128), nullable=True),
        sa.Column("assigned_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("delegation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("unassigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default="true"),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_workflow_assignments_task", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], name="fk_workflow_assignments_user", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"], name="fk_workflow_assignments_assigner", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["delegation_id"], ["workflow_delegations.id"], name="fk_workflow_assignments_delegation", ondelete="SET NULL"),
        sa.CheckConstraint("assignment_type IN ('direct','role','team','queue','delegation','escalation')", name="ck_workflow_assignments_type"),
    )
    op.create_index("ix_workflow_assignments_task_id", "workflow_assignments", ["task_id"])
    op.create_index("ix_workflow_assignments_user_id", "workflow_assignments", ["assigned_user_id"])
    op.create_index("ix_workflow_assignments_current", "workflow_assignments", ["is_current"])

    op.create_table(
        "workflow_task_comments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("mentioned_user_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("comment_type", sa.String(32), nullable=False, server_default="comment"),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_workflow_task_comments_task", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], name="fk_workflow_task_comments_author", ondelete="RESTRICT"),
        sa.CheckConstraint("comment_type IN ('comment','note','clarification_request','system')", name="ck_workflow_task_comments_type"),
    )
    op.create_index("ix_workflow_task_comments_task_id", "workflow_task_comments", ["task_id"])
    op.create_index("ix_workflow_task_comments_author_id", "workflow_task_comments", ["author_user_id"])

    op.create_table(
        "workflow_task_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("evidence_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("file_name", sa.String(512), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("mime_type", sa.String(128), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("storage_key", sa.String(1024), nullable=True),
        sa.Column("storage_bucket", sa.String(255), nullable=True),
        sa.Column("uploaded_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_workflow_task_evidence_task", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], name="fk_workflow_task_evidence_document", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], name="fk_workflow_task_evidence_uploader", ondelete="RESTRICT"),
        sa.CheckConstraint("evidence_type IN ('document','screenshot','file','link','note')", name="ck_workflow_task_evidence_type"),
    )
    op.create_index("ix_workflow_task_evidence_task_id", "workflow_task_evidence", ["task_id"])
    op.create_index("ix_workflow_task_evidence_document_id", "workflow_task_evidence", ["document_id"])

    # =========================================================================
    # STEP 11: Events & Audit tables
    # =========================================================================

    op.create_table(
        "workflow_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(128), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("correlation_id", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(256), nullable=True),
        sa.Column("source", sa.String(64), nullable=False, server_default="workflowflow"),
        sa.Column("processed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_events_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_workflow_events_execution", ondelete="CASCADE"),
        sa.CheckConstraint("event_type IN ('execution_started','execution_completed','execution_failed','step_entered','step_completed','step_failed','task_created','task_assigned','task_completed','approval_requested','approval_decided','escalation_triggered','delegation_granted','delegation_revoked')", name="ck_workflow_events_type"),
    )
    op.create_index("ix_workflow_events_org_id", "workflow_events", ["organization_id"])
    op.create_index("ix_workflow_events_execution_id", "workflow_events", ["execution_id"])
    op.create_index("ix_workflow_events_event_type", "workflow_events", ["event_type"])
    op.create_index("ix_workflow_events_correlation_id", "workflow_events", ["correlation_id"])
    op.create_index("ix_workflow_events_idempotency_key", "workflow_events", ["idempotency_key"])
    op.create_index("ix_workflow_events_processed", "workflow_events", ["processed"])
    op.create_index("ix_workflow_events_occurred_at", "workflow_events", ["occurred_at"])

    op.create_table(
        "workflow_audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approval_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("definition_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_workflow_audit_events_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_id"], ["workflow_executions.id"], name="fk_workflow_audit_events_execution", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["workflow_tasks.id"], name="fk_workflow_audit_events_task", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["approval_request_id"], ["approval_requests.id"], name="fk_workflow_audit_events_approval", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["definition_id"], ["workflow_definitions.id"], name="fk_workflow_audit_events_definition", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["workflow_versions.id"], name="fk_workflow_audit_events_version", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_workflow_audit_events_actor", ondelete="SET NULL"),
        sa.CheckConstraint("outcome IN ('success','denied','failure')", name="ck_workflow_audit_outcome"),
    )
    op.create_index("ix_workflow_audit_events_org_id", "workflow_audit_events", ["organization_id"])
    op.create_index("ix_workflow_audit_events_execution_id", "workflow_audit_events", ["execution_id"])
    op.create_index("ix_workflow_audit_events_action", "workflow_audit_events", ["action"])
    op.create_index("ix_workflow_audit_events_actor_id", "workflow_audit_events", ["actor_user_id"])
    op.create_index("ix_workflow_audit_events_correlation_id", "workflow_audit_events", ["correlation_id"])
    op.create_index("ix_workflow_audit_events_occurred_at", "workflow_audit_events", ["occurred_at"])

    # =========================================================================
    # STEP 13: Remaining FK constraints
    # =========================================================================

    # =========================================================================
    # STEP 14: RLS Policies
    # =========================================================================

    WF_TABLES_WITH_ORG_ID = [
        "workflow_definitions", "workflow_executions", "workflow_tasks",
        "approval_requests", "workflow_delegations", "workflow_escalations",
        "workflow_deadlines", "workflow_reminders", "workflow_events",
        "workflow_audit_events",
    ]
    tenant_id = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
    for table in WF_TABLES_WITH_ORG_ID:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING (organization_id = {tenant_id});")
        op.execute(f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT WITH CHECK (organization_id = {tenant_id});")
        op.execute(f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE USING (organization_id = {tenant_id}) WITH CHECK (organization_id = {tenant_id});")
        op.execute(f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING (organization_id = {tenant_id});")

    # Child tables inherit tenant ownership through their parent records.
    inherited_tenant_predicates = {
        "workflow_versions": f"EXISTS (SELECT 1 FROM workflow_definitions d WHERE d.id = workflow_versions.definition_id AND d.organization_id = {tenant_id})",
        "workflow_nodes": f"EXISTS (SELECT 1 FROM workflow_versions v JOIN workflow_definitions d ON d.id = v.definition_id WHERE v.id = workflow_nodes.version_id AND d.organization_id = {tenant_id})",
        "workflow_conditions": f"EXISTS (SELECT 1 FROM workflow_versions v JOIN workflow_definitions d ON d.id = v.definition_id WHERE v.id = workflow_conditions.version_id AND d.organization_id = {tenant_id})",
        "workflow_transitions": f"EXISTS (SELECT 1 FROM workflow_versions v JOIN workflow_definitions d ON d.id = v.definition_id WHERE v.id = workflow_transitions.version_id AND d.organization_id = {tenant_id})",
        "workflow_triggers": f"EXISTS (SELECT 1 FROM workflow_definitions d WHERE d.id = workflow_triggers.definition_id AND d.organization_id = {tenant_id})",
        "workflow_execution_steps": f"EXISTS (SELECT 1 FROM workflow_executions e WHERE e.id = workflow_execution_steps.execution_id AND e.organization_id = {tenant_id})",
        "approval_decisions": f"EXISTS (SELECT 1 FROM approval_requests r WHERE r.id = approval_decisions.request_id AND r.organization_id = {tenant_id})",
        "workflow_assignments": f"EXISTS (SELECT 1 FROM workflow_tasks t WHERE t.id = workflow_assignments.task_id AND t.organization_id = {tenant_id})",
        "workflow_task_comments": f"EXISTS (SELECT 1 FROM workflow_tasks t WHERE t.id = workflow_task_comments.task_id AND t.organization_id = {tenant_id})",
        "workflow_task_evidence": f"EXISTS (SELECT 1 FROM workflow_tasks t WHERE t.id = workflow_task_evidence.task_id AND t.organization_id = {tenant_id})",
    }
    for table, predicate in inherited_tenant_predicates.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING ({predicate});")
        op.execute(f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT WITH CHECK ({predicate});")
        op.execute(f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE USING ({predicate}) WITH CHECK ({predicate});")
        op.execute(f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING ({predicate});")


def downgrade() -> None:
    # Drop RLS policies
    WF_TABLES_WITH_ORG_ID = [
        "workflow_definitions", "workflow_executions", "workflow_tasks",
        "approval_requests", "workflow_delegations", "workflow_escalations",
        "workflow_deadlines", "workflow_reminders", "workflow_events",
        "workflow_audit_events",
    ]
    inherited_tables = [
        "workflow_versions", "workflow_nodes", "workflow_conditions", "workflow_transitions",
        "workflow_triggers", "workflow_execution_steps", "approval_decisions", "workflow_assignments",
        "workflow_task_comments", "workflow_task_evidence",
    ]
    for table in WF_TABLES_WITH_ORG_ID + inherited_tables:
        for action in ("select", "insert", "update", "delete"):
            op.execute(f"DROP POLICY IF EXISTS {table}_{action}_policy ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

    # Drop tables in reverse dependency order
    op.drop_table("workflow_audit_events")
    op.drop_table("workflow_events")
    op.drop_table("workflow_execution_steps")
    op.drop_table("workflow_reminders")
    op.drop_table("workflow_deadlines")
    op.drop_table("workflow_escalations")
    op.drop_table("workflow_delegations")
    op.drop_table("approval_decisions")
    op.drop_table("workflow_task_evidence")
    op.drop_table("workflow_task_comments")
    op.drop_table("workflow_assignments")
    op.drop_table("approval_decisions")
    op.drop_table("approval_requests")
    op.drop_table("workflow_task_evidence")
    op.drop_table("workflow_task_comments")
    op.drop_table("workflow_assignments")
    op.drop_table("workflow_tasks")
    op.drop_table("approval_decisions")
    op.drop_table("approval_requests")
    op.drop_table("workflow_reminders")
    op.drop_table("workflow_deadlines")
    op.drop_table("workflow_escalations")
    op.drop_table("workflow_delegations")
    op.drop_table("approval_decisions")
    op.drop_table("approval_requests")
    op.drop_table("workflow_execution_steps")
    op.drop_table("workflow_executions")
    op.drop_table("workflow_triggers")
    op.drop_table("workflow_conditions")
    op.drop_table("workflow_transitions")
    op.drop_table("workflow_nodes")
    op.drop_table("workflow_versions")
    op.drop_table("workflow_definitions")

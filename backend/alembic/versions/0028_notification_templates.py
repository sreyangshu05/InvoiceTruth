"""P18-003: Notification Templates, Preferences & Policies

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-17

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.dialects.postgresql import BYTEA

# revision identifiers, used by Alembic.
revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # ENUM TYPES
    # =========================================================================
    
    # Template channel enum
    template_channel_enum = postgresql.ENUM(
        "email",
        "in_app",
        "digest",
        name="template_channel",
        create_type=False,
    )
    template_channel_enum.create(op.get_bind(), checkfirst=True)
    
    # Template status enum
    template_status_enum = postgresql.ENUM(
        "draft",
        "active",
        "archived",
        name="template_status",
        create_type=False,
    )
    template_status_enum.create(op.get_bind(), checkfirst=True)

    # Explicitly create enum types that are defined inline on later tables.
    for enum in (
        postgresql.ENUM("email", "in_app", "digest", name="pref_channel", create_type=False),
        postgresql.ENUM("email", "in_app", "digest", name="policy_channel", create_type=False),
        postgresql.ENUM("immediate", "digest_daily", "digest_weekly", "never", name="policy_frequency", create_type=False),
        postgresql.ENUM("email", "in_app", "digest", name="sub_channel", create_type=False),
    ):
        enum.create(op.get_bind(), checkfirst=True)
    
    # =========================================================================
    # TEMPLATE TABLES
    # =========================================================================
    
    # Notification Templates
    op.create_table(
        "notification_templates",
        sa.Column("template_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(128), nullable=False, unique=True,
                  comment="Template key (e.g., approval.requested, document.uploaded)"),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("channel", template_channel_enum, nullable=False),
        sa.Column("subject_template", sa.String(512), nullable=True,
                  comment="Email subject template (Jinja2)"),
        sa.Column("html_body_template", sa.Text(), nullable=False,
                  comment="HTML body template (Jinja2)"),
        sa.Column("text_body_template", sa.Text(), nullable=False,
                  comment="Plain text body template (Jinja2)"),
        sa.Column("required_variables", JSONB, nullable=False, default=list,
                  comment="List of required template variable names"),
        sa.Column("optional_variables", JSONB, nullable=False, default=list,
                  comment="List of optional template variable names"),
        sa.Column("status", template_status_enum, nullable=False, default="draft"),
        sa.Column("current_version", sa.Integer(), nullable=False, default=1),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name="fk_notification_templates_creator", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["users.id"],
            name="fk_notification_templates_updater", ondelete="SET NULL"
        ),
        sa.Index("ix_notification_templates_channel", "channel"),
        sa.Index("ix_notification_templates_status", "status"),
        sa.Index("ix_notification_templates_key", "key"),
        comment="Notification templates for email, in-app, and digest channels"
    )
    
    # Notification Template Versions
    op.create_table(
        "notification_template_versions",
        sa.Column("version_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("template_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("subject_template", sa.String(512), nullable=True),
        sa.Column("html_body_template", sa.Text(), nullable=False),
        sa.Column("text_body_template", sa.Text(), nullable=False),
        sa.Column("required_variables", JSONB, nullable=False, default=list),
        sa.Column("optional_variables", JSONB, nullable=False, default=list),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=False),
        sa.ForeignKeyConstraint(
            ["template_id"], ["notification_templates.template_id"],
            name="fk_template_versions_template", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name="fk_template_versions_creator", ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("template_id", "version", name="uq_template_versions_template_version"),
        sa.Index("ix_template_versions_template_active", "template_id", "is_active"),
        comment="Version history for notification templates"
    )
    
    # =========================================================================
    # PREFERENCES & POLICIES TABLES
    # =========================================================================
    
    # User Notification Preferences
    op.create_table(
        "user_notification_preferences",
        sa.Column("preference_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("channel", postgresql.ENUM(
            "email", "in_app", "digest", name="pref_channel", create_type=False
        ), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, default=True),
        sa.Column("frequency", postgresql.ENUM(
            "immediate", "digest_daily", "digest_weekly", "never",
            name="delivery_frequency", create_type=False
        ), nullable=False, default="immediate"),
        sa.Column("quiet_hours_start", sa.Time(timezone=False), nullable=True),
        sa.Column("quiet_hours_end", sa.Time(timezone=False), nullable=True),
        sa.Column("timezone", sa.String(64), nullable=False, default="UTC",
                  comment="IANA timezone identifier"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name="fk_user_notification_prefs_user", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("user_id", "channel", "category",
                            name="uq_user_notification_prefs_user_channel_category"),
        sa.Index("ix_user_notification_prefs_user", "user_id"),
        comment="Per-user, per-channel, per-category notification preferences"
    )
    
    # Organization Notification Policies
    op.create_table(
        "organization_notification_policies",
        sa.Column("policy_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("channel", postgresql.ENUM(
            "email", "in_app", "digest", name="policy_channel", create_type=False
        ), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False, default=False,
                  comment="If true, users cannot disable this channel for this category"),
        sa.Column("default_enabled", sa.Boolean(), nullable=False, default=True),
        sa.Column("default_frequency", postgresql.ENUM(
            "immediate", "digest_daily", "digest_weekly", "never",
            name="policy_frequency", create_type=False
        ), nullable=False, default="immediate"),
        sa.Column("quiet_hours_start", sa.Time(timezone=False), nullable=True),
        sa.Column("quiet_hours_end", sa.Time(timezone=False), nullable=True),
        sa.Column("escalation_enabled", sa.Boolean(), nullable=False, default=False),
        sa.Column("escalation_delay_minutes", sa.Integer(), nullable=True,
                  comment="Minutes before escalating to next channel"),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"],
            name="fk_org_notification_policies_org", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name="fk_org_notification_policies_creator", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["users.id"],
            name="fk_org_notification_policies_updater", ondelete="SET NULL"
        ),
        sa.UniqueConstraint("organization_id", "channel", "category",
                            name="uq_org_notification_policies_org_channel_category"),
        sa.Index("ix_org_notification_policies_org", "organization_id"),
        comment="Organization-wide notification governance policies"
    )
    
    # Notification Subscriptions (opt-in for specific event categories)
    op.create_table(
        "notification_subscriptions",
        sa.Column("subscription_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("event_category", sa.String(64), nullable=False),
        sa.Column("channel", postgresql.ENUM(
            "email", "in_app", "digest", name="sub_channel", create_type=False
        ), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name="fk_notification_subscriptions_user", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("user_id", "event_category", "channel",
                            name="uq_notification_subscriptions_user_category_channel"),
        sa.Index("ix_notification_subscriptions_user", "user_id"),
        comment="User subscriptions to specific event categories (opt-in)"
    )


def downgrade() -> None:
    op.drop_table("notification_subscriptions")
    op.drop_table("organization_notification_policies")
    op.drop_table("user_notification_preferences")
    op.drop_table("notification_template_versions")
    op.drop_table("notification_templates")
    
    # Drop enums
    bind = op.get_bind()
    for enum_name in ["template_status", "template_channel"]:
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)

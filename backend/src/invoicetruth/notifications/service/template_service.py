"""Notification Template Service.

P18-013 — Email Template Management System.
P18-015 — Dynamic Email Template Rendering Engine.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.notifications.domain.models import (
    NotificationTemplate,
    NotificationTemplateVersion,
)


class TemplateService:
    """Manages notification templates with versioning and safe rendering."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # TEMPLATE CRUD
    # =========================================================================

    def create_template(
        self,
        key: str,
        name: str,
        channel: str,
        subject_template: str | None,
        html_body_template: str,
        text_body_template: str,
        required_variables: list[str],
        optional_variables: list[str],
        created_by_user_id: UUID,
        description: str | None = None,
    ) -> NotificationTemplate:
        """Create a new notification template."""
        # Validate channel
        if channel not in ["email", "in_app", "digest"]:
            raise AppError(
                status=400,
                code="invalid_channel",
                title="Invalid channel",
                detail="Channel must be email, in_app, or digest",
            )

        # Validate key uniqueness
        existing = self._session.scalar(
            select(NotificationTemplate).where(NotificationTemplate.key == key)
        )
        if existing:
            raise AppError(
                status=409,
                code="template_key_exists",
                title="Template key already exists",
                detail=f"Template with key '{key}' already exists",
            )

        # Validate templates
        self._validate_template(subject_template, html_body_template, text_body_template)

        template = NotificationTemplate(
            template_id=new_id(),
            key=key,
            name=name,
            description=description,
            channel=channel,
            subject_template=subject_template,
            html_body_template=html_body_template,
            text_body_template=text_body_template,
            required_variables=required_variables,
            optional_variables=optional_variables,
            status="draft",
            current_version=1,
            created_by_user_id=created_by_user_id,
        )

        self._session.add(template)
        self._session.flush()

        # Create initial version
        version = NotificationTemplateVersion(
            version_id=new_id(),
            template_id=template.template_id,
            version=1,
            subject_template=subject_template,
            html_body_template=html_body_template,
            text_body_template=text_body_template,
            required_variables=required_variables,
            optional_variables=optional_variables,
            created_by_user_id=created_by_user_id,
            is_active=True,
        )
        self._session.add(version)

        return template

    def get_template(self, template_id: UUID) -> NotificationTemplate | None:
        """Get template by ID."""
        return self._session.get(NotificationTemplate, template_id)

    def get_template_by_key(self, key: str, channel: str) -> NotificationTemplate | None:
        """Get active template by key and channel."""
        return self._session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == key,
                NotificationTemplate.channel == channel,
                NotificationTemplate.status == "active",
            )
        )

    def list_templates(
        self,
        channel: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[NotificationTemplate]:
        """List templates with optional filters."""
        query = select(NotificationTemplate).order_by(NotificationTemplate.key)

        if channel:
            query = query.where(NotificationTemplate.channel == channel)
        if status:
            query = query.where(NotificationTemplate.status == status)

        query = query.limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def update_template(
        self,
        template_id: UUID,
        updated_by_user_id: UUID,
        name: str | None = None,
        description: str | None = None,
        subject_template: str | None = None,
        html_body_template: str | None = None,
        text_body_template: str | None = None,
        required_variables: list[str] | None = None,
        optional_variables: list[str] | None = None,
        create_new_version: bool = True,
    ) -> NotificationTemplate:
        """Update a template, optionally creating a new version."""
        template = self.get_template(template_id)
        if not template:
            raise AppError(
                status=404,
                code="template_not_found",
                title="Template not found",
                detail="Template not found",
            )

        # Validate templates if provided
        if any(v is not None for v in [subject_template, html_body_template, text_body_template]):
            self._validate_template(
                subject_template or template.subject_template,
                html_body_template or template.html_body_template,
                text_body_template or template.text_body_template,
            )

        # Update fields
        if name is not None:
            template.name = name
        if description is not None:
            template.description = description
        if subject_template is not None:
            template.subject_template = subject_template
        if html_body_template is not None:
            template.html_body_template = html_body_template
        if text_body_template is not None:
            template.text_body_template = text_body_template
        if required_variables is not None:
            template.required_variables = required_variables
        if optional_variables is not None:
            template.optional_variables = optional_variables

        template.updated_by_user_id = updated_by_user_id

        # Create new version if requested and content changed
        if create_new_version and any(
            v is not None for v in [subject_template, html_body_template, text_body_template]
        ):
            template.current_version += 1
            version = NotificationTemplateVersion(
                version_id=new_id(),
                template_id=template.template_id,
                version=template.current_version,
                subject_template=template.subject_template,
                html_body_template=template.html_body_template,
                text_body_template=template.text_body_template,
                required_variables=template.required_variables,
                optional_variables=template.optional_variables,
                created_by_user_id=updated_by_user_id,
                is_active=True,
            )
            # Deactivate previous versions
            self._session.execute(
                update(NotificationTemplateVersion)
                .where(
                    NotificationTemplateVersion.template_id == template_id,
                    NotificationTemplateVersion.version < template.current_version,
                )
                .values(is_active=False)
            )
            self._session.add(version)

        self._session.flush()
        return template

    def activate_template(self, template_id: UUID) -> NotificationTemplate:
        """Activate a template."""
        template = self.get_template(template_id)
        if not template:
            raise AppError(
                status=404,
                code="template_not_found",
                title="Template not found",
                detail="Template not found",
            )

        template.status = "active"
        self._session.flush()
        return template

    def archive_template(self, template_id: UUID) -> NotificationTemplate:
        """Archive a template."""
        template = self.get_template(template_id)
        if not template:
            raise AppError(
                status=404,
                code="template_not_found",
                title="Template not found",
                detail="Template not found",
            )

        template.status = "archived"
        self._session.flush()
        return template

    def delete_template(self, template_id: UUID) -> bool:
        """Delete a template (only if draft)."""
        template = self.get_template(template_id)
        if not template:
            raise AppError(
                status=404,
                code="template_not_found",
                title="Template not found",
                detail="Template not found",
            )

        if template.status != "draft":
            raise AppError(
                status=400,
                code="cannot_delete_active_template",
                title="Cannot delete active template",
                detail="Only draft templates can be deleted. Archive instead.",
            )

        self._session.delete(template)
        self._session.flush()
        return True

    # =========================================================================
    # TEMPLATE VERSIONING
    # =========================================================================

    def get_template_versions(
        self,
        template_id: UUID,
    ) -> list[NotificationTemplateVersion]:
        """Get all versions of a template."""
        return list(
            self._session.scalars(
                select(NotificationTemplateVersion)
                .where(NotificationTemplateVersion.template_id == template_id)
                .order_by(NotificationTemplateVersion.version.desc())
            ).all()
        )

    def get_template_version(
        self,
        template_id: UUID,
        version: int,
    ) -> NotificationTemplateVersion | None:
        """Get a specific template version."""
        return self._session.scalar(
            select(NotificationTemplateVersion).where(
                NotificationTemplateVersion.template_id == template_id,
                NotificationTemplateVersion.version == version,
            )
        )

    def preview_template(
        self,
        template_id: UUID,
        variables: dict[str, Any],
        version: int | None = None,
    ) -> dict[str, str]:
        """Preview a template with variables."""
        template = self.get_template(template_id)
        if not template:
            raise AppError(
                status=404,
                code="template_not_found",
                title="Template not found",
                detail="Template not found",
            )

        if version:
            tmpl_version = self.get_template_version(template_id, version)
            if not tmpl_version:
                raise AppError(
                    status=404,
                    code="version_not_found",
                    title="Template version not found",
                    detail=f"Version {version} not found",
                )
            subject = tmpl_version.subject_template
            html_body = tmpl_version.html_body_template
            text_body = tmpl_version.text_body_template
        else:
            subject = template.subject_template
            html_body = template.html_body_template
            text_body = template.text_body_template

        return {
            "subject": self._render_template(subject, variables) if subject else "",
            "html_body": self._render_template(html_body, variables),
            "text_body": self._render_template(text_body, variables),
        }

    # =========================================================================
    # DEFAULT TEMPLATES
    # =========================================================================

    def initialize_default_templates(self, created_by_user_id: UUID) -> list[NotificationTemplate]:
        """Initialize default notification templates."""
        templates = []

        default_templates = [
            # Document Hub
            {
                "key": "document.uploaded",
                "name": "Document Uploaded",
                "channel": "in_app",
                "subject": "New document uploaded: {{ file_name }}",
                "html": "<p>Document <strong>{{ file_name }}</strong> has been uploaded.</p>",
                "text": "Document {{ file_name }} has been uploaded.",
                "required": ["file_name"],
                "optional": ["file_size", "uploaded_by"],
            },
            {
                "key": "document.uploaded",
                "name": "Document Uploaded (Email)",
                "channel": "email",
                "subject": "New document uploaded: {{ file_name }}",
                "html": """
                    <p>Hello,</p>
                    <p>A new document <strong>{{ file_name }}</strong> has been uploaded to
                        your organization.</p>
                    <p><a href="{{ deep_link }}">View document</a></p>
                """,
                "text": (
                    "A new document {{ file_name }} has been uploaded. View at: {{ deep_link }}"
                ),
                "required": ["file_name", "deep_link"],
                "optional": ["file_size", "uploaded_by"],
            },
            # TruthOCR
            {
                "key": "ocr.completed",
                "name": "OCR Processing Completed",
                "channel": "in_app",
                "subject": "OCR processing completed for {{ document_name }}",
                "html": (
                    "<p>OCR processing has completed for <strong>{{ document_name }}</strong>.</p>"
                ),
                "text": "OCR processing completed for {{ document_name }}.",
                "required": ["document_name"],
                "optional": ["confidence_score", "page_count"],
            },
            {
                "key": "ocr.review_required",
                "name": "OCR Review Required",
                "channel": "in_app",
                "subject": "OCR review required for {{ document_name }}",
                "html": (
                    "<p><strong>Action required:</strong> OCR "
                    "extraction for <strong>{{ document_name "
                    "}}</strong> needs review.</p>"
                ),
                "text": "Action required: OCR extraction for {{ document_name }} needs review.",
                "required": ["document_name"],
                "optional": ["fields_requiring_review", "confidence_score"],
            },
            {
                "key": "ocr.review_required",
                "name": "OCR Review Required (Email)",
                "channel": "email",
                "subject": "Review required: OCR extraction for {{ document_name }}",
                "html": """
                    <p>Hello,</p>
                    <p>OCR extraction for <strong>{{ document_name }}</strong> requires your
                        review.</p>
                    <p>Confidence score: {{ confidence_score }}%</p>
                    <p><a href="{{ deep_link }}">Review extraction</a></p>
                """,
                "text": (
                    "OCR extraction for {{ document_name }} "
                    "requires review. Confidence: {{ "
                    "confidence_score }}%. Review at: {{ "
                    "deep_link }}"
                ),
                "required": ["document_name", "confidence_score", "deep_link"],
                "optional": ["fields_requiring_review"],
            },
            # EntityLink / PurchaseVerify
            {
                "key": "supplier.unresolved",
                "name": "Supplier Identity Unresolved",
                "channel": "in_app",
                "subject": "Supplier identity unresolved: {{ supplier_name }}",
                "html": (
                    "<p>Supplier <strong>{{ supplier_name "
                    "}}</strong> could not be automatically "
                    "matched.</p>"
                ),
                "text": "Supplier {{ supplier_name }} could not be automatically matched.",
                "required": ["supplier_name"],
                "optional": ["suggested_matches", "document_count"],
            },
            # WorkflowFlow
            {
                "key": "approval.requested",
                "name": "Approval Requested",
                "channel": "in_app",
                "subject": "Approval requested: {{ approval_title }}",
                "html": (
                    "<p>Your approval is requested for <strong>{{ approval_title }}</strong>.</p>"
                ),
                "text": "Your approval is requested for {{ approval_title }}.",
                "required": ["approval_title"],
                "optional": ["amount", "due_date", "requester"],
            },
            {
                "key": "approval.requested",
                "name": "Approval Requested (Email)",
                "channel": "email",
                "subject": "Approval requested: {{ approval_title }}",
                "html": """
                    <p>Hello,</p>
                    <p>Your approval is requested for <strong>{{ approval_title }}</strong>.</p>
                    {% if amount %}<p>Amount: {{ amount }}</p>{% endif %}
                    {% if due_date %}<p>Due by: {{ due_date }}</p>{% endif %}
                    <p><a href="{{ deep_link }}">Review and approve</a></p>
                """,
                "text": (
                    "Approval requested for {{ approval_title }}. "
                    "{% if amount %}Amount: {{ amount }}{% endif "
                    "%} Review at: {{ deep_link }}"
                ),
                "required": ["approval_title", "deep_link"],
                "optional": ["amount", "due_date", "requester"],
            },
            {
                "key": "approval.approved",
                "name": "Approval Approved",
                "channel": "in_app",
                "subject": "Approval approved: {{ approval_title }}",
                "html": (
                    "<p>Your request <strong>{{ approval_title }}</strong> has been approved.</p>"
                ),
                "text": "Your request {{ approval_title }} has been approved.",
                "required": ["approval_title"],
                "optional": ["approver", "approved_at"],
            },
            # DiscrepancyIQ
            {
                "key": "discrepancy.detected",
                "name": "Discrepancy Detected",
                "channel": "in_app",
                "subject": "Discrepancy detected: {{ discrepancy_type }}",
                "html": (
                    "<p>A <strong>{{ discrepancy_type }}</strong> "
                    "discrepancy has been detected for {{ "
                    "supplier_name }}.</p>"
                ),
                "text": (
                    "A {{ discrepancy_type }} discrepancy has "
                    "been detected for {{ supplier_name }}."
                ),
                "required": ["discrepancy_type", "supplier_name"],
                "optional": ["amount", "document_reference"],
            },
            {
                "key": "discrepancy.detected",
                "name": "Discrepancy Detected (Email)",
                "channel": "email",
                "subject": "Discrepancy detected: {{ discrepancy_type }} for {{ supplier_name }}",
                "html": """
                    <p>Hello,</p>
                    <p>A <strong>{{ discrepancy_type }}</strong> discrepancy has been detected
                        for <strong>{{ supplier_name }}</strong>.</p>
                    {% if amount %}<p>Amount: {{ amount }}</p>{% endif %}
                    <p><a href="{{ deep_link }}">View discrepancy</a></p>
                """,
                "text": "Discrepancy detected for {{ supplier_name }}. View at: {{ deep_link }}",
                "required": ["discrepancy_type", "supplier_name", "deep_link"],
                "optional": ["amount", "document_reference"],
            },
            # DeliveryProof
            {
                "key": "delivery.delivered",
                "name": "Delivery Completed",
                "channel": "in_app",
                "subject": "Delivery completed: {{ tracking_number }}",
                "html": (
                    "<p>Delivery <strong>{{ tracking_number }}</strong> has been completed.</p>"
                ),
                "text": "Delivery {{ tracking_number }} has been completed.",
                "required": ["tracking_number"],
                "optional": ["carrier", "delivered_at", "recipient"],
            },
            {
                "key": "delivery.exception",
                "name": "Delivery Exception",
                "channel": "in_app",
                "subject": "Delivery exception: {{ tracking_number }}",
                "html": (
                    "<p><strong>Delivery exception:</strong> {{ "
                    "tracking_number }} - {{ exception_reason "
                    "}}</p>"
                ),
                "text": "Delivery exception: {{ tracking_number }} - {{ exception_reason }}",
                "required": ["tracking_number", "exception_reason"],
                "optional": ["carrier", "next_action"],
            },
            {
                "key": "delivery.exception",
                "name": "Delivery Exception (Email)",
                "channel": "email",
                "subject": "Delivery exception: {{ tracking_number }}",
                "html": """
                    <p>Hello,</p>
                    <p>A delivery exception occurred for <strong>{{ tracking_number }}</strong>.</p>
                    <p>Reason: {{ exception_reason }}</p>
                    <p><a href="{{ deep_link }}">View details</a></p>
                """,
                "text": (
                    "Delivery exception for {{ tracking_number "
                    "}}: {{ exception_reason }}. View at: {{ "
                    "deep_link }}"
                ),
                "required": ["tracking_number", "exception_reason", "deep_link"],
                "optional": ["carrier", "next_action"],
            },
            # PayMatch
            {
                "key": "payment.reconciled",
                "name": "Payment Reconciled",
                "channel": "in_app",
                "subject": "Payment reconciled: {{ payment_reference }}",
                "html": (
                    "<p>Payment <strong>{{ payment_reference }}</strong> has been reconciled.</p>"
                ),
                "text": "Payment {{ payment_reference }} has been reconciled.",
                "required": ["payment_reference"],
                "optional": ["amount", "matched_invoices"],
            },
            {
                "key": "payment.mismatch",
                "name": "Payment Mismatch",
                "channel": "in_app",
                "subject": "Payment mismatch: {{ payment_reference }}",
                "html": (
                    "<p><strong>Payment mismatch:</strong> {{ "
                    "payment_reference }} - {{ mismatch_details "
                    "}}</p>"
                ),
                "text": "Payment mismatch: {{ payment_reference }} - {{ mismatch_details }}",
                "required": ["payment_reference", "mismatch_details"],
                "optional": ["expected_amount", "actual_amount"],
            },
            {
                "key": "payment.mismatch",
                "name": "Payment Mismatch (Email)",
                "channel": "email",
                "subject": "Payment mismatch: {{ payment_reference }}",
                "html": """
                    <p>Hello,</p>
                    <p>A payment mismatch has been detected for
                        <strong>{{ payment_reference }}</strong>.</p>
                    <p>Details: {{ mismatch_details }}</p>
                    <p><a href="{{ deep_link }}">Review mismatch</a></p>
                """,
                "text": (
                    "Payment mismatch for {{ payment_reference "
                    "}}: {{ mismatch_details }}. Review at: {{ "
                    "deep_link }}"
                ),
                "required": ["payment_reference", "mismatch_details", "deep_link"],
                "optional": ["expected_amount", "actual_amount"],
            },
            # EvidenceVault
            {
                "key": "evidence.access_requested",
                "name": "Evidence Access Requested",
                "channel": "in_app",
                "subject": "Evidence access requested: {{ evidence_name }}",
                "html": (
                    "<p>Access has been requested for evidence "
                    "<strong>{{ evidence_name }}</strong>.</p>"
                ),
                "text": "Access has been requested for evidence {{ evidence_name }}.",
                "required": ["evidence_name"],
                "optional": ["requester", "purpose"],
            },
            # IntegrationHub
            {
                "key": "integration.disconnected",
                "name": "Integration Disconnected",
                "channel": "in_app",
                "subject": "Integration disconnected: {{ integration_name }}",
                "html": (
                    "<p><strong>Integration alert:</strong> {{ "
                    "integration_name }} has been "
                    "disconnected.</p>"
                ),
                "text": "Integration alert: {{ integration_name }} has been disconnected.",
                "required": ["integration_name"],
                "optional": ["provider", "disconnected_at", "error"],
            },
            {
                "key": "integration.disconnected",
                "name": "Integration Disconnected (Email)",
                "channel": "email",
                "subject": "Integration disconnected: {{ integration_name }}",
                "html": """
                    <p>Hello,</p>
                    <p>The integration <strong>{{ integration_name }}</strong> ({{ provider }})
                        has been disconnected.</p>
                    <p>Error: {{ error }}</p>
                    <p><a href="{{ deep_link }}">Reconnect integration</a></p>
                """,
                "text": (
                    "Integration {{ integration_name }} "
                    "disconnected. Error: {{ error }}. Reconnect "
                    "at: {{ deep_link }}"
                ),
                "required": ["integration_name", "provider", "error", "deep_link"],
                "optional": ["disconnected_at"],
            },
            # AdminControl
            {
                "key": "subscription.limit_approaching",
                "name": "Subscription Limit Approaching",
                "channel": "in_app",
                "subject": "Subscription limit approaching: {{ limit_type }}",
                "html": (
                    "<p>Your organization is approaching the {{ "
                    "limit_type }} limit ({{ current_usage }}/{{ "
                    "limit }}).</p>"
                ),
                "text": (
                    "Your organization is approaching the {{ "
                    "limit_type }} limit ({{ current_usage }}/{{ "
                    "limit }})."
                ),
                "required": ["limit_type", "current_usage", "limit"],
                "optional": ["percentage_used", "reset_date"],
            },
            {
                "key": "subscription.limit_approaching",
                "name": "Subscription Limit Approaching (Email)",
                "channel": "email",
                "subject": "Subscription limit approaching: {{ limit_type }}",
                "html": """
                    <p>Hello,</p>
                    <p>Your organization is approaching the <strong>{{ limit_type }}</strong>
                        limit.</p>
                    <p>Current usage: {{ current_usage }} / {{ limit }} ({{ percentage_used }}%)</p>
                    <p><a href="{{ deep_link }}">View subscription details</a></p>
                """,
                "text": (
                    "Subscription limit approaching: {{ "
                    "limit_type }} ({{ current_usage }}/{{ limit "
                    "}}). View at: {{ deep_link }}"
                ),
                "required": [
                    "limit_type",
                    "current_usage",
                    "limit",
                    "percentage_used",
                    "deep_link",
                ],
                "optional": ["reset_date"],
            },
            # Security
            {
                "key": "security.incident",
                "name": "Security Incident",
                "channel": "in_app",
                "subject": "Security incident: {{ incident_title }}",
                "html": (
                    "<p><strong>Security incident:</strong> {{ "
                    "incident_title }} ({{ severity }})</p>"
                ),
                "text": "Security incident: {{ incident_title }} ({{ severity }})",
                "required": ["incident_title", "severity"],
                "optional": ["category", "affected_systems", "detected_at"],
            },
            {
                "key": "security.incident",
                "name": "Security Incident (Email)",
                "channel": "email",
                "subject": "🔴 SECURITY: {{ incident_title }} ({{ severity }})",
                "html": """
                    <p>Hello,</p>
                    <p>A security incident has been detected:</p>
                    <p><strong>{{ incident_title }}</strong> (Severity: {{ severity }})</p>
                    <p>Category: {{ category }}</p>
                    <p>Detected: {{ detected_at }}</p>
                    <p><a href="{{ deep_link }}">View incident details</a></p>
                """,
                "text": (
                    "SECURITY INCIDENT: {{ incident_title }} ({{ "
                    "severity }}). Category: {{ category }}. View "
                    "at: {{ deep_link }}"
                ),
                "required": ["incident_title", "severity", "category", "detected_at", "deep_link"],
                "optional": ["affected_systems", "description"],
            },
            # Generic fallback
            {
                "key": "generic.notification",
                "name": "Generic Notification",
                "channel": "in_app",
                "subject": "New notification",
                "html": "<p>{{ body }}</p>",
                "text": "{{ body }}",
                "required": [],
                "optional": ["body"],
            },
        ]

        for tmpl_data in default_templates:
            try:
                existing = self.get_template_by_key(tmpl_data["key"], tmpl_data["channel"])
                if not existing:
                    template = self.create_template(
                        key=tmpl_data["key"],
                        name=tmpl_data["name"],
                        channel=tmpl_data["channel"],
                        subject_template=tmpl_data.get("subject"),
                        html_body_template=tmpl_data["html"],
                        text_body_template=tmpl_data["text"],
                        required_variables=tmpl_data["required"],
                        optional_variables=tmpl_data["optional"],
                        created_by_user_id=created_by_user_id,
                    )
                    self.activate_template(template.template_id)
                    templates.append(template)
            except Exception:
                # Skip if already exists or other issue
                pass

        return templates

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _validate_template(
        self,
        subject_template: str | None,
        html_body_template: str,
        text_body_template: str,
    ) -> None:
        """Validate template syntax and safety."""
        from jinja2 import (
            SandboxedEnvironment,
            StrictUndefined,
            TemplateSyntaxError,
            select_autoescape,
        )

        env = SandboxedEnvironment(
            autoescape=select_autoescape(["html", "xml"]),
            undefined=StrictUndefined,
        )

        templates_to_check = []
        if subject_template:
            templates_to_check.append(("subject", subject_template))
        templates_to_check.append(("html_body", html_body_template))
        templates_to_check.append(("text_body", text_body_template))

        for name, template_str in templates_to_check:
            try:
                env.from_string(template_str)
            except TemplateSyntaxError as e:
                raise AppError(
                    status=400,
                    code="template_syntax_error",
                    title="Template syntax error",
                    detail=f"{name}: {e.message} at line {e.lineno}",
                ) from e

    def _render_template(self, template: str | None, variables: dict[str, Any]) -> str:
        """Safely render a Jinja2 template."""
        if not template:
            return ""

        try:
            from jinja2 import SandboxedEnvironment, StrictUndefined, select_autoescape

            env = SandboxedEnvironment(
                autoescape=select_autoescape(["html", "xml"]),
                undefined=StrictUndefined,
            )

            template_obj = env.from_string(template)
            return template_obj.render(**variables)
        except Exception:
            # Fallback: simple string replacement
            result = template
            for key, value in variables.items():
                result = result.replace(f"{{{{ {key} }}}}", str(value))
            return result


def get_template_service(session: Session) -> TemplateService:
    """Dependency injection for TemplateService."""
    return TemplateService(session)

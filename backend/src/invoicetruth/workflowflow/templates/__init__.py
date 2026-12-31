"""WorkflowFlow System Templates.

Pre-built workflow templates for common business processes.
These are read-only system templates that organizations can instantiate.
"""

from __future__ import annotations

from typing import Any

SYSTEM_TEMPLATES: dict[str, dict[str, Any]] = {
    "invoice_approval": {
        "code": "invoice_approval",
        "name": "Invoice Approval Workflow",
        "description": "Standard invoice approval with amount-based routing",
        "category": "finance",
        "tags": ["invoice", "approval", "finance", "accounts_payable"],
        "nodes": [
            {
                "node_key": "start",
                "node_type": "start",
                "name": "Start",
                "position_x": 100,
                "position_y": 100,
            },
            {
                "node_key": "validate_invoice",
                "node_type": "task",
                "name": "Validate Invoice",
                "config": {
                    "title": "Validate Invoice Details",
                    "task_type": "verification",
                    "assignee_role": "ap_clerk",
                    "priority": "high",
                },
                "position_x": 300,
                "position_y": 100,
            },
            {
                "node_key": "check_amount",
                "node_type": "condition",
                "name": "Check Amount Threshold",
                "config": {
                    "expression": {
                        "or": [
                            {"field": "invoice.amount", "op": "<", "value": 10000},
                            {"field": "invoice.amount", "op": ">=", "value": 10000},
                        ]
                    }
                },
                "position_x": 500,
                "position_y": 100,
            },
            {
                "node_key": "manager_approval",
                "node_type": "approval",
                "name": "Manager Approval",
                "config": {
                    "title": "Manager Approval Required",
                    "strategy": "all_required",
                    "required_approver_roles": ["finance_manager"],
                },
                "position_x": 700,
                "position_y": 50,
            },
            {
                "node_key": "director_approval",
                "node_type": "approval",
                "name": "Director Approval",
                "config": {
                    "title": "Director Approval Required",
                    "strategy": "all_required",
                    "required_approver_roles": ["finance_director"],
                },
                "position_x": 700,
                "position_y": 150,
            },
            {
                "node_key": "schedule_payment",
                "node_type": "task",
                "name": "Schedule Payment",
                "config": {
                    "title": "Schedule Payment",
                    "task_type": "data_entry",
                    "assignee_role": "ap_clerk",
                },
                "position_x": 900,
                "position_y": 100,
            },
            {
                "node_key": "end",
                "node_type": "end",
                "name": "End",
                "position_x": 1100,
                "position_y": 100,
            },
        ],
        "transitions": [
            {"from_node_key": "start", "to_node_key": "validate_invoice"},
            {"from_node_key": "validate_invoice", "to_node_key": "check_amount"},
            {
                "from_node_key": "check_amount",
                "to_node_key": "manager_approval",
                "condition": "invoice.amount < 10000",
            },
            {
                "from_node_key": "check_amount",
                "to_node_key": "director_approval",
                "condition": "invoice.amount >= 10000",
            },
            {"from_node_key": "manager_approval", "to_node_key": "schedule_payment"},
            {"from_node_key": "director_approval", "to_node_key": "schedule_payment"},
            {"from_node_key": "schedule_payment", "to_node_key": "end"},
        ],
    },
    "purchase_order_approval": {
        "code": "purchase_order_approval",
        "name": "Purchase Order Approval Workflow",
        "description": "Multi-level PO approval with budget validation",
        "category": "procurement",
        "tags": ["purchase_order", "approval", "procurement", "budget"],
        "nodes": [
            {
                "node_key": "start",
                "node_type": "start",
                "name": "Start",
                "position_x": 100,
                "position_y": 100,
            },
            {
                "node_key": "budget_check",
                "node_type": "task",
                "name": "Budget Validation",
                "config": {
                    "title": "Validate Budget Availability",
                    "task_type": "verification",
                    "assignee_role": "budget_analyst",
                },
                "position_x": 300,
                "position_y": 100,
            },
            {
                "node_key": "check_value",
                "node_type": "condition",
                "name": "Check PO Value",
                "config": {
                    "expression": {
                        "or": [
                            {"field": "po.total_amount", "op": "<", "value": 50000},
                            {"field": "po.total_amount", "op": ">=", "value": 50000},
                        ]
                    }
                },
                "position_x": 500,
                "position_y": 100,
            },
            {
                "node_key": "dept_approval",
                "node_type": "approval",
                "name": "Department Approval",
                "config": {
                    "title": "Department Head Approval",
                    "strategy": "all_required",
                    "required_approver_roles": ["department_head"],
                },
                "position_x": 700,
                "position_y": 50,
            },
            {
                "node_key": "procurement_approval",
                "node_type": "approval",
                "name": "Procurement Approval",
                "config": {
                    "title": "Procurement Manager Approval",
                    "strategy": "all_required",
                    "required_approver_roles": ["procurement_manager"],
                },
                "position_x": 700,
                "position_y": 150,
            },
            {
                "node_key": "issue_po",
                "node_type": "task",
                "name": "Issue Purchase Order",
                "config": {
                    "title": "Issue PO to Supplier",
                    "task_type": "data_entry",
                    "assignee_role": "procurement_officer",
                },
                "position_x": 900,
                "position_y": 100,
            },
            {
                "node_key": "end",
                "node_type": "end",
                "name": "End",
                "position_x": 1100,
                "position_y": 100,
            },
        ],
        "transitions": [
            {"from_node_key": "start", "to_node_key": "budget_check"},
            {"from_node_key": "budget_check", "to_node_key": "check_value"},
            {
                "from_node_key": "check_value",
                "to_node_key": "dept_approval",
                "condition": "po.total_amount < 50000",
            },
            {
                "from_node_key": "check_value",
                "to_node_key": "procurement_approval",
                "condition": "po.total_amount >= 50000",
            },
            {"from_node_key": "dept_approval", "to_node_key": "issue_po"},
            {"from_node_key": "procurement_approval", "to_node_key": "issue_po"},
            {"from_node_key": "issue_po", "to_node_key": "end"},
        ],
    },
    "payment_exception_review": {
        "code": "payment_exception_review",
        "name": "Payment Exception Review Workflow",
        "description": "Handle payment exceptions and discrepancies",
        "category": "finance",
        "tags": ["payment", "exception", "reconciliation", "investigation"],
        "nodes": [
            {
                "node_key": "start",
                "node_type": "start",
                "name": "Start",
                "position_x": 100,
                "position_y": 100,
            },
            {
                "node_key": "categorize_exception",
                "node_type": "task",
                "name": "Categorize Exception",
                "config": {
                    "title": "Categorize Payment Exception",
                    "task_type": "investigation",
                    "assignee_role": "payment_analyst",
                },
                "position_x": 300,
                "position_y": 100,
            },
            {
                "node_key": "check_severity",
                "node_type": "condition",
                "name": "Check Severity",
                "config": {
                    "expression": {
                        "or": [
                            {"field": "exception.severity", "op": "=", "value": "high"},
                            {"field": "exception.severity", "op": "=", "value": "medium"},
                            {"field": "exception.severity", "op": "=", "value": "low"},
                        ]
                    }
                },
                "position_x": 500,
                "position_y": 100,
            },
            {
                "node_key": "high_severity_investigation",
                "node_type": "task",
                "name": "High Severity Investigation",
                "config": {
                    "title": "Conduct Detailed Investigation",
                    "task_type": "investigation",
                    "assignee_role": "senior_payment_analyst",
                },
                "position_x": 700,
                "position_y": 50,
            },
            {
                "node_key": "management_approval",
                "node_type": "approval",
                "name": "Management Approval",
                "config": {
                    "title": "Management Approval for Resolution",
                    "strategy": "all_required",
                    "required_approver_roles": ["finance_manager"],
                },
                "position_x": 900,
                "position_y": 50,
            },
            {
                "node_key": "standard_resolution",
                "node_type": "task",
                "name": "Standard Resolution",
                "config": {
                    "title": "Apply Standard Resolution",
                    "task_type": "data_entry",
                    "assignee_role": "payment_analyst",
                },
                "position_x": 700,
                "position_y": 150,
            },
            {
                "node_key": "resolution_review",
                "node_type": "approval",
                "name": "Resolution Review",
                "config": {
                    "title": "Review Proposed Resolution",
                    "strategy": "all_required",
                    "required_approver_roles": ["team_lead"],
                },
                "position_x": 900,
                "position_y": 150,
            },
            {
                "node_key": "execute_resolution",
                "node_type": "task",
                "name": "Execute Resolution",
                "config": {
                    "title": "Execute Approved Resolution",
                    "task_type": "data_entry",
                    "assignee_role": "payment_analyst",
                },
                "position_x": 1100,
                "position_y": 100,
            },
            {
                "node_key": "end",
                "node_type": "end",
                "name": "End",
                "position_x": 1300,
                "position_y": 100,
            },
        ],
        "transitions": [
            {"from_node_key": "start", "to_node_key": "categorize_exception"},
            {"from_node_key": "categorize_exception", "to_node_key": "check_severity"},
            {
                "from_node_key": "check_severity",
                "to_node_key": "high_severity_investigation",
                "condition": "exception.severity == high",
            },
            {
                "from_node_key": "check_severity",
                "to_node_key": "standard_resolution",
                "condition": "exception.severity != high",
            },
            {"from_node_key": "high_severity_investigation", "to_node_key": "management_approval"},
            {"from_node_key": "management_approval", "to_node_key": "execute_resolution"},
            {"from_node_key": "standard_resolution", "to_node_key": "resolution_review"},
            {"from_node_key": "resolution_review", "to_node_key": "execute_resolution"},
            {"from_node_key": "execute_resolution", "to_node_key": "end"},
        ],
    },
    "discrepancy_investigation": {
        "code": "discrepancy_investigation",
        "name": "Financial Discrepancy Investigation",
        "description": "Investigate and resolve financial discrepancies from DiscrepancyIQ",
        "category": "compliance",
        "tags": ["discrepancy", "investigation", "audit", "compliance"],
        "nodes": [
            {
                "node_key": "start",
                "node_type": "start",
                "name": "Start",
                "position_x": 100,
                "position_y": 100,
            },
            {
                "node_key": "triage",
                "node_type": "task",
                "name": "Initial Triage",
                "config": {
                    "title": "Triage Discrepancy",
                    "task_type": "investigation",
                    "assignee_role": "discrepancy_analyst",
                },
                "position_x": 300,
                "position_y": 100,
            },
            {
                "node_key": "check_exposure",
                "node_type": "condition",
                "name": "Check Financial Exposure",
                "config": {
                    "expression": {
                        "or": [
                            {"field": "finding.potential_exposure", "op": ">=", "value": 100000},
                            {"field": "finding.potential_exposure", "op": "<", "value": 100000},
                        ]
                    }
                },
                "position_x": 500,
                "position_y": 100,
            },
            {
                "node_key": "senior_investigation",
                "node_type": "task",
                "name": "Senior Investigation",
                "config": {
                    "title": "Conduct Senior Investigation",
                    "task_type": "investigation",
                    "assignee_role": "senior_investigator",
                },
                "position_x": 700,
                "position_y": 50,
            },
            {
                "node_key": "compliance_review",
                "node_type": "approval",
                "name": "Compliance Review",
                "config": {
                    "title": "Compliance Officer Review",
                    "strategy": "all_required",
                    "required_approver_roles": ["compliance_officer"],
                },
                "position_x": 900,
                "position_y": 50,
            },
            {
                "node_key": "standard_investigation",
                "node_type": "task",
                "name": "Standard Investigation",
                "config": {
                    "title": "Conduct Standard Investigation",
                    "task_type": "investigation",
                    "assignee_role": "discrepancy_analyst",
                },
                "position_x": 700,
                "position_y": 150,
            },
            {
                "node_key": "peer_review",
                "node_type": "approval",
                "name": "Peer Review",
                "config": {
                    "title": "Peer Review of Findings",
                    "strategy": "majority",
                    "required_approver_roles": ["discrepancy_analyst"],
                },
                "position_x": 900,
                "position_y": 150,
            },
            {
                "node_key": "corrective_action",
                "node_type": "task",
                "name": "Define Corrective Action",
                "config": {
                    "title": "Define Corrective Action",
                    "task_type": "data_entry",
                    "assignee_role": "discrepancy_analyst",
                },
                "position_x": 1100,
                "position_y": 100,
            },
            {
                "node_key": "action_approval",
                "node_type": "approval",
                "name": "Action Approval",
                "config": {
                    "title": "Approve Corrective Action",
                    "strategy": "all_required",
                    "required_approver_roles": ["team_lead"],
                },
                "position_x": 1300,
                "position_y": 100,
            },
            {
                "node_key": "end",
                "node_type": "end",
                "name": "End",
                "position_x": 1500,
                "position_y": 100,
            },
        ],
        "transitions": [
            {"from_node_key": "start", "to_node_key": "triage"},
            {"from_node_key": "triage", "to_node_key": "check_exposure"},
            {
                "from_node_key": "check_exposure",
                "to_node_key": "senior_investigation",
                "condition": "finding.potential_exposure >= 100000",
            },
            {
                "from_node_key": "check_exposure",
                "to_node_key": "standard_investigation",
                "condition": "finding.potential_exposure < 100000",
            },
            {"from_node_key": "senior_investigation", "to_node_key": "compliance_review"},
            {"from_node_key": "compliance_review", "to_node_key": "corrective_action"},
            {"from_node_key": "standard_investigation", "to_node_key": "peer_review"},
            {"from_node_key": "peer_review", "to_node_key": "corrective_action"},
            {"from_node_key": "corrective_action", "to_node_key": "action_approval"},
            {"from_node_key": "action_approval", "to_node_key": "end"},
        ],
    },
    "delivery_acceptance": {
        "code": "delivery_acceptance",
        "name": "Goods Delivery Acceptance Workflow",
        "description": "Verify and accept goods delivery against purchase order",
        "category": "operations",
        "tags": ["delivery", "acceptance", "goods_receipt", "three_way_match"],
        "nodes": [
            {
                "node_key": "start",
                "node_type": "start",
                "name": "Start",
                "position_x": 100,
                "position_y": 100,
            },
            {
                "node_key": "receive_goods",
                "node_type": "task",
                "name": "Receive Goods",
                "config": {
                    "title": "Physical Goods Receipt",
                    "task_type": "verification",
                    "assignee_role": "warehouse_clerk",
                },
                "position_x": 300,
                "position_y": 100,
            },
            {
                "node_key": "three_way_match",
                "node_type": "task",
                "name": "Three-Way Match",
                "config": {
                    "title": "Match PO, Receipt, Invoice",
                    "task_type": "verification",
                    "assignee_role": "ap_clerk",
                },
                "position_x": 500,
                "position_y": 100,
            },
            {
                "node_key": "check_discrepancy",
                "node_type": "condition",
                "name": "Check for Discrepancies",
                "config": {
                    "expression": {
                        "or": [
                            {"field": "match.discrepancy_found", "op": "=", "value": True},
                            {"field": "match.discrepancy_found", "op": "=", "value": False},
                        ]
                    }
                },
                "position_x": 700,
                "position_y": 100,
            },
            {
                "node_key": "resolve_discrepancy",
                "node_type": "task",
                "name": "Resolve Discrepancy",
                "config": {
                    "title": "Investigate and Resolve Discrepancy",
                    "task_type": "investigation",
                    "assignee_role": "ap_specialist",
                },
                "position_x": 900,
                "position_y": 50,
            },
            {
                "node_key": "accept_delivery",
                "node_type": "approval",
                "name": "Accept Delivery",
                "config": {
                    "title": "Approve Delivery Acceptance",
                    "strategy": "all_required",
                    "required_approver_roles": ["warehouse_manager"],
                },
                "position_x": 900,
                "position_y": 150,
            },
            {
                "node_key": "create_grn",
                "node_type": "task",
                "name": "Create Goods Receipt Note",
                "config": {
                    "title": "Create GRN and Update Inventory",
                    "task_type": "data_entry",
                    "assignee_role": "warehouse_clerk",
                },
                "position_x": 1100,
                "position_y": 100,
            },
            {
                "node_key": "end",
                "node_type": "end",
                "name": "End",
                "position_x": 1300,
                "position_y": 100,
            },
        ],
        "transitions": [
            {"from_node_key": "start", "to_node_key": "receive_goods"},
            {"from_node_key": "receive_goods", "to_node_key": "three_way_match"},
            {"from_node_key": "three_way_match", "to_node_key": "check_discrepancy"},
            {
                "from_node_key": "check_discrepancy",
                "to_node_key": "resolve_discrepancy",
                "condition": "match.discrepancy_found == true",
            },
            {
                "from_node_key": "check_discrepancy",
                "to_node_key": "accept_delivery",
                "condition": "match.discrepancy_found == false",
            },
            {"from_node_key": "resolve_discrepancy", "to_node_key": "accept_delivery"},
            {"from_node_key": "accept_delivery", "to_node_key": "create_grn"},
            {"from_node_key": "create_grn", "to_node_key": "end"},
        ],
    },
}


def get_template(template_code: str) -> dict[str, Any] | None:
    """Get a system template by code."""
    return SYSTEM_TEMPLATES.get(template_code)


def list_templates() -> list[dict[str, Any]]:
    """List all available system templates."""
    return [
        {
            "code": code,
            "name": tmpl["name"],
            "description": tmpl["description"],
            "category": tmpl["category"],
            "tags": tmpl["tags"],
        }
        for code, tmpl in SYSTEM_TEMPLATES.items()
    ]

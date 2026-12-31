from __future__ import annotations

from unittest.mock import Mock
from uuid import uuid4

from invoicetruth.db.document_repository import DocumentRepository


def test_document_id_lookup_always_includes_organization_scope() -> None:
    session = Mock()
    result = Mock()
    result.scalar_one_or_none.return_value = None
    session.execute.return_value = result
    document_id = uuid4()
    organization_id = uuid4()

    assert (
        DocumentRepository(session).get_by_id(document_id, organization_id=organization_id) is None
    )

    statement = session.execute.call_args.args[0]
    compiled = str(statement)
    assert "documents.id =" in compiled
    assert "documents.organization_id =" in compiled
    assert statement.compile().params["organization_id_1"] == organization_id

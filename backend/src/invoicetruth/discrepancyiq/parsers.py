"""DiscrepancyIQ Data Parsers.

P12-006 — Financial Data Normalization & Cross-Module Data Integration
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from decimal import Decimal
from io import StringIO
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ParsedRecord(BaseModel):
    """A parsed record from a data source."""

    model_config = ConfigDict(extra="allow")

    source_type: str
    source_id: str | None = None
    record_type: str
    data: dict[str, Any]
    extracted_at: datetime = Field(default_factory=datetime.now)
    parser_version: str = "1.0"
    checksum: str | None = None


class ParseResult(BaseModel):
    """Result of parsing a data source."""

    records: list[ParsedRecord]
    total_records: int
    successful: int
    failed: int
    errors: list[dict[str, Any]] = []
    parsing_duration_ms: float = 0.0


class DiscrepancyIQParser(BaseModel):
    """Base parser for DiscrepancyIQ data sources."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def parse(self, content: bytes | str, source_type: str) -> ParseResult:
        """Parse content and return structured records."""
        raise NotImplementedError

    def _create_record(
        self,
        source_type: str,
        source_id: str | None,
        record_type: str,
        data: dict[str, Any],
    ) -> ParsedRecord:
        return ParsedRecord(
            source_type=source_type,
            source_id=source_id,
            record_type=record_type,
            data=data,
        )


def _decode_bytes(content: bytes, preferred_encoding: str = "utf-8") -> str:
    """Decode bytes handling UTF-8 BOM and UTF-16 LE/BE BOMs cleanly (DIQ-001)."""
    if content.startswith(b"\xef\xbb\xbf"):
        return content.decode("utf-8-sig")
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16")
    for encoding in (preferred_encoding, "utf-8-sig", "utf-16", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


class CSVParser(DiscrepancyIQParser):
    """CSV parser for discrepancy data."""

    delimiter: str = ","
    encoding: str = "utf-8"
    has_header: bool = True
    skip_empty_rows: bool = True

    def parse(self, content: bytes | str, source_type: str = "csv") -> ParseResult:
        start_time = datetime.now()
        records = []
        errors = []
        successful = 0
        failed = 0

        if isinstance(content, bytes):
            content = _decode_bytes(content, self.encoding)

        reader = csv.DictReader(StringIO(content), delimiter=self.delimiter)

        for row_num, row in enumerate(reader, start=1):
            try:
                if self.skip_empty_rows and not any(row.values()):
                    continue

                # Normalize keys
                normalized = {
                    k.strip().lower(): v.strip() if isinstance(v, str) else v
                    for k, v in row.items()
                }

                record = self._create_record(
                    source_type=source_type,
                    source_id=f"row_{row_num}",
                    record_type="csv_row",
                    data=normalized,
                )
                records.append(record)
                successful += 1

            except Exception as e:
                failed += 1
                errors.append(
                    {
                        "row": row_num,
                        "error": str(e),
                        "data": row if isinstance(row, dict) else str(row),
                    }
                )

        duration_ms = (datetime.now() - start_time).total_seconds() * 1000

        return ParseResult(
            records=records,
            total_records=successful + failed,
            successful=successful,
            failed=failed,
            errors=errors,
            parsing_duration_ms=duration_ms,
        )


class JSONParser(DiscrepancyIQParser):
    """JSON parser for discrepancy data."""

    def parse(self, content: bytes | str, source_type: str = "json") -> ParseResult:
        start_time = datetime.now()
        records = []
        errors = []
        successful = 0
        failed = 0

        if isinstance(content, bytes):
            content = content.decode("utf-8")

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            return ParseResult(
                records=[],
                total_records=0,
                successful=0,
                failed=1,
                errors=[{"error": f"JSON decode error: {e}"}],
                parsing_duration_ms=0,
            )

        if isinstance(data, list):
            items = data
        elif isinstance(data, dict) and "records" in data:
            items = data["records"]
        elif isinstance(data, dict):
            items = [data]
        else:
            items = []

        for idx, item in enumerate(items):
            try:
                if not isinstance(item, dict):
                    raise ValueError(f"Expected dict, got {type(item)}")

                record = self._create_record(
                    source_type=source_type,
                    source_id=item.get("id", f"item_{idx}"),
                    record_type=item.get("type", "json_record"),
                    data=item,
                )
                records.append(record)
                successful += 1

            except Exception as e:
                failed += 1
                errors.append(
                    {
                        "index": idx,
                        "error": str(e),
                        "data": item,
                    }
                )

        duration_ms = (datetime.now() - start_time).total_seconds() * 1000

        return ParseResult(
            records=records,
            total_records=successful + failed,
            successful=successful,
            failed=failed,
            errors=errors,
            parsing_duration_ms=duration_ms,
        )


class NormalizedFinancialData(BaseModel):
    """Normalized financial data for cross-module comparison."""

    model_config = ConfigDict(extra="allow")

    # Core identifiers
    organization_id: UUID
    source_module: str  # purchaseverify, deliveryproof, paymatch, entitylink, truthocr
    source_entity_type: str
    source_entity_id: UUID

    # Financial data
    amount: Decimal | None = None
    currency: str | None = None
    exchange_rate: Decimal | None = None

    # Dates
    transaction_date: datetime | None = None
    value_date: datetime | None = None
    due_date: datetime | None = None

    # References
    reference_number: str | None = None
    external_reference: str | None = None
    purchase_order_number: str | None = None
    invoice_number: str | None = None

    # Parties
    supplier_entity_id: UUID | None = None
    customer_entity_id: UUID | None = None
    counterparty_name: str | None = None

    # Status
    status: str | None = None

    # Metadata
    raw_data: dict[str, Any] = Field(default_factory=dict)
    extracted_at: datetime = Field(default_factory=datetime.now)


def normalize_financial_data(
    source_module: str,
    source_data: dict[str, Any],
    organization_id: UUID,
) -> NormalizedFinancialData:
    """Normalize financial data from any source module to a common format."""
    return NormalizedFinancialData(
        organization_id=organization_id,
        source_module=source_module,
        source_entity_type=source_data.get("entity_type", "unknown"),
        source_entity_id=UUID(source_data["id"]) if source_data.get("id") else None,
        amount=Decimal(str(source_data["amount"])) if source_data.get("amount") else None,
        currency=source_data.get("currency", "USD"),
        transaction_date=datetime.fromisoformat(source_data["date"])
        if source_data.get("date")
        else None,
        reference_number=source_data.get("reference"),
        external_reference=source_data.get("external_reference"),
        purchase_order_number=source_data.get("purchase_order_number"),
        invoice_number=source_data.get("invoice_number"),
        supplier_entity_id=UUID(source_data["supplier_id"])
        if source_data.get("supplier_id")
        else None,
        customer_entity_id=UUID(source_data["customer_id"])
        if source_data.get("customer_id")
        else None,
        counterparty_name=source_data.get("counterparty_name"),
        status=source_data.get("status"),
        raw_data=source_data,
    )


def get_parser_for_file(filename: str, content_type: str | None = None) -> DiscrepancyIQParser:
    """Get appropriate parser based on file extension or content type."""
    ext = filename.lower().split(".")[-1] if "." in filename else ""

    if ext == "csv":
        return CSVParser()
    elif ext in ("json", "jsonl"):
        return JSONParser()
    elif content_type:
        if "csv" in content_type:
            return CSVParser()
        elif "json" in content_type:
            return JSONParser()

    # Default to CSV
    return CSVParser()


def parse_discrepancy_data(
    content: bytes | str,
    filename: str,
    content_type: str | None = None,
) -> ParseResult:
    """Parse discrepancy data from file content."""
    parser = get_parser_for_file(filename, content_type)
    return parser.parse(content)

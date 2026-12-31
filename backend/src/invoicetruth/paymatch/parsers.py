"""Bank statement parsers for multiple formats.

P11-013 through P11-017 — Bank Statement Parsing & Normalization Engine

Supports: CSV, OFX, QIF, CAMT.053, PDF (via TruthOCR), manual entry.
"""

from __future__ import annotations

import csv
import io
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from lxml import etree

from invoicetruth.paymatch.schemas import (
    BankTransactionCreate,
    BankTransactionDirection,
)


@dataclass
class ParsedTransaction:
    """Normalized transaction from any parser."""

    transaction_date: datetime
    value_date: datetime | None
    description: str
    reference: str | None
    counterparty_name: str | None
    counterparty_account: str | None
    direction: BankTransactionDirection
    amount: Decimal
    currency: str
    running_balance: Decimal | None
    raw_data: dict[str, Any]


@dataclass
class ParseResult:
    """Result of parsing a bank statement."""

    transactions: list[ParsedTransaction]
    statement_info: dict[str, Any]
    errors: list[str]
    warnings: list[str]


class BankStatementParser(ABC):
    """Abstract base class for bank statement parsers."""

    @abstractmethod
    def parse(self, content: bytes, filename: str) -> ParseResult:
        """Parse statement content and return normalized transactions."""
        pass

    @abstractmethod
    def can_parse(self, filename: str, content: bytes) -> bool:
        """Check if this parser can handle the file."""
        pass

    def _normalize_amount(self, value: str, currency: str = "") -> Decimal:
        """Normalize amount string to Decimal."""
        # Remove currency symbols, spaces, commas
        cleaned = re.sub(r"[^\d\.\-\+,]", "", value)
        # Handle European format (1.234,56) vs US (1,234.56)
        if "," in cleaned and "." in cleaned:
            # Both present - last one is decimal separator
            if cleaned.rfind(",") > cleaned.rfind("."):
                # European: 1.234,56
                cleaned = cleaned.replace(".", "").replace(",", ".")
            else:
                # US: 1,234.56
                cleaned = cleaned.replace(",", "")
        elif "," in cleaned:
            # Could be European decimal or thousands separator
            # If only one comma and 2-3 digits after, treat as decimal
            parts = cleaned.split(",")
            if len(parts) == 2 and len(parts[1]) <= 3:
                cleaned = cleaned.replace(",", ".")
            else:
                cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(",", "")

        try:
            return Decimal(cleaned).quantize(Decimal("0.0001"))
        except InvalidOperation:
            raise ValueError(f"Invalid amount format: {value}") from None

    def _normalize_date(self, value: str, formats: list[str] | None = None) -> datetime:
        """Parse date string with multiple format attempts."""
        default_formats = [
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%m/%d/%Y",
            "%d.%m.%Y",
            "%Y%m%d",
            "%d-%m-%Y",
            "%d %b %Y",
            "%d %B %Y",
            "%b %d, %Y",
            "%B %d, %Y",
        ]
        formats = formats or default_formats

        for fmt in formats:
            try:
                return datetime.strptime(value.strip(), fmt).replace(tzinfo=UTC)
            except ValueError:
                continue
        raise ValueError(f"Unable to parse date: {value}")

    def _determine_direction(
        self,
        debit_col: str | None,
        credit_col: str | None,
        amount: Decimal,
        description: str = "",
    ) -> BankTransactionDirection:
        """Determine transaction direction from columns or amount sign."""
        if debit_col and credit_col:
            # Both columns present
            debit_val = self._normalize_amount(debit_col) if debit_col.strip() else Decimal("0")
            credit_val = self._normalize_amount(credit_col) if credit_col.strip() else Decimal("0")
            if debit_val > 0:
                return BankTransactionDirection.DEBIT
            if credit_val > 0:
                return BankTransactionDirection.CREDIT
        # Single amount column - use sign
        if amount < 0:
            return BankTransactionDirection.DEBIT
        # Check description for clues
        desc_lower = description.lower()
        if any(
            w in desc_lower for w in ["withdrawal", "debit", "payment", "charge", "fee", "purchase"]
        ):
            return BankTransactionDirection.DEBIT
        if any(
            w in desc_lower
            for w in ["deposit", "credit", "refund", "interest", "dividend", "salary"]
        ):
            return BankTransactionDirection.CREDIT
        return BankTransactionDirection.DEBIT if amount > 0 else BankTransactionDirection.CREDIT


class CSVParser(BankStatementParser):
    """Parse CSV bank statements with flexible column mapping."""

    # Common column name patterns
    DATE_COLUMNS = [
        "date",
        "transaction date",
        "posting date",
        "value date",
        "booking date",
        "datum",
    ]
    DESCRIPTION_COLUMNS = [
        "description",
        "details",
        "narrative",
        "memo",
        "particulars",
        "transaction details",
        "beschreibung",
    ]
    REFERENCE_COLUMNS = [
        "reference",
        "ref",
        "transaction ref",
        "utr",
        "reference number",
        "referenz",
    ]
    COUNTERPARTY_COLUMNS = [
        "counterparty",
        "payee",
        "payer",
        "name",
        "beneficiary",
        "originator",
        "empfaenger",
        "auftraggeber",
    ]
    COUNTERPARTY_ACCOUNT_COLUMNS = [
        "counterparty account",
        "account",
        "iban",
        "account number",
        "konto",
        "iban",
    ]
    DEBIT_COLUMNS = ["debit", "withdrawal", "out", "amount debit", "soll", "abgang"]
    CREDIT_COLUMNS = ["credit", "deposit", "in", "amount credit", "haben", "zugang"]
    AMOUNT_COLUMNS = ["amount", "transaction amount", "value", "betrag"]
    BALANCE_COLUMNS = ["balance", "running balance", "available balance", "saldo", "kontostand"]
    CURRENCY_COLUMNS = ["currency", "ccy", "curr", "waehrung"]

    def can_parse(self, filename: str, content: bytes) -> bool:
        if not filename.lower().endswith(".csv"):
            return False
        try:
            content.decode("utf-8")
            return True
        except UnicodeDecodeError:
            try:
                content.decode("latin-1")
                return True
            except UnicodeDecodeError:
                return False

    def parse(self, content: bytes, filename: str) -> ParseResult:
        # Try multiple encodings
        text = None
        for encoding in ["utf-8", "utf-8-sig", "latin-1", "cp1252"]:
            try:
                text = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue

        if text is None:
            return ParseResult(
                transactions=[],
                statement_info={},
                errors=["Unable to decode CSV file"],
                warnings=[],
            )

        # Sniff delimiter
        try:
            sample = text[:1024]
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel

        reader = csv.DictReader(io.StringIO(text), dialect=dialect)
        if not reader.fieldnames:
            return ParseResult(
                transactions=[],
                statement_info={},
                errors=["CSV has no headers"],
                warnings=[],
            )

        # Normalize column names
        col_map = self._map_columns(reader.fieldnames)

        transactions = []
        errors = []
        warnings = []
        currencies_found = set()
        dates = []

        for row_num, row in enumerate(reader, start=2):  # 1-indexed + header
            try:
                txn = self._parse_row(row, col_map, row_num)
                if txn:
                    transactions.append(txn)
                    currencies_found.add(txn.currency)
                    dates.append(txn.transaction_date)
            except Exception as e:
                errors.append(f"Row {row_num}: {str(e)}")

        # Statement metadata
        statement_info = {
            "currency": currencies_found.pop() if len(currencies_found) == 1 else "MULTI",
            "transaction_count": len(transactions),
            "date_range": {
                "start": min(dates).isoformat() if dates else None,
                "end": max(dates).isoformat() if dates else None,
            }
            if dates
            else None,
        }

        if len(currencies_found) > 1:
            warnings.append(f"Multiple currencies detected: {', '.join(currencies_found)}")

        return ParseResult(
            transactions=transactions,
            statement_info=statement_info,
            errors=errors,
            warnings=warnings,
        )

    def _map_columns(self, fieldnames: list[str]) -> dict[str, str | None]:
        """Map CSV columns to standard fields."""
        normalized = {self._normalize_col_name(f): f for f in fieldnames}

        def find_col(patterns: list[str]) -> str | None:
            for pattern in patterns:
                for norm, orig in normalized.items():
                    if pattern in norm:
                        return orig
            return None

        return {
            "date": find_col(self.DATE_COLUMNS),
            "value_date": find_col(["value date", "posting date", "booking date", "valuta"]),
            "description": find_col(self.DESCRIPTION_COLUMNS),
            "reference": find_col(self.REFERENCE_COLUMNS),
            "counterparty": find_col(self.COUNTERPARTY_COLUMNS),
            "counterparty_account": find_col(self.COUNTERPARTY_ACCOUNT_COLUMNS),
            "debit": find_col(self.DEBIT_COLUMNS),
            "credit": find_col(self.CREDIT_COLUMNS),
            "amount": find_col(self.AMOUNT_COLUMNS),
            "balance": find_col(self.BALANCE_COLUMNS),
            "currency": find_col(self.CURRENCY_COLUMNS),
        }

    def _normalize_col_name(self, name: str) -> str:
        return re.sub(r"[^a-z0-9]", "", name.lower())

    def _parse_row(self, row: dict, col_map: dict, row_num: int) -> ParsedTransaction | None:
        # Date (required)
        date_col = col_map.get("date")
        if not date_col or not row.get(date_col, "").strip():
            raise ValueError("Missing required date column")
        transaction_date = self._normalize_date(row[date_col])

        # Value date (optional)
        value_date = None
        value_date_col = col_map.get("value_date")
        if value_date_col and row.get(value_date_col, "").strip():
            value_date = self._normalize_date(row[value_date_col])

        # Description (required)
        desc_col = col_map.get("description")
        if not desc_col or not row.get(desc_col, "").strip():
            raise ValueError("Missing required description column")
        description = row[desc_col].strip()

        # Reference (optional)
        reference = None
        ref_col = col_map.get("reference")
        if ref_col and row.get(ref_col, "").strip():
            reference = row[ref_col].strip()

        # Counterparty (optional)
        counterparty_name = None
        cp_col = col_map.get("counterparty")
        if cp_col and row.get(cp_col, "").strip():
            counterparty_name = row[cp_col].strip()

        counterparty_account = None
        cpa_col = col_map.get("counterparty_account")
        if cpa_col and row.get(cpa_col, "").strip():
            counterparty_account = row[cpa_col].strip()

        # Amount and direction
        debit_col = col_map.get("debit")
        credit_col = col_map.get("credit")
        amount_col = col_map.get("amount")

        debit_val = row.get(debit_col, "").strip() if debit_col else ""
        credit_val = row.get(credit_col, "").strip() if credit_col else ""
        amount_val = row.get(amount_col, "").strip() if amount_col else ""

        if debit_val or credit_val:
            # Separate debit/credit columns
            debit_amt = self._normalize_amount(debit_val) if debit_val else Decimal("0")
            credit_amt = self._normalize_amount(credit_val) if credit_val else Decimal("0")
            amount = debit_amt if debit_amt > 0 else credit_amt
            direction = (
                BankTransactionDirection.DEBIT if debit_amt > 0 else BankTransactionDirection.CREDIT
            )
        elif amount_val:
            # Single amount column - normalize and determine direction from sign
            raw_amount = self._normalize_amount(amount_val)
            if raw_amount < 0:
                direction = BankTransactionDirection.DEBIT
                amount = abs(raw_amount)
            else:
                direction = self._determine_direction(
                    debit_val, credit_val, raw_amount, description
                )
                amount = raw_amount
        else:
            raise ValueError("No amount column found")

        # Currency
        currency = "USD"  # default
        currency_col = col_map.get("currency")
        if currency_col and row.get(currency_col, "").strip():
            currency = row[currency_col].strip().upper()
        elif amount_val:
            # Try to extract from amount string
            currency_match = re.search(r"([A-Z]{3})", amount_val)
            if currency_match:
                currency = currency_match.group(1)

        # Running balance (optional)
        running_balance = None
        balance_col = col_map.get("balance")
        if balance_col and row.get(balance_col, "").strip():
            running_balance = self._normalize_amount(row[balance_col])

        return ParsedTransaction(
            transaction_date=transaction_date,
            value_date=value_date,
            description=description,
            reference=reference,
            counterparty_name=counterparty_name,
            counterparty_account=counterparty_account,
            direction=direction,
            amount=amount,
            currency=currency,
            running_balance=running_balance,
            raw_data=dict(row),
        )


class OFXParser(BankStatementParser):
    """Parse OFX (Open Financial Exchange) bank statements."""

    def can_parse(self, filename: str, content: bytes) -> bool:
        if not filename.lower().endswith((".ofx", ".qfx")):
            return False
        try:
            text = content.decode("utf-8", errors="ignore")
            return "OFX" in text[:500] or "<OFX>" in text[:500]
        except Exception:
            return False

    def parse(self, content: bytes, filename: str) -> ParseResult:
        try:
            text = content.decode("utf-8", errors="ignore")
            # OFX may have SGML header before XML
            xml_start = text.find("<OFX>")
            if xml_start == -1:
                xml_start = text.find("<?xml")
            if xml_start > 0:
                text = text[xml_start:]

            root = etree.fromstring(text.encode("utf-8"))
        except Exception as e:
            return ParseResult(
                transactions=[],
                statement_info={},
                errors=[f"Failed to parse OFX: {str(e)}"],
                warnings=[],
            )

        # Extract namespace - OFX may or may not use namespaces
        ns = {"ofx": "http://ofx.net/types/2003/04"}

        transactions = []
        errors = []
        warnings = []
        currencies = set()
        dates = []

        # Find bank transactions (try with namespace first, then without)
        stmts = root.xpath("//ofx:STMTTRN", namespaces=ns)
        if not stmts:
            # Try without namespace
            stmts = root.xpath("//STMTTRN")

        for stmt in stmts:
            try:
                txn = self._parse_ofx_transaction(stmt)
                if txn:
                    transactions.append(txn)
                    currencies.add(txn.currency)
                    dates.append(txn.transaction_date)
            except Exception as e:
                errors.append(f"Transaction parse error: {str(e)}")

        # Statement info from LEDGERBAL or similar (try both)
        statement_info = self._extract_statement_info(root, ns)
        if not statement_info:
            statement_info = self._extract_statement_info(root, {})

        if len(currencies) > 1:
            warnings.append(f"Multiple currencies: {', '.join(currencies)}")

        return ParseResult(
            transactions=transactions,
            statement_info=statement_info,
            errors=errors,
            warnings=warnings,
        )

    def _parse_ofx_transaction(self, elem) -> ParsedTransaction | None:
        # OFX transaction fields
        dtposted = elem.findtext("DTPOSTED")
        dtuser = elem.findtext("DTUSER")
        trntype = elem.findtext("TRNTYPE")
        trnamt = elem.findtext("TRNAMT")
        fitid = elem.findtext("FITID")
        name = elem.findtext("NAME")
        memo = elem.findtext("MEMO")
        refnum = elem.findtext("REFNUM")

        if not dtposted or not trnamt:
            return None

        # Parse date: YYYYMMDDHHMMSS or YYYYMMDD
        transaction_date = self._parse_ofx_date(dtposted)
        value_date = self._parse_ofx_date(dtuser) if dtuser else None

        amount = Decimal(trnamt).quantize(Decimal("0.0001"))
        direction = (
            BankTransactionDirection.DEBIT if amount < 0 else BankTransactionDirection.CREDIT
        )
        amount = abs(amount)

        # Description
        description = name or memo or trntype or "OFX Transaction"

        # Reference
        reference = fitid or refnum

        # Counterparty
        counterparty_name = name
        counterparty_account = None

        # Currency (from parent or default)
        currency = "USD"

        return ParsedTransaction(
            transaction_date=transaction_date,
            value_date=value_date,
            description=description,
            reference=reference,
            counterparty_name=counterparty_name,
            counterparty_account=counterparty_account,
            direction=direction,
            amount=amount,
            currency=currency,
            running_balance=None,
            raw_data={
                "trntype": trntype,
                "fitid": fitid,
                "refnum": refnum,
            },
        )

    def _parse_ofx_date(self, date_str: str) -> datetime:
        """Parse OFX date format."""
        # OFX: YYYYMMDDHHMMSS[.mmm][:TZ] or YYYYMMDD
        date_str = date_str.strip()
        if len(date_str) >= 14:
            return datetime.strptime(date_str[:14], "%Y%m%d%H%M%S").replace(tzinfo=UTC)
        elif len(date_str) >= 8:
            return datetime.strptime(date_str[:8], "%Y%m%d").replace(tzinfo=UTC)
        raise ValueError(f"Invalid OFX date: {date_str}")

    def _extract_statement_info(self, root, ns: dict) -> dict:
        info = {}
        # Try to get account info (with namespace)
        for acct in root.xpath("//ofx:BANKACCTFROM", namespaces=ns):
            info["account_id"] = acct.findtext("ACCTID")
            info["account_type"] = acct.findtext("ACCTTYPE")
            info["bank_id"] = acct.findtext("BANKID")
            break
        # Try without namespace if not found
        if not info.get("account_id"):
            for acct in root.xpath("//BANKACCTFROM"):
                info["account_id"] = acct.findtext("ACCTID")
                info["account_type"] = acct.findtext("ACCTTYPE")
                info["bank_id"] = acct.findtext("BANKID")
                break

        # Currency
        for curdef in root.xpath("//ofx:CURDEF", namespaces=ns):
            info["currency"] = curdef.text
            break
        if not info.get("currency"):
            for curdef in root.xpath("//CURDEF"):
                info["currency"] = curdef.text
                break

        # Balance
        for bal in root.xpath("//ofx:LEDGERBAL", namespaces=ns):
            info["ledger_balance"] = bal.findtext("BALAMT")
            info["balance_date"] = (
                self._parse_ofx_date(bal.findtext("DTASOF")).isoformat()
                if bal.findtext("DTASOF")
                else None
            )
            break
        if not info.get("ledger_balance"):
            for bal in root.xpath("//LEDGERBAL"):
                info["ledger_balance"] = bal.findtext("BALAMT")
                info["balance_date"] = (
                    self._parse_ofx_date(bal.findtext("DTASOF")).isoformat()
                    if bal.findtext("DTASOF")
                    else None
                )
                break

        return info


class QIFParser(BankStatementParser):
    """Parse QIF (Quicken Interchange Format) bank statements."""

    def can_parse(self, filename: str, content: bytes) -> bool:
        if not filename.lower().endswith(".qif"):
            return False
        try:
            text = content.decode("utf-8", errors="ignore")
            return text.strip().startswith("!Type:")
        except Exception:
            return False

    def parse(self, content: bytes, filename: str) -> ParseResult:
        try:
            text = content.decode("utf-8", errors="ignore")
        except Exception as e:
            return ParseResult(
                transactions=[],
                statement_info={},
                errors=[f"Failed to decode QIF: {str(e)}"],
                warnings=[],
            )

        transactions = []
        errors = []
        warnings = []
        currencies = set()
        dates = []

        # Split by transaction records (each ends with ^)
        lines = text.split("\n")
        current_txn = {}
        account_type = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if line.startswith("!Type:"):
                account_type = line[6:]
                continue

            if line == "^":
                # End of transaction
                if current_txn:
                    try:
                        txn = self._parse_qif_transaction(current_txn)
                        if txn:
                            transactions.append(txn)
                            currencies.add(txn.currency)
                            dates.append(txn.transaction_date)
                    except Exception as e:
                        errors.append(f"Transaction parse error: {str(e)}")
                    current_txn = {}
                continue

            # QIF fields: D=date, T=amount, P=payee, M=memo, N=num/check#, L=category, $=balance
            if len(line) >= 2:
                field = line[0]
                value = line[1:].strip()
                if field in current_txn:
                    current_txn[field] += "\n" + value
                else:
                    current_txn[field] = value

        # Handle last transaction if no trailing ^
        if current_txn:
            try:
                txn = self._parse_qif_transaction(current_txn)
                if txn:
                    transactions.append(txn)
                    currencies.add(txn.currency)
                    dates.append(txn.transaction_date)
            except Exception as e:
                errors.append(f"Transaction parse error: {str(e)}")

        if len(currencies) > 1:
            warnings.append(f"Multiple currencies: {', '.join(currencies)}")

        return ParseResult(
            transactions=transactions,
            statement_info={"account_type": account_type},
            errors=errors,
            warnings=warnings,
        )

    def _parse_qif_transaction(self, txn: dict) -> ParsedTransaction | None:
        # Date (required)
        date_str = txn.get("D", "").split("\n")[0]
        if not date_str:
            return None

        # QIF date format: MM/DD/YYYY or MM/DD/YY
        try:
            if len(date_str.split("/")[-1]) == 2:
                transaction_date = datetime.strptime(date_str, "%m/%d/%y").replace(tzinfo=UTC)
            else:
                transaction_date = datetime.strptime(date_str, "%m/%d/%Y").replace(tzinfo=UTC)
        except ValueError:
            return None

        # Amount (required)
        amount_str = txn.get("T", "").split("\n")[0]
        if not amount_str:
            return None

        amount = self._normalize_amount(amount_str)
        direction = (
            BankTransactionDirection.DEBIT if amount < 0 else BankTransactionDirection.CREDIT
        )
        amount = abs(amount)

        # Description from payee and memo
        payee = txn.get("P", "").split("\n")[0]
        memo = txn.get("M", "").split("\n")[0]
        description = payee or memo or "QIF Transaction"

        # Reference from check number
        reference = txn.get("N", "").split("\n")[0] or None

        # Counterparty
        counterparty_name = payee
        counterparty_account = None

        # Currency
        currency = "USD"

        # Running balance
        running_balance = None
        balance_str = txn.get("$", "").split("\n")[0]
        if balance_str:
            try:
                running_balance = self._normalize_amount(balance_str)
            except Exception:
                pass

        return ParsedTransaction(
            transaction_date=transaction_date,
            value_date=None,
            description=description,
            reference=reference,
            counterparty_name=counterparty_name,
            counterparty_account=counterparty_account,
            direction=direction,
            amount=amount,
            currency=currency,
            running_balance=running_balance,
            raw_data=txn,
        )


class CAMTParser(BankStatementParser):
    """Parse CAMT.053 (ISO 20022) bank statements."""

    def can_parse(self, filename: str, content: bytes) -> bool:
        if not filename.lower().endswith((".xml", ".camt")):
            return False
        try:
            text = content.decode("utf-8", errors="ignore")
            return (
                "camt.053" in text[:1000]
                or "Document" in text[:100]
                and "BkToCstmrStmt" in text[:1000]
            )
        except Exception:
            return False

    def parse(self, content: bytes, filename: str) -> ParseResult:
        try:
            root = etree.fromstring(content)
        except Exception as e:
            return ParseResult(
                transactions=[],
                statement_info={},
                errors=[f"Failed to parse CAMT XML: {str(e)}"],
                warnings=[],
            )

        # CAMT namespaces
        ns = {
            "camt": "urn:iso:std:iso:20022:tech:xsd:camt.053.001.02",
            "iso": "urn:iso:std:iso:20022:tech:xsd:camt.053.001.02",
        }

        transactions = []
        errors = []
        warnings = []
        currencies = set()
        dates = []

        # Find all Ntry (entries) in the statement
        for ntry in root.xpath("//camt:Ntry", namespaces=ns):
            try:
                for txn in self._parse_camt_entry(ntry, ns):
                    if txn:
                        transactions.append(txn)
                        currencies.add(txn.currency)
                        dates.append(txn.transaction_date)
            except Exception as e:
                errors.append(f"Entry parse error: {str(e)}")

        # Statement metadata
        statement_info = self._extract_camt_info(root, ns)

        if len(currencies) > 1:
            warnings.append(f"Multiple currencies: {', '.join(currencies)}")

        return ParseResult(
            transactions=transactions,
            statement_info=statement_info,
            errors=errors,
            warnings=warnings,
        )

    def _parse_camt_entry(self, ntry, ns: dict) -> list[ParsedTransaction]:
        """Parse a CAMT entry (may contain multiple transactions)."""
        results = []

        # Entry-level info
        bookg_date = ntry.findtext("camt:BookgDt/camt:Dt", namespaces=ns)
        val_dt = ntry.findtext("camt:ValDt/camt:Dt", namespaces=ns)
        amt_elem = ntry.find("camt:Amt", namespaces=ns)
        cdt_dbt = ntry.findtext("camt:CdtDbtInd", namespaces=ns)
        status = ntry.findtext("camt:Sts", namespaces=ns)

        if status and status != "BOOK":
            return results  # Skip non-booked entries

        if amt_elem is None:
            return results

        entry_amount = Decimal(amt_elem.text or "0").quantize(Decimal("0.0001"))
        entry_currency = amt_elem.get("Ccy", "USD")
        entry_direction = (
            BankTransactionDirection.CREDIT if cdt_dbt == "CRDT" else BankTransactionDirection.DEBIT
        )

        entry_date = self._parse_camt_date(bookg_date) if bookg_date else datetime.now(UTC)
        value_date = self._parse_camt_date(val_dt) if val_dt else None

        # Transaction details
        for ntry_dtls in ntry.xpath("camt:NtryDtls", namespaces=ns):
            for tx_dtls in ntry_dtls.xpath("camt:TxDtls", namespaces=ns):
                try:
                    txn = self._parse_camt_transaction_details(
                        tx_dtls,
                        ns,
                        entry_date,
                        value_date,
                        entry_amount,
                        entry_currency,
                        entry_direction,
                    )
                    if txn:
                        results.append(txn)
                except Exception:
                    continue

        # If no transaction details, create one from entry
        if not results:
            txn = ParsedTransaction(
                transaction_date=entry_date,
                value_date=value_date,
                description="CAMT Entry",
                reference=None,
                counterparty_name=None,
                counterparty_account=None,
                direction=entry_direction,
                amount=abs(entry_amount),
                currency=entry_currency,
                running_balance=None,
                raw_data={},
            )
            results.append(txn)

        return results

    def _parse_camt_transaction_details(
        self,
        tx_dtls,
        ns: dict,
        entry_date: datetime,
        value_date: datetime | None,
        entry_amount: Decimal,
        entry_currency: str,
        entry_direction: BankTransactionDirection,
    ) -> ParsedTransaction | None:
        # References
        refs = tx_dtls.xpath("camt:Refs", namespaces=ns)
        msg_id = refs[0].findtext("camt:MsgId", namespaces=ns) if refs else None
        acct_svcr_ref = refs[0].findtext("camt:AcctSvcrRef", namespaces=ns) if refs else None
        end_to_end_id = refs[0].findtext("camt:EndToEndId", namespaces=ns) if refs else None
        tx_id = refs[0].findtext("camt:TxId", namespaces=ns) if refs else None

        # Amount (may differ from entry)
        amt_dtls = tx_dtls.find("camt:AmtDtls", namespaces=ns)
        txn_amount = entry_amount
        txn_currency = entry_currency
        if amt_dtls is not None:
            inst_amt = amt_dtls.find("camt:InstdAmt", namespaces=ns)
            if inst_amt is not None:
                txn_amount = Decimal(inst_amt.text or "0").quantize(Decimal("0.0001"))
                txn_currency = inst_amt.get("Ccy", entry_currency)

        # Related parties
        rltd_pts = tx_dtls.find("camt:RltdPties", namespaces=ns)
        counterparty_name = None
        counterparty_account = None
        if rltd_pts is not None:
            # Try creditor (for debits) or debtor (for credits)
            if entry_direction == BankTransactionDirection.DEBIT:
                cdtr = rltd_pts.find("camt:Cdtr", namespaces=ns)
                if cdtr is not None:
                    nm = cdtr.find("camt:Nm", namespaces=ns)
                    if nm is not None and nm.text:
                        counterparty_name = nm.text
                    acct = cdtr.find("camt:Acct/camt:Id/camt:IBAN", namespaces=ns)
                    if acct is None:
                        acct = cdtr.find("camt:Acct/camt:Id/camt:Othr/camt:Id", namespaces=ns)
                    if acct is not None and acct.text:
                        counterparty_account = acct.text
            else:
                dbtr = rltd_pts.find("camt:Dbtr", namespaces=ns)
                if dbtr is not None:
                    nm = dbtr.find("camt:Nm", namespaces=ns)
                    if nm is not None and nm.text:
                        counterparty_name = nm.text
                    acct = dbtr.find("camt:Acct/camt:Id/camt:IBAN", namespaces=ns)
                    if acct is None:
                        acct = dbtr.find("camt:Acct/camt:Id/camt:Othr/camt:Id", namespaces=ns)
                    if acct is not None and acct.text:
                        counterparty_account = acct.text

        # Remittance information
        rmt_inf = tx_dtls.find("camt:RmtInf", namespaces=ns)
        description_parts = []
        if rmt_inf is not None:
            ustrd = rmt_inf.findall("camt:Ustrd", namespaces=ns)
            for u in ustrd:
                if u.text:
                    description_parts.append(u.text)
            strd = rmt_inf.find("camt:Strd", namespaces=ns)
            if strd is not None:
                cdtr_ref = strd.find("camt:CdtrRefInf/camt:Ref", namespaces=ns)
                if cdtr_ref is not None and cdtr_ref.text:
                    description_parts.append(cdtr_ref.text)

        description = " ".join(description_parts) if description_parts else "CAMT Transaction"

        # Reference priority: EndToEndId > TxId > AcctSvcrRef > MsgId
        reference = end_to_end_id or tx_id or acct_svcr_ref or msg_id

        return ParsedTransaction(
            transaction_date=entry_date,
            value_date=value_date,
            description=description[:500],  # Limit length
            reference=reference,
            counterparty_name=counterparty_name,
            counterparty_account=counterparty_account,
            direction=entry_direction,
            amount=abs(txn_amount),
            currency=txn_currency,
            running_balance=None,
            raw_data={
                "msg_id": msg_id,
                "end_to_end_id": end_to_end_id,
                "tx_id": tx_id,
            },
        )

    def _parse_camt_date(self, date_str: str) -> datetime:
        """Parse CAMT date format (YYYY-MM-DD)."""
        return datetime.strptime(date_str[:10], "%Y-%m-%d").replace(tzinfo=UTC)

    def _extract_camt_info(self, root, ns: dict) -> dict:
        info = {}
        # Statement identification
        stmt = root.find(".//camt:Stmt", namespaces=ns)
        if stmt is not None:
            info["statement_id"] = stmt.findtext("camt:Id", namespaces=ns)
            info["creation_date"] = stmt.findtext("camt:CreDtTm", namespaces=ns)
            info["from_date"] = stmt.findtext("camt:FrToDt/camt:FrDtTm", namespaces=ns)
            info["to_date"] = stmt.findtext("camt:FrToDt/camt:ToDtTm", namespaces=ns)

        # Account
        acct = root.find(".//camt:Acct", namespaces=ns)
        if acct is not None:
            info["account_iban"] = acct.findtext("camt:Id/camt:IBAN", namespaces=ns)
            info["account_currency"] = acct.findtext("camt:Ccy", namespaces=ns)
            info["account_owner"] = acct.findtext("camt:Ownr/camt:Nm", namespaces=ns)

        # Balances
        for bal in root.xpath(".//camt:Bal", namespaces=ns):
            bal_type = bal.findtext("camt:Tp/camt:CdOrPrtry/camt:Cd", namespaces=ns)
            bal_amt = bal.find("camt:Amt", namespaces=ns)
            if bal_amt is not None:
                info[f"balance_{bal_type}"] = {
                    "amount": bal_amt.text,
                    "currency": bal_amt.get("Ccy"),
                    "date": bal.findtext("camt:Dt/camt:Dt", namespaces=ns),
                }

        return info


class ManualParser(BankStatementParser):
    """Parser for manually entered transactions (JSON array)."""

    def can_parse(self, filename: str, content: bytes) -> bool:
        if not filename.lower().endswith(".json"):
            return False
        try:
            import json

            data = json.loads(content.decode("utf-8"))
            return isinstance(data, list)
        except Exception:
            return False

    def parse(self, content: bytes, filename: str) -> ParseResult:
        import json

        try:
            data = json.loads(content.decode("utf-8"))
        except Exception as e:
            return ParseResult(
                transactions=[],
                statement_info={},
                errors=[f"Invalid JSON: {str(e)}"],
                warnings=[],
            )

        if not isinstance(data, list):
            return ParseResult(
                transactions=[],
                statement_info={},
                errors=["Expected JSON array of transactions"],
                warnings=[],
            )

        transactions = []
        errors = []
        warnings = []
        currencies = set()
        dates = []

        for idx, item in enumerate(data):
            try:
                txn = self._parse_manual_transaction(item, idx)
                if txn:
                    transactions.append(txn)
                    currencies.add(txn.currency)
                    dates.append(txn.transaction_date)
            except Exception as e:
                errors.append(f"Transaction {idx}: {str(e)}")

        return ParseResult(
            transactions=transactions,
            statement_info={"source": "manual"},
            errors=errors,
            warnings=warnings,
        )

    def _parse_manual_transaction(self, item: dict, idx: int) -> ParsedTransaction:
        """Parse a manually entered transaction."""
        # Required fields
        transaction_date = self._normalize_date(item["transaction_date"])
        description = str(item["description"]).strip()
        amount = Decimal(str(item["amount"])).quantize(Decimal("0.0001"))
        currency = str(item.get("currency", "USD")).upper()

        # Optional fields
        value_date = None
        if item.get("value_date"):
            value_date = self._normalize_date(item["value_date"])

        reference = item.get("reference")
        counterparty_name = item.get("counterparty_name")
        counterparty_account = item.get("counterparty_account")
        direction = BankTransactionDirection(item.get("direction", "debit"))

        running_balance = None
        if item.get("running_balance"):
            running_balance = Decimal(str(item["running_balance"])).quantize(Decimal("0.0001"))

        return ParsedTransaction(
            transaction_date=transaction_date,
            value_date=value_date,
            description=description,
            reference=reference,
            counterparty_name=counterparty_name,
            counterparty_account=counterparty_account,
            direction=direction,
            amount=abs(amount),
            currency=currency,
            running_balance=running_balance,
            raw_data=item,
        )


# Parser registry
_PARSERS: list[BankStatementParser] = [
    CSVParser(),
    OFXParser(),
    QIFParser(),
    CAMTParser(),
    ManualParser(),
]


def get_parser_for_file(filename: str, content: bytes) -> BankStatementParser | None:
    """Auto-detect and return appropriate parser for a file."""
    for parser in _PARSERS:
        if parser.can_parse(filename, content):
            return parser
    return None


def parse_bank_statement(content: bytes, filename: str) -> ParseResult:
    """Parse a bank statement file using auto-detected parser."""
    parser = get_parser_for_file(filename, content)
    if not parser:
        return ParseResult(
            transactions=[],
            statement_info={},
            errors=[f"No parser found for file: {filename}"],
            warnings=[],
        )
    return parser.parse(content, filename)


def parsed_to_schema(
    transactions: list[ParsedTransaction],
    bank_statement_id: UUID,
) -> list[BankTransactionCreate]:
    """Convert parsed transactions to API schema."""
    return [
        BankTransactionCreate(
            bank_statement_id=bank_statement_id,
            transaction_date=txn.transaction_date,
            value_date=txn.value_date,
            description=txn.description,
            reference=txn.reference,
            counterparty_name=txn.counterparty_name,
            counterparty_account=txn.counterparty_account,
            direction=txn.direction,
            amount=txn.amount,
            currency=txn.currency,
            running_balance=txn.running_balance,
        )
        for txn in transactions
    ]

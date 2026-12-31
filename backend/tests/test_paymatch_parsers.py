"""Tests for PayMatch bank statement parsers.

P11-013 through P11-017 — Parser tests for CSV, OFX, QIF, CAMT, manual.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from invoicetruth.paymatch.parsers import (
    CAMTParser,
    CSVParser,
    ManualParser,
    OFXParser,
    QIFParser,
    parse_bank_statement,
    parsed_to_schema,
)


class TestCSVParser:
    """Test CSV bank statement parsing."""

    def test_parse_simple_csv(self):
        csv_content = b"""Date,Description,Amount,Currency,Reference
2024-01-15,Payment to Supplier A,-1000.00,USD,REF001
2024-01-16,Deposit from Customer B,2500.00,USD,REF002
2024-01-17,Bank Fee,-25.00,USD,FEE001"""

        result = parse_bank_statement(csv_content, "statement.csv")

        assert len(result.errors) == 0
        assert len(result.transactions) == 3

        # Check first transaction (debit)
        txn1 = result.transactions[0]
        assert txn1.transaction_date == datetime(2024, 1, 15, tzinfo=UTC)
        assert txn1.description == "Payment to Supplier A"
        assert txn1.amount == Decimal("1000.00")
        assert txn1.direction.value == "debit"
        assert txn1.currency == "USD"
        assert txn1.reference == "REF001"

        # Check second transaction (credit)
        txn2 = result.transactions[1]
        assert txn2.amount == Decimal("2500.00")
        assert txn2.direction.value == "credit"

    def test_parse_csv_with_european_format(self):
        # Use semicolon delimiter for European format (comma in amounts)
        csv_content = b"""Datum;Beschreibung;Betrag;Waehrung
15.01.2024;Zahlung an Lieferant;-1.000,00;EUR
16.01.2024;Einzahlung Kunde;2.500,00;EUR"""

        result = parse_bank_statement(csv_content, "statement.csv")

        assert len(result.errors) == 0
        assert len(result.transactions) == 2

        txn1 = result.transactions[0]
        assert txn1.amount == Decimal("1000.00")
        assert txn1.currency == "EUR"

    def test_parse_csv_with_separate_debit_credit_columns(self):
        csv_content = b"""Date,Description,Debit,Credit,Currency,Ref
2024-01-15,Payment out,1000.00,,USD,OUT001
2024-01-16,Payment in,,2500.00,USD,IN001"""

        result = parse_bank_statement(csv_content, "statement.csv")

        assert len(result.errors) == 0
        assert len(result.transactions) == 2

        assert result.transactions[0].direction.value == "debit"
        assert result.transactions[0].amount == Decimal("1000.00")

        assert result.transactions[1].direction.value == "credit"
        assert result.transactions[1].amount == Decimal("2500.00")

    def test_parse_csv_with_balance_column(self):
        csv_content = b"""Date,Description,Amount,Balance,Currency
2024-01-15,Payment,-1000.00,9000.00,USD
2024-01-16,Deposit,500.00,9500.00,USD"""

        result = parse_bank_statement(csv_content, "statement.csv")

        assert len(result.errors) == 0
        assert len(result.transactions) == 2
        assert result.transactions[0].running_balance == Decimal("9000.00")
        assert result.transactions[1].running_balance == Decimal("9500.00")

    def test_parse_csv_missing_required_columns(self):
        csv_content = b"""Description,Amount
Payment to Supplier,-1000.00"""

        result = parse_bank_statement(csv_content, "statement.csv")

        assert len(result.errors) > 0
        assert "Missing required date column" in result.errors[0]


class TestOFXParser:
    """Test OFX bank statement parsing."""

    def test_parse_ofx_basic(self):
        ofx_content = b"""OFXHEADER:100
DATA:OFXSGML
VERSION:102
SECURITY:NONE
ENCODING:USASCII
CHARSET:1252
COMPRESSION:NONE
OLDFILEUID:NONE
NEWFILEUID:NONE
<OFX>
<SIGNONMSGSRSV1>
<SONRS>
<STATUS><CODE>0</CODE><SEVERITY>INFO</SEVERITY></STATUS>
<DTSERVER>20240115120000</DTSERVER>
<LANGUAGE>ENG</LANGUAGE>
</SONRS>
</SIGNONMSGSRSV1>
<BANKMSGSRSV1>
<STMTTRNRS>
<TRNUID>1</TRNUID>
<STATUS><CODE>0</CODE><SEVERITY>INFO</SEVERITY></STATUS>
<STMTRS>
<CURDEF>USD</CURDEF>
<BANKACCTFROM>
<BANKID>123456789</BANKID>
<ACCTID>987654321</ACCTID>
<ACCTTYPE>CHECKING</ACCTTYPE>
</BANKACCTFROM>
<BANKTRANLIST>
<DTSTART>20240101</DTSTART>
<DTEND>20240131</DTEND>
<STMTTRN>
<TRNTYPE>DEBIT</TRNTYPE>
<DTPOSTED>20240115120000</DTPOSTED>
<TRNAMT>-1000.00</TRNAMT>
<FITID>REF001</FITID>
<NAME>Supplier A</NAME>
<MEMO>Invoice payment</MEMO>
</STMTTRN>
<STMTTRN>
<TRNTYPE>CREDIT</TRNTYPE>
<DTPOSTED>20240116120000</DTPOSTED>
<TRNAMT>2500.00</TRNAMT>
<FITID>REF002</FITID>
<NAME>Customer B</NAME>
<MEMO>Invoice payment</MEMO>
</STMTTRN>
</BANKTRANLIST>
<LEDGERBAL>
<BALAMT>10000.00</BALAMT>
<DTASOF>20240131120000</DTASOF>
</LEDGERBAL>
</STMTRS>
</STMTTRNRS>
</BANKMSGSRSV1>
</OFX>"""

        result = parse_bank_statement(ofx_content, "statement.ofx")

        assert len(result.errors) == 0
        assert len(result.transactions) == 2

        txn1 = result.transactions[0]
        assert txn1.amount == Decimal("1000.00")
        assert txn1.direction.value == "debit"
        assert txn1.reference == "REF001"
        assert txn1.counterparty_name == "Supplier A"

        txn2 = result.transactions[1]
        assert txn2.amount == Decimal("2500.00")
        assert txn2.direction.value == "credit"

        # Check statement info
        assert result.statement_info.get("currency") == "USD"
        assert result.statement_info.get("account_id") == "987654321"


class TestQIFParser:
    """Test QIF bank statement parsing."""

    def test_parse_qif_basic(self):
        qif_content = b"""!Type:Bank
D01/15/2024
T-1000.00
PSupplier A
MInvoice payment
NREF001
^
D01/16/2024
T2500.00
PCustomer B
MInvoice payment
NREF002
^"""

        result = parse_bank_statement(qif_content, "statement.qif")

        assert len(result.errors) == 0
        assert len(result.transactions) == 2

        txn1 = result.transactions[0]
        assert txn1.transaction_date == datetime(2024, 1, 15, tzinfo=UTC)
        assert txn1.amount == Decimal("1000.00")
        assert txn1.direction.value == "debit"
        assert txn1.counterparty_name == "Supplier A"
        assert txn1.reference == "REF001"

        txn2 = result.transactions[1]
        assert txn2.amount == Decimal("2500.00")
        assert txn2.direction.value == "credit"


class TestCAMTParser:
    """Test CAMT.053 bank statement parsing."""

    def test_parse_camt_basic(self):
        camt_content = b"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.02">
<BkToCstmrStmt>
<GrpHdr>
<MsgId>STMT001</MsgId>
<CreDtTm>2024-01-31T12:00:00</CreDtTm>
</GrpHdr>
<Stmt>
<Id>STMT001</Id>
<CreDtTm>2024-01-31T12:00:00</CreDtTm>
<FrToDt>
<FrDtTm>2024-01-01T00:00:00</FrDtTm>
<ToDtTm>2024-01-31T23:59:59</ToDtTm>
</FrToDt>
<Acct>
<Id><IBAN>DE89370400440532013000</IBAN></Id>
<Ccy>EUR</Ccy>
<Ownr><Nm>Test Company</Nm></Ownr>
</Acct>
<Bal>
<Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp>
<Amt Ccy="EUR">10000.00</Amt>
<Dt><Dt>2024-01-01</Dt></Dt>
</Bal>
<Bal>
<Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp>
<Amt Ccy="EUR">11500.00</Amt>
<Dt><Dt>2024-01-31</Dt></Dt>
</Bal>
<Ntry>
<Amt Ccy="EUR">1000.00</Amt>
<CdtDbtInd>CRDT</CdtDbtInd>
<Sts>BOOK</Sts>
<BookgDt><Dt>2024-01-15</Dt></BookgDt>
<ValDt><Dt>2024-01-15</Dt></ValDt>
<NtryDtls>
<TxDtls>
<Refs>
<MsgId>MSG001</MsgId>
<AcctSvcrRef>REF001</AcctSvcrRef>
<EndToEndId>E2E001</EndToEndId>
</Refs>
<AmtDtls><InstdAmt Ccy="EUR">1000.00</InstdAmt></AmtDtls>
<RltdPties>
<Dbtr><Nm>Customer A</Nm><Acct><Id><IBAN>DE1234567890</IBAN></Id></Acct></Dbtr>
</RltdPties>
<RmtInf><Ustrd>Invoice INV-001</Ustrd></RmtInf>
</TxDtls>
</NtryDtls>
</Ntry>
<Ntry>
<Amt Ccy="EUR">-500.00</Amt>
<CdtDbtInd>DBIT</CdtDbtInd>
<Sts>BOOK</Sts>
<BookgDt><Dt>2024-01-16</Dt></BookgDt>
<ValDt><Dt>2024-01-16</Dt></ValDt>
<NtryDtls>
<TxDtls>
<Refs><AcctSvcrRef>REF002</AcctSvcrRef></Refs>
<AmtDtls><InstdAmt Ccy="EUR">500.00</InstdAmt></AmtDtls>
<RltdPties>
<Cdtr><Nm>Supplier B</Nm><Acct><Id><IBAN>DE0987654321</IBAN></Id></Acct></Cdtr>
</RltdPties>
<RmtInf><Ustrd>Invoice INV-002</Ustrd></RmtInf>
</TxDtls>
</NtryDtls>
</Ntry>
</Stmt>
</BkToCstmrStmt>
</Document>"""

        result = parse_bank_statement(camt_content, "statement.xml")

        assert len(result.errors) == 0
        assert len(result.transactions) == 2

        txn1 = result.transactions[0]
        assert txn1.amount == Decimal("1000.00")
        assert txn1.direction.value == "credit"
        assert txn1.currency == "EUR"
        assert txn1.counterparty_name == "Customer A"
        assert txn1.counterparty_account == "DE1234567890"
        assert txn1.reference == "E2E001"

        txn2 = result.transactions[1]
        assert txn2.amount == Decimal("500.00")
        assert txn2.direction.value == "debit"
        assert txn2.counterparty_name == "Supplier B"

        # Check statement info
        assert result.statement_info.get("account_iban") == "DE89370400440532013000"
        assert result.statement_info.get("account_currency") == "EUR"


class TestManualParser:
    """Test manual JSON transaction parsing."""

    def test_parse_manual_json(self):
        json_content = b"""[
  {
    "transaction_date": "2024-01-15",
    "description": "Manual payment",
    "amount": 1000.00,
    "currency": "USD",
    "direction": "debit",
    "reference": "MAN001",
    "counterparty_name": "Test Supplier",
    "value_date": "2024-01-16",
    "running_balance": 9000.00
  },
  {
    "transaction_date": "2024-01-16",
    "description": "Manual deposit",
    "amount": 2500.00,
    "currency": "USD",
    "direction": "credit"
  }
]"""

        result = parse_bank_statement(json_content, "transactions.json")

        assert len(result.errors) == 0
        assert len(result.transactions) == 2

        txn1 = result.transactions[0]
        assert txn1.amount == Decimal("1000.00")
        assert txn1.direction.value == "debit"
        assert txn1.reference == "MAN001"
        assert txn1.value_date == datetime(2024, 1, 16, tzinfo=UTC)
        assert txn1.running_balance == Decimal("9000.00")

        txn2 = result.transactions[1]
        assert txn2.amount == Decimal("2500.00")
        assert txn2.direction.value == "credit"


class TestParsedToSchema:
    """Test conversion to API schema."""

    def test_convert_parsed_transactions(self):
        from uuid import uuid4

        from invoicetruth.paymatch.parsers import BankTransactionDirection, ParsedTransaction

        parsed = [
            ParsedTransaction(
                transaction_date=datetime(2024, 1, 15, tzinfo=UTC),
                value_date=datetime(2024, 1, 16, tzinfo=UTC),
                description="Test payment",
                reference="REF001",
                counterparty_name="Supplier A",
                counterparty_account="DE123456789",
                direction=BankTransactionDirection.DEBIT,
                amount=Decimal("1000.00"),
                currency="USD",
                running_balance=Decimal("9000.00"),
                raw_data={},
            )
        ]

        statement_id = uuid4()
        schemas = parsed_to_schema(parsed, statement_id)

        assert len(schemas) == 1
        schema = schemas[0]
        assert schema.description == "Test payment"
        assert schema.amount == Decimal("1000.00")
        assert schema.direction == BankTransactionDirection.DEBIT
        assert schema.currency == "USD"
        assert schema.counterparty_name == "Supplier A"
        assert schema.bank_statement_id == statement_id


class TestParserAutoDetection:
    """Test automatic parser detection."""

    def test_detect_csv(self):
        from invoicetruth.paymatch.parsers import get_parser_for_file

        parser = get_parser_for_file("statement.csv", b"Date,Amount\n2024-01-15,100.00")
        assert isinstance(parser, CSVParser)

    def test_detect_ofx(self):
        from invoicetruth.paymatch.parsers import get_parser_for_file

        parser = get_parser_for_file("statement.ofx", b"OFXHEADER:100\n<OFX>")
        assert isinstance(parser, OFXParser)

    def test_detect_qif(self):
        from invoicetruth.paymatch.parsers import get_parser_for_file

        parser = get_parser_for_file("statement.qif", b"!Type:Bank\nD01/15/2024\nT100.00\n^")
        assert isinstance(parser, QIFParser)

    def test_detect_camt(self):
        from invoicetruth.paymatch.parsers import get_parser_for_file

        parser = get_parser_for_file(
            "statement.xml",
            b'<?xml version="1.0"?><Document '
            b'xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.02">',
        )
        assert isinstance(parser, CAMTParser)

    def test_detect_manual(self):
        from invoicetruth.paymatch.parsers import get_parser_for_file

        parser = get_parser_for_file(
            "transactions.json",
            b'[{"transaction_date":"2024-01-15","description":"Test","amount":100,"currency":"USD"}]',
        )
        assert isinstance(parser, ManualParser)

    def test_unknown_format(self):
        from invoicetruth.paymatch.parsers import get_parser_for_file

        parser = get_parser_for_file("statement.txt", b"some text")
        assert parser is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

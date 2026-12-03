
from types import SimpleNamespace

from app.services.analysis import check_document_type


def make_invoice(document_type="INVOICE", amount_ht=100):
    return SimpleNamespace(
        document_type=document_type,
        amount_ht=amount_ht,
    )


def test_positive_invoice():
    findings = check_document_type(make_invoice("INVOICE", 100))

    assert findings[0]["status"] == "PASS"


def test_negative_invoice():
    findings = check_document_type(make_invoice("INVOICE", -500))

    assert findings[0]["status"] == "ANOMALY"


def test_negative_credit_note():
    findings = check_document_type(make_invoice("CREDIT_NOTE", -500))

    assert findings[0]["status"] == "PASS"


def test_positive_credit_note():
    findings = check_document_type(make_invoice("CREDIT_NOTE", 500))

    assert findings[0]["status"] == "REVIEW"


def test_zero_credit_note():
    findings = check_document_type(make_invoice("CREDIT_NOTE", 0))

    assert findings[0]["status"] == "PASS"


def test_missing_amount_ht():
    findings = check_document_type(make_invoice("INVOICE", None))

    assert findings[0]["status"] == "NOT_CHECKED"


def test_unknown_document_type():
    findings = check_document_type(make_invoice("UNKNOWN", 100))

    assert findings[0]["status"] == "NOT_CHECKED"

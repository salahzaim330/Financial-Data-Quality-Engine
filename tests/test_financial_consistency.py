from types import SimpleNamespace

from app.services.analysis import check_financial_consistency


def make_invoice(amount_ht=1000, vat_rate=20, vat_amount=200, amount_ttc=1200):
    return SimpleNamespace(
        amount_ht=amount_ht,
        vat_rate=vat_rate,
        vat_amount=vat_amount,
        amount_ttc=amount_ttc,
    )


def test_financial_values_are_consistent():
    findings = check_financial_consistency(make_invoice())

    assert len(findings) == 2
    assert all(f["status"] == "PASS" for f in findings)


def test_vat_amount_mismatch():
    invoice = make_invoice(vat_amount=100)

    findings = check_financial_consistency(invoice)

    assert findings[0]["status"] == "ANOMALY"
    assert findings[1]["status"] == "PASS"


def test_ttc_mismatch():
    invoice = make_invoice(amount_ttc=1250)

    findings = check_financial_consistency(invoice)

    assert findings[0]["status"] == "PASS"
    assert findings[1]["status"] == "ANOMALY"


def test_difference_within_tolerance():
    invoice = make_invoice(amount_ttc=1200.01)

    findings = check_financial_consistency(invoice)

    assert all(f["status"] == "PASS" for f in findings)


def test_missing_vat_rate():
    invoice = make_invoice(vat_rate=None)

    findings = check_financial_consistency(invoice)

    assert findings[0]["status"] == "NOT_CHECKED"
    assert findings[1]["status"] == "PASS"


def test_missing_amount_ht():
    invoice = make_invoice(amount_ht=None)

    findings = check_financial_consistency(invoice)

    assert all(f["status"] == "NOT_CHECKED" for f in findings)

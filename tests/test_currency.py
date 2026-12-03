
from types import SimpleNamespace

from app.services.analysis import check_currency


def make_invoice(currency="EUR", contract_currency="EUR"):
    return SimpleNamespace(
        currency=currency,
        contract_currency=contract_currency,
    )


def test_same_currency():
    findings = check_currency(make_invoice())

    assert len(findings) == 1
    assert findings[0]["status"] == "PASS"


def test_different_currency():
    findings = check_currency(
        make_invoice(currency="USD", contract_currency="EUR")
    )

    assert findings[0]["status"] == "ANOMALY"


def test_missing_currency():
    findings = check_currency(make_invoice(currency=None))

    assert findings[0]["status"] == "NOT_CHECKED"


def test_missing_contract_currency():
    findings = check_currency(make_invoice(contract_currency=None))

    assert findings[0]["status"] == "NOT_CHECKED"


def test_currency_comparison_is_case_insensitive():
    findings = check_currency(
        make_invoice(currency="eur", contract_currency="EUR")
    )

    assert findings[0]["status"] == "PASS"

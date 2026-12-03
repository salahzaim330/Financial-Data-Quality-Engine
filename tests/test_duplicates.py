
from types import SimpleNamespace

from app.services.analysis import check_duplicates


def make_invoice(invoice_id, erp, entity="FR01", supplier="SUP100"):
    return SimpleNamespace(
        invoice_id=invoice_id,
        erp=erp,
        legal_entity=entity,
        supplier_id=supplier,
    )


def test_inter_erp_duplicate():
    invoices = [
        make_invoice("FAC-001", "SAP"),
        make_invoice("FAC-001", "SAGE"),
    ]

    findings = check_duplicates(invoices)

    assert len(findings) == 2
    assert all(f["status"] == "ANOMALY" for f in findings)
    assert all(f["duplicate_type"] == "INTER_ERP" for f in findings)
    assert all(f["erp_sources"] == ["SAGE", "SAP"] for f in findings)


def test_intra_erp_duplicate():
    invoices = [
        make_invoice("FAC-001", "SAP"),
        make_invoice("FAC-001", "SAP"),
    ]

    findings = check_duplicates(invoices)

    assert len(findings) == 2
    assert all(f["duplicate_type"] == "INTRA_ERP" for f in findings)


def test_different_legal_entities_are_not_duplicates():
    invoices = [
        make_invoice("FAC-001", "SAP", entity="FR01"),
        make_invoice("FAC-001", "SAP", entity="FR02"),
    ]

    findings = check_duplicates(invoices)

    assert findings == []


def test_different_suppliers_are_not_duplicates():
    invoices = [
        make_invoice("FAC-001", "SAP", supplier="SUP100"),
        make_invoice("FAC-001", "SAP", supplier="SUP200"),
    ]

    findings = check_duplicates(invoices)

    assert findings == []


def test_invoice_id_normalization():
    invoices = [
        make_invoice(" fac-001 ", "SAP"),
        make_invoice("FAC-001", "SAGE"),
    ]

    findings = check_duplicates(invoices)

    assert len(findings) == 2
    assert all(f["duplicate_type"] == "INTER_ERP" for f in findings)


def test_missing_composite_key():
    invoices = [
        make_invoice("FAC-001", "SAP", entity=""),
    ]

    findings = check_duplicates(invoices)

    assert len(findings) == 1
    assert findings[0]["status"] == "NOT_CHECKED"

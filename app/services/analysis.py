
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app.schemas.invoice import Invoice


RULE_VERSION = "1.0"
TOLERANCE = Decimal("0.02")
CENT = Decimal("0.01")


def to_decimal(value):
    """Convertit une valeur numérique en Decimal sans calcul flottant."""
    if value is None:
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def money(value):
    """Arrondit un montant à deux décimales."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def format_amount(value):
    """Prépare un montant pour le résultat JSON."""
    if value is None:
        return None
    return format(money(value), ".2f")


def create_finding(
    invoice,
    rule_id,
    status,
    explanation,
    expected=None,
    observed=None,
    severity=None,
    **extra
):
    """Construit un constat standardisé."""

    finding = {
        # Les contrôles peuvent être appelés indépendamment avec des objets
        # légers (par exemple SimpleNamespace dans les tests).
        "invoice_id": getattr(invoice, "invoice_id", None),
        "rule_id": rule_id,
        "status": status,
        "severity": severity,
        "expected": expected,
        "observed": observed,
        "explanation": explanation,
        "erp": getattr(invoice, "erp", None),
        "rule_version": RULE_VERSION,
    }

    finding.update(extra)
    return finding


# ==========================================================
# RULE 1 : DUPLICATE DETECTION
# ==========================================================

def check_duplicates(invoices):
    """
    Detects intra-ERP and inter-ERP duplicates.

    Comparison key:
    (normalized invoice_id, legal_entity, supplier_id)
    """

    groups = defaultdict(list)
    findings = []

    for invoice in invoices:

        normalized_id = (invoice.invoice_id or "").strip().upper()
        legal_entity = (invoice.legal_entity or "").strip()
        supplier_id = (invoice.supplier_id or "").strip()

        if not normalized_id or not legal_entity or not supplier_id:
            findings.append(
                create_finding(
                    invoice,
                    "DUPLICATE_CHECK",
                    "NOT_CHECKED",
                    "Impossible de vérifier les doublons : "
                    "la clé composite est incomplète.",
                )
            )
            continue

        key = (normalized_id, legal_entity, supplier_id)
        groups[key].append(invoice)

    for key, group in groups.items():

        if len(group) <= 1:
            continue

        erp_sources = sorted({
            (invoice.erp or "").strip()
            for invoice in group
        })

        if len(erp_sources) > 1:
            duplicate_type = "INTER_ERP"
            explanation = (
                "Doublon potentiel : la même clé composite "
                "est présente dans plusieurs ERP."
            )
        else:
            duplicate_type = "INTRA_ERP"
            explanation = (
                "Doublon potentiel : la même clé composite "
                "est répétée dans un seul ERP."
            )

        for invoice in group:
            findings.append(
                create_finding(
                    invoice,
                    "DUPLICATE_CHECK",
                    "ANOMALY",
                    explanation,
                    expected="Une seule occurrence de la clé composite",
                    observed=f"{len(group)} occurrences",
                    severity="HIGH",
                    duplicate_type=duplicate_type,
                    erp_sources=erp_sources,
                )
            )

    return findings


# ==========================================================
# RULE 2 : HT / VAT / TTC CONSISTENCY
# ==========================================================

def check_financial_consistency(invoice):
    findings = []

    amount_ht = to_decimal(invoice.amount_ht)
    vat_rate = to_decimal(invoice.vat_rate)
    vat_amount = to_decimal(invoice.vat_amount)
    amount_ttc = to_decimal(invoice.amount_ttc)

    # Check 1: VAT = HT * VAT rate / 100

    if amount_ht is None or vat_rate is None or vat_amount is None:

        findings.append(
            create_finding(
                invoice,
                "VAT_AMOUNT_CHECK",
                "NOT_CHECKED",
                "Contrôle TVA impossible : un ou plusieurs "
                "champs nécessaires sont manquants.",
                expected=None,
                observed=format_amount(vat_amount),
            )
        )

    else:

        expected_vat = money(
            amount_ht * vat_rate / Decimal("100")
        )

        observed_vat = money(vat_amount)

        difference = abs(expected_vat - observed_vat)

        if difference > TOLERANCE:
            status = "ANOMALY"
            severity = "HIGH"
            explanation = (
                "Le montant de TVA déclaré ne correspond "
                "pas au montant calculé."
            )
        else:
            status = "PASS"
            severity = None
            explanation = (
                "Le montant de TVA est cohérent avec le HT "
                "et le taux de TVA."
            )

        findings.append(
            create_finding(
                invoice,
                "VAT_AMOUNT_CHECK",
                status,
                explanation,
                expected=format_amount(expected_vat),
                observed=format_amount(observed_vat),
                severity=severity,
            )
        )

    # Check 2: TTC = HT + VAT amount

    if amount_ht is None or vat_amount is None or amount_ttc is None:

        findings.append(
            create_finding(
                invoice,
                "TTC_AMOUNT_CHECK",
                "NOT_CHECKED",
                "Contrôle TTC impossible : un ou plusieurs "
                "champs nécessaires sont manquants.",
                expected=None,
                observed=format_amount(amount_ttc),
            )
        )

    else:

        # Le contrôle TTC reste indépendant du contrôle du montant de TVA :
        # si le taux est disponible, utilise la TVA recalculée. Sinon, utilise
        # le montant déclaré afin de pouvoir tout de même vérifier le TTC.
        ttc_vat = (
            money(amount_ht * vat_rate / Decimal("100"))
            if vat_rate is not None
            else money(vat_amount)
        )
        expected_ttc = money(amount_ht + ttc_vat)
        observed_ttc = money(amount_ttc)

        difference = abs(expected_ttc - observed_ttc)

        if difference > TOLERANCE:
            status = "ANOMALY"
            severity = "HIGH"
            explanation = (
                "Le montant TTC ne correspond pas à la somme "
                "du HT et de la TVA."
            )
        else:
            status = "PASS"
            severity = None
            explanation = (
                "Le montant TTC est cohérent avec le HT "
                "et le montant de TVA."
            )

        findings.append(
            create_finding(
                invoice,
                "TTC_AMOUNT_CHECK",
                status,
                explanation,
                expected=format_amount(expected_ttc),
                observed=format_amount(observed_ttc),
                severity=severity,
            )
        )

    return findings


# ==========================================================
# RULE 3 : CURRENCY CONSISTENCY
# ==========================================================

def check_currency(invoice):

    currency = (
        invoice.currency.strip().upper()
        if invoice.currency and invoice.currency.strip()
        else None
    )

    contract_currency = (
        invoice.contract_currency.strip().upper()
        if invoice.contract_currency
        and invoice.contract_currency.strip()
        else None
    )

    if currency is None:

        return [
            create_finding(
                invoice,
                "CURRENCY_CHECK",
                "NOT_CHECKED",
                "La devise de la facture est manquante. "
                "La comparaison contractuelle est impossible.",
                expected=contract_currency,
                observed=None,
            )
        ]

    if contract_currency is None:

        return [
            create_finding(
                invoice,
                "CURRENCY_CHECK",
                "NOT_CHECKED",
                "La devise contractuelle est manquante. "
                "Le contrôle contractuel est impossible.",
                expected=None,
                observed=currency,
            )
        ]

    if currency != contract_currency:

        return [
            create_finding(
                invoice,
                "CURRENCY_CHECK",
                "ANOMALY",
                "La devise de la facture est différente "
                "de la devise du contrat.",
                expected=contract_currency,
                observed=currency,
                severity="HIGH",
            )
        ]

    return [
        create_finding(
            invoice,
            "CURRENCY_CHECK",
            "PASS",
            "La devise de la facture correspond "
            "à la devise contractuelle.",
            expected=contract_currency,
            observed=currency,
        )
    ]


# ==========================================================
# RULE 4 : INVOICE / CREDIT NOTE
# ==========================================================

def check_document_type(invoice):

    raw_document_type = getattr(invoice, "document_type", None)
    document_type = raw_document_type.strip().upper() if raw_document_type else ""

    amount_ht = to_decimal(invoice.amount_ht)

    if amount_ht is None:

        return [
            create_finding(
                invoice,
                "DOCUMENT_TYPE_CHECK",
                "NOT_CHECKED",
                "Contrôle impossible : le montant HT est manquant.",
                observed=None,
            )
        ]

    if document_type == "INVOICE":

        if amount_ht < 0:
            status = "ANOMALY"
            severity = "HIGH"
            explanation = (
                "Une facture de type INVOICE possède "
                "un montant HT négatif."
            )
        else:
            status = "PASS"
            severity = None
            explanation = (
                "Le montant HT est cohérent avec "
                "le type INVOICE."
            )

    elif document_type == "CREDIT_NOTE":

        if amount_ht < 0:
            status = "PASS"
            severity = None
            explanation = (
                "Le montant HT négatif est autorisé "
                "pour un avoir."
            )

        elif amount_ht > 0:
            status = "REVIEW"
            severity = "MEDIUM"
            explanation = (
                "Un avoir possède un montant HT positif. "
                "Une vérification humaine est recommandée."
            )

        else:
            status = "PASS"
            severity = None
            explanation = (
                "Le montant HT nul est accepté dans cet exercice."
            )

    else:
        status = "NOT_CHECKED"
        severity = None
        explanation = (
            f"Contrôle impossible : type de document "
            f"inconnu ({document_type!r})."
        )

    return [
        create_finding(
            invoice,
            "DOCUMENT_TYPE_CHECK",
            status,
            explanation,
            expected=document_type,
            observed=format_amount(amount_ht),
            severity=severity,
        )
    ]


# ==========================================================
# MAIN ANALYSIS SERVICE
# ==========================================================

def analyze_batch(invoices: list[Invoice]) -> dict:
    """
    Runs all four deterministic business controls.
    """

    findings = []

    # Rule 1: duplicate detection on the entire batch
    findings.extend(check_duplicates(invoices))

    # Rules 2, 3 and 4: checks on each invoice
    for invoice in invoices:

        findings.extend(
            check_financial_consistency(invoice)
        )

        findings.extend(
            check_currency(invoice)
        )

        findings.extend(
            check_document_type(invoice)
        )

    return {
        "analyzed_count": len(invoices),
        "findings": findings,
    }

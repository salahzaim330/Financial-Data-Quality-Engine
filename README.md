# Financial Data Quality Engine

API REST de contrôle déterministe des factures, basée sur Python, FastAPI et Pydantic.

## Installation

Prérequis : Python 3.11+ et `pip`. Créez et activez un environnement virtuel, puis installez les dépendances de développement :

```bash
python -m venv .venv
# Windows : .venv\Scripts\Activate.ps1
# Linux/macOS : source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Pour l'API seule, installez `requirements.txt`.

## Lancement

```bash
uvicorn app.main:app --reload
```

URL locale : `http://127.0.0.1:8000`. Documentation : `/docs` et `/redoc`.

## Endpoints

- `GET /health` : retourne `{"status":"ok"}`.
- `POST /analyze` : reçoit `{"invoices": [...]}`. Champs requis : `invoice_id`, `erp`, `legal_entity`, `supplier_id`, `document_type`. Les champs textes requis sont nettoyés des espaces et doivent rester non vides. Champs facultatifs : `currency`, `contract_currency`, `amount_ht`, `vat_rate`, `vat_amount`, `amount_ttc`. Montants et taux sont validés en `Decimal`.

La réponse comprend `analyzed_count` et `findings`. Statuts : `PASS`, `ANOMALY`, `REVIEW`, `NOT_CHECKED`.

## Règles métier

1. `DUPLICATE_CHECK` : doublons selon l'identifiant de facture normalisé, l'entité légale et le fournisseur ; qualifiés intra-ERP ou inter-ERP.
2. `VAT_AMOUNT_CHECK` : TVA déclarée comparée à HT × taux / 100.
3. `TTC_AMOUNT_CHECK` : TTC comparé au HT augmenté de la TVA calculée (TVA déclarée si le taux est absent).
4. `CURRENCY_CHECK` : comparaison de la devise facture et contrat, sans distinction de casse.
5. `DOCUMENT_TYPE_CHECK` : cohérence du signe HT avec le type facture ou avoir.

Les montants sont arrondis à deux décimales (`ROUND_HALF_UP`) ; la tolérance financière est de 0,02.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Les dépendances d'exécution sont dans `requirements.txt`; les dépendances de test (`pytest`, `httpx`) dans `requirements-dev.txt`.

## Structure

- `app/main.py` : application FastAPI et santé
- `app/api/routes.py` : routes API
- `app/schemas/invoice.py` : schémas d'entrée
- `app/services/analysis.py` : contrôles métier
- `tests/` : tests automatisés
- `data/invoices.json` : lot d'exemple

Ce dépôt est fictif et indépendant de tout code propriétaire FLOWS.

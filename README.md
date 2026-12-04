# Financial Data Quality Engine

API REST de contrôle de la qualité des données financières, développée avec **Python, FastAPI et Pydantic**.

Ce projet consiste à concevoir un moteur de contrôles déterministes permettant d'identifier les incohérences et les anomalies présentes dans des factures provenant de plusieurs ERP. Les contrôles reposent sur des règles explicites et produisent des constats structurés, traçables et explicables.

Le dépôt est fictif et indépendant de tout code propriétaire FLOWS.

### Flux de traitement

1. Le client transmet un lot de factures via l'API REST.
2. FastAPI reçoit et valide les données à l'aide des schémas Pydantic.
3. Le service d'analyse applique les règles métier de manière déterministe.
4. Chaque contrôle produit un constat associé à une règle et à un statut.
5. L'API retourne les résultats sous forme de JSON.

## 1. Installation

### Prérequis

- Python 3.11 ou supérieur.
- pip.

### Création de l'environnement virtuel

```bash
python -m venv .venv
```

Activation sous Windows :

```powershell
.venv\Scripts\Activate.ps1
```

Activation sous Linux/macOS :

```bash
source .venv/bin/activate
```

Installation des dépendances de développement :

```bash
python -m pip install -r requirements-dev.txt
```

Pour installer uniquement les dépendances nécessaires à l'exécution de l'API :

```bash
python -m pip install -r requirements.txt
```

## 2. Lancement de l'application

```bash
uvicorn app.main:app --reload
```

L'API est accessible à l'adresse :

`http://127.0.0.1:8000`

Documentation interactive Swagger :

`http://127.0.0.1:8000/docs`

## 3. Endpoints API

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/health` | Vérification de disponibilité de l'API |
| POST | `/analyze` | Analyse d'un lot de factures |

### Endpoint `/analyze`

Exemple de requête :

```json
{
  "invoices": [
    {
      "invoice_id": "INV-001",
      "erp": "ERP_A",
      "legal_entity": "COMPANY_A",
      "supplier_id": "SUP-001",
      "document_type": "INVOICE",
      "currency": "EUR",
      "contract_currency": "EUR",
      "amount_ht": "100.00",
      "vat_rate": "20",
      "vat_amount": "20.00",
      "amount_ttc": "120.00"
    }
  ]
}
```

## 4. Règles métier implémentées

### 4.1 Détection des doublons — `DUPLICATE_CHECK`

La clé de comparaison est constituée de trois éléments :

`(invoice_id normalisé, legal_entity, supplier_id)`

L'identifiant de facture est normalisé en supprimant les espaces périphériques et en ignorant la casse.

L'entité légale et l'identifiant fournisseur sont nettoyés des espaces périphériques, mais restent sensibles à la casse. L'ERP sert à qualifier le doublon comme intra-ERP ou inter-ERP ; il ne fait pas partie de la clé de comparaison.

Deux situations sont distinguées :

- **Doublon inter-ERP** : une même clé est présente dans plusieurs ERP. Les ERP sources sont conservés dans le constat.
- **Doublon intra-ERP** : une même clé apparaît plusieurs fois dans un seul ERP.

La comparaison ne repose jamais uniquement sur l'identifiant de facture.

### 6.2 Cohérence HT / TVA / TTC

Deux vérifications financières sont effectuées.

**Contrôle du montant de TVA — `VAT_AMOUNT_CHECK`**

La TVA attendue est calculée selon la formule :

`TVA attendue = HT × taux de TVA / 100`

Le montant calculé est arrondi à deux décimales avec `ROUND_HALF_UP`, puis comparé à la TVA déclarée.

**Contrôle du montant TTC — `TTC_AMOUNT_CHECK`**

Si le taux de TVA est fourni :

`TTC attendu = HT + TVA recalculée (HT × taux / 100)`

Si le taux de TVA est absent :

`TTC attendu = HT + TVA déclarée`

Le montant TTC attendu est comparé au montant déclaré.

L'implémentation exige actuellement HT, TVA déclarée et TTC pour effectuer ce contrôle. Par conséquent, si la TVA déclarée manque, le résultat est `NOT_CHECKED`, même lorsque le taux de TVA est disponible.

**Tolérance financière :** 0,02 dans la devise de la facture.

Les données manquantes nécessaires à un contrôle empêchent sa validation et produisent un statut `NOT_CHECKED`, plutôt qu'un résultat faussement conforme.

### 4.3 Cohérence des devises — `CURRENCY_CHECK`

Le contrôle compare la devise de la facture (`currency`) avec la devise contractuelle (`contract_currency`).

Les situations suivantes sont distinguées :

- Devises identiques : `PASS`.
- Devises différentes : `ANOMALY`.
- Devise de facture absente : `NOT_CHECKED`.
- Devise contractuelle absente : `NOT_CHECKED`.

Les codes sont normalisés en majuscules pour la comparaison. Aucune devise par défaut ni conversion monétaire n'est appliquée.

### 4.4 Cohérence du type de document — `DOCUMENT_TYPE_CHECK`

Le contrôle prend en charge deux types de documents :

| Type de document | Montant HT | Résultat attendu |
|---|---|---|
| INVOICE | Positif ou nul | PASS |
| INVOICE | Négatif | ANOMALY |
| CREDIT_NOTE | Négatif ou nul | PASS |
| CREDIT_NOTE | Positif | REVIEW |
| Type inconnu | Toute valeur | NOT_CHECKED |

Un avoir positif est signalé pour vérification sans être automatiquement considéré comme erroné.

## 5. Format et interprétation des constats

Chaque constat permet d'identifier la facture concernée, la règle appliquée et le résultat du contrôle.

Les informations documentées dans les constats peuvent notamment comprendre :

- Identifiant de la facture.
- Identifiant de la règle (`rule_id`).
- Statut du contrôle.
- Niveau de sévérité, lorsqu'il est pertinent.
- Valeur attendue et valeur observée, lorsqu'elles sont disponibles.
- Explication du résultat.
- ERP source.
- Version de la règle.

### Statuts utilisés

| Statut | Signification |
|---|---|
| `PASS` | Le contrôle est conforme. |
| `ANOMALY` | Une incohérence ou anomalie est détectée. |
| `REVIEW` | Une vérification humaine est recommandée. |
| `NOT_CHECKED` | Le contrôle n'a pas pu être effectué faute de données suffisantes ou de conditions applicables. |

Ces statuts permettent de distinguer une anomalie réelle d'une situation nécessitant simplement des informations complémentaires.

Exemple abrégé de réponse pour une facture conforme (les autres constats du lot sont omis ici) :

```json
{
  "analyzed_count": 1,
  "findings": [
    {
      "invoice_id": "INV-001",
      "rule_id": "VAT_AMOUNT_CHECK",
      "status": "PASS",
      "severity": null,
      "expected": "20.00",
      "observed": "20.00",
      "explanation": "Le montant de TVA est cohérent avec le HT et le taux de TVA.",
      "erp": "ERP_A",
      "rule_version": "1.0"
    }
  ]
}
```

## 6. Choix techniques et hypothèses

- **FastAPI** : exposition des contrôles via une API REST.
- **Pydantic** : validation et structuration des données entrantes.
- **Decimal** : représentation précise des valeurs financières.
- **pytest** : automatisation des tests unitaires et des tests API.

Les contrôles sont déterministes : une même entrée produit les mêmes résultats, sans recours à un modèle de langage pour décider de la conformité financière.

## 7. Tests et validation

État de vérification constaté le **4 décembre 2026**. La suite de tests automatisés a été exécutée avec :

```bash
python -m pytest -q -p no:cacheprovider
```

**Résultat obtenu : 26 tests réussis.**


La cohérence des dépendances a également été vérifiée :

```bash
pip check
```

Aucun conflit entre les dépendances installées n'a été signalé.

## 8. Limites identifiées

- La normalisation des identifiants ne supprime pas les différences internes de format autres que les espaces périphériques et la casse.
- Les devises sont comparées sous forme de codes texte ; leur validité ISO n'est pas vérifiée.
- Aucun taux de change ni aucune conversion monétaire ne sont appliqués.
- La tolérance financière est fixe et peut nécessiter une adaptation aux règles comptables de l'organisation.
- Les contrôles dépendent de la disponibilité et de la qualité des données transmises.
- Les résultats ne garantissent pas l'authenticité des factures ni leur conformité à des contrats ou documents externes.

## 9. Utilisation de l'intelligence artificielle

OpenAI Codex a été utilisé comme assistant de développement pour accompagner plusieurs étapes du projet :

- Analyse initiale de la structure du dépôt et compréhension du flux applicatif.
- Analyse et correction du service de contrôles métier.
- Mise à jour de la documentation technique.

L'assistance IA a servi à accélérer l'analyse et le développement ; les modifications ont été revues et les résultats techniques vérifiés.  

## 10. Perspectives d'amélioration  

Dans une perspective d'évolution vers un environnement de production, plusieurs améliorations pourraient être envisagées, sous réserve de validation des règles métier avec les responsables fonctionnels :

- **Normalisation avancée des identifiants :** harmoniser davantage les formats d'identifiants de factures provenant de différents ERP, tout en évitant les risques de collisions entre identifiants distincts.
- **Validation des devises :** intégrer un référentiel ISO 4217 afin de vérifier la validité des codes de devises reçus.
- **Paramétrage des règles financières :** rendre la tolérance financière configurable, tout en conservant la valeur de 0,02 définie pour le présent exercice.
- **Renforcement de la validation des données :** enrichir les contrôles sur les valeurs numériques et les données incohérentes selon les règles métier applicables.
- **Amélioration de la traçabilité :** renforcer le suivi des versions des règles et l'historique des constats pour faciliter les audits.
- **Contrôles contractuels complémentaires :** intégrer des référentiels contractuels pour comparer les données des factures avec les conditions négociées avec les fournisseurs.

Ces évolutions constituent des pistes d'amélioration et nécessiteraient une validation fonctionnelle avant leur mise en œuvre afin de garantir leur cohérence avec les règles métier de l'organisation.

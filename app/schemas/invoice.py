from decimal import Decimal

from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated


NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Invoice(BaseModel):
    invoice_id: NonEmptyText
    erp: NonEmptyText
    legal_entity: NonEmptyText
    supplier_id: NonEmptyText
    document_type: NonEmptyText
    currency: str | None = None
    contract_currency: str | None = None
    amount_ht: Decimal | None = None
    vat_rate: Decimal | None = None
    vat_amount: Decimal | None = None
    amount_ttc: Decimal | None = None


class InvoiceBatch(BaseModel):
    invoices: list[Invoice] = Field(default_factory=list)

from fastapi import APIRouter
from app.schemas.invoice import InvoiceBatch
from app.services.analysis import analyze_batch
router = APIRouter()
@router.post("/analyze")
def analyze(payload: InvoiceBatch):
    return analyze_batch(payload.invoices)

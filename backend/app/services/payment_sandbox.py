from dataclasses import dataclass
from typing import Literal
import uuid
from fastapi import HTTPException, status


@dataclass
class SandboxPaymentResult:
    txn_id: str
    payment_method: str
    payment_status: str


def process_sandbox_payment(
    amount: float,
    payment_method: str,
    simulate_outcome: Literal["success", "declined"] = "success",
) -> SandboxPaymentResult:
    """
    Prototype-only mock payment gateway.
    Never collects, accepts, or stores real card numbers, CVVs, or UPI PINs.
    """
    if amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment amount must be greater than zero.",
        )

    if simulate_outcome == "declined":
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Sandbox payment declined (simulated test failure). Order stays in Cart.",
        )

    txn_id = f"SBX-TXN-{uuid.uuid4().hex[:10].upper()}"
    return SandboxPaymentResult(
        txn_id=txn_id,
        payment_method=payment_method,
        payment_status="authorized_sandbox",
    )

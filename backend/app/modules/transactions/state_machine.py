"""Central transaction state machine enforcing valid lifecycle transitions."""
from __future__ import annotations

import enum
from typing import Dict, Set

from app.core.exceptions import ConflictError


class TransactionState(str, enum.Enum):
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    VALIDATING = "VALIDATING"
    APPROVED = "APPROVED"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    PAID = "PAID"
    COMMITTED = "COMMITTED"
    CANCELLED = "CANCELLED"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    REFUND_PENDING = "REFUND_PENDING"
    REFUNDED = "REFUNDED"
    RETURNED = "RETURNED"
    EXCHANGED = "EXCHANGED"
    EXCEPTION = "EXCEPTION"


VALID_TRANSITIONS: Dict[TransactionState, Set[TransactionState]] = {
    TransactionState.CREATED: {
        TransactionState.ACTIVE,
        TransactionState.VALIDATING,
        TransactionState.CANCELLED,
        TransactionState.EXCEPTION,
    },
    TransactionState.ACTIVE: {
        TransactionState.VALIDATING,
        TransactionState.APPROVED,
        TransactionState.CANCELLED,
        TransactionState.EXCEPTION,
    },
    TransactionState.VALIDATING: {
        TransactionState.ACTIVE,
        TransactionState.APPROVED,
        TransactionState.CANCELLED,
        TransactionState.EXCEPTION,
    },
    TransactionState.APPROVED: {
        TransactionState.ACTIVE,
        TransactionState.PAYMENT_PENDING,
        TransactionState.PARTIALLY_PAID,
        TransactionState.PAID,
        TransactionState.COMMITTED,
        TransactionState.CANCELLED,
        TransactionState.EXCEPTION,
    },
    TransactionState.PAYMENT_PENDING: {
        TransactionState.PARTIALLY_PAID,
        TransactionState.PAID,
        TransactionState.PAYMENT_FAILED,
        TransactionState.CANCELLED,
        TransactionState.EXCEPTION,
    },
    TransactionState.PARTIALLY_PAID: {
        TransactionState.PAYMENT_PENDING,
        TransactionState.PAID,
        TransactionState.COMMITTED,
        TransactionState.PAYMENT_FAILED,
        TransactionState.REFUND_PENDING,
        TransactionState.CANCELLED,
        TransactionState.EXCEPTION,
    },
    TransactionState.PAID: {
        TransactionState.COMMITTED,
        TransactionState.REFUND_PENDING,
        TransactionState.EXCEPTION,
    },
    TransactionState.PAYMENT_FAILED: {
        TransactionState.PAYMENT_PENDING,
        TransactionState.PARTIALLY_PAID,
        TransactionState.CANCELLED,
        TransactionState.EXCEPTION,
    },
    TransactionState.COMMITTED: {
        TransactionState.REFUND_PENDING,
        TransactionState.RETURNED,
        TransactionState.EXCHANGED,
        TransactionState.EXCEPTION,
    },
    TransactionState.REFUND_PENDING: {
        TransactionState.REFUNDED,
        TransactionState.COMMITTED,
        TransactionState.EXCEPTION,
    },
    TransactionState.REFUNDED: {TransactionState.RETURNED},
    TransactionState.RETURNED: set(),
    TransactionState.EXCHANGED: set(),
    TransactionState.CANCELLED: set(),
    TransactionState.EXCEPTION: {
        TransactionState.ACTIVE,
        TransactionState.CANCELLED,
        TransactionState.REFUND_PENDING,
    },
}


def ensure_valid_transition(current: TransactionState, target: TransactionState) -> None:
    if current == target:
        return
    allowed = VALID_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise ConflictError(
            f"Invalid transaction transition from {current.value} to {target.value}.",
            code="invalid_transaction_transition",
            details={"current_state": current.value, "target_state": target.value},
        )

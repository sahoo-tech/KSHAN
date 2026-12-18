"""Central SQLAlchemy model registry ensuring all tables are registered on Base.metadata."""
from app.core.database import Base
from app.core.idempotency import IdempotencyRecord
from app.modules.attestations.models import CameraEvidence
from app.modules.audit.models import AuditLog
from app.modules.auth.models import DeviceSession, OtpChallenge, User
from app.modules.geniffy.models import GeniffyMemoryRef
from app.modules.inventory.models import InventoryBalance, StockMovement
from app.modules.logistics.models import DeliveryAgent, DeliveryLocationLog, DeliveryOrder
from app.modules.payments.models import Payment, PaymentComponent, PaymentWebhookEvent, Refund
from app.modules.procurement.models import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Shipment,
    Supplier,
    SupplierInvoice,
)
from app.modules.products.models import Product, ProductAlias
from app.modules.returns.models import ReturnItem, ReturnRequest
from app.modules.shops.models import CustomerProfile, Shop, ShopMembership
from app.modules.transactions.models import (
    OfflineOperationLog,
    Transaction,
    TransactionAttestation,
    TransactionEvent,
    TransactionItem,
    TransactionParticipant,
    TransactionVersion,
)
from app.workers.models import OutboxEvent

__all__ = [
    "Base",
    "IdempotencyRecord",
    "User",
    "OtpChallenge",
    "DeviceSession",
    "AuditLog",
    "Shop",
    "ShopMembership",
    "CustomerProfile",
    "Product",
    "ProductAlias",
    "InventoryBalance",
    "StockMovement",
    "Transaction",
    "TransactionItem",
    "TransactionParticipant",
    "TransactionVersion",
    "TransactionAttestation",
    "TransactionEvent",
    "OfflineOperationLog",
    "CameraEvidence",
    "Payment",
    "PaymentComponent",
    "PaymentWebhookEvent",
    "Refund",
    "Supplier",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "SupplierInvoice",
    "Shipment",
    "GoodsReceipt",
    "GoodsReceiptItem",
    "DeliveryAgent",
    "DeliveryOrder",
    "DeliveryLocationLog",
    "ReturnRequest",
    "ReturnItem",
    "GeniffyMemoryRef",
    "OutboxEvent",
]

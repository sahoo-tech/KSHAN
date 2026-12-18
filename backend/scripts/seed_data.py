"""Idempotent seed script creating comprehensive demo data for Shopkeeper, Customer, Supplier, and Delivery Agent workflows."""
from __future__ import annotations

import asyncio
import hashlib
from datetime import timedelta
from decimal import Decimal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

import app.core.models_registry  # noqa: F401
from app.core.database import get_session_factory, utcnow
from app.core.security import hash_password, hash_secret_code
from app.modules.auth.models import User, UserRole
from app.modules.inventory.models import InventoryBalance, MovementType, StockMovement
from app.modules.logistics.models import DeliveryAgent, DeliveryOrder, DeliveryStatus
from app.modules.payments.models import (
    ComponentStatus,
    Payment,
    PaymentComponent,
    PaymentMethod,
    PaymentStatus,
)
from app.modules.procurement.models import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    Shipment,
    ShipmentStatus,
    Supplier,
)
from app.modules.products.models import Product, ProductAlias
from app.modules.returns.models import ReturnItem, ReturnRequest, ReturnStatus, ReturnType
from app.modules.shops.models import CustomerProfile, Shop, ShopCategory, ShopMembership
from app.modules.transactions.models import (
    Transaction,
    TransactionAttestation,
    TransactionEvent,
    TransactionItem,
)
from app.modules.transactions.state_machine import TransactionState


async def _get_or_create_user(
    db, *, phone: str, full_name: str, password: str, role: UserRole
) -> User:
    user = (await db.execute(select(User).where(User.phone == phone))).scalar_one_or_none()
    if user is None:
        user = User(
            phone=phone,
            full_name=full_name,
            password_hash=hash_password(password),
            global_role=role,
            phone_verified=True,
        )
        db.add(user)
        await db.flush()
    return user


async def seed() -> None:
    factory = get_session_factory()
    async with factory() as db:
        owner = await _get_or_create_user(
            db,
            phone="+919900000001",
            full_name="Ramesh Kirana Owner",
            password="KshanOwner123!",
            role=UserRole.SHOP_OWNER,
        )
        customer = await _get_or_create_user(
            db,
            phone="+919900000002",
            full_name="Asha Customer",
            password="KshanCust123!",
            role=UserRole.CUSTOMER,
        )
        rider = await _get_or_create_user(
            db,
            phone="+919900000003",
            full_name="Vikram Delivery Partner",
            password="KshanRider123!",
            role=UserRole.DELIVERY_AGENT,
        )
        supplier_user = await _get_or_create_user(
            db,
            phone="+919900000099",
            full_name="Metro Wholesale Dispatch",
            password="KshanSupp123!",
            role=UserRole.SUPPLIER,
        )

        # Shop 1: Annapurna Neighbourhood Kirana
        kirana = (
            await db.execute(
                select(Shop).where(Shop.owner_id == owner.id, Shop.name == "Annapurna Neighbourhood Kirana")
            )
        ).scalar_one_or_none()
        if kirana is None:
            kirana = Shop(
                name="Annapurna Neighbourhood Kirana",
                category=ShopCategory.GROCERY_KIRANA,
                owner_id=owner.id,
                phone="+919900000001",
                address="14th Cross, Indiranagar",
                city="Bengaluru",
                latitude=12.9716,
                longitude=77.5946,
            )
            db.add(kirana)
            await db.flush()
            db.add(ShopMembership(shop_id=kirana.id, user_id=owner.id, role=UserRole.SHOP_OWNER))
            db.add(ShopMembership(shop_id=kirana.id, user_id=rider.id, role=UserRole.DELIVERY_AGENT))
            cust_profile = CustomerProfile(
                shop_id=kirana.id,
                user_id=customer.id,
                name="Asha Customer",
                phone=customer.phone,
                address="42 Indiranagar, Bengaluru",
                credit_limit=Decimal("2000.00"),
                store_credit_approved=True,
                geniffy_consent=True,
            )
            db.add(cust_profile)
            agent = DeliveryAgent(
                user_id=rider.id,
                shop_id=kirana.id,
                vehicle_type="TWO_WHEELER",
                capacity_kg=25.0,
                is_available=True,
                active_load=1,
                current_lat=12.9720,
                current_lng=77.5950,
            )
            db.add(agent)
            supplier = Supplier(
                shop_id=kirana.id,
                user_id=supplier_user.id,
                name="Metro Cash & Carry",
                phone="+919900000099",
                address="Yeshwanthpur APMC, Bengaluru",
                payment_terms="NET_15",
                reliability_score=0.96,
                on_time_deliveries=23,
                total_deliveries=24,
            )
            db.add(supplier)
            await db.flush()

            kirana_catalog = [
                ("India Gate Basmati Rice", "India Gate", "grains", "kg", True, "120.00", "95.00", "48.000", "10.000", ["chawal", "basmati chawal"]),
                ("Amul Taaza Milk 500ml", "Amul", "dairy", "packet", False, "28.00", "24.00", "38.000", "10.000", ["doodh", "amul doodh"]),
                ("Tata Salt 1kg", "Tata", "staples", "packet", False, "28.00", "20.00", "59.000", "12.000", ["namak"]),
                ("Aashirvaad Whole Wheat Atta 5kg", "ITC", "grains", "bag", False, "275.00", "235.00", "24.000", "6.000", ["atta", "gehu"]),
                ("Fortune Sunlite Oil 1L", "Fortune", "oils", "pouch", False, "148.00", "128.00", "18.000", "8.000", ["tel", "cooking oil"]),
                ("Tata Sampann Toor Dal 1kg", "Tata", "pulses", "packet", False, "165.00", "138.00", "3.000", "10.000", ["dal", "arhar dal"]),
            ]
            products_by_name = {}
            for name, brand, cat, unit, loose, price, cost, stock, threshold, aliases in kirana_catalog:
                prod = Product(
                    shop_id=kirana.id,
                    name=name,
                    brand=brand,
                    category=cat,
                    unit=unit,
                    base_unit=unit,
                    is_loose=loose,
                    selling_price=Decimal(price),
                    purchase_cost=Decimal(cost),
                    tax_rate=Decimal("0.00"),
                )
                db.add(prod)
                await db.flush()
                products_by_name[name] = prod
                for al in aliases:
                    db.add(ProductAlias(shop_id=kirana.id, product_id=prod.id, alias_text=al))
                db.add(
                    InventoryBalance(
                        shop_id=kirana.id,
                        product_id=prod.id,
                        on_hand_qty=Decimal(stock),
                        reorder_threshold=Decimal(threshold),
                    )
                )
                db.add(
                    StockMovement(
                        shop_id=kirana.id,
                        product_id=prod.id,
                        quantity=Decimal(stock),
                        unit=unit,
                        base_quantity=Decimal(stock),
                        movement_type=MovementType.INTAKE,
                        source_event="seed_opening_stock",
                        actor_id=owner.id,
                    )
                )

            dal_prod = products_by_name["Tata Sampann Toor Dal 1kg"]
            rice_prod = products_by_name["India Gate Basmati Rice"]
            milk_prod = products_by_name["Amul Taaza Milk 500ml"]
            salt_prod = products_by_name["Tata Salt 1kg"]
            oil_prod = products_by_name["Fortune Sunlite Oil 1L"]

            # Purchase Order 1 (DRAFT - awaiting Supplier acceptance)
            po_draft = PurchaseOrder(
                shop_id=kirana.id,
                supplier_id=supplier.id,
                created_by=owner.id,
                status=PurchaseOrderStatus.DRAFT,
                total_amount=Decimal("2760.00"),
                notes="Urgent low-stock replenish for Toor Dal",
            )
            db.add(po_draft)
            await db.flush()
            db.add(
                PurchaseOrderItem(
                    purchase_order_id=po_draft.id,
                    product_id=dal_prod.id,
                    ordered_qty=Decimal("20.000"),
                    unit="packet",
                    unit_cost=Decimal("138.00"),
                )
            )

            # Purchase Order 2 (DISPATCHED) + In-Transit Shipment
            po_active = PurchaseOrder(
                shop_id=kirana.id,
                supplier_id=supplier.id,
                created_by=owner.id,
                status=PurchaseOrderStatus.DISPATCHED,
                total_amount=Decimal("2375.00"),
                notes="Morning Basmati refill",
            )
            db.add(po_active)
            await db.flush()
            db.add(
                PurchaseOrderItem(
                    purchase_order_id=po_active.id,
                    product_id=rice_prod.id,
                    ordered_qty=Decimal("25.000"),
                    unit="kg",
                    unit_cost=Decimal("95.00"),
                )
            )
            db.add(
                Shipment(
                    shop_id=kirana.id,
                    supplier_id=supplier.id,
                    purchase_order_id=po_active.id,
                    origin="Yeshwanthpur APMC",
                    destination="Annapurna Kirana, Indiranagar",
                    status=ShipmentStatus.IN_TRANSIT,
                    expected_arrival_at=utcnow() + timedelta(hours=2),
                    items_json=[{"product_id": str(rice_prod.id), "qty": "25.000", "unit": "kg"}],
                )
            )

            now = utcnow()
            digest_hex = hashlib.sha256(b"kshan-demo-committed-v1").hexdigest()

            # Transaction 1: Committed Home Delivery + Settled Cash Payment + Assigned Rider Order (OTP: 123456)
            tx_committed = Transaction(
                shop_id=kirana.id,
                customer_id=cust_profile.id,
                customer_user_id=customer.id,
                created_by_user_id=customer.id,
                state=TransactionState.COMMITTED,
                current_version=1,
                fulfillment_type="DELIVERY",
                delivery_address="42 Indiranagar, Bengaluru",
                subtotal_amount=Decimal("296.00"),
                tax_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                total_amount=Decimal("296.00"),
                last_event_seq=3,
                expires_at=now + timedelta(hours=2),
                approved_at=now - timedelta(minutes=25),
                approved_version=1,
                committed_at=now - timedelta(minutes=18),
            )
            db.add(tx_committed)
            await db.flush()
            it_rice = TransactionItem(
                transaction_id=tx_committed.id,
                product_id=rice_prod.id,
                product_name_snapshot=rice_prod.name,
                unit_snapshot=rice_prod.unit,
                quantity=Decimal("2.000"),
                unit_price=Decimal("120.00"),
                line_total=Decimal("240.00"),
            )
            it_milk = TransactionItem(
                transaction_id=tx_committed.id,
                product_id=milk_prod.id,
                product_name_snapshot=milk_prod.name,
                unit_snapshot=milk_prod.unit,
                quantity=Decimal("2.000"),
                unit_price=Decimal("28.00"),
                line_total=Decimal("56.00"),
            )
            db.add_all([it_rice, it_milk])
            db.add(
                TransactionAttestation(
                    transaction_id=tx_committed.id,
                    basket_version=1,
                    party="SHOPKEEPER",
                    actor_id=owner.id,
                    device_id="demo-owner-pos",
                    canonical_digest=digest_hex,
                    server_signature=digest_hex,
                )
            )
            db.add(
                TransactionAttestation(
                    transaction_id=tx_committed.id,
                    basket_version=1,
                    party="CUSTOMER",
                    actor_id=customer.id,
                    device_id="demo-cust-app",
                    canonical_digest=digest_hex,
                    server_signature=digest_hex,
                )
            )
            db.add(
                TransactionEvent(
                    transaction_id=tx_committed.id,
                    seq_num=1,
                    event_type="TRANSACTION_COMMITTED",
                    actor_id=owner.id,
                    payload_json={"total": "296.00"},
                )
            )
            pay1 = Payment(
                shop_id=kirana.id,
                transaction_id=tx_committed.id,
                total_due=Decimal("296.00"),
                settled_amount=Decimal("296.00"),
                status=PaymentStatus.SETTLED,
                reconciled_at=now - timedelta(minutes=18),
            )
            db.add(pay1)
            await db.flush()
            db.add(
                PaymentComponent(
                    payment_id=pay1.id,
                    method=PaymentMethod.CASH,
                    amount=Decimal("296.00"),
                    status=ComponentStatus.CAPTURED,
                    provider="cash_counter",
                    settled_at=now - timedelta(minutes=19),
                )
            )
            db.add(
                DeliveryOrder(
                    shop_id=kirana.id,
                    transaction_id=tx_committed.id,
                    customer_user_id=customer.id,
                    assigned_agent_id=agent.id,
                    status=DeliveryStatus.ASSIGNED,
                    delivery_address="42 Indiranagar, Bengaluru",
                    destination_lat=12.9780,
                    destination_lng=77.6400,
                    estimated_arrival_at=now + timedelta(minutes=22),
                    picking_list_json=[
                        {"product_id": str(rice_prod.id), "name": rice_prod.name, "quantity": "2.000", "unit": "kg", "picked": True},
                        {"product_id": str(milk_prod.id), "name": milk_prod.name, "quantity": "2.000", "unit": "packet", "picked": True},
                    ],
                    packing_verified=True,
                    customer_otp_hash=hash_secret_code("123456"),
                )
            )

            # Transaction 2: Committed Pickup Order + Open Return Request (for Returns demo)
            tx_returnable = Transaction(
                shop_id=kirana.id,
                customer_id=cust_profile.id,
                customer_user_id=customer.id,
                created_by_user_id=owner.id,
                state=TransactionState.COMMITTED,
                current_version=1,
                fulfillment_type="PICKUP",
                subtotal_amount=Decimal("176.00"),
                tax_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                total_amount=Decimal("176.00"),
                last_event_seq=2,
                expires_at=now + timedelta(hours=2),
                approved_at=now - timedelta(days=1),
                approved_version=1,
                committed_at=now - timedelta(days=1),
            )
            db.add(tx_returnable)
            await db.flush()
            it_oil = TransactionItem(
                transaction_id=tx_returnable.id,
                product_id=oil_prod.id,
                product_name_snapshot=oil_prod.name,
                unit_snapshot=oil_prod.unit,
                quantity=Decimal("1.000"),
                unit_price=Decimal("148.00"),
                line_total=Decimal("148.00"),
            )
            it_salt = TransactionItem(
                transaction_id=tx_returnable.id,
                product_id=salt_prod.id,
                product_name_snapshot=salt_prod.name,
                unit_snapshot=salt_prod.unit,
                quantity=Decimal("1.000"),
                unit_price=Decimal("28.00"),
                line_total=Decimal("28.00"),
            )
            db.add_all([it_oil, it_salt])
            await db.flush()
            pay2 = Payment(
                shop_id=kirana.id,
                transaction_id=tx_returnable.id,
                total_due=Decimal("176.00"),
                settled_amount=Decimal("176.00"),
                status=PaymentStatus.SETTLED,
                reconciled_at=now - timedelta(days=1),
            )
            db.add(pay2)
            await db.flush()
            db.add(
                PaymentComponent(
                    payment_id=pay2.id,
                    method=PaymentMethod.UPI,
                    amount=Decimal("176.00"),
                    status=ComponentStatus.CAPTURED,
                    provider="sandbox_upi",
                    settled_at=now - timedelta(days=1),
                )
            )
            ret = ReturnRequest(
                shop_id=kirana.id,
                original_transaction_id=tx_returnable.id,
                requested_by=customer.id,
                return_type=ReturnType.PARTIAL_RETURN,
                status=ReturnStatus.REQUESTED,
                reason="Outer oil pouch seal arrived slightly leaking",
            )
            db.add(ret)
            await db.flush()
            db.add(
                ReturnItem(
                    return_request_id=ret.id,
                    original_item_id=it_oil.id,
                    product_id=oil_prod.id,
                    quantity=Decimal("1.000"),
                )
            )

            # Transaction 3: Open ACTIVE shared basket between Customer & Shopkeeper
            tx_active = Transaction(
                shop_id=kirana.id,
                customer_id=cust_profile.id,
                customer_user_id=customer.id,
                created_by_user_id=customer.id,
                state=TransactionState.ACTIVE,
                current_version=1,
                fulfillment_type="DELIVERY",
                delivery_address="42 Indiranagar, Bengaluru",
                subtotal_amount=Decimal("395.00"),
                tax_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                total_amount=Decimal("395.00"),
                last_event_seq=1,
                expires_at=now + timedelta(hours=3),
            )
            db.add(tx_active)
            await db.flush()
            db.add(
                TransactionItem(
                    transaction_id=tx_active.id,
                    product_id=products_by_name["Aashirvaad Whole Wheat Atta 5kg"].id,
                    product_name_snapshot="Aashirvaad Whole Wheat Atta 5kg",
                    unit_snapshot="bag",
                    quantity=Decimal("1.000"),
                    unit_price=Decimal("275.00"),
                    line_total=Decimal("275.00"),
                    reserved_qty=Decimal("1.000"),
                )
            )
            db.add(
                TransactionItem(
                    transaction_id=tx_active.id,
                    product_id=rice_prod.id,
                    product_name_snapshot=rice_prod.name,
                    unit_snapshot=rice_prod.unit,
                    quantity=Decimal("1.000"),
                    unit_price=Decimal("120.00"),
                    line_total=Decimal("120.00"),
                    reserved_qty=Decimal("1.000"),
                )
            )

            # Completed historical delivery for Rider Delivery History demo
            tx_delivered = Transaction(
                shop_id=kirana.id,
                customer_id=cust_profile.id,
                customer_user_id=customer.id,
                created_by_user_id=customer.id,
                state=TransactionState.COMMITTED,
                current_version=1,
                fulfillment_type="DELIVERY",
                delivery_address="88 Domlur Layout, Bengaluru",
                subtotal_amount=Decimal("423.00"),
                tax_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                total_amount=Decimal("423.00"),
                last_event_seq=2,
                expires_at=now - timedelta(days=2),
                approved_at=now - timedelta(days=2, hours=1),
                approved_version=1,
                committed_at=now - timedelta(days=2),
            )
            db.add(tx_delivered)
            await db.flush()
            db.add(
                TransactionItem(
                    transaction_id=tx_delivered.id,
                    product_id=products_by_name["Aashirvaad Whole Wheat Atta 5kg"].id,
                    product_name_snapshot="Aashirvaad Whole Wheat Atta 5kg",
                    unit_snapshot="bag",
                    quantity=Decimal("1.000"),
                    unit_price=Decimal("275.00"),
                    line_total=Decimal("275.00"),
                )
            )
            db.add(
                TransactionItem(
                    transaction_id=tx_delivered.id,
                    product_id=oil_prod.id,
                    product_name_snapshot=oil_prod.name,
                    unit_snapshot=oil_prod.unit,
                    quantity=Decimal("1.000"),
                    unit_price=Decimal("148.00"),
                    line_total=Decimal("148.00"),
                )
            )
            pay3 = Payment(
                shop_id=kirana.id,
                transaction_id=tx_delivered.id,
                total_due=Decimal("423.00"),
                settled_amount=Decimal("423.00"),
                status=PaymentStatus.SETTLED,
                reconciled_at=now - timedelta(days=2),
            )
            db.add(pay3)
            await db.flush()
            db.add(
                PaymentComponent(
                    payment_id=pay3.id,
                    method=PaymentMethod.UPI,
                    amount=Decimal("423.00"),
                    status=ComponentStatus.CAPTURED,
                    provider="sandbox_upi",
                    settled_at=now - timedelta(days=2),
                )
            )
            db.add(
                DeliveryOrder(
                    shop_id=kirana.id,
                    transaction_id=tx_delivered.id,
                    customer_user_id=customer.id,
                    assigned_agent_id=agent.id,
                    status=DeliveryStatus.DELIVERED,
                    delivery_address="88 Domlur Layout, Bengaluru",
                    destination_lat=12.9610,
                    destination_lng=77.6387,
                    estimated_arrival_at=now - timedelta(days=2),
                    picking_list_json=[
                        {"product_id": str(oil_prod.id), "name": oil_prod.name, "quantity": "1.000", "unit": "pouch", "picked": True},
                    ],
                    packing_verified=True,
                    customer_otp_hash=hash_secret_code("123456"),
                    otp_verified_at=now - timedelta(days=2),
                    completed_at=now - timedelta(days=2),
                )
            )

        # Shop 2: Second Storefront in the District
        hardware = (
            await db.execute(
                select(Shop).where(Shop.owner_id == owner.id, Shop.name == "Lohar Tools & Electrical")
            )
        ).scalar_one_or_none()
        if hardware is None:
            hardware = Shop(
                name="Lohar Tools & Electrical",
                category=ShopCategory.HARDWARE,
                owner_id=owner.id,
                phone="+919900000001",
                address="100 Feet Road, Indiranagar",
                city="Bengaluru",
                latitude=12.9742,
                longitude=77.6412,
            )
            db.add(hardware)
            await db.flush()
            db.add(ShopMembership(shop_id=hardware.id, user_id=owner.id, role=UserRole.SHOP_OWNER))
            hw_cust = CustomerProfile(
                shop_id=hardware.id,
                user_id=customer.id,
                name="Asha Customer",
                phone=customer.phone,
                address="42 Indiranagar, Bengaluru",
                credit_limit=Decimal("1500.00"),
                store_credit_approved=True,
            )
            db.add(hw_cust)
            hw_catalog = [
                ("Philips 9W LED Bulb Cool Day", "Philips", "lighting", "piece", False, "115.00", "82.00", "35.000", ["bulb", "led bulb"]),
                ("Anchor Roma 6A Modular Switch", "Anchor", "electrical", "piece", False, "45.00", "31.00", "80.000", ["switch", "modular switch"]),
                ("Taparia 8-in-1 Screwdriver Set", "Taparia", "tools", "set", False, "320.00", "245.00", "4.000", ["pechkas", "screwdriver"]),
            ]
            hw_prods = {}
            for name, brand, cat, unit, loose, price, cost, stock, aliases in hw_catalog:
                prod = Product(
                    shop_id=hardware.id,
                    name=name,
                    brand=brand,
                    category=cat,
                    unit=unit,
                    base_unit=unit,
                    is_loose=loose,
                    selling_price=Decimal(price),
                    purchase_cost=Decimal(cost),
                    tax_rate=Decimal("18.00"),
                )
                db.add(prod)
                await db.flush()
                hw_prods[name] = prod
                for al in aliases:
                    db.add(ProductAlias(shop_id=hardware.id, product_id=prod.id, alias_text=al))
                db.add(
                    InventoryBalance(
                        shop_id=hardware.id,
                        product_id=prod.id,
                        on_hand_qty=Decimal(stock),
                        reorder_threshold=Decimal("8.000"),
                    )
                )

        # Shop 3: Kagaz Books & Stationery
        stationery = (
            await db.execute(
                select(Shop).where(Shop.owner_id == owner.id, Shop.name == "Kagaz Books & Stationery")
            )
        ).scalar_one_or_none()
        if stationery is None:
            stationery = Shop(
                name="Kagaz Books & Stationery",
                category=ShopCategory.STATIONERY,
                owner_id=owner.id,
                phone="+919900000001",
                address="Church Street, Ashok Nagar",
                city="Bengaluru",
                latitude=12.9756,
                longitude=77.6032,
            )
            db.add(stationery)
            await db.flush()
            db.add(ShopMembership(shop_id=stationery.id, user_id=owner.id, role=UserRole.SHOP_OWNER))
            st_supplier = Supplier(
                shop_id=stationery.id,
                user_id=supplier_user.id,
                name="Metro Cash & Carry",
                phone="+919900000099",
                address="Yeshwanthpur APMC, Bengaluru",
                payment_terms="NET_30",
                reliability_score=0.94,
            )
            db.add(st_supplier)
            await db.flush()
            st_catalog = [
                ("Classmate Pulse A4 Notebook (Pack of 6)", "Classmate", "notebooks", "pack", False, "390.00", "295.00", "22.000", "6.000", ["copy", "notebook"]),
                ("Reynolds Trimax Gold Roller Pen", "Reynolds", "pens", "piece", False, "55.00", "38.00", "65.000", "15.000", ["pen", "trimax"]),
                ("JK Copier A4 75 GSM (500 Sheets)", "JK Paper", "paper", "ream", False, "310.00", "255.00", "4.000", "10.000", ["paper", "a4 sheet"]),
                ("Faber-Castell Mathematical Set", "Faber-Castell", "instruments", "box", False, "145.00", "105.00", "19.000", "5.000", ["geometry box"]),
            ]
            st_prods = {}
            for name, brand, cat, unit, loose, price, cost, stock, threshold, aliases in st_catalog:
                prod = Product(
                    shop_id=stationery.id,
                    name=name,
                    brand=brand,
                    category=cat,
                    unit=unit,
                    base_unit=unit,
                    is_loose=loose,
                    selling_price=Decimal(price),
                    purchase_cost=Decimal(cost),
                    tax_rate=Decimal("12.00"),
                )
                db.add(prod)
                await db.flush()
                st_prods[name] = prod
                for al in aliases:
                    db.add(ProductAlias(shop_id=stationery.id, product_id=prod.id, alias_text=al))
                db.add(
                    InventoryBalance(
                        shop_id=stationery.id,
                        product_id=prod.id,
                        on_hand_qty=Decimal(stock),
                        reorder_threshold=Decimal(threshold),
                    )
                )

            paper_prod = st_prods["JK Copier A4 75 GSM (500 Sheets)"]
            po_st = PurchaseOrder(
                shop_id=stationery.id,
                supplier_id=st_supplier.id,
                created_by=owner.id,
                status=PurchaseOrderStatus.APPROVED,
                total_amount=Decimal("6375.00"),
                notes="Monthly A4 paper ream restock",
            )
            db.add(po_st)
            await db.flush()
            db.add(
                PurchaseOrderItem(
                    purchase_order_id=po_st.id,
                    product_id=paper_prod.id,
                    ordered_qty=Decimal("25.000"),
                    unit="ream",
                    unit_cost=Decimal("255.00"),
                )
            )
            db.add(
                Shipment(
                    shop_id=stationery.id,
                    supplier_id=st_supplier.id,
                    purchase_order_id=po_st.id,
                    origin="Yeshwanthpur APMC",
                    destination="Kagaz Stationery, Church Street",
                    status=ShipmentStatus.PACKED,
                    expected_arrival_at=utcnow() + timedelta(hours=4),
                    items_json=[{"product_id": str(paper_prod.id), "qty": "25.000", "unit": "ream"}],
                )
            )

        # Shop 4: Vastram Handloom & Apparel
        clothing = (
            await db.execute(
                select(Shop).where(Shop.owner_id == owner.id, Shop.name == "Vastram Handloom & Apparel")
            )
        ).scalar_one_or_none()
        if clothing is None:
            clothing = Shop(
                name="Vastram Handloom & Apparel",
                category=ShopCategory.CLOTHING,
                owner_id=owner.id,
                phone="+919900000001",
                address="4th Block Shopping Complex, Jayanagar",
                city="Bengaluru",
                latitude=12.9279,
                longitude=77.5835,
            )
            db.add(clothing)
            await db.flush()
            db.add(ShopMembership(shop_id=clothing.id, user_id=owner.id, role=UserRole.SHOP_OWNER))
            cl_catalog = [
                ("Mangalagiri Handloom Cotton Kurta", "Vastram", "ethnic", "piece", False, "890.00", "580.00", "16.000", ["kurta", "cotton kurta"]),
                ("Mysore Mulberry Silk Stole", "Kaveri Craft", "accessories", "piece", False, "1250.00", "850.00", "11.000", ["stole", "dupatta"]),
                ("Linen Mandarin Collar Shirt", "Vastram", "shirts", "piece", False, "1150.00", "760.00", "20.000", ["linen shirt", "shirt"]),
            ]
            for name, brand, cat, unit, loose, price, cost, stock, aliases in cl_catalog:
                prod = Product(
                    shop_id=clothing.id,
                    name=name,
                    brand=brand,
                    category=cat,
                    unit=unit,
                    base_unit=unit,
                    is_loose=loose,
                    selling_price=Decimal(price),
                    purchase_cost=Decimal(cost),
                    tax_rate=Decimal("5.00"),
                )
                db.add(prod)
                await db.flush()
                for al in aliases:
                    db.add(ProductAlias(shop_id=clothing.id, product_id=prod.id, alias_text=al))
                db.add(
                    InventoryBalance(
                        shop_id=clothing.id,
                        product_id=prod.id,
                        on_hand_qty=Decimal(stock),
                        reorder_threshold=Decimal("5.000"),
                    )
                )

        # Shop 5: Circuit & Volt Electronics
        electronics = (
            await db.execute(
                select(Shop).where(Shop.owner_id == owner.id, Shop.name == "Circuit & Volt Electronics")
            )
        ).scalar_one_or_none()
        if electronics is None:
            electronics = Shop(
                name="Circuit & Volt Electronics",
                category=ShopCategory.ELECTRONICS,
                owner_id=owner.id,
                phone="+919900000001",
                address="80 Feet Road, Koramangala 4th Block",
                city="Bengaluru",
                latitude=12.9352,
                longitude=77.6245,
            )
            db.add(electronics)
            await db.flush()
            db.add(ShopMembership(shop_id=electronics.id, user_id=owner.id, role=UserRole.SHOP_OWNER))
            el_catalog = [
                ("Belkin 25W USB-C PD Fast Charger", "Belkin", "chargers", "piece", False, "1199.00", "890.00", "14.000", ["charger", "usb c adapter"]),
                ("boAt Deuce Braided Type-C Cable 1.5m", "boAt", "cables", "piece", False, "349.00", "210.00", "32.000", ["cable", "charging wire"]),
                ("Belkin 4-Socket Surge Protector Strip", "Belkin", "power", "piece", False, "949.00", "680.00", "9.000", ["extension board", "power strip"]),
            ]
            for name, brand, cat, unit, loose, price, cost, stock, aliases in el_catalog:
                prod = Product(
                    shop_id=electronics.id,
                    name=name,
                    brand=brand,
                    category=cat,
                    unit=unit,
                    base_unit=unit,
                    is_loose=loose,
                    selling_price=Decimal(price),
                    purchase_cost=Decimal(cost),
                    tax_rate=Decimal("18.00"),
                )
                db.add(prod)
                await db.flush()
                for al in aliases:
                    db.add(ProductAlias(shop_id=electronics.id, product_id=prod.id, alias_text=al))
                db.add(
                    InventoryBalance(
                        shop_id=electronics.id,
                        product_id=prod.id,
                        on_hand_qty=Decimal(stock),
                        reorder_threshold=Decimal("5.000"),
                    )
                )

        await db.commit()
        print("KSHAN rich demo seed complete.")
        print(f"Shop 1 (Kirana):      {kirana.id} ({kirana.name})")
        print(f"Shop 2 (Hardware):    {hardware.id} ({hardware.name})")
        print(f"Shop 3 (Stationery):  {stationery.id} ({stationery.name})")
        print(f"Shop 4 (Clothing):    {clothing.id} ({clothing.name})")
        print(f"Shop 5 (Electronics): {electronics.id} ({electronics.name})")
        print("Demo Accounts:")
        print("  Shop Owner:     +919900000001 / KshanOwner123!")
        print("  Customer:       +919900000002 / KshanCust123!")
        print("  Delivery Agent: +919900000003 / KshanRider123! (Handover OTP: 123456)")
        print("  Supplier:       +919900000099 / KshanSupp123!")


if __name__ == "__main__":
    asyncio.run(seed())

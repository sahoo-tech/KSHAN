"""Product catalog, unit conversion, multi-modal resolution, image recognition, and inventory engine tests."""
from __future__ import annotations

import asyncio
import io
from decimal import Decimal

import pytest
from httpx import AsyncClient
from PIL import Image, ImageDraw

from app.modules.products.units import convert_quantity
from app.tests.conftest import auth_headers, register_and_auth


def _make_png_bytes(color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (64, 64), color=color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([12, 12, 52, 52], fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_unit_conversion_and_product_resolution(client: AsyncClient) -> None:
    assert convert_quantity(Decimal("500"), "g", "kg") == Decimal("0.500")
    assert convert_quantity(Decimal("1.5"), "l", "ml") == Decimal("1500.000")

    owner = await register_and_auth(client, phone="+919800000101", full_name="Shopkeeper", role="SHOP_OWNER")
    shop = (
        await client.post(
            "/api/v1/shops",
            json={"name": "Smart Kirana", "category": "GROCERY_KIRANA", "phone": "+919800000101"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    shop_id = shop["id"]

    p1 = (
        await client.post(
            f"/api/v1/shops/{shop_id}/products",
            json={
                "name": "India Gate Basmati Rice",
                "brand": "India Gate",
                "category": "grains",
                "barcode": "8901234567890",
                "unit": "kg",
                "is_loose": True,
                "selling_price": "120.00",
                "aliases": ["basmati chawal", "biryani rice"],
                "initial_stock": "25.000",
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    p2 = (
        await client.post(
            f"/api/v1/shops/{shop_id}/products",
            json={
                "name": "Daawat Basmati Rice Classic",
                "brand": "Daawat",
                "category": "grains",
                "unit": "kg",
                "is_loose": True,
                "selling_price": "115.00",
                "initial_stock": "15.000",
            },
            headers=auth_headers(owner["access_token"]),
        )
    ).json()

    # 1. Exact barcode match auto-resolves
    res_barcode = (
        await client.post(
            "/api/v1/products/resolve",
            json={"shop_id": shop_id, "barcode": "8901234567890"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    assert res_barcode["resolution_status"] == "MATCHED"
    assert res_barcode["requires_confirmation"] is False
    assert res_barcode["auto_selected_product_id"] == p1["id"]

    # 2. Spoken Hinglish phrase extracts quantity & unit + matches alias
    res_spoken = (
        await client.post(
            "/api/v1/products/resolve",
            json={"shop_id": shop_id, "spoken_text": "do kilo basmati chawal dena"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    assert res_spoken["parsed_quantity"] == 2.0
    assert res_spoken["parsed_unit"] == "kg"
    assert res_spoken["candidates"][0]["product_id"] == p1["id"]

    # 3. Ambiguous partial query requires manual confirmation (never auto-selects!)
    res_ambig = (
        await client.post(
            "/api/v1/products/resolve",
            json={"shop_id": shop_id, "query_text": "basmati rice"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    assert res_ambig["requires_confirmation"] is True
    assert res_ambig["auto_selected_product_id"] is None
    assert len(res_ambig["candidates"]) == 2

    # 4. Product image recognition with hint text never auto-selects without confirmation
    img_bytes = _make_png_bytes((20, 120, 220))
    res_img = (
        await client.post(
            "/api/v1/products/recognise-image",
            data={"shop_id": shop_id, "hint_text": "Daawat Basmati"},
            files={"file": ("rice.png", img_bytes, "image/png")},
            headers=auth_headers(owner["access_token"]),
        )
    )
    assert res_img.status_code == 200
    assert res_img.json()["requires_confirmation"] is True
    assert res_img.json()["candidates"][0]["product_id"] == p2["id"]


@pytest.mark.asyncio
async def test_inventory_invariants_concurrency_and_confidence(client: AsyncClient) -> None:
    owner = await register_and_auth(client, phone="+919800000102", full_name="Owner Inv", role="SHOP_OWNER")
    shop = (
        await client.post(
            "/api/v1/shops",
            json={"name": "Stock Shop", "category": "GENERAL", "phone": "+919800000102"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    shop_id = shop["id"]

    prod = (
        await client.post(
            f"/api/v1/shops/{shop_id}/products",
            json={"name": "Amul Milk 500ml", "unit": "packet", "selling_price": "28.00", "initial_stock": "5.000"},
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    pid = prod["id"]

    # Reserve 3 -> available becomes 2
    r1 = await client.post(
        "/api/v1/inventory/reserve",
        json={"shop_id": shop_id, "product_id": pid, "quantity": "3.000", "reference_id": "tx-1"},
        headers=auth_headers(owner["access_token"]),
    )
    assert r1.status_code == 200
    assert Decimal(r1.json()["available_qty"]) == Decimal("2.000")

    # Reserving another 3 exceeds available (2) -> blocked!
    r2 = await client.post(
        "/api/v1/inventory/reserve",
        json={"shop_id": shop_id, "product_id": pid, "quantity": "3.000", "reference_id": "tx-2"},
        headers=auth_headers(owner["access_token"]),
    )
    assert r2.status_code == 409

    # Concurrent reservation test: 4 requests of 1.000 each when only 2.000 available -> max 2 succeed!
    results = await asyncio.gather(
        *[
            client.post(
                "/api/v1/inventory/reserve",
                json={"shop_id": shop_id, "product_id": pid, "quantity": "1.000", "reference_id": f"conc-{i}"},
                headers=auth_headers(owner["access_token"]),
            )
            for i in range(4)
        ]
    )
    ok_count = sum(1 for r in results if r.status_code == 200)
    assert ok_count == 2

    # Release and check stock confidence after unverified adjustment
    await client.post(
        "/api/v1/inventory/adjust",
        json={"shop_id": shop_id, "product_id": pid, "quantity_delta": "2.000", "reason": "Found extra crate"},
        headers=auth_headers(owner["access_token"]),
    )
    conf = (
        await client.get(
            f"/api/v1/inventory/{pid}/confidence?shop_id={shop_id}",
            headers=auth_headers(owner["access_token"]),
        )
    ).json()
    assert conf["confidence_score"] < 1.0
    assert len(conf["uncertainty_reasons"]) >= 1

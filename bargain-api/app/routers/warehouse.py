"""
Warehouse / fulfillment — the RaaS endgame foundation. Sellers ship inventory
to the warehouse once; orders against warehoused stock fulfill centrally
instead of seller-ships-parcel. This is the skeletal-but-real v1: inbound
shipments, inventory with bin locations, fulfillment routing, receiving ops.

Doctrine (per owner's sequencing counsel): the data model and flows are real
and usable the moment a physical decision exists — until then nothing routes
through it because nothing is warehoused. The software is not the commitment;
the lease is. Building it now means the day the first pallet jack exists,
the platform already speaks warehouse.
"""
import logging
import uuid as uuidlib
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session
from uuid import UUID

from app.db.session import get_db
from app.db.models import User, MarketplaceItem, MarketplaceOrder
from app.routers.auth import get_current_user
from app.routers.crm import require_admin

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/warehouse", tags=["warehouse"])


def _ensure_tables(db: Session) -> None:
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS warehouse_inbound_shipments (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            seller_id UUID NOT NULL REFERENCES users(id),
            carrier VARCHAR(60),
            tracking_number VARCHAR(120),
            status VARCHAR(20) NOT NULL DEFAULT 'created',
            -- created, in_transit, received, cancelled
            expected_lines JSONB NOT NULL DEFAULT '[]',
            -- [{item_id, quantity}] what the seller says is inside
            received_lines JSONB,
            -- what the warehouse actually counted — variance is visible, never silent
            notes VARCHAR(500),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            received_at TIMESTAMPTZ
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS warehouse_inventory (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            item_id UUID NOT NULL REFERENCES marketplace_items(id),
            seller_id UUID NOT NULL REFERENCES users(id),
            quantity INTEGER NOT NULL DEFAULT 0,
            bin_location VARCHAR(40),
            inbound_shipment_id UUID REFERENCES warehouse_inbound_shipments(id),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (item_id, bin_location)
        )
    """))
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS warehouse_fulfillments (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            order_id UUID NOT NULL REFERENCES marketplace_orders(id),
            inventory_id UUID NOT NULL REFERENCES warehouse_inventory(id),
            status VARCHAR(20) NOT NULL DEFAULT 'queued',
            -- queued, picked, packed, shipped, delivered, exception
            carrier VARCHAR(60),
            tracking_number VARCHAR(120),
            exception_note VARCHAR(400),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            shipped_at TIMESTAMPTZ
        )
    """))
    db.commit()


# ─── seller side ───────────────────────────────────────────────────────────

class InboundLine(BaseModel):
    item_id: str
    quantity: int = Field(..., ge=1, le=10000)


class InboundCreate(BaseModel):
    lines: list[InboundLine] = Field(..., min_length=1, max_length=50)
    carrier: Optional[str] = Field(None, max_length=60)
    tracking_number: Optional[str] = Field(None, max_length=120)
    notes: Optional[str] = Field(None, max_length=500)


@router.post("/inbound", status_code=status.HTTP_201_CREATED)
def create_inbound(body: InboundCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Seller declares 'this inventory is coming to the warehouse'. Only
    commodity items can be warehoused — a one-of-one find ships from the
    hunter's hands, that's the soul of the platform."""
    _ensure_tables(db)
    lines = []
    for line in body.lines:
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(line.item_id)).first()
        if item is None or item.seller_id != current_user.id:
            raise HTTPException(status_code=404, detail=f"item {line.item_id} not found")
        if item.inventory_type != "commodity":
            raise HTTPException(status_code=422, detail=f"'{item.title[:40]}' is one-of-one — warehouse is for multi-stock commodity items only")
        lines.append({"item_id": line.item_id, "quantity": line.quantity, "title": item.title[:120]})
    sid = db.execute(text("""
        INSERT INTO warehouse_inbound_shipments (seller_id, carrier, tracking_number, expected_lines, notes, status)
        VALUES (:sid, :carrier, :tracking, :lines, :notes, :status) RETURNING id
    """), {
        "sid": str(current_user.id), "carrier": body.carrier, "tracking": body.tracking_number,
        "lines": __import__("json").dumps(lines), "notes": body.notes,
        "status": "in_transit" if body.tracking_number else "created",
    }).scalar()
    db.commit()
    return {"shipmentId": str(sid)}


@router.get("/inbound")
def list_inbound(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _ensure_tables(db)
    rows = db.execute(text("""
        SELECT id, carrier, tracking_number, status, expected_lines, received_lines, created_at, received_at
        FROM warehouse_inbound_shipments WHERE seller_id = :sid ORDER BY created_at DESC LIMIT 100
    """), {"sid": str(current_user.id)}).mappings().all()
    return {"shipments": [{
        "id": str(r["id"]), "carrier": r["carrier"], "trackingNumber": r["tracking_number"],
        "status": r["status"], "expectedLines": r["expected_lines"], "receivedLines": r["received_lines"],
        "createdAt": r["created_at"].isoformat() if r["created_at"] else None,
        "receivedAt": r["received_at"].isoformat() if r["received_at"] else None,
    } for r in rows]}


@router.get("/inventory")
def seller_inventory(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _ensure_tables(db)
    rows = db.execute(text("""
        SELECT wi.id, wi.item_id, wi.quantity, wi.bin_location, wi.updated_at, mi.title
        FROM warehouse_inventory wi JOIN marketplace_items mi ON mi.id = wi.item_id
        WHERE wi.seller_id = :sid ORDER BY wi.updated_at DESC LIMIT 200
    """), {"sid": str(current_user.id)}).mappings().all()
    return {"inventory": [{
        "id": str(r["id"]), "itemId": str(r["item_id"]), "title": r["title"],
        "quantity": r["quantity"], "binLocation": r["bin_location"],
        "updatedAt": r["updated_at"].isoformat() if r["updated_at"] else None,
    } for r in rows]}


# ─── ops side (admin) ──────────────────────────────────────────────────────

@router.get("/ops/inbound")
def ops_inbound_queue(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    _ensure_tables(db)
    rows = db.execute(text("""
        SELECT ws.*, u.email AS seller_email FROM warehouse_inbound_shipments ws
        JOIN users u ON u.id = ws.seller_id
        WHERE ws.status IN ('created', 'in_transit') ORDER BY ws.created_at ASC LIMIT 100
    """)).mappings().all()
    return {"queue": [{
        "id": str(r["id"]), "sellerEmail": r["seller_email"], "carrier": r["carrier"],
        "trackingNumber": r["tracking_number"], "status": r["status"],
        "expectedLines": r["expected_lines"],
        "createdAt": r["created_at"].isoformat() if r["created_at"] else None,
    } for r in rows]}


class ReceiveLine(BaseModel):
    item_id: str
    quantity: int = Field(..., ge=0, le=10000)
    bin_location: Optional[str] = Field(None, max_length=40)


class ReceivePayload(BaseModel):
    lines: list[ReceiveLine] = Field(..., min_length=1, max_length=50)


@router.post("/ops/inbound/{shipment_id}/receive")
def ops_receive(shipment_id: str, body: ReceivePayload, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """The warehouse counts what actually arrived — variance against the
    seller's declaration is recorded, never silently corrected. Inventory
    lands in bins; warehoused stock is what makes an item fulfillment-eligible."""
    _ensure_tables(db)
    sh = db.execute(text("SELECT * FROM warehouse_inbound_shipments WHERE id = :id"), {"id": shipment_id}).mappings().first()
    if not sh:
        raise HTTPException(status_code=404, detail="shipment not found")
    if sh["status"] == "received":
        raise HTTPException(status_code=409, detail="already received")

    import json as _json
    received = []
    for line in body.lines:
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(line.item_id)).first()
        if item is None:
            raise HTTPException(status_code=404, detail=f"item {line.item_id} not found")
        if line.quantity > 0:
            binloc = (line.bin_location or "UNBINNED").strip().upper()
            db.execute(text("""
                INSERT INTO warehouse_inventory (item_id, seller_id, quantity, bin_location, inbound_shipment_id)
                VALUES (:item, :seller, :qty, :bin, :sh)
                ON CONFLICT (item_id, bin_location) DO UPDATE
                SET quantity = warehouse_inventory.quantity + EXCLUDED.quantity, updated_at = now()
            """), {"item": line.item_id, "seller": str(sh["seller_id"]), "qty": line.quantity, "bin": binloc, "sh": shipment_id})
        received.append({"item_id": line.item_id, "quantity": line.quantity, "bin_location": binloc if line.quantity > 0 else None})

    db.execute(text("""
        UPDATE warehouse_inbound_shipments SET status = 'received', received_lines = :lines, received_at = now() WHERE id = :id
    """), {"lines": _json.dumps(received), "id": shipment_id})
    db.commit()
    return {"received": True, "lines": len(received)}


@router.get("/ops/fulfillments")
def ops_fulfillment_queue(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    _ensure_tables(db)
    rows = db.execute(text("""
        SELECT wf.*, mi.title, mo.buyer_email FROM warehouse_fulfillments wf
        JOIN marketplace_orders mo ON mo.id = wf.order_id
        JOIN marketplace_items mi ON mi.id = mo.item_id
        WHERE wf.status IN ('queued', 'picked', 'packed') ORDER BY wf.created_at ASC LIMIT 100
    """)).mappings().all()
    return {"queue": [{
        "id": str(r["id"]), "orderId": str(r["order_id"]), "title": r["title"],
        "status": r["status"], "createdAt": r["created_at"].isoformat() if r["created_at"] else None,
    } for r in rows]}


class FulfillmentUpdate(BaseModel):
    status: str = Field(..., pattern="^(picked|packed|shipped|exception)$")
    carrier: Optional[str] = Field(None, max_length=60)
    tracking_number: Optional[str] = Field(None, max_length=120)
    exception_note: Optional[str] = Field(None, max_length=400)


@router.post("/ops/fulfillments/{fulfillment_id}/advance")
def ops_advance_fulfillment(fulfillment_id: str, body: FulfillmentUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    _ensure_tables(db)
    row = db.execute(text("SELECT * FROM warehouse_fulfillments WHERE id = :id"), {"id": fulfillment_id}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="fulfillment not found")
    db.execute(text("""
        UPDATE warehouse_fulfillments SET status = :st, carrier = COALESCE(:carrier, carrier),
        tracking_number = COALESCE(:tracking, tracking_number), exception_note = :exc,
        shipped_at = CASE WHEN :st = 'shipped' THEN now() ELSE shipped_at END
        WHERE id = :id
    """), {"st": body.status, "carrier": body.carrier, "tracking": body.tracking_number,
           "exc": body.exception_note, "id": fulfillment_id})
    # when the warehouse ships, the marketplace order itself moves to dispatched —
    # buyer-facing truth stays unified no matter which leg fulfills
    if body.status == "shipped" and body.tracking_number:
        order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == row["order_id"]).first()
        if order and order.status == "paid":
            order.status = "dispatched"
            order.dispatched_at = datetime.utcnow()
            order.carrier = body.carrier or order.carrier
            order.tracking_number = body.tracking_number
            try:
                from app.services import email_service
                item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
                email_service.send_dispatch_buyer(
                    order.buyer_email, str(order.id),
                    item.title if item else "your order",
                    order.carrier, order.tracking_number)
            except Exception as exc:
                logger.error("warehouse dispatch notification failed order=%s: %s", order.id, exc)
    db.commit()
    return {"ok": True, "status": body.status}

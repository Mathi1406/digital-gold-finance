from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.models.auth import User
from app.models.commerce import Order, OrderItem, Product
from app.models.customer import Customer
from app.models.gold import GoldAccount
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.schemas.commerce import OrderCreate, OrderOut, OrderReverseRequest, OrderUpdate
from app.schemas.common import PaginatedResponse
from app.services.audit_service import create_notification, log_activity, log_audit
from app.services.gold_service import get_active_rate, record_gold_transaction
from app.utils.formatters import format_date_in, format_grams, format_inr, next_code
from app.utils.pdf_generator import build_pdf_document

router = APIRouter(prefix="/orders", tags=["Orders"])
GST_RATE = Decimal("0.03")  # 3% GST for jewellery/gold


def _serialize_order(o: Order) -> OrderOut:
    return OrderOut(
        id=o.id,
        order_code=o.order_code,
        customer_id=o.customer_id,
        customer_name=o.customer.full_name if o.customer else None,
        customer_code=o.customer.customer_code if o.customer else None,
        gold_account_id=o.gold_account_id,
        order_date=o.order_date,
        order_type=o.order_type,
        gold_weight=o.gold_weight,
        gold_purity=o.gold_purity,
        gold_rate=o.gold_rate,
        product_amount=o.product_amount,
        making_charges=o.making_charges,
        wastage_charges=o.wastage_charges,
        gst_amount=o.gst_amount,
        discount_amount=o.discount_amount,
        total_amount=o.total_amount,
        payment_status=o.payment_status,
        order_status=o.order_status,
        notes=o.notes,
        reversal_reason=o.reversal_reason,
        items=o.items or [],
        created_at=o.created_at,
    )


@router.get("", response_model=PaginatedResponse[OrderOut])
def list_orders(
    search: Optional[str] = Query(default=None),
    order_status: Optional[str] = Query(default=None),
    order_type: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=200),
    current_user: User = Depends(require_permission("orders:read", "orders:read_own")),
    db: Session = Depends(get_db),
):
    query = db.query(Order).options(joinedload(Order.customer), joinedload(Order.items))
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        query = query.filter(Order.customer_id == scoped_cid)
    elif customer_id:
        query = query.filter(Order.customer_id == customer_id)

    if search:
        term = f"%{search.strip()}%"
        query = query.join(Customer).filter(
            or_(Order.order_code.ilike(term), Customer.full_name.ilike(term), Customer.customer_code.ilike(term))
        )
    if order_status:
        query = query.filter(Order.order_status == order_status)
    if order_type:
        query = query.filter(Order.order_type == order_type)
    if payment_status:
        query = query.filter(Order.payment_status == payment_status)

    total = query.count()
    items = query.order_by(Order.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_order(o) for o in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.post("", response_model=OrderOut, status_code=201)
def create_order(
    payload: OrderCreate,
    current_user: User = Depends(require_permission("orders:write", "orders:write_own")),
    db: Session = Depends(get_db),
):
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and payload.customer_id != scoped_cid:
        raise ForbiddenException("Customers can only create orders for themselves")

    customer = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise NotFoundException("Customer")

    gold_account = None
    purity = payload.gold_purity
    if payload.gold_account_id:
        gold_account = db.query(GoldAccount).filter(GoldAccount.id == payload.gold_account_id).first()
        if not gold_account or gold_account.customer_id != customer.id:
            raise BadRequestException("Invalid gold account for this customer")
        if gold_account.account_status != "Active":
            raise BadRequestException(f"Gold account {gold_account.account_number} is {gold_account.account_status}")
        purity = gold_account.gold_purity

    rate_obj = get_active_rate(db, purity)
    if not rate_obj:
        raise BadRequestException(f"No active demo gold rate configured for {purity}")
    gold_rate = Decimal(str(rate_obj.rate_per_gram)).quantize(Decimal("0.01"))

    gold_weight = Decimal(str(payload.gold_weight or 0)).quantize(Decimal("0.0001"))
    product_amount = Decimal("0.00")
    making_charges = Decimal("0.00")
    wastage_charges = Decimal("0.00")
    order_items: list[OrderItem] = []

    if payload.items:
        total_weight = Decimal("0.0000")
        for item in payload.items:
            if item.product_id:
                prod = db.query(Product).filter(Product.id == item.product_id, Product.is_deleted == False).first()
                if not prod:
                    raise NotFoundException(f"Product {item.product_id}")
                item_rate_obj = get_active_rate(db, prod.purity)
                item_rate = Decimal(str(item_rate_obj.rate_per_gram)) if item_rate_obj else gold_rate
                qty = item.quantity
                wt = (Decimal(str(prod.net_weight)) * qty).quantize(Decimal("0.0001"))
                p_amt = (wt * item_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                mk = (Decimal(str(prod.making_charges)) * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                ws = (p_amt * (Decimal(str(prod.wastage_percentage)) / Decimal("100"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                line_total = p_amt + mk + ws
                total_weight += wt
                product_amount += p_amt
                making_charges += mk
                wastage_charges += ws
                order_items.append(
                    OrderItem(
                        product_id=prod.id,
                        item_name=prod.name,
                        quantity=qty,
                        weight_grams=wt,
                        rate_per_gram=item_rate,
                        making_charges=mk,
                        wastage_charges=ws,
                        line_total=line_total,
                    )
                )
            else:
                wt = Decimal(str(item.weight_grams or gold_weight)).quantize(Decimal("0.0001"))
                p_amt = (wt * gold_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                total_weight += wt
                product_amount += p_amt
                order_items.append(
                    OrderItem(
                        item_name=item.item_name or f"{purity} Digital Gold",
                        quantity=item.quantity,
                        weight_grams=wt,
                        rate_per_gram=gold_rate,
                        making_charges=Decimal("0.00"),
                        wastage_charges=Decimal("0.00"),
                        line_total=p_amt,
                    )
                )
        gold_weight = total_weight
    else:
        if payload.order_type == "Digital Gold Purchase" and payload.purchase_amount and gold_weight <= Decimal("0"):
            # Purchase amount includes 3% GST -> base = amount / 1.03
            base_amt = (Decimal(str(payload.purchase_amount)) / (Decimal("1") + GST_RATE)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            gold_weight = (base_amt / gold_rate).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            product_amount = (gold_weight * gold_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            if gold_weight <= Decimal("0"):
                raise BadRequestException("Provide gold_weight, purchase_amount, or product items")
            product_amount = (gold_weight * gold_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if payload.order_type == "Gold Redemption":
        if not gold_account:
            raise BadRequestException("A gold account is required for Gold Redemption")
        if Decimal(str(gold_account.current_balance)) < gold_weight:
            raise BadRequestException(
                f"Insufficient gold balance ({gold_account.current_balance} g) for redemption of {gold_weight} g"
            )

    subtotal = product_amount + making_charges + wastage_charges - Decimal(str(payload.discount_amount))
    if subtotal < Decimal("0"):
        subtotal = Decimal("0.00")
    gst_amount = (subtotal * GST_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total_amount = (subtotal + gst_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    max_id = db.query(func.max(Order.id)).scalar()
    order = Order(
        order_code=next_code("ORD", max_id, 5),
        customer_id=customer.id,
        gold_account_id=gold_account.id if gold_account else None,
        order_date=datetime.now(timezone.utc),
        order_type=payload.order_type,
        gold_weight=gold_weight,
        gold_purity=purity,
        gold_rate=gold_rate,
        product_amount=product_amount,
        making_charges=making_charges,
        wastage_charges=wastage_charges,
        gst_amount=gst_amount,
        discount_amount=payload.discount_amount,
        total_amount=total_amount,
        payment_status="Not Applicable" if payload.order_type == "Gold Redemption" else "Pending",
        order_status="Draft" if payload.is_draft else "Pending",
        created_by_user_id=current_user.id,
        notes=payload.notes,
        items=order_items,
    )
    db.add(order)
    db.flush()

    log_activity(
        db,
        user=current_user,
        action="Create Order",
        module="Orders",
        record_id=order.order_code,
        description=f"Created {order.order_type} order {order.order_code} ({order.gold_weight} g, INR {order.total_amount})",
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    current_user: User = Depends(require_permission("orders:read", "orders:read_own")),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.customer), joinedload(Order.items))
        .filter(Order.id == order_id)
        .first()
    )
    if not order:
        raise NotFoundException("Order")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and order.customer_id != scoped_cid:
        raise ForbiddenException("You can only view your own orders")
    return _serialize_order(order)


@router.put("/{order_id}", response_model=OrderOut)
def update_draft_order(
    order_id: int,
    payload: OrderUpdate,
    current_user: User = Depends(require_permission("orders:write")),
    db: Session = Depends(get_db),
):
    order = db.query(Order).options(joinedload(Order.customer), joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundException("Order")
    if order.order_status in {"Completed", "Cancelled", "Reversed"}:
        raise BadRequestException(f"Cannot modify an order in '{order.order_status}' status")

    if payload.gold_weight is not None and order.order_status == "Draft":
        order.gold_weight = payload.gold_weight
        order.product_amount = (order.gold_weight * order.gold_rate).quantize(Decimal("0.01"))
    if payload.discount_amount is not None:
        order.discount_amount = payload.discount_amount
    if payload.notes is not None:
        order.notes = payload.notes

    subtotal = order.product_amount + order.making_charges + order.wastage_charges - order.discount_amount
    if subtotal < Decimal("0"):
        subtotal = Decimal("0.00")
    order.gst_amount = (subtotal * GST_RATE).quantize(Decimal("0.01"))
    order.total_amount = (subtotal + order.gst_amount).quantize(Decimal("0.01"))

    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.post("/{order_id}/confirm", response_model=OrderOut)
def confirm_or_complete_order(
    order_id: int,
    current_user: User = Depends(require_permission("orders:approve", "orders:write")),
    db: Session = Depends(get_db),
):
    order = db.query(Order).options(joinedload(Order.customer), joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundException("Order")
    if order.order_status in {"Completed", "Cancelled", "Reversed"}:
        raise BadRequestException(f"Order {order.order_code} is already {order.order_status}")

    if order.order_type == "Gold Redemption":
        if not order.gold_account_id:
            raise BadRequestException("Gold account missing for redemption order")
        account = db.query(GoldAccount).filter(GoldAccount.id == order.gold_account_id).first()
        if not account:
            raise NotFoundException("Gold Account")
        record_gold_transaction(
            db,
            account=account,
            transaction_type="Redemption",
            grams=order.gold_weight,
            rate_per_gram=order.gold_rate,
            amount=order.total_amount,
            order_id=order.id,
            description=f"Gold Redemption approved via Order {order.order_code}",
            user=current_user,
        )
        order.order_status = "Completed"
        order.approved_by_user_id = current_user.id
    else:
        if order.order_status in {"Draft", "Pending"}:
            order.order_status = "Confirmed"
        elif order.order_status in {"Confirmed", "Processing"}:
            order.order_status = "Completed"
            order.approved_by_user_id = current_user.id

    create_notification(
        db,
        title=f"Order {order.order_status}",
        message=f"Order {order.order_code} ({order.order_type}) is now {order.order_status}.",
        category="Order",
        severity="success" if order.order_status == "Completed" else "info",
        link=f"/orders/{order.id}",
    )
    log_activity(
        db,
        user=current_user,
        action=f"Order {order.order_status}",
        module="Orders",
        record_id=order.order_code,
        description=f"Order {order.order_code} moved to {order.order_status}",
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int,
    current_user: User = Depends(require_permission("orders:write")),
    db: Session = Depends(get_db),
):
    order = db.query(Order).options(joinedload(Order.customer), joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundException("Order")
    if order.order_status in {"Completed", "Reversed"}:
        raise BadRequestException(f"Cannot cancel a {order.order_status} order; use reversal instead")
    order.order_status = "Cancelled"
    log_activity(
        db,
        user=current_user,
        action="Cancel Order",
        module="Orders",
        record_id=order.order_code,
        description=f"Cancelled order {order.order_code}",
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.post("/{order_id}/reverse", response_model=OrderOut)
def reverse_order(
    order_id: int,
    payload: OrderReverseRequest,
    current_user: User = Depends(require_permission("orders:reverse")),
    db: Session = Depends(get_db),
):
    order = db.query(Order).options(joinedload(Order.customer), joinedload(Order.items)).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundException("Order")
    if order.order_status == "Reversed":
        raise BadRequestException("Order is already reversed")

    order.order_status = "Reversed"
    order.reversal_reason = payload.reason
    log_audit(
        db,
        user=current_user,
        action="REVERSE_ORDER",
        entity_type="order",
        entity_id=order.id,
        after_state={"status": "Reversed", "reason": payload.reason},
    )
    log_activity(
        db,
        user=current_user,
        action="Reverse Order",
        module="Orders",
        record_id=order.order_code,
        description=f"Reversed order {order.order_code}: {payload.reason}",
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(order)


@router.get("/{order_id}/invoice/pdf")
def download_order_invoice_pdf(
    order_id: int,
    current_user: User = Depends(require_permission("orders:read", "orders:read_own")),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .options(joinedload(Order.customer), joinedload(Order.items))
        .filter(Order.id == order_id)
        .first()
    )
    if not order:
        raise NotFoundException("Order")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and order.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")

    rows = [
        [
            it.item_name,
            str(it.quantity),
            format_grams(it.weight_grams),
            format_inr(it.rate_per_gram),
            format_inr(it.line_total),
        ]
        for it in (order.items or [])
    ] or [
        [
            f"{order.order_type} ({order.gold_purity})",
            "1",
            format_grams(order.gold_weight),
            format_inr(order.gold_rate),
            format_inr(order.product_amount),
        ]
    ]
    pdf_bytes = build_pdf_document(
        title="Tax Invoice (DEMO)",
        subtitle=f"Order {order.order_code} — {order.order_type}",
        meta_rows=[
            ("Customer", f"{order.customer.full_name} ({order.customer.customer_code})"),
            ("Order Date", format_date_in(order.order_date)),
            ("Order Status", order.order_status),
            ("Payment Status", order.payment_status),
            ("GST (3%)", format_inr(order.gst_amount)),
            ("Discount", format_inr(order.discount_amount)),
            ("Total Amount", format_inr(order.total_amount)),
        ],
        table_headers=["Item", "Qty", "Weight", "Rate/g", "Amount"],
        table_rows=rows,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=invoice_{order.order_code}.pdf"},
    )

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.bid import Bid
from app.models.rfq import RFQ, RFQStatus
from app.schemas.rfq import SupplierRank


def get_current_utc() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(UTC)


def check_and_update_auction_status(
    rfq: RFQ, db: Session, now: datetime | None = None
) -> str:
    """Check if the auction has expired and update status to CLOSED or FORCE_CLOSED."""
    if rfq.status in [RFQStatus.CLOSED.value, RFQStatus.FORCE_CLOSED.value]:
        return rfq.status

    current_time = now or get_current_utc()

    if current_time >= rfq.forced_closing_time:
        rfq.status = RFQStatus.FORCE_CLOSED.value
        log = ActivityLog(
            rfq_id=rfq.id,
            event_type="AUCTION_FORCE_CLOSED",
            summary=f"Auction reached forced closing time ({rfq.forced_closing_time.isoformat()}) and was force-closed.",
            created_at=current_time,
        )
        db.add(log)
        db.flush()
        return rfq.status

    if current_time >= rfq.current_closing_time:
        rfq.status = RFQStatus.CLOSED.value
        log = ActivityLog(
            rfq_id=rfq.id,
            event_type="AUCTION_CLOSED",
            summary=f"Auction reached closing time ({rfq.current_closing_time.isoformat()}) and closed.",
            created_at=current_time,
        )
        db.add(log)
        db.flush()
        return rfq.status

    return rfq.status


def calculate_supplier_rankings(bids: list[Bid]) -> list[SupplierRank]:
    """Calculate current supplier rankings based on each supplier's latest accepted bid.

    Lower total price ranks higher (L1, L2, L3).
    """
    if not bids:
        return []

    # Filter to each supplier's latest bid (sort desc by created_at, id to ensure determinism)
    latest_bids_by_supplier: dict[str, Bid] = {}
    sorted_input_bids = sorted(
        bids,
        key=lambda b: (b.created_at, b.id or 0),
        reverse=True,
    )
    for bid in sorted_input_bids:
        if bid.supplier_name not in latest_bids_by_supplier:
            latest_bids_by_supplier[bid.supplier_name] = bid

    # Sort suppliers by total_quote ascending. Tiebreaker: earlier submission time
    sorted_bids = sorted(
        latest_bids_by_supplier.values(),
        key=lambda b: (b.total_quote, b.created_at),
    )

    rankings: list[SupplierRank] = []
    for idx, bid in enumerate(sorted_bids, start=1):
        rankings.append(
            SupplierRank(
                rank=idx,
                rank_label=f"L{idx}",
                supplier_name=bid.supplier_name,
                total_quote=bid.total_quote,
                freight_charges=bid.freight_charges,
                origin_charges=bid.origin_charges,
                destination_charges=bid.destination_charges,
                transit_time_days=bid.transit_time_days,
                submitted_at=bid.created_at,
            )
        )

    return rankings


def evaluate_extension(
    rfq: RFQ,
    new_bid_time: datetime,
    prev_ranks: list[SupplierRank],
    new_ranks: list[SupplierRank],
) -> tuple[bool, int, datetime, list[str]]:
    """Evaluate whether an incoming bid triggers an auction extension.

    Returns: (is_extended, extension_minutes, new_closing_time, trigger_reasons)
    """
    window_minutes = rfq.trigger_window_x
    window_start = rfq.current_closing_time - timedelta(minutes=window_minutes)

    # Check if the bid fell inside the trigger window [current_closing - X, current_closing]
    if not (window_start <= new_bid_time < rfq.current_closing_time):
        return False, 0, rfq.current_closing_time, []

    trigger_reasons: list[str] = []

    # Trigger A: Any bid submitted within last X minutes
    if rfq.trigger_on_bid:
        trigger_reasons.append(f"Bid received in last {window_minutes}m window")

    # Trigger B: Any supplier ranking changed
    if rfq.trigger_on_rank_change:
        prev_map = {r.supplier_name: r.rank for r in prev_ranks}
        new_map = {r.supplier_name: r.rank for r in new_ranks}
        if prev_map != new_map:
            trigger_reasons.append("Supplier rankings changed")

    # Trigger C: L1 supplier identity changed
    if rfq.trigger_on_l1_change:
        prev_l1 = prev_ranks[0].supplier_name if prev_ranks else None
        new_l1 = new_ranks[0].supplier_name if new_ranks else None
        if new_l1 and new_l1 != prev_l1:
            trigger_reasons.append(f"L1 supplier changed to {new_l1}")

    if not trigger_reasons:
        return False, 0, rfq.current_closing_time, []

    # Extension formula: min(current_closing + Y, forced_closing)
    extension_y = rfq.extension_duration_y
    proposed_closing = rfq.current_closing_time + timedelta(minutes=extension_y)
    new_closing = min(proposed_closing, rfq.forced_closing_time)

    if new_closing > rfq.current_closing_time:
        actual_ext_seconds = int(
            (new_closing - rfq.current_closing_time).total_seconds()
        )
        actual_ext_minutes = max(1, actual_ext_seconds // 60)
        return True, actual_ext_minutes, new_closing, trigger_reasons

    return False, 0, rfq.current_closing_time, []


def submit_bid(
    rfq_id: int,
    supplier_name: str,
    freight_charges: Decimal,
    origin_charges: Decimal,
    destination_charges: Decimal,
    transit_time_days: int,
    quote_validity_date: datetime,
    db: Session,
    submission_time: datetime | None = None,
) -> tuple[Bid, list[SupplierRank], bool, int, datetime]:
    """Atomic bid submission with row-level locking on RFQ."""
    now = submission_time or get_current_utc()

    # Lock RFQ row using SELECT FOR UPDATE
    rfq = db.query(RFQ).filter(RFQ.id == rfq_id).with_for_update().first()
    if not rfq:
        raise ValueError(f"RFQ with ID {rfq_id} not found.")

    # Check status and update if expired
    status = check_and_update_auction_status(rfq, db, now=now)
    if status in [RFQStatus.CLOSED.value, RFQStatus.FORCE_CLOSED.value]:
        raise ValueError(f"Cannot submit bid: Auction is {status}.")

    if now < rfq.bid_start_time:
        raise ValueError(
            f"Cannot submit bid: Auction has not started yet (starts at {rfq.bid_start_time.isoformat()})."
        )

    # Fetch existing bids to compare previous rankings
    existing_bids = (
        db.query(Bid)
        .filter(Bid.rfq_id == rfq.id)
        .order_by(Bid.created_at.desc(), Bid.id.desc())
        .all()
    )
    prev_ranks = calculate_supplier_rankings(existing_bids)

    # Compute total quote
    total_quote = freight_charges + origin_charges + destination_charges

    # Insert new bid
    new_bid = Bid(
        rfq_id=rfq.id,
        supplier_name=supplier_name.strip(),
        freight_charges=freight_charges,
        origin_charges=origin_charges,
        destination_charges=destination_charges,
        total_quote=total_quote,
        transit_time_days=transit_time_days,
        quote_validity_date=quote_validity_date,
        created_at=now,
    )
    db.add(new_bid)
    db.flush()

    # Log bid submission activity
    db.add(
        ActivityLog(
            rfq_id=rfq.id,
            event_type="BID_SUBMITTED",
            summary=f"Supplier '{supplier_name}' submitted quote of ₹{total_quote:,.2f}",
            details=f"Freight: ₹{freight_charges:,.2f}, Origin: ₹{origin_charges:,.2f}, Dest: ₹{destination_charges:,.2f}, Transit: {transit_time_days} days",
            created_at=now,
        )
    )

    # Re-calculate rankings with the new bid included
    all_bids = [new_bid] + existing_bids
    new_ranks = calculate_supplier_rankings(all_bids)

    # Check for L1 or Rank changes to log
    prev_l1 = prev_ranks[0].supplier_name if prev_ranks else None
    new_l1 = new_ranks[0].supplier_name if new_ranks else None
    if new_l1 and new_l1 != prev_l1:
        db.add(
            ActivityLog(
                rfq_id=rfq.id,
                event_type="L1_CHANGED",
                summary=f"L1 supplier changed to '{new_l1}' with quote ₹{new_ranks[0].total_quote:,.2f} (previously '{prev_l1 or 'None'}')",
                created_at=now,
            )
        )

    # Evaluate extension
    is_extended, ext_min, new_closing, reasons = evaluate_extension(
        rfq, now, prev_ranks, new_ranks
    )

    if is_extended:
        rfq.current_closing_time = new_closing
        reasons_text = "; ".join(reasons)
        db.add(
            ActivityLog(
                rfq_id=rfq.id,
                event_type="AUCTION_EXTENDED",
                summary=f"Auction closing time extended by {ext_min}m to {new_closing.isoformat()}",
                details=f"Triggers hit: {reasons_text}. Forced closing limit: {rfq.forced_closing_time.isoformat()}",
                created_at=now,
            )
        )

    db.commit()
    db.refresh(new_bid)
    db.refresh(rfq)

    return new_bid, new_ranks, is_extended, ext_min, rfq.current_closing_time

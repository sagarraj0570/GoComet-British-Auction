from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.activity_log import ActivityLog
from app.models.bid import Bid
from app.models.rfq import RFQ, RFQStatus
from app.schemas.bid import BidCreate, BidSubmissionResult
from app.schemas.rfq import (
    ActivityLogOut,
    BidOut,
    RFQCreate,
    RFQDetail,
    RFQSummary,
    RFQUpdate,
)
from app.services.auction_service import (
    calculate_supplier_rankings,
    check_and_update_auction_status,
    get_current_utc,
    submit_bid,
)

DbSession = Annotated[Session, Depends(get_db)]

router = APIRouter(prefix="/api/rfqs", tags=["RFQs"])


@router.post("", response_model=RFQDetail, status_code=status.HTTP_201_CREATED)
def create_rfq(payload: RFQCreate, db: DbSession):
    """Create a new RFQ British Reverse Auction."""
    # Check if reference_id already exists
    existing = db.query(RFQ).filter(RFQ.reference_id == payload.reference_id).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"RFQ with reference ID '{payload.reference_id}' already exists.",
        )

    now = get_current_utc()

    # Determine initial status based on bid_start_time
    initial_status = RFQStatus.ACTIVE.value

    rfq = RFQ(
        name=payload.name,
        reference_id=payload.reference_id,
        bid_start_time=payload.bid_start_time,
        initial_closing_time=payload.initial_closing_time,
        current_closing_time=payload.initial_closing_time,
        forced_closing_time=payload.forced_closing_time,
        pickup_date=payload.pickup_date,
        trigger_window_x=payload.trigger_window_x,
        extension_duration_y=payload.extension_duration_y,
        trigger_on_bid=payload.trigger_on_bid,
        trigger_on_rank_change=payload.trigger_on_rank_change,
        trigger_on_l1_change=payload.trigger_on_l1_change,
        status=initial_status,
        created_at=now,
    )
    db.add(rfq)
    db.flush()

    # Log RFQ creation
    log = ActivityLog(
        rfq_id=rfq.id,
        event_type="RFQ_CREATED",
        summary=f"RFQ '{rfq.name}' ({rfq.reference_id}) created with closing time {rfq.current_closing_time.isoformat()}.",
        details=f"Extension rules: X={rfq.trigger_window_x}m, Y={rfq.extension_duration_y}m, Forced closing: {rfq.forced_closing_time.isoformat()}",
        created_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(rfq)

    return RFQDetail(
        id=rfq.id,
        reference_id=rfq.reference_id,
        name=rfq.name,
        status=rfq.status,
        bid_start_time=rfq.bid_start_time,
        initial_closing_time=rfq.initial_closing_time,
        current_closing_time=rfq.current_closing_time,
        forced_closing_time=rfq.forced_closing_time,
        pickup_date=rfq.pickup_date,
        trigger_window_x=rfq.trigger_window_x,
        extension_duration_y=rfq.extension_duration_y,
        trigger_on_bid=rfq.trigger_on_bid,
        trigger_on_rank_change=rfq.trigger_on_rank_change,
        trigger_on_l1_change=rfq.trigger_on_l1_change,
        current_lowest_bid=None,
        current_l1_supplier=None,
        rankings=[],
        bids=[],
        activity_logs=[
            ActivityLogOut(
                id=log.id,
                rfq_id=log.rfq_id,
                event_type=log.event_type,
                summary=log.summary,
                details=log.details,
                created_at=log.created_at,
            )
        ],
        created_at=rfq.created_at,
    )


@router.get("", response_model=list[RFQSummary])
def list_rfqs(db: DbSession):
    """List all RFQs with current status, lowest bid, and closing times."""
    rfqs = db.query(RFQ).order_by(RFQ.created_at.desc()).all()
    now = get_current_utc()

    summaries: list[RFQSummary] = []
    for rfq in rfqs:
        # Check and update closure status if expired
        check_and_update_auction_status(rfq, db, now=now)

        bids = (
            db.query(Bid)
            .filter(Bid.rfq_id == rfq.id)
            .order_by(Bid.created_at.desc(), Bid.id.desc())
            .all()
        )
        ranks = calculate_supplier_rankings(bids)
        lowest_bid = ranks[0].total_quote if ranks else None
        l1_supplier = ranks[0].supplier_name if ranks else None

        summaries.append(
            RFQSummary(
                id=rfq.id,
                reference_id=rfq.reference_id,
                name=rfq.name,
                status=rfq.status,
                bid_start_time=rfq.bid_start_time,
                initial_closing_time=rfq.initial_closing_time,
                current_closing_time=rfq.current_closing_time,
                forced_closing_time=rfq.forced_closing_time,
                pickup_date=rfq.pickup_date,
                trigger_window_x=rfq.trigger_window_x,
                extension_duration_y=rfq.extension_duration_y,
                trigger_on_bid=rfq.trigger_on_bid,
                trigger_on_rank_change=rfq.trigger_on_rank_change,
                trigger_on_l1_change=rfq.trigger_on_l1_change,
                current_lowest_bid=lowest_bid,
                current_l1_supplier=l1_supplier,
                total_bids_count=len(bids),
                created_at=rfq.created_at,
            )
        )

    db.commit()
    return summaries


@router.get("/{rfq_id}", response_model=RFQDetail)
def get_rfq_details(rfq_id: int, db: DbSession):
    """Get complete details of an RFQ including live rankings, full bid history, and audit log."""
    rfq = db.query(RFQ).filter(RFQ.id == rfq_id).first()
    if not rfq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RFQ with ID {rfq_id} not found.",
        )

    # Check status expiration
    check_and_update_auction_status(rfq, db)
    db.commit()
    db.refresh(rfq)

    bids = (
        db.query(Bid)
        .filter(Bid.rfq_id == rfq.id)
        .order_by(Bid.created_at.desc(), Bid.id.desc())
        .all()
    )
    rankings = calculate_supplier_rankings(bids)
    lowest_bid = rankings[0].total_quote if rankings else None
    l1_supplier = rankings[0].supplier_name if rankings else None

    logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.rfq_id == rfq.id)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
        .all()
    )

    return RFQDetail(
        id=rfq.id,
        reference_id=rfq.reference_id,
        name=rfq.name,
        status=rfq.status,
        bid_start_time=rfq.bid_start_time,
        initial_closing_time=rfq.initial_closing_time,
        current_closing_time=rfq.current_closing_time,
        forced_closing_time=rfq.forced_closing_time,
        pickup_date=rfq.pickup_date,
        trigger_window_x=rfq.trigger_window_x,
        extension_duration_y=rfq.extension_duration_y,
        trigger_on_bid=rfq.trigger_on_bid,
        trigger_on_rank_change=rfq.trigger_on_rank_change,
        trigger_on_l1_change=rfq.trigger_on_l1_change,
        current_lowest_bid=lowest_bid,
        current_l1_supplier=l1_supplier,
        rankings=rankings,
        bids=[BidOut.model_validate(b) for b in bids],
        activity_logs=[ActivityLogOut.model_validate(l) for l in logs],
        created_at=rfq.created_at,
    )


@router.post(
    "/{rfq_id}/bids",
    response_model=BidSubmissionResult,
    status_code=status.HTTP_201_CREATED,
)
def create_bid(rfq_id: int, payload: BidCreate, db: DbSession):
    """Submit a supplier quote for an RFQ with atomic row locking and extension evaluation."""
    try:
        new_bid, rankings, is_extended, ext_min, new_closing = submit_bid(
            rfq_id=rfq_id,
            supplier_name=payload.supplier_name,
            freight_charges=payload.freight_charges,
            origin_charges=payload.origin_charges,
            destination_charges=payload.destination_charges,
            transit_time_days=payload.transit_time_days,
            quote_validity_date=payload.quote_validity_date,
            db=db,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    # Determine supplier's rank
    supplier_rank_obj = next(
        (r for r in rankings if r.supplier_name == new_bid.supplier_name), None
    )
    rank_label = supplier_rank_obj.rank_label if supplier_rank_obj else "Unranked"
    is_l1 = (supplier_rank_obj.rank == 1) if supplier_rank_obj else False

    message = (
        f"Bid accepted at ₹{new_bid.total_quote:,.2f}. Current Rank: {rank_label}."
    )
    if is_extended:
        message += f" Auction closing extended by {ext_min} minutes."

    return BidSubmissionResult(
        success=True,
        message=message,
        bid=payload,
        total_quote=new_bid.total_quote,
        current_rank=rank_label,
        is_l1=is_l1,
        auction_extended=is_extended,
        extension_minutes=ext_min,
        new_closing_time=new_closing,
    )


@router.post("/{rfq_id}/force-close", response_model=RFQSummary)
def force_close_rfq(rfq_id: int, db: DbSession):
    """Manually force close an active auction."""
    rfq = db.query(RFQ).filter(RFQ.id == rfq_id).with_for_update().first()
    if not rfq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"RFQ {rfq_id} not found."
        )

    if rfq.status != RFQStatus.ACTIVE.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Auction is already {rfq.status}.",
        )

    now = get_current_utc()
    rfq.status = RFQStatus.FORCE_CLOSED.value

    log = ActivityLog(
        rfq_id=rfq.id,
        event_type="AUCTION_FORCE_CLOSED",
        summary="Auction was manually force-closed by buyer.",
        created_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(rfq)

    bids = db.query(Bid).filter(Bid.rfq_id == rfq.id).all()
    ranks = calculate_supplier_rankings(bids)

    return RFQSummary(
        id=rfq.id,
        reference_id=rfq.reference_id,
        name=rfq.name,
        status=rfq.status,
        bid_start_time=rfq.bid_start_time,
        initial_closing_time=rfq.initial_closing_time,
        current_closing_time=rfq.current_closing_time,
        forced_closing_time=rfq.forced_closing_time,
        pickup_date=rfq.pickup_date,
        trigger_window_x=rfq.trigger_window_x,
        extension_duration_y=rfq.extension_duration_y,
        trigger_on_bid=rfq.trigger_on_bid,
        trigger_on_rank_change=rfq.trigger_on_rank_change,
        trigger_on_l1_change=rfq.trigger_on_l1_change,
        current_lowest_bid=ranks[0].total_quote if ranks else None,
        current_l1_supplier=ranks[0].supplier_name if ranks else None,
        total_bids_count=len(bids),
        created_at=rfq.created_at,
    )


@router.put("/{rfq_id}", response_model=RFQDetail)
def update_rfq(rfq_id: int, payload: RFQUpdate, db: DbSession):
    """Update an already-created RFQ before bidding starts and when no bids exist."""
    # Lock RFQ row using SELECT FOR UPDATE
    rfq = db.query(RFQ).filter(RFQ.id == rfq_id).with_for_update().first()
    if not rfq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RFQ with ID {rfq_id} not found.",
        )

    now = get_current_utc()

    # Restriction: Cannot edit if auction is closed or force closed
    if rfq.status in [RFQStatus.CLOSED.value, RFQStatus.FORCE_CLOSED.value]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot edit RFQ: Auction is already {rfq.status}.",
        )

    # Restriction 1: Cannot edit if bidding has already started
    if now >= rfq.bid_start_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot edit RFQ: Bidding has already started for this auction.",
        )

    # Restriction 2: Cannot edit if any bids have been submitted
    bids_count = db.query(Bid).filter(Bid.rfq_id == rfq.id).count()
    if bids_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot edit RFQ: One or more bids have already been submitted.",
        )

    # Apply updates (reference_id remains strictly immutable)
    rfq.name = payload.name
    rfq.bid_start_time = payload.bid_start_time
    rfq.initial_closing_time = payload.initial_closing_time
    rfq.current_closing_time = (
        payload.initial_closing_time
    )  # Reset current closing to updated initial closing
    rfq.forced_closing_time = payload.forced_closing_time
    rfq.pickup_date = payload.pickup_date
    rfq.trigger_window_x = payload.trigger_window_x
    rfq.extension_duration_y = payload.extension_duration_y
    rfq.trigger_on_bid = payload.trigger_on_bid
    rfq.trigger_on_rank_change = payload.trigger_on_rank_change
    rfq.trigger_on_l1_change = payload.trigger_on_l1_change

    # Record RFQ_UPDATED event in activity log
    log = ActivityLog(
        rfq_id=rfq.id,
        event_type="RFQ_UPDATED",
        summary=f"RFQ '{rfq.name}' details and schedule updated by buyer.",
        details=(
            f"Start: {rfq.bid_start_time.isoformat()}, Initial Close: {rfq.initial_closing_time.isoformat()}, "
            f"Forced Close: {rfq.forced_closing_time.isoformat()}, X: {rfq.trigger_window_x}m, Y: {rfq.extension_duration_y}m"
        ),
        created_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(rfq)

    logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.rfq_id == rfq.id)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
        .all()
    )

    return RFQDetail(
        id=rfq.id,
        reference_id=rfq.reference_id,
        name=rfq.name,
        status=rfq.status,
        bid_start_time=rfq.bid_start_time,
        initial_closing_time=rfq.initial_closing_time,
        current_closing_time=rfq.current_closing_time,
        forced_closing_time=rfq.forced_closing_time,
        pickup_date=rfq.pickup_date,
        trigger_window_x=rfq.trigger_window_x,
        extension_duration_y=rfq.extension_duration_y,
        trigger_on_bid=rfq.trigger_on_bid,
        trigger_on_rank_change=rfq.trigger_on_rank_change,
        trigger_on_l1_change=rfq.trigger_on_l1_change,
        current_lowest_bid=None,
        current_l1_supplier=None,
        rankings=[],
        bids=[],
        activity_logs=[ActivityLogOut.model_validate(l) for l in logs],
        created_at=rfq.created_at,
    )

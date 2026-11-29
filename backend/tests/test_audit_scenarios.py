import concurrent.futures
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models.activity_log import ActivityLog
from app.models.bid import Bid
from app.models.rfq import RFQ, RFQStatus
from app.services.auction_service import (
    calculate_supplier_rankings,
    check_and_update_auction_status,
    submit_bid,
)
from main import app

client = TestClient(app)


def test_scenario_1_latest_bid_rule():
    """SCENARIO 1: LATEST BID RULE

    - Supplier A submits 50,000.
    - Supplier A submits 45,000.
    - Supplier A submits 55,000.
    - Confirm that 55,000 is now used for Supplier A's ranking.
    - Confirm all three submissions remain in bid history.
    """
    now = datetime.now(UTC)
    ref_id = f"AUDIT-S1-{int(now.timestamp())}"
    rfq_payload = {
        "name": "Audit Scenario 1 - Latest Bid Rule",
        "reference_id": ref_id,
        "bid_start_time": (now - timedelta(minutes=10)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
    }
    rfq = client.post("/api/rfqs", json=rfq_payload).json()
    rfq_id = rfq["id"]

    # 1. Supplier A submits 50,000
    res1 = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier A",
            "freight_charges": 30000,
            "origin_charges": 10000,
            "destination_charges": 10000,
            "transit_time_days": 2,
            "quote_validity_date": (now + timedelta(days=5)).isoformat(),
        },
    )
    assert res1.status_code == 201

    # 2. Supplier A submits 45,000
    res2 = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier A",
            "freight_charges": 25000,
            "origin_charges": 10000,
            "destination_charges": 10000,
            "transit_time_days": 2,
            "quote_validity_date": (now + timedelta(days=5)).isoformat(),
        },
    )
    assert res2.status_code == 201

    # 3. Supplier A submits 55,000 (higher than previous!)
    res3 = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier A",
            "freight_charges": 35000,
            "origin_charges": 10000,
            "destination_charges": 10000,
            "transit_time_days": 2,
            "quote_validity_date": (now + timedelta(days=5)).isoformat(),
        },
    )
    assert res3.status_code == 201

    # Verify details
    details = client.get(f"/api/rfqs/{rfq_id}").json()
    # Confirm all three submissions remain in bid history
    assert len(details["bids"]) == 3
    # Confirm that 55,000 is used for Supplier A's current ranking
    assert len(details["rankings"]) == 1
    assert details["rankings"][0]["supplier_name"] == "Supplier A"
    assert Decimal(str(details["rankings"][0]["total_quote"])) == Decimal("55000.00")
    assert Decimal(str(details["current_lowest_bid"])) == Decimal("55000.00")


def test_scenario_2_rank_change_extension():
    """SCENARIO 2: RANK CHANGE EXTENSION

    - Enable only the rank-change trigger.
    - Submit a bid inside the X-minute window that changes a supplier's rank.
    - Verify exactly one extension occurs.
    """
    now = datetime.now(UTC)
    db = SessionLocal()
    try:
        # Initial closing in 4 minutes, window X = 5m -> now is inside the window
        # forced closing in 20m
        rfq = RFQ(
            reference_id=f"AUDIT-S2-{int(now.timestamp())}",
            name="Audit Scenario 2 - Rank Change Only",
            bid_start_time=now - timedelta(minutes=10),
            initial_closing_time=now + timedelta(minutes=4),
            current_closing_time=now + timedelta(minutes=4),
            forced_closing_time=now + timedelta(minutes=20),
            pickup_date=now + timedelta(days=2),
            trigger_window_x=5,
            extension_duration_y=5,
            trigger_on_bid=False,
            trigger_on_rank_change=True,
            trigger_on_l1_change=False,
            status=RFQStatus.ACTIVE.value,
            created_at=now - timedelta(minutes=10),
        )
        db.add(rfq)
        db.commit()
        db.refresh(rfq)

        # Baseline: Supplier A = 50,000 (L1), Supplier B = 60,000 (L2) submitted before window
        db.add(
            Bid(
                rfq_id=rfq.id,
                supplier_name="Supplier A",
                freight_charges=Decimal(30000),
                origin_charges=Decimal(10000),
                destination_charges=Decimal(10000),
                total_quote=Decimal(50000),
                transit_time_days=2,
                quote_validity_date=now + timedelta(days=5),
                created_at=now - timedelta(minutes=6),
            )
        )
        db.add(
            Bid(
                rfq_id=rfq.id,
                supplier_name="Supplier B",
                freight_charges=Decimal(40000),
                origin_charges=Decimal(10000),
                destination_charges=Decimal(10000),
                total_quote=Decimal(60000),
                transit_time_days=2,
                quote_validity_date=now + timedelta(days=5),
                created_at=now - timedelta(minutes=6),
            )
        )
        db.commit()

        initial_closing = rfq.current_closing_time

        # Test Case 2A: Supplier B submits 55,000 inside window (now = closing - 4m)
        # Ranks before: Supplier A=1, Supplier B=2
        # Ranks after: Supplier A=1 (50k), Supplier B=2 (55k)
        # Rank did NOT change! Therefore, NO extension should occur.
        _bid_no_change, _, is_ext_1, _, _ = submit_bid(
            rfq_id=rfq.id,
            supplier_name="Supplier B",
            freight_charges=Decimal(35000),
            origin_charges=Decimal(10000),
            destination_charges=Decimal(10000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            db=db,
            submission_time=now,
        )
        assert is_ext_1 is False
        assert rfq.current_closing_time == initial_closing

        # Test Case 2B: Supplier B submits 45,000 inside window (now = closing - 4m)
        # Ranks before: Supplier A=1, Supplier B=2
        # Ranks after: Supplier B=1 (45k), Supplier A=2 (50k)
        # Rank CHANGED! Exactly ONE extension should occur (+5m).
        _bid_change, _, is_ext_2, ext_min, new_closing = submit_bid(
            rfq_id=rfq.id,
            supplier_name="Supplier B",
            freight_charges=Decimal(25000),
            origin_charges=Decimal(10000),
            destination_charges=Decimal(10000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            db=db,
            submission_time=now,
        )
        assert is_ext_2 is True
        assert ext_min == 5
        assert new_closing == initial_closing + timedelta(minutes=5)
        assert rfq.current_closing_time == initial_closing + timedelta(minutes=5)
    finally:
        db.close()


def test_scenario_3_l1_change_extension():
    """SCENARIO 3: L1 CHANGE EXTENSION

    - Enable only the L1-change trigger.
    - Change the leading supplier inside the X-minute window.
    - Verify the extension occurs.
    """
    now = datetime.now(UTC)
    db = SessionLocal()
    try:
        rfq = RFQ(
            reference_id=f"AUDIT-S3-{int(now.timestamp())}",
            name="Audit Scenario 3 - L1 Change Only",
            bid_start_time=now - timedelta(minutes=10),
            initial_closing_time=now + timedelta(minutes=4),
            current_closing_time=now + timedelta(minutes=4),
            forced_closing_time=now + timedelta(minutes=20),
            pickup_date=now + timedelta(days=2),
            trigger_window_x=5,
            extension_duration_y=5,
            trigger_on_bid=False,
            trigger_on_rank_change=False,
            trigger_on_l1_change=True,
            status=RFQStatus.ACTIVE.value,
            created_at=now - timedelta(minutes=10),
        )
        db.add(rfq)
        db.commit()

        # Baseline: Supplier A is L1 (50k)
        db.add(
            Bid(
                rfq_id=rfq.id,
                supplier_name="Supplier A",
                freight_charges=Decimal(30000),
                origin_charges=Decimal(10000),
                destination_charges=Decimal(10000),
                total_quote=Decimal(50000),
                transit_time_days=2,
                quote_validity_date=now + timedelta(days=5),
                created_at=now - timedelta(minutes=6),
            )
        )
        db.commit()
        initial_closing = rfq.current_closing_time

        # Test Case 3A: Supplier A bids 48,000 inside window
        # Supplier A was already L1. L1 supplier identity did NOT change!
        # Extension should NOT occur.
        _, _, is_ext_1, _, _ = submit_bid(
            rfq_id=rfq.id,
            supplier_name="Supplier A",
            freight_charges=Decimal(28000),
            origin_charges=Decimal(10000),
            destination_charges=Decimal(10000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            db=db,
            submission_time=now,
        )
        assert is_ext_1 is False
        assert rfq.current_closing_time == initial_closing

        # Test Case 3B: Supplier B bids 45,000 inside window
        # L1 changes from Supplier A to Supplier B!
        # Extension SHOULD occur!
        _, ranks_2, is_ext_2, _ext_min, new_closing = submit_bid(
            rfq_id=rfq.id,
            supplier_name="Supplier B",
            freight_charges=Decimal(25000),
            origin_charges=Decimal(10000),
            destination_charges=Decimal(10000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            db=db,
            submission_time=now,
        )
        assert is_ext_2 is True
        assert ranks_2[0].supplier_name == "Supplier B"
        assert new_closing == initial_closing + timedelta(minutes=5)
    finally:
        db.close()


def test_scenario_4_multiple_triggers_single_extension():
    """SCENARIO 4: MULTIPLE TRIGGERS

    - Enable all three triggers.
    - Submit one bid satisfying all three (in window, changes rank, changes L1).
    - Verify the system does not accidentally apply three extensions for one submission.
    """
    now = datetime.now(UTC)
    db = SessionLocal()
    try:
        rfq = RFQ(
            reference_id=f"AUDIT-S4-{int(now.timestamp())}",
            name="Audit Scenario 4 - Multiple Triggers",
            bid_start_time=now - timedelta(minutes=10),
            initial_closing_time=now + timedelta(minutes=3),
            current_closing_time=now + timedelta(minutes=3),
            forced_closing_time=now + timedelta(minutes=30),
            pickup_date=now + timedelta(days=2),
            trigger_window_x=5,
            extension_duration_y=7,  # +7 minutes
            trigger_on_bid=True,
            trigger_on_rank_change=True,
            trigger_on_l1_change=True,
            status=RFQStatus.ACTIVE.value,
            created_at=now - timedelta(minutes=10),
        )
        db.add(rfq)
        db.commit()

        # Baseline: Supplier A is L1 with 50,000
        db.add(
            Bid(
                rfq_id=rfq.id,
                supplier_name="Supplier A",
                freight_charges=Decimal(30000),
                origin_charges=Decimal(10000),
                destination_charges=Decimal(10000),
                total_quote=Decimal(50000),
                transit_time_days=2,
                quote_validity_date=now + timedelta(days=5),
                created_at=now - timedelta(minutes=6),
            )
        )
        db.commit()

        initial_closing = rfq.current_closing_time

        # Submit bid by Supplier B for 40,000 inside window (now = closing - 3m)
        # This satisfies ALL THREE:
        # 1. trigger_on_bid: bid inside window
        # 2. trigger_on_rank_change: rank changed (Supplier B=1, Supplier A=2)
        # 3. trigger_on_l1_change: L1 changed (A -> B)
        _, _, is_ext, ext_min, new_closing = submit_bid(
            rfq_id=rfq.id,
            supplier_name="Supplier B",
            freight_charges=Decimal(20000),
            origin_charges=Decimal(10000),
            destination_charges=Decimal(10000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            db=db,
            submission_time=now,
        )

        assert is_ext is True
        # Verify exactly ONE extension of Y=7 minutes was applied, NOT 3 * 7 = 21 minutes!
        assert ext_min == 7
        assert new_closing == initial_closing + timedelta(minutes=7)
        assert rfq.current_closing_time == initial_closing + timedelta(minutes=7)
    finally:
        db.close()


def test_scenario_5_closing_boundary_conditions():
    """SCENARIO 5: CLOSING BOUNDARY

    - Test a bid immediately before closing.
    - Test a bid exactly at closing.
    - Test a bid after closing.
    - Verify the correct acceptance/rejection behavior.
    """
    now = datetime.now(UTC)
    closing_time = now + timedelta(minutes=5)
    db = SessionLocal()
    try:
        rfq = RFQ(
            reference_id=f"AUDIT-S5-{int(now.timestamp())}",
            name="Audit Scenario 5 - Closing Boundary",
            bid_start_time=now - timedelta(minutes=10),
            initial_closing_time=closing_time,
            current_closing_time=closing_time,
            forced_closing_time=now + timedelta(minutes=30),
            pickup_date=now + timedelta(days=2),
            trigger_window_x=1,  # 1 min window
            extension_duration_y=5,
            trigger_on_bid=False,
            trigger_on_rank_change=False,
            trigger_on_l1_change=False,
            status=RFQStatus.ACTIVE.value,
            created_at=now - timedelta(minutes=10),
        )
        db.add(rfq)
        db.commit()

        # 1. Immediately before closing: closing - 1 millisecond -> ACCEPTED
        t_before = closing_time - timedelta(milliseconds=10)
        bid_before, _, _, _, _ = submit_bid(
            rfq_id=rfq.id,
            supplier_name="Supplier Prompt",
            freight_charges=Decimal(30000),
            origin_charges=Decimal(10000),
            destination_charges=Decimal(10000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            db=db,
            submission_time=t_before,
        )
        assert bid_before.id is not None

        # 2. Exactly at closing: t == closing_time -> REJECTED (Auction closes)
        with pytest.raises(ValueError) as exc_exact:
            submit_bid(
                rfq_id=rfq.id,
                supplier_name="Supplier OnTheDot",
                freight_charges=Decimal(25000),
                origin_charges=Decimal(10000),
                destination_charges=Decimal(10000),
                transit_time_days=2,
                quote_validity_date=now + timedelta(days=5),
                db=db,
                submission_time=closing_time,
            )
        assert "CLOSED" in str(exc_exact.value)

        # 3. After closing: t > closing_time -> REJECTED
        t_after = closing_time + timedelta(seconds=1)
        with pytest.raises(ValueError) as exc_after:
            submit_bid(
                rfq_id=rfq.id,
                supplier_name="Supplier Late",
                freight_charges=Decimal(20000),
                origin_charges=Decimal(10000),
                destination_charges=Decimal(10000),
                transit_time_days=2,
                quote_validity_date=now + timedelta(days=5),
                db=db,
                submission_time=t_after,
            )
        assert "CLOSED" in str(exc_after.value)
    finally:
        db.close()


def test_scenario_6_forced_closure():
    """SCENARIO 6: FORCED CLOSURE

    - Verify the closing time never exceeds forced_closing_time.
    - Verify bids are rejected at the forced deadline.
    - Verify automatic closure updates the status to FORCE_CLOSED.
    """
    now = datetime.now(UTC)
    # Closing in 2m, forced closing in 4m, extension Y = 10m
    rfq_close = now + timedelta(minutes=2)
    forced_close = now + timedelta(minutes=4)

    db = SessionLocal()
    try:
        rfq = RFQ(
            reference_id=f"AUDIT-S6-{int(now.timestamp())}",
            name="Audit Scenario 6 - Forced Closure",
            bid_start_time=now - timedelta(minutes=10),
            initial_closing_time=rfq_close,
            current_closing_time=rfq_close,
            forced_closing_time=forced_close,
            pickup_date=now + timedelta(days=2),
            trigger_window_x=5,
            extension_duration_y=10,  # 10m extension would reach now + 12m!
            trigger_on_bid=True,
            status=RFQStatus.ACTIVE.value,
            created_at=now - timedelta(minutes=10),
        )
        db.add(rfq)
        db.commit()

        # Submit bid in window (now is 2m before closing)
        # Extension is triggered: proposed = rfq_close + 10m = now + 12m.
        # But forced_close is now + 4m.
        # Verified: closing time MUST NEVER exceed forced_closing_time!
        _, _, is_ext, _, new_closing = submit_bid(
            rfq_id=rfq.id,
            supplier_name="Supplier CapTest",
            freight_charges=Decimal(30000),
            origin_charges=Decimal(10000),
            destination_charges=Decimal(10000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            db=db,
            submission_time=now,
        )
        assert is_ext is True
        assert new_closing == forced_close
        assert rfq.current_closing_time == forced_close

        # Verify automatic status update to FORCE_CLOSED at forced deadline
        status_at_forced = check_and_update_auction_status(rfq, db, now=forced_close)
        assert status_at_forced == "FORCE_CLOSED"
        assert rfq.status == "FORCE_CLOSED"

        # Verify bids are rejected at the forced deadline
        with pytest.raises(ValueError) as exc_at_forced:
            submit_bid(
                rfq_id=rfq.id,
                supplier_name="Supplier Late",
                freight_charges=Decimal(20000),
                origin_charges=Decimal(10000),
                destination_charges=Decimal(10000),
                transit_time_days=2,
                quote_validity_date=now + timedelta(days=5),
                db=db,
                submission_time=forced_close,
            )
        assert "FORCE_CLOSED" in str(exc_at_forced.value)
    finally:
        db.close()


def test_scenario_7_concurrency():
    """SCENARIO 7: CONCURRENCY

    - Submit simultaneous bids from multiple suppliers using multi-threading.
    - Verify no bid is lost.
    - Verify rankings are correct.
    - Verify extensions and activity logs remain consistent.
    """
    now = datetime.now(UTC)
    ref_id = f"AUDIT-S7-{int(now.timestamp())}"
    rfq_payload = {
        "name": "Audit Scenario 7 - Concurrency Test",
        "reference_id": ref_id,
        "bid_start_time": (now - timedelta(minutes=10)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
    }
    rfq = client.post("/api/rfqs", json=rfq_payload).json()
    rfq_id = rfq["id"]

    supplier_quotes = [
        ("Supplier A", 50000),
        ("Supplier B", 48000),
        ("Supplier C", 46000),
        ("Supplier D", 44000),
        ("Supplier E", 42000),
        ("Supplier F", 40000),
    ]

    def submit_supplier_bid(supplier_info):
        name, amount = supplier_info
        # Use separate client or thread request
        res = client.post(
            f"/api/rfqs/{rfq_id}/bids",
            json={
                "supplier_name": name,
                "freight_charges": amount - 5000,
                "origin_charges": 2500,
                "destination_charges": 2500,
                "transit_time_days": 2,
                "quote_validity_date": (now + timedelta(days=5)).isoformat(),
            },
        )
        return res.status_code, res.json()

    # Submit all 6 bids concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(submit_supplier_bid, supplier_quotes))

    for status_code, body in results:
        assert status_code == 201
        assert body["success"] is True

    # Verify final auction state
    details = client.get(f"/api/rfqs/{rfq_id}").json()
    # 1. No bid lost: Exactly 6 bids exist
    assert len(details["bids"]) == 6
    # 2. Exactly 6 ranked suppliers
    assert len(details["rankings"]) == 6
    # 3. L1 must be Supplier F (lowest quote: 40,000)
    assert details["rankings"][0]["supplier_name"] == "Supplier F"
    assert Decimal(str(details["rankings"][0]["total_quote"])) == Decimal("40000.00")
    assert details["current_lowest_bid"] == "40000.00"
    # 4. Activity logs contain RFQ_CREATED + 6 BID_SUBMITTED + L1_CHANGED events
    bid_logs = [
        l for l in details["activity_logs"] if l["event_type"] == "BID_SUBMITTED"
    ]
    assert len(bid_logs) == 6


def test_scenario_8_data_integrity():
    """SCENARIO 8: DATA INTEGRITY

    - Verify total_quote equals freight_charges + origin_charges + destination_charges.
    - Verify monetary calculations use Decimal/Numeric.
    - Verify every accepted bid has an activity log.
    - Verify the latest accepted bid is selected deterministically.
    """
    now = datetime.now(UTC)
    ref_id = f"AUDIT-S8-{int(now.timestamp())}"
    rfq_payload = {
        "name": "Audit Scenario 8 - Data Integrity",
        "reference_id": ref_id,
        "bid_start_time": (now - timedelta(minutes=10)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
    }
    rfq_id = client.post("/api/rfqs", json=rfq_payload).json()["id"]

    freight = Decimal("31250.75")
    origin = Decimal("4250.50")
    dest = Decimal("2498.75")
    expected_total = freight + origin + dest  # 38000.00

    bid_res = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Precision Logistics",
            "freight_charges": float(freight),
            "origin_charges": float(origin),
            "destination_charges": float(dest),
            "transit_time_days": 3,
            "quote_validity_date": (now + timedelta(days=5)).isoformat(),
        },
    ).json()

    # 1. Total quote equals sum of components
    assert Decimal(str(bid_res["total_quote"])) == expected_total

    # 2. Check database row directly for Decimal types and activity logs
    db = SessionLocal()
    try:
        db_bid = db.query(Bid).filter(Bid.rfq_id == rfq_id).first()
        assert isinstance(db_bid.total_quote, Decimal)
        assert db_bid.total_quote == expected_total

        # 3. Check activity log exists for this bid
        log = (
            db.query(ActivityLog)
            .filter(
                ActivityLog.rfq_id == rfq_id, ActivityLog.event_type == "BID_SUBMITTED"
            )
            .first()
        )
        assert log is not None
        assert "38,000.00" in log.summary

        # 4. Check deterministic ranking selection
        # Add another bid with earlier timestamp manually to test sorting
        old_bid = Bid(
            rfq_id=rfq_id,
            supplier_name="Precision Logistics",
            freight_charges=Decimal(20000),
            origin_charges=Decimal(5000),
            destination_charges=Decimal(5000),
            total_quote=Decimal(30000),
            transit_time_days=2,
            quote_validity_date=now + timedelta(days=5),
            created_at=now - timedelta(minutes=5),  # earlier
        )
        db.add(old_bid)
        db.commit()

        # Passed in random/scrambled order to calculate_supplier_rankings
        rankings = calculate_supplier_rankings([old_bid, db_bid])
        # Must pick db_bid (the later one, quote 38,000) deterministically
        assert len(rankings) == 1
        assert rankings[0].total_quote == Decimal("38000.00")
    finally:
        db.close()

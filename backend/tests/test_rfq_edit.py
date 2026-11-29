import time
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models.activity_log import ActivityLog
from app.models.rfq import RFQ, RFQStatus
from main import app

client = TestClient(app)


def test_successful_rfq_edit_before_start():
    """Test updating an RFQ before bid_start_time with 0 bids.

    Verifies:
    - Updated fields (name, dates, config).
    - Reference ID is immutable.
    - current_closing_time is reset to updated initial_closing_time.
    - RFQ_UPDATED activity log entry is recorded.
    """
    now = datetime.now(UTC)
    unique_suffix = int(time.time() * 1000)
    original_ref_id = f"EDIT-OK-{unique_suffix}"

    create_payload = {
        "name": "Original RFQ Name",
        "reference_id": original_ref_id,
        "bid_start_time": (now + timedelta(hours=1)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=3)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=5)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": False,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }

    create_res = client.post("/api/rfqs", json=create_payload)
    assert create_res.status_code == 201
    created_rfq = create_res.json()
    rfq_id = created_rfq["id"]

    new_start = (now + timedelta(hours=2)).isoformat()
    new_initial_close = (now + timedelta(hours=4)).isoformat()
    new_forced_close = (now + timedelta(hours=6)).isoformat()
    new_pickup = (now + timedelta(days=5)).isoformat()

    update_payload = {
        "name": "Updated Freight RFQ Name",
        "bid_start_time": new_start,
        "initial_closing_time": new_initial_close,
        "forced_closing_time": new_forced_close,
        "pickup_date": new_pickup,
        "trigger_window_x": 8,
        "extension_duration_y": 10,
        "trigger_on_bid": True,
        "trigger_on_rank_change": False,
        "trigger_on_l1_change": True,
    }

    update_res = client.put(f"/api/rfqs/{rfq_id}", json=update_payload)
    assert update_res.status_code == 200
    updated_rfq = update_res.json()

    assert updated_rfq["name"] == "Updated Freight RFQ Name"
    assert updated_rfq["reference_id"] == original_ref_id  # Immutable
    assert updated_rfq["trigger_window_x"] == 8
    assert updated_rfq["extension_duration_y"] == 10
    assert updated_rfq["trigger_on_bid"] is True
    assert updated_rfq["trigger_on_rank_change"] is False
    assert updated_rfq["trigger_on_l1_change"] is True

    # Check reset of current_closing_time
    assert updated_rfq["current_closing_time"] == updated_rfq["initial_closing_time"]

    # Verify activity log entry in database
    db = SessionLocal()
    try:
        logs = (
            db.query(ActivityLog)
            .filter(
                ActivityLog.rfq_id == rfq_id,
                ActivityLog.event_type == "RFQ_UPDATED",
            )
            .all()
        )
        assert len(logs) == 1
        assert "Updated Freight RFQ Name" in logs[0].summary
        assert "X: 8m, Y: 10m" in logs[0].details
    finally:
        db.close()


def test_reject_edit_with_invalid_dates():
    """Test rejection when forced_closing_time <= initial_closing_time."""
    now = datetime.now(UTC)
    unique_suffix = int(time.time() * 1000)
    original_ref_id = f"EDIT-DATE-{unique_suffix}"

    create_payload = {
        "name": "Date Validation RFQ",
        "reference_id": original_ref_id,
        "bid_start_time": (now + timedelta(hours=1)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=3)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=5)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
    }

    create_res = client.post("/api/rfqs", json=create_payload)
    assert create_res.status_code == 201
    rfq_id = create_res.json()["id"]

    # 1. forced_closing_time equal to initial_closing_time
    invalid_payload_1 = {
        "name": "Invalid Date RFQ",
        "bid_start_time": (now + timedelta(hours=2)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=4)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=4)).isoformat(),
        "pickup_date": (now + timedelta(days=3)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": True,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }
    res1 = client.put(f"/api/rfqs/{rfq_id}", json=invalid_payload_1)
    assert res1.status_code == 422

    # 2. forced_closing_time before initial_closing_time
    invalid_payload_2 = {
        "name": "Invalid Date RFQ 2",
        "bid_start_time": (now + timedelta(hours=2)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=4)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=3)).isoformat(),
        "pickup_date": (now + timedelta(days=3)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": True,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }
    res2 = client.put(f"/api/rfqs/{rfq_id}", json=invalid_payload_2)
    assert res2.status_code == 422


def test_reject_edit_after_auction_started():
    """Test rejection when bid_start_time is already in the past."""
    now = datetime.now(UTC)
    unique_suffix = int(time.time() * 1000)
    original_ref_id = f"EDIT-STARTED-{unique_suffix}"

    create_payload = {
        "name": "Already Started RFQ",
        "reference_id": original_ref_id,
        "bid_start_time": (now - timedelta(minutes=5)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
    }

    create_res = client.post("/api/rfqs", json=create_payload)
    assert create_res.status_code == 201
    rfq_id = create_res.json()["id"]

    update_payload = {
        "name": "Attempted Edit on Started RFQ",
        "bid_start_time": (now + timedelta(hours=1)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=3)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=5)).isoformat(),
        "pickup_date": (now + timedelta(days=3)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": True,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }

    update_res = client.put(f"/api/rfqs/{rfq_id}", json=update_payload)
    assert update_res.status_code == 400
    assert "started" in update_res.json()["detail"].lower()


def test_reject_edit_after_bids_submitted():
    """Test rejection when one or more bids have already been placed."""
    now = datetime.now(UTC)
    unique_suffix = int(time.time() * 1000)
    original_ref_id = f"EDIT-BIDS-{unique_suffix}"

    create_payload = {
        "name": "RFQ With Bids",
        "reference_id": original_ref_id,
        "bid_start_time": (now - timedelta(minutes=10)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
    }

    create_res = client.post("/api/rfqs", json=create_payload)
    assert create_res.status_code == 201
    rfq_id = create_res.json()["id"]

    bid_res = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier FastLog",
            "freight_charges": 25000,
            "origin_charges": 3000,
            "destination_charges": 2000,
            "transit_time_days": 4,
            "quote_validity_date": (now + timedelta(days=10)).isoformat(),
        },
    )
    assert bid_res.status_code == 201

    update_payload = {
        "name": "Attempted Edit on RFQ with Bids",
        "bid_start_time": (now + timedelta(hours=1)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=3)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=5)).isoformat(),
        "pickup_date": (now + timedelta(days=3)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": True,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }

    update_res = client.put(f"/api/rfqs/{rfq_id}", json=update_payload)
    assert update_res.status_code == 400


def test_reject_edit_on_closed_rfq():
    """Test rejection when RFQ is closed or force closed."""
    now = datetime.now(UTC)
    unique_suffix = int(time.time() * 1000)
    original_ref_id = f"EDIT-CLOSED-{unique_suffix}"

    create_payload = {
        "name": "Closed RFQ Edit Attempt",
        "reference_id": original_ref_id,
        "bid_start_time": (now + timedelta(hours=1)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=3)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=5)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
    }

    create_res = client.post("/api/rfqs", json=create_payload)
    assert create_res.status_code == 201
    rfq_id = create_res.json()["id"]

    # Mark as FORCE_CLOSED directly in DB
    db = SessionLocal()
    try:
        rfq = db.query(RFQ).filter(RFQ.id == rfq_id).first()
        rfq.status = RFQStatus.FORCE_CLOSED
        db.commit()
    finally:
        db.close()

    update_payload = {
        "name": "Attempt on Closed RFQ",
        "bid_start_time": (now + timedelta(hours=2)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=4)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=6)).isoformat(),
        "pickup_date": (now + timedelta(days=3)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": True,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }

    update_res = client.put(f"/api/rfqs/{rfq_id}", json=update_payload)
    assert update_res.status_code == 400
    assert "already force_closed" in update_res.json()["detail"].lower()


def test_reject_edit_nonexistent_rfq():
    """Test 404 for editing a non-existent RFQ."""
    now = datetime.now(UTC)
    update_payload = {
        "name": "Nonexistent RFQ",
        "bid_start_time": (now + timedelta(hours=1)).isoformat(),
        "initial_closing_time": (now + timedelta(hours=3)).isoformat(),
        "forced_closing_time": (now + timedelta(hours=5)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": True,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }

    update_res = client.put("/api/rfqs/999999999", json=update_payload)
    assert update_res.status_code == 404

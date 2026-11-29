from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_rfq_creation_and_listing():
    now = datetime.now(UTC)
    payload = {
        "name": "Delhi to Mumbai Freight",
        "reference_id": f"TEST-RFQ-{int(now.timestamp())}",
        "bid_start_time": (now - timedelta(minutes=5)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=2)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
        "trigger_on_bid": True,
        "trigger_on_rank_change": True,
        "trigger_on_l1_change": True,
    }

    create_res = client.post("/api/rfqs", json=payload)
    assert create_res.status_code == 201
    rfq_data = create_res.json()
    assert rfq_data["name"] == payload["name"]
    assert rfq_data["status"] == "ACTIVE"
    assert len(rfq_data["activity_logs"]) >= 1

    # Check listing
    list_res = client.get("/api/rfqs")
    assert list_res.status_code == 200
    rfqs = list_res.json()
    assert any(r["id"] == rfq_data["id"] for r in rfqs)


def test_bidding_rankings_and_latest_quote_rule():
    now = datetime.now(UTC)
    ref_id = f"TEST-BID-{int(now.timestamp())}"
    rfq_payload = {
        "name": "Bangalore to Chennai Transport",
        "reference_id": ref_id,
        "bid_start_time": (now - timedelta(minutes=10)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=3)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 5,
    }
    rfq_id = client.post("/api/rfqs", json=rfq_payload).json()["id"]

    # 1. Supplier A quotes 50,000 (30,000 freight + 10,000 origin + 10,000 dest)
    bid_a = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier A",
            "freight_charges": 30000,
            "origin_charges": 10000,
            "destination_charges": 10000,
            "transit_time_days": 2,
            "quote_validity_date": (now + timedelta(days=10)).isoformat(),
        },
    ).json()
    assert Decimal(str(bid_a["total_quote"])) == Decimal("50000.00")
    assert bid_a["current_rank"] == "L1"
    assert bid_a["is_l1"] is True

    # 2. Supplier B quotes 47,000
    bid_b = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier B",
            "freight_charges": 27000,
            "origin_charges": 10000,
            "destination_charges": 10000,
            "transit_time_days": 2,
            "quote_validity_date": (now + timedelta(days=10)).isoformat(),
        },
    ).json()
    assert Decimal(str(bid_b["total_quote"])) == Decimal("47000.00")
    assert bid_b["current_rank"] == "L1"

    # 3. Supplier C quotes 45,000
    bid_c = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier C",
            "freight_charges": 25000,
            "origin_charges": 10000,
            "destination_charges": 10000,
            "transit_time_days": 2,
            "quote_validity_date": (now + timedelta(days=10)).isoformat(),
        },
    ).json()
    assert Decimal(str(bid_c["total_quote"])) == Decimal("45000.00")
    assert bid_c["current_rank"] == "L1"

    # 4. Supplier A reduces quote to 43,000 -> Supplier A becomes L1 again!
    bid_a_revised = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier A",
            "freight_charges": 23000,
            "origin_charges": 10000,
            "destination_charges": 10000,
            "transit_time_days": 2,
            "quote_validity_date": (now + timedelta(days=10)).isoformat(),
        },
    ).json()
    assert Decimal(str(bid_a_revised["total_quote"])) == Decimal("43000.00")
    assert bid_a_revised["current_rank"] == "L1"
    assert bid_a_revised["is_l1"] is True

    # Verify overall RFQ details
    details = client.get(f"/api/rfqs/{rfq_id}").json()
    assert len(details["bids"]) == 4  # All 4 bids kept permanently in history
    assert len(details["rankings"]) == 3  # 3 distinct active suppliers
    assert details["rankings"][0]["supplier_name"] == "Supplier A"
    assert details["rankings"][0]["rank_label"] == "L1"
    assert Decimal(str(details["rankings"][0]["total_quote"])) == Decimal("43000.00")
    assert details["rankings"][1]["supplier_name"] == "Supplier C"
    assert details["rankings"][1]["rank_label"] == "L2"
    assert details["rankings"][2]["supplier_name"] == "Supplier B"
    assert details["rankings"][2]["rank_label"] == "L3"


def test_extension_within_trigger_window_and_forced_close_ceiling():
    now = datetime.now(UTC)
    ref_id = f"TEST-EXT-{int(now.timestamp())}"

    # Set closing time 3 minutes from now, with X=5m window, Y=10m extension, forced closing in 8m
    rfq_payload = {
        "name": "Extension Trigger Test",
        "reference_id": ref_id,
        "bid_start_time": (now - timedelta(minutes=10)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=3)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=8)).isoformat(),
        "pickup_date": (now + timedelta(days=1)).isoformat(),
        "trigger_window_x": 5,
        "extension_duration_y": 10,
        "trigger_on_bid": True,
    }
    rfq = client.post("/api/rfqs", json=rfq_payload).json()
    rfq_id = rfq["id"]

    # Submit bid now (which is 3m before closing -> within the 5m window)
    bid_res = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Supplier X",
            "freight_charges": 10000,
            "origin_charges": 2000,
            "destination_charges": 3000,
            "transit_time_days": 1,
            "quote_validity_date": (now + timedelta(days=5)).isoformat(),
        },
    ).json()

    assert bid_res["auction_extended"] is True
    # Initial closing was now + 3m. Proposed was now + 3m + 10m = now + 13m.
    # Forced closing is now + 8m.
    # Therefore, new closing time MUST be capped at forced_closing_time (now + 8m)!
    details = client.get(f"/api/rfqs/{rfq_id}").json()
    assert details["current_closing_time"] == details["forced_closing_time"]


def test_force_close_auction():
    now = datetime.now(UTC)
    ref_id = f"TEST-FC-{int(now.timestamp())}"
    rfq_payload = {
        "name": "Force Close Test",
        "reference_id": ref_id,
        "bid_start_time": (now - timedelta(minutes=5)).isoformat(),
        "initial_closing_time": (now + timedelta(minutes=30)).isoformat(),
        "forced_closing_time": (now + timedelta(minutes=60)).isoformat(),
        "pickup_date": (now + timedelta(days=1)).isoformat(),
    }
    rfq_id = client.post("/api/rfqs", json=rfq_payload).json()["id"]

    # Force close
    fc_res = client.post(f"/api/rfqs/{rfq_id}/force-close")
    assert fc_res.status_code == 200
    assert fc_res.json()["status"] == "FORCE_CLOSED"

    # Attempting to submit bid after closure must fail
    bid_res = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "supplier_name": "Late Supplier",
            "freight_charges": 10000,
            "origin_charges": 1000,
            "destination_charges": 1000,
            "transit_time_days": 1,
            "quote_validity_date": (now + timedelta(days=5)).isoformat(),
        },
    )
    assert bid_res.status_code == 400
    assert "FORCE_CLOSED" in bid_res.json()["detail"]

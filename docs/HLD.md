# High Level Design (HLD) - GoComet British Reverse Auction

This document describes the high-level architecture and system design of the British Reverse Auction system built for the GoComet Full Stack Intern assignment.

---

## 1. System Architecture

The application follows a standard three-tier architecture:
1. **Frontend:** React 19 single-page application built with Vite and styled with Tailwind CSS.
2. **Backend API:** FastAPI (Python 3.13) service handling business logic, validation, and auction state.
3. **Database:** PostgreSQL 19 relational database storing RFQs, bids, and activity logs.

```mermaid
flowchart TD
    subgraph Client ["Client Tier (Browser)"]
        UI_List["Auction Listing Page (/)"]
        UI_Create["Create RFQ Page (/create)"]
        UI_Detail["Auction Details & Bidding Page (/rfqs/:id)"]
        Timer["Live Countdown Timer Component"]
    end

    subgraph Server ["Application Tier (FastAPI Backend)"]
        Router["API Router (/api/rfqs)"]
        Service["Auction Service Engine"]
        Lock["Row Locking (SELECT FOR UPDATE)"]
        Ranker["Ranking Engine"]
        ExtEngine["Extension Evaluator"]
        Closure["Auction Closure Guard"]
    end

    subgraph Data ["Data Tier (PostgreSQL 19)"]
        T_RFQ[("rfqs Table")]
        T_BID[("bids Table")]
        T_LOG[("activity_logs Table")]
    end

    UI_List -->|GET /api/rfqs| Router
    UI_Create -->|POST /api/rfqs| Router
    UI_Detail -->|GET /api/rfqs/:id| Router
    UI_Detail -->|POST /api/rfqs/:id/bids| Router
    UI_Detail -->|POST /api/rfqs/:id/force-close| Router

    Router --> Service
    Service --> Lock
    Lock --> T_RFQ
    Service --> Ranker
    Service --> ExtEngine
    Service --> Closure
    Service --> T_BID
    Service --> T_LOG
```

---

## 2. Component Responsibilities

### Frontend (React 19)
- **Role:** Pure presentation and user interaction layer.
- **Listing Page (`RFQListPage.jsx`):** Fetches and displays auction summary cards with status filtering (`ALL`, `ACTIVE`, `CLOSED`, `FORCE_CLOSED`) and live text search.
- **Creation Page (`CreateRFQPage.jsx`):** Buyer form collecting RFQ details, service date, schedule times, and extension trigger configurations ($X$, $Y$, and Triggers A, B, C).
- **Details Page (`RFQDetailPage.jsx`):** 
  - Real-time countdown timer showing remaining regular time and forced close ceiling.
  - Urgency indicator that pulses amber when the auction enters the $X$-minute trigger window.
  - Supplier Quote Submission form with real-time total quote preview.
  - Dynamic Supplier Rankings leaderboard (highlighting L1).
  - Permanent Bid History table and chronological Activity Log feed.
  - Auto-refreshes data every 3 seconds to keep multiple browser tabs in sync.

### Backend (FastAPI & SQLAlchemy)
- **Role:** Authoritative business logic, validation, and transaction coordinator.
- **Validation:** Pydantic schemas validate all incoming payloads (e.g. initial closing time must be after start time; forced closing cannot be earlier than initial closing; charges must be non-negative).
- **Single Source of Truth:** Rankings, extensions, total prices, and closure states are exclusively calculated by the backend. The frontend never decides an auction outcome.
- **Row-Level Concurrency Control:** During bid submissions, the backend locks the RFQ row using PostgreSQL's `SELECT ... FOR UPDATE`. This ensures simultaneous bids are processed in serial order, avoiding race conditions on rankings and extension triggers.

### Database (PostgreSQL 19)
- **Role:** Relational ACID storage.
- Stores full auction schedules, configurations, permanent bid records, and an append-only audit trail.
- Uses `NUMERIC(12, 2)` for currency and `TIMESTAMP WITH TIME ZONE` for all timestamps.

---

## 3. Core Workflows

### A. Bid Submission & Ranking Flow

```mermaid
sequenceDiagram
    actor Supplier as Supplier / User
    participant API as FastAPI Router
    participant Service as Auction Service
    participant DB as PostgreSQL 19

    Supplier->>API: POST /api/rfqs/{id}/bids (Quote Details)
    API->>Service: submit_bid(payload)
    Service->>DB: BEGIN Transaction
    Service->>DB: SELECT * FROM rfqs WHERE id = :id FOR UPDATE
    DB-->>Service: Locked RFQ Record

    alt Auction Expired or Inactive
        Service-->>API: Raise ValueError (Auction is Closed)
        API-->>Supplier: 400 Bad Request
    else Auction Active
        Service->>DB: INSERT INTO bids (quote details, total_quote)
        Service->>DB: INSERT INTO activity_logs (BID_SUBMITTED)
        Service->>Service: Calculate new rankings (sorted by price asc)
        
        opt L1 Supplier Changed
            Service->>DB: INSERT INTO activity_logs (L1_CHANGED)
        end

        opt Extension Triggered
            Service->>Service: Apply formula: min(current + Y, forced)
            Service->>DB: UPDATE rfqs SET current_closing_time = new_time
            Service->>DB: INSERT INTO activity_logs (AUCTION_EXTENDED)
        end

        Service->>DB: COMMIT Transaction
        Service-->>API: Success Response (New Rank, Extension Info)
        API-->>Supplier: 201 Created (Bid Accepted)
    end
```

### B. Extension Engine Rules & Evaluation

The extension engine evaluates bids submitted within the active window:
$$\text{Window Start} = \text{Current Closing Time} - X \text{ minutes}$$
$$\text{Is In Window} = \text{Window Start} \le \text{Bid Submission Time} < \text{Current Closing Time}$$

If inside the window, the engine checks three configurable triggers:
1. **Trigger A (`trigger_on_bid`):** Any bid received during the last $X$ minutes.
2. **Trigger B (`trigger_on_rank_change`):** Any supplier ranking change compared to the pre-bid state.
3. **Trigger C (`trigger_on_l1_change`):** The supplier at rank 1 changes identity.

If one or more triggers are satisfied:
$$\text{New Closing Time} = \min(\text{Current Closing Time} + Y, \text{Forced Closing Time})$$

- If multiple triggers fire on the same bid, $Y$ minutes is added **once** (not multiplied).
- The new closing time can never exceed `forced_closing_time`.

### C. Auction Closure Flow

- **Regular Closure:** When `now >= current_closing_time` and `now < forced_closing_time`, status changes to `CLOSED`, and an `AUCTION_CLOSED` activity log is written.
- **Forced Closure:** When `now >= forced_closing_time` (or when a buyer clicks "Force Close"), status changes to `FORCE_CLOSED`, and an `AUCTION_FORCE_CLOSED` activity log is written.
- Any bid submitted after regular or forced closure is rejected with HTTP 400.

# Database Schema Design - GoComet British Reverse Auction

This document describes the PostgreSQL 19 database schema design used by the GoComet British Reverse Auction system. The schema is managed through Alembic migrations.

---

## 1. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    RFQS ||--o{ BIDS : "receives"
    RFQS ||--o{ ACTIVITY_LOGS : "logs events for"

    RFQS {
        int id PK
        string reference_id UK "Unique reference, e.g. RFQ-DEL-MUM-1001"
        string name "Descriptive auction title"
        timestamptz bid_start_time "Auction start timestamp"
        timestamptz initial_closing_time "Original scheduled close"
        timestamptz current_closing_time "Dynamic close (updated by extensions)"
        timestamptz forced_closing_time "Hard ceiling deadline"
        timestamptz pickup_date "Cargo pickup / service date"
        int trigger_window_x "Trigger window X in minutes"
        int extension_duration_y "Extension duration Y in minutes"
        boolean trigger_on_bid "Trigger A flag"
        boolean trigger_on_rank_change "Trigger B flag"
        boolean trigger_on_l1_change "Trigger C flag"
        string status "ACTIVE, CLOSED, FORCE_CLOSED"
        timestamptz created_at "Record creation timestamp"
    }

    BIDS {
        int id PK
        int rfq_id FK "References rfqs.id (CASCADE DELETE)"
        string supplier_name "Carrier / supplier company name"
        numeric freight_charges "Base freight charge (12, 2)"
        numeric origin_charges "Origin handling charge (12, 2)"
        numeric destination_charges "Destination handling charge (12, 2)"
        numeric total_quote "Freight + Origin + Destination (12, 2)"
        int transit_time_days "Estimated delivery time in days"
        timestamptz quote_validity_date "Quote expiration date"
        timestamptz created_at "Submission timestamp"
    }

    ACTIVITY_LOGS {
        int id PK
        int rfq_id FK "References rfqs.id (CASCADE DELETE)"
        string event_type "RFQ_CREATED, BID_SUBMITTED, etc."
        string summary "Human-readable event summary"
        text details "Optional extra event details"
        timestamptz created_at "Event timestamp"
    }
```

---

## 2. Table Specifications

### A. Table: `rfqs`
Stores auction configuration, schedules, extension parameters, and current status.

| Column | Type | Constraints / Defaults | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | Primary Key, Autoincrement | Unique internal RFQ ID |
| `reference_id` | `VARCHAR(64)` | Unique, Indexed, Not Null | Buyer-facing reference ID (e.g. `RFQ-DEL-MUM-1001`) |
| `name` | `VARCHAR(255)` | Not Null | Name of the freight RFQ |
| `bid_start_time` | `TIMESTAMP WITH TIME ZONE` | Not Null | When suppliers may start placing quotes |
| `initial_closing_time` | `TIMESTAMP WITH TIME ZONE` | Not Null | Initial closing time before any extensions |
| `current_closing_time` | `TIMESTAMP WITH TIME ZONE` | Not Null | Effective closing time (shifts forward on extensions) |
| `forced_closing_time` | `TIMESTAMP WITH TIME ZONE` | Not Null | Hard ceiling; extensions cannot exceed this timestamp |
| `pickup_date` | `TIMESTAMP WITH TIME ZONE` | Not Null | Scheduled cargo pickup date |
| `trigger_window_x` | `INTEGER` | Default: `5`, Not Null | Window $X$ in minutes before current closing time |
| `extension_duration_y` | `INTEGER` | Default: `5`, Not Null | Duration $Y$ in minutes added when an extension triggers |
| `trigger_on_bid` | `BOOLEAN` | Default: `TRUE`, Not Null | Trigger A: Any bid in the last $X$ minutes |
| `trigger_on_rank_change` | `BOOLEAN` | Default: `TRUE`, Not Null | Trigger B: Any supplier rank change in the last $X$ minutes |
| `trigger_on_l1_change` | `BOOLEAN` | Default: `TRUE`, Not Null | Trigger C: L1 supplier identity change in the last $X$ minutes |
| `status` | `VARCHAR(32)` | Default: `'ACTIVE'`, Not Null | Status: `ACTIVE`, `CLOSED`, or `FORCE_CLOSED` |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | Default: `now()`, Not Null | Creation timestamp |

**Indexes:**
- `ix_rfqs_id` ON `(id)`
- `ix_rfqs_reference_id` ON `(reference_id)` (Unique)

---

### B. Table: `bids`
Stores every accepted supplier bid permanently for auditability and ranking calculations.

| Column | Type | Constraints / Defaults | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | Primary Key, Autoincrement | Unique bid ID |
| `rfq_id` | `INTEGER` | Foreign Key (`rfqs.id`), Not Null | Parent RFQ reference (Cascades on delete) |
| `supplier_name` | `VARCHAR(255)` | Indexed, Not Null | Carrier or supplier company name |
| `freight_charges` | `NUMERIC(12, 2)` | Not Null | Base freight charge component |
| `origin_charges` | `NUMERIC(12, 2)` | Not Null | Origin terminal / pickup charges |
| `destination_charges` | `NUMERIC(12, 2)` | Not Null | Destination terminal / delivery charges |
| `total_quote` | `NUMERIC(12, 2)` | Not Null | Total price: $\text{Freight} + \text{Origin} + \text{Destination}$ |
| `transit_time_days` | `INTEGER` | Not Null | Estimated transit duration in days |
| `quote_validity_date` | `TIMESTAMP WITH TIME ZONE` | Not Null | Date until which the supplier guarantees quote |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | Default: `now()`, Not Null | Timestamp when the bid was accepted |

**Indexes:**
- `ix_bids_id` ON `(id)`
- `ix_bids_rfq_id` ON `(rfq_id)`
- `ix_bids_supplier_name` ON `(supplier_name)`

---

### C. Table: `activity_logs`
An append-only audit trail recording every state change and event in an auction.

| Column | Type | Constraints / Defaults | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | Primary Key, Autoincrement | Unique activity log ID |
| `rfq_id` | `INTEGER` | Foreign Key (`rfqs.id`), Not Null | Parent RFQ reference (Cascades on delete) |
| `event_type` | `VARCHAR(64)` | Not Null | `RFQ_CREATED`, `RFQ_UPDATED`, `BID_SUBMITTED`, `L1_CHANGED`, `AUCTION_EXTENDED`, `AUCTION_CLOSED`, `AUCTION_FORCE_CLOSED` |
| `summary` | `VARCHAR(500)` | Not Null | Human-readable event description |
| `details` | `TEXT` | Nullable | Additional structured context (triggers hit, price breakdowns, timestamps) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | Default: `now()`, Not Null | Event timestamp |

**Indexes:**
- `ix_activity_logs_id` ON `(id)`
- `ix_activity_logs_rfq_id` ON `(rfq_id)`

---

### D. Table: `alembic_version`
Managed by Alembic to track migration versions.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `version_num` | `VARCHAR(32)` | Primary Key | Current active revision hash (e.g. `9d32730dacdc`) |

---

## 3. Key Design Decisions

1. **`NUMERIC(12, 2)` for Currency:**
   Floating-point types (`FLOAT` or `DOUBLE PRECISION`) suffer from binary representation rounding errors. Using `NUMERIC(12, 2)` mapped to Python's `Decimal` guarantees exact two-decimal monetary precision up to ₹9,999,999,999.99.

2. **`TIMESTAMP WITH TIME ZONE`:**
   All datetime fields use UTC timezone-aware timestamps. This prevents daylight saving and local time ambiguities when calculating trigger windows ($X$) and extension durations ($Y$).

3. **Append-Only History:**
   The `bids` and `activity_logs` tables are strictly append-only. When a supplier submits a new bid, the old bid is not overwritten or updated; a new row is inserted. Rankings are determined dynamically by taking each supplier's latest accepted submission.

4. **Foreign Key Cascade Deletion:**
   Both `bids` and `activity_logs` have foreign keys pointing to `rfqs.id` with `ON DELETE CASCADE`. If an RFQ is deleted, all associated bids and logs are cleanly cleaned up.

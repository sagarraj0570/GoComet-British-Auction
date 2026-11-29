# GoComet Simplified RFQ British Reverse Auction System

A production-grade, modular Full Stack procurement platform implementing a **Simplified British Reverse Auction** for freight Requests for Quotations (RFQs). 

In this reverse auction system, suppliers compete by progressively lowering their quotes. The supplier offering the lowest valid price is designated **L1**. The system features real-time supplier rankings, buyer-configurable automatic auction extensions, hard forced closing deadlines, concurrency serialization, and a permanent append-only audit trail.

---

## Visual UI & Application Walkthrough

| 1. RFQ Listing & Status Filtering | 2. Create RFQ & Extension Engine Setup |
| :---: | :---: |
| ![RFQ Listing Page](docs/screenshots/01_rfq_listing_page.png) | ![RFQ Creation Page](docs/screenshots/02_rfq_creation_page.png) |

| 3. Auction Countdown & Header | 4. Supplier Rankings (L1, L2, L3) |
| :---: | :---: |
| ![Auction Details Header](docs/screenshots/03_auction_details_page.png) | ![L1/L2 Leaderboard](docs/screenshots/04_leaderboard_l1_l2.png) |

| 5. Permanent Bid Audit History & Live Event Timeline |
| :---: |
| ![Bid History and Activity Log](docs/screenshots/05_bid_history_and_activity_log.png) |

---

## 1. Features

### A. RFQ Creation & Management
- Buyer-configurable RFQ attributes: RFQ Name, Reference ID, Pickup/Service Date.
- Multi-phase auction schedule: Bid Start Time, Initial Closing Time, and Forced Closing Time.
- Configurable Extension Engine parameters:
  - **$X$ (Trigger Window in minutes):** Monitored window before the current closing time.
  - **$Y$ (Extension Duration in minutes):** Time added to the auction upon triggering.
  - **Configurable Extension Triggers (A, B, C):**
    1. *Trigger A:* Any accepted bid submitted during the last $X$ minutes.
    2. *Trigger B:* Any supplier ranking change during the last $X$ minutes.
    3. *Trigger C:* Identity of the leading (L1) supplier changes during the last $X$ minutes.

### B. Supplier Bidding & Quotation Breakdown
- Itemized cost components: Freight charges, Origin charges, and Destination charges.
- Total quotation computed authoritatively by the backend:
  $$\text{Total Quote} = \text{Freight Charges} + \text{Origin Charges} + \text{Destination Charges}$$
- Operational logistics parameters: Transit time (in days) and Quote validity date.
- Full permanent history: Every accepted bid is permanently preserved in the database.

### C. British Reverse Auction Rules & Rankings
- **Latest Bid Rule:** The latest accepted bid from each supplier determines their current ranking, even if a supplier raises their price above their previous bid.
- **Dynamic Leaderboard:** Suppliers are ranked ascending by price ($L1, L2, L3, \dots$).
- **Tie-Breaking:** If two suppliers quote identical total amounts, the earlier submission wins the higher rank.

### D. Automatic Auction Extension & Hard Ceiling
- **Extension Formula:**
  $$\text{new\_closing\_time} = \min(\text{current\_closing\_time} + Y, \text{forced\_closing\_time})$$
- When multiple triggers are met by a single bid, exactly one extension of $Y$ minutes is applied.
- **Forced Close Ceiling:** The auction strictly terminates at `forced_closing_time`. No extension can bypass this hard deadline.

### E. Concurrency & Data Integrity
- **Row-Level Locking:** Uses PostgreSQL `SELECT ... FOR UPDATE` on the RFQ record during bid submission to serialize concurrent requests.
- **Atomic Transactions:** Bid validation, rank evaluation, closing time extension, and audit logging execute within a single atomic database transaction.
- **Monetary Precision:** Stored using PostgreSQL `NUMERIC(12, 2)` and Python `Decimal` to avoid floating-point rounding errors.

### F. Real-Time Frontend UI
- Live countdown timer with visual urgency indicators when inside the $X$-minute trigger window.
- L1, L2, L3 Leaderboard with automatic live polling every 3 seconds.
- Live quote total calculation directly in the bidding form.
- Real-time activity timeline recording bids, ranking changes, extensions, and closures.
- Buyer manual force-close control.

---

## 2. Technology Stack

| Layer | Technology | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Backend API** | Python / FastAPI | 3.13 / 0.165 | High-performance asynchronous REST API framework |
| **Server** | Uvicorn | 0.54 | Production ASGI web server |
| **Database** | PostgreSQL | 19 | Authoritative ACID relational data store |
| **ORM** | SQLAlchemy | 2.1 | Data modeling, row-level locking, and connection pooling |
| **Migrations** | Alembic | 1.20 | Version-controlled database schema migrations |
| **Data Validation** | Pydantic | 2.14 | Schema enforcement and runtime type validation |
| **Frontend UI** | React / Vite | 19.3 / 8.4 | Component-based interactive user interface |
| **Styling** | Tailwind CSS | 4.3 | Responsive utility-first styling |
| **HTTP Client** | Axios | 1.21 | Frontend API communication |
| **Testing** | Pytest / HTTPX | 9.2 / 0.29 | End-to-end integration and concurrency testing |
| **Code Quality** | Ruff / Oxlint / Prettier | Latest | Python & JavaScript linting and formatting |

---

## 3. Architecture Overview

```text
[ React 19 Frontend (Vite) ]
      │ (HTTP / JSON via Axios - Polling 3s)
      ▼
[ FastAPI Backend (Python 3.13) ]
      │
      ├──> API Routers (/api/rfqs)
      ├──> Concurrency Guard (SELECT FOR UPDATE)
      ├──> Ranking & Extension Service (auction_service.py)
      └──> SQLAlchemy ORM (SessionLocal)
            │
            ▼
[ PostgreSQL 19 Database ]
      ├── rfqs (Schedules, X & Y rules, Status)
      ├── bids (Itemized quotes, timestamps, suppliers)
      └── activity_logs (Append-only audit trail)
```

---

## 4. Prerequisites

Ensure you have the following installed on your machine:
- **Python:** 3.11 or newer (tested with Python 3.13.5)
- **Node.js & npm:** Node.js v20+ and npm 10+ (tested with Node 24.18.1 / npm 11.16.0)
- **PostgreSQL:** Version 14 or newer (tested with PostgreSQL 19)
- **Git:** Version 2.40+

---

## 5. PostgreSQL Database Setup

1. Start your local PostgreSQL service (e.g. `postgresql-x64-19` on Windows or `systemctl start postgresql` on Linux).
2. Create the application database using pgAdmin, `psql`, or standard SQL:
   ```sql
   CREATE DATABASE gocomet_auction;
   ```

---

## 6. Environment Configuration

The application uses an environment variable file (`.env`) placed in the project root.

1. Copy the example configuration template:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and configure your database credentials:
   ```env
   DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/gocomet_auction
   ```
   > **Note:** If your password contains special characters (such as `@`, `#`, `:`, or `/`), ensure they are properly URL-encoded (e.g. `@` becomes `%40`, `#` becomes `%23`).

---

## 7. Backend Setup & Startup

1. Open a terminal and navigate to the `backend/` directory:
   ```bash
   cd backend
   ```
2. Activate your virtual environment:
   - **Windows (PowerShell):**
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   - **Linux / macOS:**
     ```bash
     source venv/bin/activate
     ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run database migrations to create all tables:
   ```bash
   alembic upgrade head
   ```
5. Start the FastAPI development server:
   ```bash
   uvicorn main:app --reload --host 127.0.0.1 --port 8000
   ```
6. **API Documentation:**
   - Interactive Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
   - ReDoc alternative: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
   - Health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

## 8. Frontend Setup & Startup

1. Open a second terminal and navigate to the `frontend/` directory:
   ```bash
   cd frontend
   ```
2. Install npm dependencies:
   ```bash
   npm install
   ```
3. Start the Vite development server:
   ```bash
   npm run dev
   ```
4. Open your browser and navigate to:
   ```text
   http://localhost:5173
   ```

---

## 9. Testing & Quality Assurance

### A. Run Backend Automated Test Suite
From the `backend/` directory:
```bash
pytest -v
```
Runs 13 end-to-end integration tests covering:
- Health checks and RFQ CRUD operations
- Multi-supplier bidding and dynamic L1 re-ranking
- Latest bid precedence rule
- Isolated extension triggers (Rank Change, L1 Change, Multiple Triggers)
- Boundary condition checks (bids before, exactly at, and after closing)
- Forced closure hard ceiling enforcement
- Concurrency and race condition testing under parallel load
- Monetary precision and append-only activity logging

### B. Run Python Linting & Formatting
```bash
ruff check
ruff format --check
```

### C. Run Frontend Linting & Production Build
From the `frontend/` directory:
```bash
npm run lint
npm run build
```

---

## 10. Database Migrations Reference

- **Apply all pending migrations:**
  ```bash
  alembic upgrade head
  ```
- **Inspect current migration state:**
  ```bash
  alembic current
  ```
- **Generate a new migration after model changes:**
  ```bash
  alembic revision --autogenerate -m "describe_change"
  ```

---

## 11. Project Directory Structure

```text
GoComet_BritishAuction/
├── .editorconfig               # Unified indentation and formatting rules
├── .env                        # Local database credentials (GIT-IGNORED)
├── .env.example                # Sanitized environment template
├── .gitignore                  # Comprehensive exclusion rules
├── README.md                   # Complete system documentation
├── backend/
│   ├── alembic/                # Database migration scripts
│   │   ├── versions/           # Versioned migration revisions
│   │   └── env.py              # Dynamic .env configuration loader
│   ├── alembic.ini             # Alembic configuration
│   ├── app/
│   │   ├── api/
│   │   │   └── rfqs.py         # REST endpoints for RFQs, bids & closures
│   │   ├── database/
│   │   │   └── session.py      # SQLAlchemy engine, sessionmaker & Base
│   │   ├── models/
│   │   │   ├── rfq.py          # RFQ table model
│   │   │   ├── bid.py          # Bid table model
│   │   │   └── activity_log.py # Audit activity log table model
│   │   ├── schemas/
│   │   │   ├── rfq.py          # Pydantic schemas for RFQ I/O
│   │   │   └── bid.py          # Pydantic schemas for Bids & Rankings
│   │   └── services/
│   │       └── auction_service.py # Core bidding, ranking & extension engine
│   ├── tests/
│   │   ├── test_auction_engine.py  # Base engine tests
│   │   └── test_audit_scenarios.py # Comprehensive 8-scenario audit suite
│   ├── main.py                 # FastAPI application root & CORS setup
│   └── requirements.txt        # Isolated Python dependencies
├── frontend/
│   ├── public/                 # Static assets
│   ├── src/
│   │   ├── components/
│   │   │   ├── CountdownTimer.jsx # Live countdown with trigger alerts
│   │   │   └── Navbar.jsx         # App navigation header
│   │   ├── pages/
│   │   │   ├── RFQListPage.jsx    # Auction listing with status filters
│   │   │   ├── CreateRFQPage.jsx  # RFQ configuration & publish form
│   │   │   └── RFQDetailPage.jsx  # Live bidding, leaderboard & audit log
│   │   ├── api.js              # Axios HTTP client
│   │   ├── App.jsx             # React Router route definitions
│   │   ├── index.css           # Tailwind CSS imports & global styles
│   │   └── main.jsx            # React root mount
│   ├── package.json            # Frontend dependencies & scripts
│   └── vite.config.js          # Vite & Tailwind v4 plugin config
└── docs/
    └── screenshots/            # Verification & UI walkthrough screenshots
```

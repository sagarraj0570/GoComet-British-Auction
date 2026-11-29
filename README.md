# GoComet British Reverse Auction

This is my submission for the GoComet Full Stack Intern assignment. It is a simplified RFQ (Request for Quotation) British Reverse Auction system built using FastAPI, PostgreSQL, and React.

In this reverse auction, suppliers compete for freight contracts by lowering their quotes. The supplier with the lowest valid price is ranked as **L1**. The system handles live bidding, automatic rankings, configurable auction extensions, forced closing deadlines, and an activity log that tracks all events.

---

## Screenshots

Here are screenshots of the running application:

### 1. Auction Listing Page (`/`)
Shows all RFQs with their reference IDs, status badges (Active, Closed, Force Closed), current lowest quote (L1), closing times, and total bids submitted.

![RFQ Listing Page](docs/screenshots/01_rfq_listing_page.png)

---

### 2. Create RFQ Page (`/create`)
Form where the buyer sets up the RFQ name, route, pickup date, bidding schedule, extension window ($X$), extension duration ($Y$), and selects which extension triggers are active.

![RFQ Creation Page](docs/screenshots/02_rfq_creation_page.png)

---

### 3. Auction Details & Live Countdown (`/rfqs/:id`)
Shows the real-time countdown timer, forced closing limit, buyer force-close button, and extension configuration summary.

![Auction Details Page](docs/screenshots/03_auction_details_page.png)

---

### 4. Supplier Leaderboard (L1, L2, L3)
Displays the current supplier rankings. The lowest total quote is highlighted with a crown as L1. Also shows transit days and the price breakdown (Freight + Origin + Destination).

![Supplier Leaderboard](docs/screenshots/04_leaderboard_l1_l2.png)

---

### 5. Bid History & Activity Log
Maintains a permanent record of every accepted bid submitted during the auction, alongside a chronological activity timeline that tracks RFQ creation, bids, rank changes, extensions, and closures.

![Bid History and Activity Log](docs/screenshots/05_bid_history_and_activity_log.png)

---

### 6. Pre-Auction RFQ Editing
Allows buyers to update RFQ details, service dates, closing times, and extension trigger rules before bidding begins and only when no bids have been placed. The RFQ reference ID is immutable, and successful edits reset the current closing time and log an `RFQ_UPDATED` event in the audit trail.

![Pre-Auction RFQ Editing](docs/screenshots/06_rfq_edit_page.png)

---

## How the Auction Works

### 1. Bidding & Total Price
When a supplier submits a quote, they provide:
- Supplier name
- Freight charges
- Origin charges
- Destination charges
- Transit time (in days)
- Quote validity date

The backend calculates the total price:
$$\text{Total Quote} = \text{Freight Charges} + \text{Origin Charges} + \text{Destination Charges}$$

### 2. Latest Accepted Bid Rule
The latest accepted bid from each supplier determines their current ranking, even if a supplier submits a quote that is higher than their previous bid. All past bids are kept permanently in the database for history and auditing.

### 3. Supplier Rankings (L1, L2, L3)
- Suppliers are ranked by their latest total quote in ascending order.
- The lowest quote becomes **L1**, the second lowest becomes **L2**, and so on.
- **Tie-breaking:** If two suppliers submit the exact same total price, the supplier who submitted earlier gets the better rank.

### 4. Automatic Auction Extension
Buyers configure two parameters when creating the RFQ:
- **$X$ (Trigger window in minutes):** How close to closing time an event must happen to trigger an extension.
- **$Y$ (Extension duration in minutes):** How much time gets added when triggered.

There are three configurable triggers:
- **Trigger A:** Any accepted bid submitted during the last $X$ minutes.
- **Trigger B:** Any supplier ranking changes during the last $X$ minutes.
- **Trigger C:** The identity of the L1 supplier changes during the last $X$ minutes.

When an extension is triggered, the new closing time is calculated as:
$$\text{New Closing Time} = \min(\text{Current Closing Time} + Y, \text{Forced Closing Time})$$

If multiple triggers are satisfied by a single bid submission, only one extension of $Y$ minutes is added.

### 5. Forced Closing Time (Hard Limit)
The buyer sets a `forced_closing_time`. The auction can never extend beyond this timestamp. Once the clock reaches this time, the auction automatically transitions to `FORCE_CLOSED`, and no further bids are accepted.

### 6. Pre-Auction RFQ Editing Rules
Buyers can modify an RFQ after creation, subject to strict guardrails that preserve auction integrity:
- **Pre-Start Only:** An RFQ can only be edited before its `bid_start_time` (`now < bid_start_time`).
- **Zero Bids Required:** If any supplier has already submitted a quote (`bids_count > 0`), editing is rejected to preserve fair competition.
- **Active Status Only:** Closed or force-closed auctions cannot be modified.
- **Immutable Reference ID:** The reference ID (`reference_id`) is permanently fixed upon creation and cannot be changed.
- **Closing Time Reset:** When the initial closing time is edited, `current_closing_time` is automatically reset to match the new `initial_closing_time`.
- **Audit Logging:** Every successful edit records an `RFQ_UPDATED` event with full details in the activity log.

---

## Tech Stack & Versions

Here are the exact tools and versions used in this project:

### Backend
- **Python:** 3.13.5
- **FastAPI:** 0.165.0 (REST API endpoints)
- **Uvicorn:** 0.54.0 (ASGI server)
- **SQLAlchemy:** 2.1.9 (database models and queries)
- **psycopg2-binary:** 2.9.13 (PostgreSQL driver)
- **Alembic:** 1.20.1 (database schema migrations)
- **Pydantic:** 2.14.4 (data validation and schemas)
- **python-dotenv:** 1.2.4 (environment variable management)
- **pytest:** 9.2.0 (automated testing)
- **HTTPX:** 0.29.0 (test client)
- **Ruff:** 0.17.6 (Python linter and code formatter)

### Database
- **PostgreSQL:** 19 (installed locally, database named `gocomet_auction`)

### Frontend
- **Node.js:** 24.18.1 / **npm:** 11.16.0
- **React:** 19.3.1 (UI library)
- **Vite:** 8.4.0 (frontend build tool and dev server)
- **Tailwind CSS:** 4.3.5 (styling)
- **React Router:** 7.18.7 (client-side routing)
- **Axios:** 1.21.1 (HTTP client for API calls)
- **Oxlint:** 1.94.0 (fast JavaScript/React linter)
- **Prettier:** 3.10.1 (code formatter)

---

## Architecture & Implementation Details

For detailed architectural flowcharts and entity relationships, see:
- [High-Level Design (HLD)](docs/HLD.md)
- [Database Schema Design](docs/DATABASE_SCHEMA.md)

1. **PostgreSQL as the Single Source of Truth:**
   The backend does all validation and calculations. The frontend never determines rankings, extensions, or auction status.

2. **Concurrency & Row Locking (`SELECT ... FOR UPDATE`):**
   When multiple suppliers submit bids at the same moment, race conditions could lead to incorrect rankings or missed extensions. To solve this, `submit_bid` and `update_rfq` use SQLAlchemy's `.with_for_update()` to lock the specific RFQ row during transactions. This serializes operations so each one is evaluated safely against the most up-to-date state.

3. **Atomic Transactions:**
   Adding the bid, recalculating supplier rankings, evaluating extension triggers, updating the closing time, and creating the activity log entry all happen inside a single database transaction. If anything fails, the entire transaction rolls back.

4. **Monetary Precision:**
   All charges and total quotes are stored using PostgreSQL's `NUMERIC(12, 2)` and Python's `Decimal` type to avoid floating-point math issues.

5. **Append-Only Activity Log:**
   Every major action creates an immutable log entry in the `activity_logs` table (e.g. `RFQ_CREATED`, `RFQ_UPDATED`, `BID_SUBMITTED`, `L1_CHANGED`, `AUCTION_EXTENDED`, `AUCTION_CLOSED`, `AUCTION_FORCE_CLOSED`).

6. **Live Polling on Frontend:**
   The auction details page polls the backend every 3 seconds so the countdown clock, leaderboard, bid table, and activity timeline stay synchronized across different browser tabs without requiring a complex WebSocket server.

---

## Project Structure

```text
GoComet_BritishAuction/
├── .editorconfig               # Editor formatting configuration
├── .env                        # Local database credentials (ignored by git)
├── .env.example                # Template for environment variables
├── .gitignore                  # Git ignore rules for venv, node_modules, etc.
├── README.md                   # Project documentation
├── backend/
│   ├── alembic/                # Database migration scripts
│   │   ├── versions/           # Migration revisions
│   │   └── env.py              # Loads .env dynamically for migrations
│   ├── alembic.ini             # Alembic configuration
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── rfqs.py         # FastAPI endpoints for RFQs, bids, force close
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   └── session.py      # Database engine, SessionLocal, and get_db()
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── activity_log.py # ActivityLog database model
│   │   │   ├── bid.py          # Bid database model
│   │   │   └── rfq.py          # RFQ database model
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── bid.py          # Pydantic schemas for bids
│   │   │   └── rfq.py          # Pydantic schemas for RFQs and rankings
│   │   └── services/
│   │       ├── __init__.py
│   │       └── auction_service.py # Core bidding, ranking, and extension logic
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_auction_engine.py  # Base engine tests
│   │   ├── test_audit_scenarios.py # Tests for all 8 audit scenarios
│   │   └── test_rfq_edit.py        # Automated tests for RFQ editing & restrictions
│   ├── main.py                 # FastAPI application and CORS setup
│   └── requirements.txt        # Backend dependencies
├── frontend/
│   ├── public/                 # Static assets and icons
│   ├── src/
│   │   ├── components/
│   │   │   ├── CountdownTimer.jsx # Live countdown with trigger window alert
│   │   │   └── Navbar.jsx         # Navigation bar
│   │   ├── pages/
│   │   │   ├── CreateRFQPage.jsx  # Form to publish new RFQs
│   │   │   ├── EditRFQPage.jsx    # Form to edit pre-auction RFQs
│   │   │   ├── RFQDetailPage.jsx  # Live bidding, leaderboard, and logs
│   │   │   └── RFQListPage.jsx    # Auction listing with status filter
│   │   ├── api.js              # Axios API service
│   │   ├── App.css
│   │   ├── App.jsx             # React Router setup
│   │   ├── index.css           # Tailwind CSS imports
│   │   └── main.jsx            # React root mount
│   ├── package.json            # Frontend dependencies and scripts
│   └── vite.config.js          # Vite and Tailwind config
└── docs/
    ├── HLD.md                  # High-level design document and workflow diagrams
    ├── DATABASE_SCHEMA.md      # Database schema design and ER diagram
    └── screenshots/            # UI screenshots used in this README
```

---

## Setup Instructions

### Prerequisites
- Python 3.11 or newer (tested with 3.13.5)
- Node.js 20 or newer (tested with 24.18.1) and npm
- PostgreSQL 14 or newer (tested with PostgreSQL 19)
- Git

---

### Step 1: Database Setup
1. Make sure your PostgreSQL service is running.
2. Create the database using pgAdmin or `psql`:
   ```sql
   CREATE DATABASE gocomet_auction;
   ```

---

### Step 2: Environment Variables
1. Copy `.env.example` to create `.env` in the root folder:
   ```bash
   cp .env.example .env
   ```
2. Update the `DATABASE_URL` with your local PostgreSQL password:
   ```env
   DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/gocomet_auction
   ```
   > **Note:** If your password contains special characters like `@` or `#`, URL-encode them (for example, `@` becomes `%40`, `#` becomes `%23`).

---

### Step 3: Backend Setup
1. Navigate to the `backend/` folder:
   ```bash
   cd backend
   ```
2. Activate your virtual environment:
   - **Windows PowerShell:**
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
4. Run migrations to create the database tables:
   ```bash
   alembic upgrade head
   ```
5. Start the backend server:
   ```bash
   uvicorn main:app --reload --host 127.0.0.1 --port 8000
   ```
6. The backend will be running at `http://127.0.0.1:8000`.
   - **Swagger API Docs:** `http://127.0.0.1:8000/docs`
   - **ReDoc:** `http://127.0.0.1:8000/redoc`
   - **Health check:** `http://127.0.0.1:8000/health`

---

### Step 4: Frontend Setup
1. Open a new terminal and navigate to the `frontend/` folder:
   ```bash
   cd frontend
   ```
2. Install frontend dependencies:
   ```bash
   npm install
   ```
3. Start the Vite development server:
   ```bash
   npm run dev
   ```
4. Open your browser and go to `http://localhost:5173`.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/rfqs` | Create a new RFQ auction |
| `GET` | `/api/rfqs` | List all RFQs with current status and lowest quote |
| `GET` | `/api/rfqs/{id}` | Get complete RFQ details, current rankings, bids, and activity logs |
| `PUT` | `/api/rfqs/{id}` | Update an RFQ before bidding begins (validates start time and zero bids) |
| `POST` | `/api/rfqs/{id}/bids` | Submit a supplier quote (with row locking and extension checks) |
| `POST` | `/api/rfqs/{id}/force-close` | Manually force close an active auction |
| `GET` | `/health` | Health check endpoint |

---

## Running Tests & Linters

### Backend Tests
From the `backend/` folder with your virtual environment activated:
```powershell
pytest -v
```
All 19 tests pass:
- RFQ creation, validation, and listing
- Multi-supplier bidding and L1 re-ranking
- Latest bid precedence rule (50k $\rightarrow$ 45k $\rightarrow$ 55k)
- Extension triggers (Rank Change, L1 Change, Multiple Triggers)
- Boundary checks (before closing, exactly at closing, after closing)
- Forced closure ceiling enforcement
- Concurrent multi-threaded bidding with row-level locks
- Decimal precision and activity logging
- Pre-auction RFQ editing (successful updates, date validations, reject after start, reject after bids, reject when closed, 404 handling)

### Code Quality Checks
```powershell
# Python linting
cd backend
ruff check

# Frontend linting
cd ../frontend
npm run lint

# Frontend production build
npm run build
```

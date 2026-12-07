# Sahulat – Booking Cost Estimator

A simple, beginner-friendly **Python + Streamlit + Object-Oriented Programming** booking cost estimator.

The application lets a user:

1. Enter a customer name.
2. Select a service.
3. Enter a positive whole-number quantity.
4. See an automatically calculated estimated total.
5. Confirm a synthetic booking.
6. Receive confirmation with a generated booking ID.
7. Load previously saved bookings.
8. Receive clear validation, calculation, and CSV error messages without crashing.

## Basic scope

This project implements only the required booking workflow, cost estimation, validation, exception handling, CSV persistence, testing, flowchart, and documentation. It does not add cancellation, payments, accounts, unrelated dashboards, external APIs, or other features.

No requirement for five services is assumed. The app currently contains one clearly labelled sample service.

## Sample pricing — project assumptions, not official prices

```python
SERVICE_PRICES = {
    "Sample Service": Decimal("100.00"),
}
CURRENCY = "PKR"
```

- **Sample Service:** sample unit price **PKR 100.00**.
- Currency and price are **synthetic project assumptions**, not official Sahulat prices, provider quotations, or official charges.
- Replace these values only if actual original service/price details are supplied.
- No cancellation policy or additional charge has been invented.

### Cost formula

```text
unit_price      = documented sample unit price for selected service
quantity        = required positive whole number
estimated_total = unit_price × quantity
```

Example:

```text
Sample Service unit price = PKR 100.00 sample
quantity = 2
estimated_total = PKR 200.00 sample
```

Money uses Python `Decimal`. Invalid, blank, negative, fractional, malformed, `NaN`, infinity, unknown-service, and invalid-quantity inputs are rejected. Required customer name is trimmed and cannot be blank.

## Booking fields

```text
booking_id
customer_name
service
quantity
unit_price
estimated_total
created_at
```

- `booking_id`: generated unique ID, e.g. `BK-XXXXXXXX`.
- `customer_name`: required synthetic/customer name.
- `service`: configured service name.
- `quantity`: integer `>= 1`.
- `unit_price`: documented sample unit price.
- `estimated_total`: `unit_price × quantity`.
- `created_at`: generated timezone-aware UTC ISO timestamp.
- No arbitrary price, total, status, cancellation, or extra fields are accepted from the UI.

## CSV save and load

Bookings are appended to:

```text
data/bookings.csv
```

Resolved portably from application source:

```python
PROJECT_ROOT = Path(__file__).resolve().parent.parent  # src/booking.py
DATA_DIR = PROJECT_ROOT / "data"
CSV_PATH = DATA_DIR / "bookings.csv"
```

The application file itself is at project root `app.py`. No current-working-directory or local-only absolute path is used.

### Required CSV columns

```csv
booking_id,customer_name,service,quantity,unit_price,estimated_total,created_at
```

- UTF-8 encoding.
- `csv.DictReader`, `csv.DictWriter`.
- `newline=""`.
- Correct header + field counts.
- Append without removing existing records.
- Preserve original bytes when adding a valid record.
- Atomic temporary-file + `os.replace` append for safer local writes; existing content is copied, not truncated.
- No duplicate `booking_id`.
- No test writes real project data; tests use `TemporaryDirectory`.

### Missing, empty, invalid, and error cases

```text
data/ missing                load returns []; save creates data/
CSV missing                  load returns []; first valid save creates header + one row
CSV zero bytes               load returns []; first valid save writes header + one row
Header-only CSV              load returns []; valid save appends
Valid existing CSV           records loaded; valid new records appended
Blank lines                  harmless blank lines are skipped
Malformed non-empty CSV      BookingStorageError; no rewrite/truncation
Incorrect header/schema      BookingStorageError
Missing required value       BookingStorageError
Invalid number               BookingStorageError; no invented/default price
Invalid service              BookingStorageError for saved data / ValidationError for input
Duplicate ID                 rejected
Invalid UTF-8                BookingStorageError
Unreadable CSV               BookingStorageError; no crash
Unwritable CSV/data folder   BookingStorageError; no crash; original retained where possible
Failed atomic replacement    BookingStorageError; original retained; temp cleaned
```

Missing/empty CSV is not confused with malformed non-empty CSV. Failed validation occurs before writing. A failed save never produces a false confirmation. A failed read never produces a false success or data rewrite.

## Validation + exception handling

```python
class ValidationError(Exception): ...
class BookingStorageError(Exception): ...
```

- `ValidationError`: missing/blank/invalid user input or invalid saved value.
- `BookingStorageError`: CSV reading, writing, structure, file, encoding, or persistence error.
- Known `OSError`, `UnicodeError`, `csv.Error`, `ValueError`, `TypeError`, `KeyError`, `Decimal.InvalidOperation`, missing value, and invalid-number problems are converted to safe application errors where appropriate.
- No bare `except`; known failures are converted or handled; no accidental raw traceback in the UI.
- User sees clear `st.error`, `st.warning`, `st.info`, and `st.success` messages.
- Confirmation appears only after `save_new()` returns successfully.
- Unknown unexpected errors produce a generic readable failure; no unsupported success claim.

## Object-Oriented structure + reusable functions

```text
Booking
    Immutable validated booking object
    to_csv_row()

BookingRepository
    __init__(csv_path)
    load()
    existing_ids()
    save_new(booking)
    safe CSV read/append + header checks + atomic local append

BookingCostEstimator
    __init__(repository, service_prices)
    validate_customer_name()
    validate_service()
    validate_quantity()
    calculate_total()
    create_booking(customer_name, service, quantity)

Reusable functions
    calculate_total()
    validate_customer_name()
    validate_service()
    validate_quantity()
    format_money()       # app display only
```

### `app.py`

Contains only Streamlit presentation + calls into `src.booking`. Includes:

- `render_booking_form`
- `render_confirmation`
- `render_booking_history`
- `format_money`
- `main`

No CSV parsing or pricing formula is duplicated in `app.py`.

### `src/booking.py`

Contains reusable backend, data model, validation, calculation, CSV persistence, exceptions, and sample configuration. No Streamlit dependency.

## Folder structure

```text
femhack2026/
├── .streamlit\             # existing empty directory; unchanged
├── data\                   # existing; runtime bookings.csv when first saved
├── src\
│   ├── __init__.py
│   └── booking.py
├── tests\
│   └── test_booking.py
├── app.py
├── README.md
└── requirments.txt         # pre-existing empty misspelled file; unchanged
```

## Program flowchart

```mermaid
flowchart TD
    A([Start Sahulat Booking Cost Estimator]) --> B[Enter customer name]
    B --> C[Choose service]
    C --> D[Enter quantity]
    D --> E{Required fields + numeric input valid?}
    E -- No --> F[Show clear error; write nothing]
    F --> B
    E -- Yes --> G[Calculate total = unit price × quantity]
    G --> H[Show automatic estimated output]
    H --> I[Confirm booking]
    I --> J[Append validated booking to CSV safely]
    J --> K{Save successful?}
    K -- No --> L[Show safe file error; no false confirmation]
    L --> B
    K -- Yes --> M[Show generated booking ID + confirmation]
    M --> N[Load + display previous bookings]
    N --> O([End])
```

## Install + run

Python 3 and Streamlit are required. The project does not create or modify `requirements.txt`; currently `requirements.txt` is absent and pre-existing `requirments.txt` is empty + misspelled + unchanged.

Install Streamlit separately if needed:

```powershell
python -m pip install streamlit
```

Run from project root:

```powershell
Set-Location C:\Users\CC\Desktop\femhack2026
python -m streamlit run app.py
```

Open the local URL shown by Streamlit. No paid API key or external service is needed.

## Tests

Run syntax checks + complete tests:

```powershell
Set-Location C:\Users\CC\Desktop\femhack2026
python -m compileall app.py src tests
python -m unittest discover -s tests -v
```

Optional dependency check:

```powershell
python -m pip check
```

### Three required documented test cases

#### 1. Normal test case

```text
Name:
    test_normal_valid_booking_created_and_saved

Input:
    customer_name = "Ayesha Khan"   synthetic
    service       = "Sample Service"
    quantity      = 2
    CSV path      = temporary directory / bookings.csv

Expected result:
    No error.
    estimated_total = PKR 200.00 sample.
    Unique BK- booking_id generated.
    created_at generated.
    One correctly formatted CSV row appended.
    Reload returns matching booking.
    Existing records remain.

Actual result:
    PASSED.
    test_normal_valid_booking_created_and_saved ... ok
    Saved + reloaded one matching booking; estimated_total=200.00.
```

#### 2. Invalid test case

```text
Name:
    test_invalid_missing_or_blank_customer_name_rejected

Input:
    customer_name = "   "
    service       = "Sample Service"
    quantity      = 1
    CSV path      = temporary directory / bookings.csv

Expected result:
    ValidationError.
    Clear name-required message.
    No CSV row appended.
    No false confirmation.
    No crash.
    Existing data unchanged.

Actual result:
    PASSED.
    test_invalid_missing_or_blank_customer_name_rejected ... ok
    ValidationError raised; repo.load()==[]; no CSV created.
```

Additional invalid checks cover `None`, blank, invalid type, missing/unknown service, missing/zero/negative/fractional/malformed/NaN/infinity/excessive quantity, invalid saved numeric/missing values, malformed CSV, invalid encoding, duplicate IDs, read/write `OSError`, and no partial save.

#### 3. Edge test case

```text
Name:
    test_edge_minimum_quantity_with_missing_empty_or_header_only_csv

Input:
    customer_name = "Ali"      synthetic
    service       = "Sample Service"
    quantity      = 1          minimum valid boundary
    CSV state     = missing OR zero-byte OR header-only, tested separately
    CSV path      = temporary directory / bookings.csv

Expected result:
    quantity=1 accepted.
    estimated_total = PKR 100.00 sample.
    load returns [] initially.
    Missing CSV is created with header + one row.
    Zero-byte CSV receives header + one row.
    Header-only CSV receives appended row.
    No truncation/data loss; reload returns correct record.

Actual result:
    PASSED.
    test_edge_minimum_quantity_with_missing_empty_or_header_only_csv ... ok
    Subtests passed for missing, empty, and header_only.
```

### Actual complete test run

```text
Command: python -m unittest discover -s tests -v
Ran 21 tests
OK
Failed: 0
Skipped: 0
```

An initial verified failure (directory at CSV path incorrectly appearing empty) was corrected by rejecting non-file CSV paths; the complete suite was re-run successfully.

### Actual Streamlit checks

```text
streamlit version:
    Streamlit 1.58.0

Syntax:
    python -m compileall app.py src tests
    PASSED

Streamlit AppTest:
    AppTest.from_file("app.py").run()
    No exception; title + Confirm Booking button rendered

Actual Streamlit server:
    python -m streamlit run app.py --server.headless true --server.port 8505
    Server started
    HTTP GET http://127.0.0.1:8505 returned 200
    Test server stopped
```

No full external browser click-through is claimed. No real CSV test record was created. No CSV test artifacts were added to `data/`. `__pycache__` / test cache artifacts, if generated by Python, are not application data.

## Deployment readiness

### Verified locally

- `app.py` exists at project root.
- `src` package + imports.
- Python syntax checks.
- Complete unit + CSV + validation + calculation + booking tests.
- Missing/empty/header-only CSV.
- Invalid + malformed + file-error handling.
- Atomic local CSV append + preservation + duplicate prevention.
- Streamlit in-process render.
- Real Streamlit server HTTP `200`.
- Portable `Path(__file__).resolve()` project-relative CSV.
- No local-only absolute application path.
- No secrets.
- No real customer data.
- No unrelated features.

### Checks not verified / remaining

- **Streamlit Community Cloud deployment has NOT been completed.**
- No cloud repository, cloud secrets, cloud app, cloud restart, or cloud persistence test has been checked.
- No full browser interaction test was performed.
- No full production-scale/concurrency test was performed.
- No official pricing or cancellation rules are claimed.

### Requirements note

Currently actual project contains **empty `requirments.txt`, misspelled**; it does **not** contain correctly named `requirements.txt`. Because preservation requires not renaming, replacing, creating, editing, or truncating requirements files, deployment packaging is **not complete**.

For cloud deployment, separately approve creating correctly named `requirements.txt` at the app directory/repository location containing:

```text
streamlit
```

Confirm Streamlit Community Cloud main-file path (`app.py`, or `femhack2026/app.py` if repository root is parent), matching requirements location, supported Python version, `.streamlit` configuration if desired, no secrets, no committed real CSV data, and synthetic test data only. Leave existing `requirments.txt`, if present, unchanged; currently it is empty, misspelled, and preserved.

### CSV persistence limitation

CSV is suitable for this Basic local assignment but **not reliable permanent cloud storage** on Streamlit Community Cloud.

- Runtime `data/bookings.csv` may be lost after restart, redeployment, rebuilding, recycling, or sleeping.
- Runtime appends are not automatically committed back to GitHub.
- Multiple users or app instances can conflict or lose updates.
- Concurrent read/append operations are not transactionally safe.
- No cloud backup, encryption, retention, recovery, or user isolation is provided.
- Cloud permissions/ephemeral filesystem can cause `BookingStorageError`.

If reliable permanent multi-user cloud booking is required, separately approve migration to **hosted PostgreSQL** with transactions, unique `booking_id`, database checks, concurrency protection, secrets, backups, and restore testing. Database migration is not part of this app.

## Synthetic data + scope

Only synthetic/fictional test names and values are used. No real customer data, official Sahulat prices, paid APIs, keys, external services, cancellation fees, or invented policy are included. No pre-existing non-empty work or existing CSV data has been renamed, moved, deleted, overwritten, replaced, edited, or truncated. Empty `app.py` was populated; new `README.md`, `tests/`, `src/__init__.py`, and `src/booking.py` were created; pre-existing `requirments.txt`, `.streamlit`, `data`, `src`, `app.py`, and root folder were preserved.

## AI Coding Assistance

**AI coding assistance was used.** AI helped analyze requirements, prepare the implementation plan, scaffold the OOP application, implement validation + CSV persistence + Streamlit UI, draft tests, create this README, debug verified errors, and run checks.

The human author remains responsible for checking original requirements, reviewing generated code, verifying sample-pricing assumptions, running tests, checking outputs, and explaining the application in viva.

- AI assistance is **not a runtime dependency**.
- No paid AI API, key, external AI service, or internet API is used by this application.
- Test results in this README are recorded only because commands were actually run; untested deployment is explicitly marked incomplete.
- Existing project content was checked before creation; no existing work was overwritten.

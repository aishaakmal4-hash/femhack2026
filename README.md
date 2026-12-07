# SAHULAT – Your Services, Made Simple

A polished, responsive **Python + Streamlit + Object-Oriented Programming** service-booking marketplace and booking cost estimator.

## Professional marketplace experience

- **Home:** original Sahulat logo-style wordmark; professional hero; welcoming headline + supporting description; prominent service search; service categories; modern icon service cards; promotional information; responsive professional footer.
- **Services:** visually attractive marketplace cards; service name; description; clearly labelled sample price; actual booking action; consistent icons + category styling; search; category filtering; helpful no-match + empty states; easy first-time-user instructions.
- **Book Now:** customer full name + mobile + Karachi area + Other + complete address; selected service; quantity; future date + preferred time; optional instructions; selected-service details; automatic **PKR** estimate; price breakdown; reward summary; complete booking summary; **Review Booking**; explicit **Confirm Booking**; validation; duplicate-submission protection; **Confirmation step before saving**.
- **Confirmation:** professional confirmation screen + `Your booking has been successfully confirmed!`; generated unique `Booking ID`; customer name; service; quantity; booking date + preferred time; area; address; estimated total; `Confirmed`; reward points earned; clear success only **after actual CSV persistence**.
- **My Bookings:** separate saved-history page; attractive Confirmed + Cancelled cards; booking ID; customer name; mobile; address; area; service; quantity; booking date/time; estimated total; reward points earned/deducted; cancellation timestamp; safe loading; missing/empty/invalid CSV; helpful empty state; no fake bookings.
- **About:** concise project explanation, simple booking flow, sample-data + pricing transparency.
- **Navigation:** Home · Services · Book Now · My Bookings · About.

### Design

Consistent original Sahulat green/orange palette; readable typography + hierarchy; spacing + alignment; rounded cards; subtle shadows; polished buttons + fields; consistent icons; accessible labels; keyboard-focus styling; responsive laptop/tablet/mobile layout. No external assets, fonts, APIs, or unrelated dependencies.

## Basic scope

This project implements only the required booking workflow, marketplace presentation, cost estimation, validation, exception handling, CSV persistence, testing, flowchart, documentation, Confirmed/Cancelled booking management, cancellation confirmation, and simple reward-point rules. It does not add payments, accounts, real provider availability, invented official policies, external APIs, real financial charges/refunds, or unrelated features.

All five required services are displayed as separate cards: **Home Cleaning, Plumbing, Electrician, AC Repair, and Home Tuition**. Each has appropriate icons, a short description, clearly labelled synthetic sample PKR pricing, and a **Book Now** action. No duplicate services are shown.

## Sample pricing — project assumptions, not official prices

```python
SERVICE_PRICES = {
    "Home Cleaning": Decimal("500.00"),
    "Plumbing": Decimal("800.00"),
    "Electrician": Decimal("700.00"),
    "AC Repair": Decimal("1200.00"),
    "Home Tuition": Decimal("1500.00"),
}
CURRENCY = "PKR"
```

Sample unit prices:

| Service | Sample unit price (PKR) |
|---|---:|
| Home Cleaning | 500.00 |
| Plumbing | 800.00 |
| Electrician | 700.00 |
| AC Repair | 1,200.00 |
| Home Tuition | 1,500.00 |

- Currency and prices are **synthetic student-project assumptions**, not official Sahulat prices, provider quotations, or official charges.
- Replace these values only if actual original service/price details are supplied.
- No official cancellation policy, real provider availability, official rate, actual money charge, refund, or additional charge has been invented. Cancellation + reward-point rules below are clearly documented **student-project assumptions**.

### Cost formula

```text
unit_price      = documented sample unit price for selected service
quantity        = required positive whole number
estimated_total = unit_price × quantity
```

Example:

```text
Home Cleaning sample unit price = PKR 500.00
quantity = 2
estimated_total = PKR 1,000.00 sample
```

Money uses Python `Decimal`. Invalid, blank, negative, fractional, malformed, `NaN`, infinity, unknown-service, and invalid-quantity inputs are rejected. Required customer name is trimmed and cannot be blank.

## Booking fields

```text
booking_id
customer_name
mobile_number
service
quantity
unit_price
estimated_total
appointment_date
appointment_time
area
address
instructions
status
created_at
cancelled_at
reward_points_earned
reward_points_deducted
```

Required customer fields:

```text
Customer Full Name
Mobile Number
Karachi Area
Complete House/Street Address
```

Karachi-area dropdown includes Gulshan-e-Iqbal, Gulistan-e-Johar, North Nazimabad, North Karachi, Federal B Area, Nazimabad, Saddar, Clifton, DHA, PECHS, Malir, Korangi, Landhi, Orangi Town, Surjani Town, Buffer Zone, Scheme 33, Other, plus other verified common Karachi areas. **Other** permits manual area entry.

Required booking details:

```text
Selected Service
Booking Date       future
Preferred Time     valid; half-hour choices in UI; backend validates
Quantity           positive integer
Additional Instructions (optional)
```

- `booking_id`: generated unique ID, e.g. `BK-XXXXXXXX`.
- `customer_name`: required synthetic/customer name.
- `mobile_number`: required validated Pakistani mobile/contact number.
- `service`: one of five configured services.
- `quantity`: integer `>= 1`.
- `unit_price`: documented sample unit price.
- `estimated_total`: `unit_price × quantity`.
- `appointment_date`, `appointment_time`: valid future appointment.
- `area`, `address`: required; area `Other` uses customer-entered area.
- `instructions`: optional.
- `status`: `Confirmed` or `Cancelled`.
- `created_at`: generated timezone-aware UTC ISO timestamp.
- `cancelled_at`: empty for Confirmed; generated timezone-aware UTC timestamp for Cancelled.
- `reward_points_earned`: `floor(estimated_total / PKR 100)`, whole points.
- `reward_points_deducted`: `0` for Confirmed; cancellation deduction for Cancelled.
- No arbitrary price/total fields are accepted from the UI.

## Booking cancellation + customer reward points

**Cancellation (mandatory student-project rule; not an invented official cancellation fee/policy):**

1. Only `Confirmed` bookings can be cancelled.
2. Open **My Bookings**; find a Confirmed card.
3. Review points to deduct.
4. Tick **I confirm I want to cancel this booking and accept the points deduction**.
5. Select **Cancel Booking**.
6. Booking changes `Confirmed → Cancelled`.
7. `cancelled_at` + `reward_points_deducted` are recorded.
8. Booking remains in history; no record is permanently deleted.
9. Cancelled bookings cannot be cancelled again; points cannot be deducted twice.
10. No real money is charged or refunded; no hidden cancellation fee.

**Reward points (clearly documented project assumptions; not real financial value):**

```text
Confirmed booking earns: floor(estimated_total PKR / 100) = whole points
Example: PKR 500 confirmed → 5 points; PKR 1,000 confirmed → 10 points
Cancellation deduction: half-up(10% × reward_points_earned_from_this_booking) whole points
Example: 50 earned → 5 deducted; 5 earned → 1 deducted; 4 earned → 0 deducted
Confirmed → Cancelled only; no repeated cancellation; no repeated deduction
Available balance = total earned - total deducted; never negative
Deduction is capped at available balance; original estimated_total remains unchanged
```

Points are shown before booking + cancellation. My Bookings shows available points. Confirmation + cancellation explain these rules. No payments or unrelated loyalty features are added.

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
booking_id,customer_name,mobile_number,service,quantity,unit_price,estimated_total,appointment_date,appointment_time,area,address,instructions,status,created_at,cancelled_at,reward_points_earned,reward_points_deducted
```

**Backwards-compatible reading:** original seven-column Confirmed CSV (`booking_id,customer_name,service,quantity,unit_price,estimated_total,created_at`) remains readable; unavailable optional fields display as not recorded; original cells are not rewritten on reading. Original legacy Confirmed records can be cancelled with a non-destructive legacy-cancelled hybrid row that preserves original values + appends only `status`, `cancelled_at`, `reward_points_deducted`. New bookings use expanded schema. Valid existing expanded Confirmed/Cancelled records are preserved. Hybrid legacy + expanded append files are supported.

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

- `render_home`
- `render_services`
- `render_service_catalog`
- `render_service_card`
- `render_booking_form`
- `render_confirmation`
- `render_booking_history`
- `render_my_bookings`
- `render_about`
- `render_footer`
- `filter_services`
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
│   ├── test_booking.py     # 21 original booking + CSV + validation tests
│   └── test_app.py         # marketplace UI + complete workflow + edge tests
├── app.py
├── README.md
└── requirments.txt         # pre-existing empty misspelled file; unchanged
```

## Program flowchart

```mermaid
flowchart TD
    A([Start Sahulat Booking Cost Estimator]) --> B[Enter customer + mobile + address]
    B --> B1[Choose Karachi area; Other → enter area]
    B1 --> C[Choose service + future date + preferred time]
    C --> D[Enter quantity + optional instructions]
    D --> E{Required fields + validation + future appointment valid?}
    E -- No --> F[Show clear error; write nothing]
    F --> B
    E -- Yes --> G[Calculate total = unit price × quantity]
    G --> H[Show estimated output + price breakdown + reward summary + booking summary]
    H --> Review[Review Booking: verify all details; not saved yet]
    Review -- Edit --> B
    Review -- Confirm Booking --> J[Append validated reviewed Confirmed booking to CSV safely]
    J --> K{Save successful?}
    K -- No --> L[Show safe file error; no false confirmation]
    L --> Review
    K -- Yes --> M[Your booking has been successfully confirmed! + generated Booking ID + Confirmed]
    M --> N[My Bookings: Confirmed + Cancelled history + saved details + points]
    N --> P{Cancel eligible Confirmed booking?}
    P -- No --> O([End])
    P -- Yes --> Q[Show 10% reward-points deduction + rules]
    Q --> R[Confirm cancellation checkbox]
    R -- Not confirmed --> N
    R -- Confirmed --> V[Cancel Booking]
    V --> S{Confirmed + valid + not already cancelled + saved?}
    S -- No --> T[Show safe error; no extra deduction]
    T --> N
    S -- Yes --> U[Status=Cancelled + cancelled_at + points_deducted; retain record]
    U --> N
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
    service       = "Home Cleaning"
    quantity      = 2
    CSV path      = temporary directory / bookings.csv

Expected result:
    No error.
    estimated_total = PKR 1,000.00 sample.
    Unique BK- booking_id generated.
    created_at generated.
    One correctly formatted CSV row appended.
    Reload returns matching booking.
    Existing records remain.

Actual result:
    PASSED.
    test_normal_valid_booking_created_and_saved ... ok
    Saved + reloaded one matching booking; estimated_total=1000.00.
```

#### 2. Invalid test case

```text
Name:
    test_invalid_missing_or_blank_customer_name_rejected

Input:
    customer_name = "   "
    service       = "Home Cleaning"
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
    service       = "Home Cleaning"
    quantity      = 1          minimum valid boundary
    CSV state     = missing OR zero-byte OR header-only, tested separately
    CSV path      = temporary directory / bookings.csv

Expected result:
    quantity=1 accepted.
    estimated_total = PKR 500.00 sample.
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
Ran 46 tests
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

Premium redesign checks:
    All Home / Services / Book Now / My Bookings / About navigation renders
    Hero + search + service cards + promotions + footer
    Service search + category filtering
    Automatic PKR price breakdown + booking summary
    Validation + invalid quantity + missing-value rejection
    Review Booking before saving
    Confirm Booking only after review
    Successful CSV confirmation + generated reference + correct total
    Accidental duplicate submission prevention
    My Bookings reload + Confirmed records
    Missing + empty + invalid CSV
    AppTest rendering from project root + another working directory
    Streamlit HTTP 200 from project root + another working directory
```

**Actual Chrome checks:** rendered homepage + all five service cards + per-service Book Now + correctly rendered booking form + navigation + Confirmed + Cancelled + cancellation controls + mobile/desktop no-horizontal-overflow checks. **Complete synthetic Confirmed→Cancelled + points + CSV + repeated-cancellation checks** pass in `AppTest` + repository tests; complete synthetic browser-submission tests use isolated temporary CSV rather than real project data. No real CSV test record was created in `data/`. No real CSV test artifacts were added. `__pycache__` / test cache artifacts, if generated by Python, are not application data. Pixel-level screenshot inspection is not claimed; rendered DOM + responsive checks were run.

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
- No full production-scale/concurrency test was performed.
- No pixel-level screenshot inspection is claimed; rendered Chrome DOM + responsive checks + `AppTest` + tests were performed.
- No official pricing or cancellation rules are claimed; cancellation + rewards are explicitly documented student-project assumptions.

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

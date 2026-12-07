"""Validation, pricing, reward points, cancellation, and safe CSV persistence.

Prices and reward rules are clearly labelled synthetic student-project assumptions,
not official Sahulat prices, financial charges, or cancellation fees.

The original seven-column CSV is read compatibly. New records use expanded fields.
Existing CSV content is not rewritten merely to add new columns.
"""

from __future__ import annotations

import csv
import io
import os
import re
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple, Union


CENT = Decimal("0.01")
QUANTITY_PATTERN = re.compile(r"[0-9]+")
UNSIGNED_INTEGER_PATTERN = re.compile(r"[0-9]+")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CSV_PATH = DATA_DIR / "bookings.csv"

BOOKING_STATUS_CONFIRMED = "Confirmed"
BOOKING_STATUS_CANCELLED = "Cancelled"
BOOKING_STATUSES = {BOOKING_STATUS_CONFIRMED, BOOKING_STATUS_CANCELLED}

# Original safe storage fields retained for backwards compatibility.
LEGACY_BOOKING_FIELDS = [
    "booking_id",
    "customer_name",
    "service",
    "quantity",
    "unit_price",
    "estimated_total",
    "created_at",
]
LEGACY_CANCELLED_BOOKING_FIELDS = LEGACY_BOOKING_FIELDS + [
    "status",
    "cancelled_at",
    "reward_points_deducted",
]

BOOKING_FIELDS = [
    "booking_id",
    "customer_name",
    "mobile_number",
    "service",
    "quantity",
    "unit_price",
    "estimated_total",
    "appointment_date",
    "appointment_time",
    "area",
    "address",
    "instructions",
    "status",
    "created_at",
    "cancelled_at",
    "reward_points_earned",
    "reward_points_deducted",
]

SERVICE_PRICES: Dict[str, Decimal] = {
    "Home Cleaning": Decimal("500.00"),
    "Plumbing": Decimal("800.00"),
    "Electrician": Decimal("700.00"),
    "AC Repair": Decimal("1200.00"),
    "Home Tuition": Decimal("1500.00"),
}
CURRENCY = "PKR"  # sample currency; no official pricing is claimed

KARACHI_AREAS = [
    "Gulshan-e-Iqbal",
    "Gulistan-e-Johar",
    "Gulistan-e-Jauhar",
    "North Nazimabad",
    "North Karachi",
    "Federal B Area",
    "Nazimabad",
    "Saddar",
    "Clifton",
    "DHA",
    "PECHS",
    "Malir",
    "Korangi",
    "Landhi",
    "Orangi",
    "Orangi Town",
    "Surjani Town",
    "Buffer Zone",
    "Scheme 33",
    "Cantt",
    "Johar Town",
    "KDA Scheme",
    "Shahrah-e-Faisal",
    "Model Town",
    "Other",
]

# Demo project rules only; no real money is charged or refunded.
REWARD_POINTS_PER_PKR = Decimal("100.00")
REWARD_POINTS_PER_PKR_100 = 1
CANCELLATION_POINTS_DEDUCTION_RATE = Decimal("0.10")
CANCELLATION_POINTS_ROUNDING = ROUND_HALF_UP

DateLike = Union[date, datetime, str]
TimeLike = Union[time, str]


class ValidationError(Exception):
    """Raised when required input or a stored value is missing or invalid."""


class BookingStorageError(Exception):
    """Raised when booking data cannot be read or written safely."""


class BookingStatus:
    """Simple string constants for booking status."""

    CONFIRMED = BOOKING_STATUS_CONFIRMED
    CANCELLED = BOOKING_STATUS_CANCELLED
    ACTIVE = CONFIRMED


@dataclass(frozen=True)
class Booking:
    """One validated Confirmed or Cancelled booking record."""

    booking_id: str
    customer_name: str
    service: str
    quantity: int
    unit_price: Decimal
    estimated_total: Decimal
    created_at: str
    mobile_number: str = ""
    appointment_date: str = ""
    appointment_time: str = ""
    area: str = ""
    address: str = ""
    instructions: str = ""
    status: str = BOOKING_STATUS_CONFIRMED
    cancelled_at: str = ""
    reward_points_earned: int = 0
    reward_points_deducted: int = 0

    def is_cancelled(self) -> bool:
        return self.status == BOOKING_STATUS_CANCELLED

    def is_active(self) -> bool:
        return self.status == BOOKING_STATUS_CONFIRMED

    def appointment_datetime(self) -> datetime:
        """Return appointment as local datetime when valid."""
        try:
            appointment_day = date.fromisoformat(self.appointment_date.strip())
            appointment_time_value = _parse_time_string(self.appointment_time)
            return datetime.combine(appointment_day, appointment_time_value)
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError(f"Invalid appointment date/time for booking {self.booking_id!r}.") from exc

    def to_csv_row(self) -> Dict[str, str]:
        """Return complete expanded CSV values; empty optional fields stay empty."""
        return {
            "booking_id": self.booking_id,
            "customer_name": self.customer_name,
            "mobile_number": self.mobile_number,
            "service": self.service,
            "quantity": str(self.quantity),
            "unit_price": _money_string(self.unit_price),
            "estimated_total": _money_string(self.estimated_total),
            "appointment_date": self.appointment_date,
            "appointment_time": self.appointment_time,
            "area": self.area,
            "address": self.address,
            "instructions": self.instructions,
            "status": self.status,
            "created_at": self.created_at,
            "cancelled_at": self.cancelled_at,
            "reward_points_earned": str(self.reward_points_earned),
            "reward_points_deducted": str(self.reward_points_deducted),
        }

    @classmethod
    def from_csv_row(cls, row: Mapping[str, Any]) -> "Booking":
        return _booking_from_csv_row(row, line_number=0)


def _money_string(value: Decimal) -> str:
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def validate_customer_name(name: object) -> str:
    """Validate trimmed required Customer Full Name."""
    if name is None or not isinstance(name, str):
        raise ValidationError("Customer name is required.")
    cleaned = name.strip()
    if not cleaned:
        raise ValidationError("Please enter your name.")
    if len(cleaned) > 120:
        raise ValidationError("Customer name is too long.")
    return cleaned


def _required_text(value: object, field_name: str, max_length: int = 300) -> str:
    if value is None or not isinstance(value, str):
        raise ValidationError(f"{field_name} is required.")
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"{field_name} is required.")
    if len(cleaned) > max_length:
        raise ValidationError(f"{field_name} is too long.")
    return cleaned


def normalize_contact_number(raw: object) -> str:
    """Clean + normalize a Pakistani phone number."""
    if raw is None:
        return ""
    text = str(raw).strip()
    text = re.sub(r"[\s\-\(\)]", "", text)
    if text.startswith("+92"):
        text = "0" + text[3:]
    elif text.startswith("92"):
        text = "0" + text[2:]
    return text


def is_valid_contact_number(raw: object) -> bool:
    """Validate Pakistani mobile; also accept common Pakistani landlines."""
    text = normalize_contact_number(raw)
    if not text or not text.isdigit():
        return False
    if re.fullmatch(r"03\d{9}", text):
        return True
    if re.fullmatch(r"021\d{7}", text):
        return True
    if re.fullmatch(r"0\d{9,10}", text):
        return True
    return False


def validate_mobile_number(raw: object) -> str:
    if raw is None or not str(raw).strip():
        raise ValidationError("Mobile number is required.")
    normalized = normalize_contact_number(raw)
    if not is_valid_contact_number(raw):
        raise ValidationError("Please enter a valid Pakistani mobile or contact number.")
    return normalized


def validate_service(service: object, service_prices: Optional[Mapping[str, Decimal]] = None) -> str:
    prices = SERVICE_PRICES if service_prices is None else service_prices
    if service is None or not isinstance(service, str):
        raise ValidationError("Please choose a service.")
    cleaned = service.strip()
    if not cleaned:
        raise ValidationError("Please choose a service.")
    if cleaned not in prices:
        raise ValidationError("Unknown service. Please choose a valid service.")
    return cleaned


def validate_quantity(quantity: object) -> int:
    """Require a positive whole-number quantity."""
    if quantity is None or isinstance(quantity, bool):
        raise ValidationError("Please enter a valid quantity greater than 0.")
    if isinstance(quantity, int):
        result = quantity
    elif isinstance(quantity, str):
        cleaned = quantity.strip()
        if not cleaned:
            raise ValidationError("Please enter quantity.")
        if QUANTITY_PATTERN.fullmatch(cleaned) is None:
            raise ValidationError("Quantity must be a whole number.")
        try:
            result = int(cleaned)
        except ValueError as exc:
            raise ValidationError("Quantity must be a whole number.") from exc
    else:
        raise ValidationError("Quantity must be a whole number.")
    if result < 1:
        raise ValidationError("Please enter a valid quantity greater than 0.")
    return result


def validate_area(area: object, other_area: object = "") -> str:
    """Validate Karachi area; Other requires customer-entered area."""
    if area is None or not isinstance(area, str):
        raise ValidationError("Karachi area is required.")
    cleaned = area.strip()
    if not cleaned:
        raise ValidationError("Karachi area is required.")
    if cleaned == "Other":
        return _required_text(other_area, "Your area", max_length=120)
    if cleaned not in KARACHI_AREAS:
        raise ValidationError("Please choose a valid Karachi area.")
    return cleaned


def _non_negative_decimal(value: object, field_name: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise ValidationError(f"Invalid numeric value for {field_name}.")
    try:
        if isinstance(value, Decimal):
            result = value
        else:
            text = str(value).strip()
            if not text:
                raise ValueError("empty numeric value")
            result = Decimal(text)
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValidationError(f"Invalid numeric value for {field_name}.") from exc
    if not result.is_finite() or result < 0:
        raise ValidationError(f"Invalid numeric value for {field_name}.")
    return result


def calculate_total(
    service: str,
    quantity: int,
    service_prices: Optional[Mapping[str, Decimal]] = None,
) -> Decimal:
    prices = SERVICE_PRICES if service_prices is None else service_prices
    service_name = validate_service(service, prices)
    validated_quantity = validate_quantity(quantity)
    unit_price = _non_negative_decimal(prices[service_name], "unit price")
    try:
        total = (unit_price * validated_quantity).quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValidationError("Could not calculate a valid estimated total.") from exc
    if not total.is_finite() or total < 0:
        raise ValidationError("Could not calculate a valid estimated total.")
    return total


def reward_points_for_amount(amount: object) -> int:
    """Award whole points: floor(PKR confirmed total / PKR 100); never negative."""
    value = _non_negative_decimal(amount, "estimated total")
    try:
        return int((value / REWARD_POINTS_PER_PKR).to_integral_value(rounding=ROUND_DOWN))
    except (InvalidOperation, ValueError, OverflowError) as exc:
        raise ValidationError("Could not calculate reward points.") from exc


def cancellation_points_deduction(points_earned: object) -> int:
    """Return rounded whole-point deduction: half-up(10% of earned points)."""
    points = _non_negative_int(points_earned, "reward_points_earned")
    try:
        deduction = (Decimal(points) * CANCELLATION_POINTS_DEDUCTION_RATE).quantize(
            Decimal("1"), rounding=CANCELLATION_POINTS_ROUNDING
        )
    except InvalidOperation as exc:
        raise ValidationError("Could not calculate cancellation points.") from exc
    return min(points, max(0, int(deduction)))


def _non_negative_int(value: object, field_name: str) -> int:
    if value is None or isinstance(value, bool):
        raise ValidationError(f"Invalid value for {field_name}.")
    if isinstance(value, int):
        result = value
    elif isinstance(value, str) and UNSIGNED_INTEGER_PATTERN.fullmatch(value.strip()):
        result = int(value.strip())
    else:
        raise ValidationError(f"Invalid value for {field_name}.")
    if result < 0:
        raise ValidationError(f"Invalid value for {field_name}.")
    return result


def customer_identifier(mobile_number: object = "", customer_name: object = "") -> str:
    """Stable per-customer key for local demo points; mobile is preferred."""
    normalized_mobile = normalize_contact_number(mobile_number)
    if normalized_mobile:
        return f"mobile:{normalized_mobile}"
    name = str(customer_name or "").strip().lower()
    return f"name:{name}" if name else ""


def reward_points_balance(bookings: Sequence[Booking], customer_key: str = "") -> int:
    """Return per-customer Confirmed + Cancelled earned-minus-deducted points."""
    total = 0
    for booking in bookings:
        if customer_key:
            if customer_identifier(booking.mobile_number, booking.customer_name) != customer_key:
                continue
        total += max(0, booking.reward_points_earned - booking.reward_points_deducted)
    return max(0, total)


def _parse_time_string(value: object) -> time:
    if value is None or not isinstance(value, str) or not value.strip():
        raise ValueError("empty time")
    return time.fromisoformat(value.strip())


def _format_time_string(value: object) -> str:
    if isinstance(value, time):
        return value.strftime("%H:%M")
    parsed_time = _parse_time_string(value)
    return parsed_time.strftime("%H:%M")


def parse_appointment(
    appointment_date: DateLike,
    appointment_time: TimeLike,
    now: Optional[datetime] = None,
    require_future: bool = True,
) -> datetime:
    """Validate + combine local appointment date/time; reject past appointments."""
    if appointment_date is None or appointment_time is None:
        raise ValidationError("Booking date and preferred time are required.")
    try:
        if isinstance(appointment_date, datetime):
            appointment_day = appointment_date.date()
        elif isinstance(appointment_date, date):
            appointment_day = appointment_date
        else:
            raw_date = str(appointment_date).strip()
            if not raw_date:
                raise ValueError("empty date")
            appointment_day = date.fromisoformat(raw_date)
    except (ValueError, TypeError) as exc:
        raise ValidationError("Please choose a valid booking date.") from exc

    try:
        if isinstance(appointment_time, time):
            appointment_time_value = appointment_time
        else:
            appointment_time_value = _parse_time_string(appointment_time)
    except (ValueError, TypeError) as exc:
        raise ValidationError("Please choose a valid preferred time.") from exc

    appointment_dt = datetime.combine(appointment_day, appointment_time_value)
    current = now or datetime.now()
    if require_future and appointment_dt <= current:
        raise ValidationError("Booking date/time must be in the future. Choose a later date/time.")
    return appointment_dt


def _required_cell(row: Mapping[str, Any], field_name: str, line_number: int) -> str:
    value = row.get(field_name)
    if value is None or not str(value).strip():
        raise ValidationError(f"CSV record on line {line_number}: missing {field_name}.")
    return str(value).strip()


def _optional_cell(row: Mapping[str, Any], field_name: str) -> str:
    value = row.get(field_name, "")
    return "" if value is None else str(value).strip()


def _validate_iso_timestamp(value: object, field_name: str, required: bool = True) -> str:
    if value is None or not str(value).strip():
        if required:
            raise ValidationError(f"{field_name} is required.")
        return ""
    text = str(value).strip()
    try:
        datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(f"Invalid {field_name} timestamp.") from exc
    return text


def _validate_appointment_date_string(value: object) -> str:
    if value is None or not str(value).strip():
        raise ValidationError("Booking date is required.")
    text = str(value).strip()
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise ValidationError("Invalid booking date.") from exc


def _validate_appointment_time_string(value: object) -> str:
    if value is None or not str(value).strip():
        raise ValidationError("Preferred time is required.")
    text = str(value).strip()
    try:
        return _format_time_string(text)
    except ValueError as exc:
        raise ValidationError("Invalid preferred time.") from exc


def _common_booking_values(row: Mapping[str, Any], line_number: int) -> Tuple[str, str, str, int, Decimal, Decimal, str]:
    booking_id = _required_cell(row, "booking_id", line_number)
    customer_name = validate_customer_name(_required_cell(row, "customer_name", line_number))
    service = validate_service(_required_cell(row, "service", line_number))
    quantity = validate_quantity(_required_cell(row, "quantity", line_number))
    unit_price = _non_negative_decimal(_required_cell(row, "unit_price", line_number), "unit_price")
    estimated_total = _non_negative_decimal(_required_cell(row, "estimated_total", line_number), "estimated_total")
    created_at = _validate_iso_timestamp(_required_cell(row, "created_at", line_number), "created_at")

    try:
        rounded_unit_price = unit_price.quantize(CENT, rounding=ROUND_HALF_UP)
        rounded_estimated_total = estimated_total.quantize(CENT, rounding=ROUND_HALF_UP)
        expected_total = (unit_price * quantity).quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValidationError(f"CSV record on line {line_number}: invalid numeric value.") from exc
    if unit_price != rounded_unit_price:
        raise ValidationError(f"CSV record on line {line_number}: unit_price must have two decimals.")
    if estimated_total != rounded_estimated_total:
        raise ValidationError(f"CSV record on line {line_number}: estimated_total must have two decimals.")
    if estimated_total != expected_total:
        raise ValidationError(f"CSV record on line {line_number}: incorrect estimated_total.")
    return booking_id, customer_name, service, quantity, unit_price, estimated_total, created_at


def _legacy_booking_from_csv_row(row: Mapping[str, Any], line_number: int) -> Booking:
    """Read original Confirmed seven-column records without modifying source CSV."""
    booking_id, customer_name, service, quantity, unit_price, estimated_total, created_at = _common_booking_values(
        row, line_number
    )
    return Booking(
        booking_id=booking_id,
        customer_name=customer_name,
        service=service,
        quantity=quantity,
        unit_price=unit_price,
        estimated_total=estimated_total,
        created_at=created_at,
        status=BOOKING_STATUS_CONFIRMED,
        reward_points_earned=reward_points_for_amount(estimated_total),
    )


def _legacy_cancelled_from_csv_row(cells: Sequence[str], line_number: int) -> Booking:
    """Read legacy original seven fields + only cancellation fields; invent nothing."""
    legacy_row = dict(zip(LEGACY_BOOKING_FIELDS, cells[: len(LEGACY_BOOKING_FIELDS)]))
    booking = _legacy_booking_from_csv_row(legacy_row, line_number)
    status = cells[7].strip()
    cancelled_at = cells[8].strip()
    if status != BOOKING_STATUS_CANCELLED:
        raise BookingStorageError(f"CSV record on line {line_number}: invalid legacy status.")
    try:
        _validate_iso_timestamp(cancelled_at, "cancelled_at")
        points_deducted = _non_negative_int(cells[9].strip(), "reward_points_deducted")
    except ValidationError as exc:
        raise BookingStorageError(str(exc)) from exc
    if points_deducted > cancellation_points_deduction(booking.reward_points_earned):
        raise BookingStorageError(f"CSV record on line {line_number}: excessive reward_points_deducted.")
    return replace(
        booking,
        status=BOOKING_STATUS_CANCELLED,
        cancelled_at=cancelled_at,
        reward_points_deducted=points_deducted,
    )


def _booking_from_csv_row(row: Mapping[str, Any], line_number: int) -> Booking:
    """Validate expanded CSV record and all Confirmed/Cancelled invariants."""
    try:
        if None in row:
            raise ValidationError(f"CSV record on line {line_number}: too many cells.")
        booking_id, customer_name, service, quantity, unit_price, estimated_total, created_at = _common_booking_values(
            row, line_number
        )
        mobile_number = validate_mobile_number(_required_cell(row, "mobile_number", line_number))
        appointment_date = _validate_appointment_date_string(_required_cell(row, "appointment_date", line_number))
        appointment_time = _validate_appointment_time_string(_required_cell(row, "appointment_time", line_number))
        area = _required_text(_required_cell(row, "area", line_number), "Karachi area", max_length=120)
        address = _required_text(_required_cell(row, "address", line_number), "Complete address", max_length=300)
        instructions_value = _optional_cell(row, "instructions")
        if len(instructions_value) > 1000:
            raise ValidationError(f"CSV record on line {line_number}: instructions are too long.")
        status = _optional_cell(row, "status") or BOOKING_STATUS_CONFIRMED
        if status not in BOOKING_STATUSES:
            raise ValidationError(f"CSV record on line {line_number}: invalid booking status.")
        cancelled_at = _optional_cell(row, "cancelled_at")
        reward_points_earned = _non_negative_int(
            _required_cell(row, "reward_points_earned", line_number), "reward_points_earned"
        )
        reward_points_deducted = _non_negative_int(
            _required_cell(row, "reward_points_deducted", line_number), "reward_points_deducted"
        )
        if reward_points_earned != reward_points_for_amount(estimated_total):
            raise ValidationError(f"CSV record on line {line_number}: incorrect reward_points_earned.")
        max_deduction = cancellation_points_deduction(reward_points_earned)
        if reward_points_deducted > max_deduction:
            raise ValidationError(f"CSV record on line {line_number}: excessive reward_points_deducted.")
        if status == BOOKING_STATUS_CONFIRMED:
            if cancelled_at:
                raise ValidationError(f"CSV record on line {line_number}: Confirmed booking has cancelled_at.")
            if reward_points_deducted != 0:
                raise ValidationError(f"CSV record on line {line_number}: Confirmed booking has points deducted.")
        else:
            _validate_iso_timestamp(cancelled_at, "cancelled_at")
        return Booking(
            booking_id=booking_id,
            customer_name=customer_name,
            mobile_number=mobile_number,
            service=service,
            quantity=quantity,
            unit_price=unit_price,
            estimated_total=estimated_total,
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            area=area,
            address=address,
            instructions=instructions_value,
            status=status,
            created_at=created_at,
            cancelled_at=cancelled_at,
            reward_points_earned=reward_points_earned,
            reward_points_deducted=reward_points_deducted,
        )
    except ValidationError as exc:
        raise BookingStorageError(str(exc)) from exc


def _booking_from_raw_cells(cells: Sequence[str], line_number: int, header: Sequence[str]) -> Booking:
    """Parse legacy seven-cell or expanded seventeen-cell rows in hybrid CSV."""
    if len(cells) == len(LEGACY_BOOKING_FIELDS):
        return _legacy_booking_from_csv_row(dict(zip(LEGACY_BOOKING_FIELDS, cells)), line_number)
    if len(cells) == len(LEGACY_CANCELLED_BOOKING_FIELDS):
        return _legacy_cancelled_from_csv_row(cells, line_number)
    if len(cells) == len(BOOKING_FIELDS):
        return _booking_from_csv_row(dict(zip(BOOKING_FIELDS, cells)), line_number)
    raise BookingStorageError(
        f"CSV record on line {line_number}: expected {len(LEGACY_BOOKING_FIELDS)}, {len(LEGACY_CANCELLED_BOOKING_FIELDS)}, or {len(BOOKING_FIELDS)} cells; found {len(cells)}."
    )


class BookingRepository:
    """Append, load, cancel, and preserve Booking records in CSV."""

    def __init__(self, csv_path: Path = CSV_PATH) -> None:
        self.csv_path = Path(csv_path)

    def _read_document(self) -> Tuple[List[str], List[List[str]], List[Booking], bytes]:
        try:
            if not self.csv_path.exists():
                return [], [], [], b""
            if not self.csv_path.is_file():
                raise BookingStorageError("Booking CSV path is not a regular file; no data was changed.")
            if self.csv_path.stat().st_size == 0:
                return [], [], [], b""

            original_bytes = self.csv_path.read_bytes()
            text = original_bytes.decode("utf-8")
            reader = csv.reader(io.StringIO(text, newline=""))
            try:
                header = next(reader, None)
            except csv.Error as exc:
                raise BookingStorageError(f"Could not read booking CSV header safely: {exc}") from exc
            if header is None:
                return [], [], [], original_bytes
            if header == [] or header == [""]:
                if not text.strip():
                    return [], [], [], original_bytes
                raise BookingStorageError("Booking CSV has an invalid empty header; existing data was not changed.")
            if header == BOOKING_FIELDS:
                pass
            elif header == LEGACY_BOOKING_FIELDS:
                pass
            else:
                raise BookingStorageError("Booking CSV has an invalid header; existing data was not changed.")

            raw_rows: List[List[str]] = []
            bookings: List[Booking] = []
            seen_ids: Set[str] = set()
            for line_number, cells in enumerate(reader, start=2):
                if not cells or not any(str(value).strip() for value in cells):
                    continue
                booking = _booking_from_raw_cells(cells, line_number, header)
                if booking.booking_id in seen_ids:
                    raise BookingStorageError(f"CSV record on line {line_number}: duplicate booking_id.")
                seen_ids.add(booking.booking_id)
                raw_rows.append(cells)
                bookings.append(booking)
            return header, raw_rows, bookings, original_bytes
        except BookingStorageError:
            raise
        except UnicodeDecodeError as exc:
            raise BookingStorageError("Booking CSV is not valid UTF-8; no data was changed.") from exc
        except csv.Error as exc:
            raise BookingStorageError(f"Could not read booking CSV safely: {exc}") from exc
        except OSError as exc:
            raise BookingStorageError(f"Could not read booking CSV: {exc}") from exc
        except (ValueError, TypeError, KeyError) as exc:
            raise BookingStorageError(f"Could not read booking CSV safely: {exc}") from exc

    def load(self) -> List[Booking]:
        """Return saved Confirmed + Cancelled bookings; missing/empty returns []."""
        _, _, bookings, _ = self._read_document()
        return bookings

    def existing_ids(self) -> Set[str]:
        return {booking.booking_id for booking in self.load()}

    def _validate_for_save(self, booking: Booking) -> None:
        if not isinstance(booking, Booking):
            raise ValidationError("Invalid booking object.")
        if not isinstance(booking.booking_id, str) or not booking.booking_id.strip():
            raise ValidationError("Invalid booking ID.")
        validate_customer_name(booking.customer_name)
        validate_mobile_number(booking.mobile_number)
        validate_service(booking.service)
        validated_quantity = validate_quantity(booking.quantity)
        unit_price = _non_negative_decimal(booking.unit_price, "unit_price")
        try:
            rounded_unit_price = unit_price.quantize(CENT, rounding=ROUND_HALF_UP)
            estimated_total = _non_negative_decimal(booking.estimated_total, "estimated_total")
            expected_total = (unit_price * validated_quantity).quantize(CENT, rounding=ROUND_HALF_UP)
        except InvalidOperation as exc:
            raise ValidationError("Invalid or excessive numeric value.") from exc
        if unit_price != rounded_unit_price:
            raise ValidationError("Unit price must have two-decimal precision.")
        if estimated_total != expected_total:
            raise ValidationError("Estimated total does not match unit price × quantity.")
        _validate_appointment_date_string(booking.appointment_date)
        _validate_appointment_time_string(booking.appointment_time)
        _required_text(booking.area, "Karachi area", max_length=120)
        _required_text(booking.address, "Complete address", max_length=300)
        if not isinstance(booking.instructions, str):
            raise ValidationError("Additional instructions must be text.")
        if len(booking.instructions.strip()) > 1000:
            raise ValidationError("Additional instructions are too long.")
        if booking.status not in BOOKING_STATUSES:
            raise ValidationError("Invalid booking status.")
        _validate_iso_timestamp(booking.created_at, "created_at")
        _non_negative_int(booking.reward_points_earned, "reward_points_earned")
        _non_negative_int(booking.reward_points_deducted, "reward_points_deducted")
        if booking.reward_points_earned != reward_points_for_amount(estimated_total):
            raise ValidationError("Reward points earned do not match confirmed booking total.")
        if booking.reward_points_deducted > cancellation_points_deduction(booking.reward_points_earned):
            raise ValidationError("Reward points deducted are invalid.")
        if booking.is_active():
            if booking.cancelled_at:
                raise ValidationError("Confirmed booking cannot have cancelled_at.")
            if booking.reward_points_deducted != 0:
                raise ValidationError("Confirmed booking cannot have points deducted.")

    @staticmethod
    def _atomic_replace(temporary_path: Path, target_path: Path) -> None:
        os.replace(temporary_path, target_path)

    def _write_bytes_atomically(self, contents: bytes) -> None:
        temporary_path: Optional[Path] = None
        try:
            self.csv_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = self.csv_path.parent / (f".{self.csv_path.name}.{uuid.uuid4().hex}.tmp")
            temporary_path.write_bytes(contents)
            self._atomic_replace(temporary_path, self.csv_path)
            temporary_path = None
        except OSError as exc:
            raise BookingStorageError(f"Could not write booking CSV safely: {exc}") from exc
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def save_new(self, booking: Booking) -> Booking:
        """Append one Confirmed/validated booking without removing existing records."""
        self._validate_for_save(booking)
        try:
            self.csv_path.parent.mkdir(parents=True, exist_ok=True)
            header, _, currently_saved, original_bytes = self._read_document()
            if booking.booking_id in {saved.booking_id for saved in currently_saved}:
                raise ValidationError(f"Duplicate booking ID: {booking.booking_id!r}.")

            expanded_values = [booking.to_csv_row().get(field, "") for field in BOOKING_FIELDS]
            output = io.StringIO(newline="")
            writer = csv.writer(output)
            if not original_bytes:
                writer.writerow(BOOKING_FIELDS)
            writer.writerow(expanded_values)
            addition = output.getvalue().encode("utf-8")

            separator = b""
            if original_bytes and not original_bytes.endswith((b"\n", b"\r")):
                separator = b"\n"

            self._write_bytes_atomically(original_bytes + separator + addition)
            return booking
        except ValidationError:
            raise
        except BookingStorageError:
            raise
        except (OSError, UnicodeError, csv.Error, ValueError, TypeError) as exc:
            raise BookingStorageError(f"Could not save booking to CSV safely: {exc}") from exc

    def cancel_booking(self, booking_id: str, now: Optional[datetime] = None) -> Booking:
        """Mark matching Confirmed booking Cancelled; retain all records + fields."""
        if booking_id is None or not isinstance(booking_id, str) or not booking_id.strip():
            raise ValidationError("Invalid booking ID. Please enter a valid booking ID.")
        selected_id = booking_id.strip()
        header, raw_rows, currently_saved, original_bytes = self._read_document()

        match_index: Optional[int] = None
        matching_booking: Optional[Booking] = None
        for index, booking in enumerate(currently_saved):
            if booking.booking_id == selected_id:
                match_index = index
                matching_booking = booking
                break
        if match_index is None or matching_booking is None:
            raise ValidationError(f"Invalid booking ID: {booking_id!r}. No matching booking found.")
        if matching_booking.is_cancelled():
            raise ValidationError(f"Booking {matching_booking.booking_id!r} is already cancelled.")
        if not matching_booking.is_active():
            raise ValidationError("Only Confirmed bookings can be cancelled.")

        # match_index refers to non-blank validated rows; locate matching raw row by ID.
        raw_match_index: Optional[int] = None
        for index, cells in enumerate(raw_rows):
            if cells and cells[0].strip() == selected_id:
                raw_match_index = index
                break
        if raw_match_index is None:
            raise BookingStorageError("Could not locate matching CSV row safely.")

        customer_key = customer_identifier(matching_booking.mobile_number, matching_booking.customer_name)
        available_points = reward_points_balance(currently_saved, customer_key)
        requested_deduction = cancellation_points_deduction(matching_booking.reward_points_earned)
        points_deducted = min(
            requested_deduction,
            matching_booking.reward_points_earned,
            available_points,
        )
        points_deducted = max(0, points_deducted)
        cancelled_at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
        cancelled_booking = replace(
            matching_booking,
            status=BOOKING_STATUS_CANCELLED,
            cancelled_at=cancelled_at,
            reward_points_deducted=points_deducted,
        )

        output = io.StringIO(newline="")
        writer = csv.writer(output)
        output_header = header or BOOKING_FIELDS
        writer.writerow(output_header)

        matching_cells = raw_rows[raw_match_index]
        if len(matching_cells) == len(LEGACY_BOOKING_FIELDS):
            # Preserve original legacy values; append only cancellation metadata.
            cancelled_output_values = matching_cells[: len(LEGACY_BOOKING_FIELDS)] + [
                BOOKING_STATUS_CANCELLED,
                cancelled_at,
                str(points_deducted),
            ]
        else:
            cancelled_output_values = [
                cancelled_booking.to_csv_row().get(field, "") for field in BOOKING_FIELDS
            ]

        for index, cells in enumerate(raw_rows):
            if index == raw_match_index:
                writer.writerow(cancelled_output_values)
            else:
                writer.writerow(cells)
        contents = output.getvalue().encode("utf-8")
        self._write_bytes_atomically(contents)
        return cancelled_booking

    def cancellation_points_for(self, booking_id: str) -> int:
        """Preview currently persistable points deduction for a Confirmed booking."""
        bookings = self.load()
        selected = booking_id.strip() if isinstance(booking_id, str) else ""
        for booking in bookings:
            if booking.booking_id == selected:
                if booking.is_cancelled():
                    raise ValidationError("This booking has already been cancelled.")
                key = customer_identifier(booking.mobile_number, booking.customer_name)
                return min(
                    cancellation_points_deduction(booking.reward_points_earned),
                    reward_points_balance(bookings, key),
                )
        raise ValidationError("Invalid booking ID. No matching booking found.")

    def reward_points_balance_for_customer(self, mobile_number: str = "", customer_name: str = "") -> int:
        key = customer_identifier(mobile_number, customer_name)
        return reward_points_balance(self.load(), key) if key else reward_points_balance(self.load())

    def dashboard_counts(self) -> Dict[str, int]:
        bookings = self.load()
        return {
            "total_bookings": len(bookings),
            "active_bookings": sum(1 for booking in bookings if booking.is_active()),
            "cancelled_bookings": sum(1 for booking in bookings if booking.is_cancelled()),
            "services_available": len(SERVICE_PRICES),
        }


class BookingCostEstimator:
    """Validate + calculate + create one complete Confirmed booking."""

    def __init__(
        self,
        repository: BookingRepository,
        service_prices: Optional[Mapping[str, Decimal]] = None,
    ) -> None:
        self.repository = repository
        self.service_prices = SERVICE_PRICES if service_prices is None else service_prices

    @staticmethod
    def validate_customer_name(name: object) -> str:
        return validate_customer_name(name)

    def validate_service(self, service: object) -> str:
        return validate_service(service, self.service_prices)

    @staticmethod
    def validate_quantity(quantity: object) -> int:
        return validate_quantity(quantity)

    def calculate_total(self, service: str, quantity: int) -> Decimal:
        return calculate_total(service, quantity, self.service_prices)

    @staticmethod
    def _generate_booking_id(existing_ids: Set[str]) -> str:
        for _ in range(100):
            booking_id = f"BK-{uuid.uuid4().hex[:8].upper()}"
            if booking_id not in existing_ids:
                return booking_id
        raise BookingStorageError("Could not generate a unique booking ID.")

    def create_booking(
        self,
        customer_name: str,
        service: str,
        quantity: int,
        mobile_number: str = "",
        appointment_date: DateLike = "",
        appointment_time: TimeLike = "",
        area: str = "",
        address: str = "",
        instructions: str = "",
        other_area: str = "",
        now: Optional[datetime] = None,
    ) -> Booking:
        """Validate all fields, calculate estimate + points, append, confirm."""
        validated_name = validate_customer_name(customer_name)
        validated_service = self.validate_service(service)
        validated_quantity = validate_quantity(quantity)
        validated_mobile = validate_mobile_number(mobile_number)
        current = now or datetime.now()
        appointment_dt = parse_appointment(appointment_date, appointment_time, now=current, require_future=True)
        validated_area = validate_area(area, other_area)
        validated_address = _required_text(address, "Complete address", max_length=300)

        if instructions is None:
            instructions = ""
        if not isinstance(instructions, str):
            raise ValidationError("Additional instructions must be text.")
        extra = instructions.strip()
        if len(extra) > 1000:
            raise ValidationError("Additional instructions are too long.")

        unit_price = _non_negative_decimal(self.service_prices[validated_service], "unit price")
        estimated_total = self.calculate_total(validated_service, validated_quantity)
        # UUID generation + repository check prevents duplicate processing + IDs.
        booking_id = self._generate_booking_id(set())
        booking = Booking(
            booking_id=booking_id,
            customer_name=validated_name,
            mobile_number=validated_mobile,
            service=validated_service,
            quantity=validated_quantity,
            unit_price=unit_price.quantize(CENT, rounding=ROUND_HALF_UP),
            estimated_total=estimated_total,
            appointment_date=appointment_dt.date().isoformat(),
            appointment_time=appointment_dt.strftime("%H:%M"),
            area=validated_area,
            address=validated_address,
            instructions=extra,
            status=BOOKING_STATUS_CONFIRMED,
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            reward_points_earned=reward_points_for_amount(estimated_total),
        )
        return self.repository.save_new(booking)


def load_bookings(csv_path: Path = CSV_PATH) -> List[Booking]:
    return BookingRepository(csv_path).load()


def save_booking(csv_path: Path, booking: Booking) -> Booking:
    return BookingRepository(csv_path).save_new(booking)


def cancel_booking(csv_path: Path, booking_id: str, now: Optional[datetime] = None) -> Booking:
    return BookingRepository(csv_path).cancel_booking(booking_id, now)

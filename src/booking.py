"""Core validation, pricing, and CSV persistence for Sahulat Booking Cost Estimator.

Sample service names and prices are synthetic project assumptions, not official
Sahulat prices.  No cancellation, payment, or unrelated booking rules are added.
"""

from __future__ import annotations

import csv
import io
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Set


CENT = Decimal("0.01")
QUANTITY_PATTERN = re.compile(r"[0-9]+")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
CSV_PATH = DATA_DIR / "bookings.csv"

BOOKING_FIELDS = [
    "booking_id",
    "customer_name",
    "service",
    "quantity",
    "unit_price",
    "estimated_total",
    "created_at",
]

# Clearly labelled synthetic project assumption. Replace only if actual original
# service/price details are supplied; no official Sahulat prices are claimed.
SERVICE_PRICES: Dict[str, Decimal] = {
    "Sample Service": Decimal("100.00"),
}
CURRENCY = "PKR"  # sample currency; replace only if original requires it


class ValidationError(Exception):
    """Raised when required input or a stored value is missing or invalid."""


class BookingStorageError(Exception):
    """Raised when booking data cannot be read or written safely."""


@dataclass(frozen=True)
class Booking:
    """One validated booking record."""

    booking_id: str
    customer_name: str
    service: str
    quantity: int
    unit_price: Decimal
    estimated_total: Decimal
    created_at: str

    def to_csv_row(self) -> Dict[str, str]:
        """Return a complete string dictionary matching BOOKING_FIELDS."""
        return {
            "booking_id": self.booking_id,
            "customer_name": self.customer_name,
            "service": self.service,
            "quantity": str(self.quantity),
            "unit_price": _money_string(self.unit_price),
            "estimated_total": _money_string(self.estimated_total),
            "created_at": self.created_at,
        }


def _money_string(value: Decimal) -> str:
    """Serialize money explicitly with two decimal places."""
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def validate_customer_name(name: object) -> str:
    """Validate and trim a required customer name."""
    if name is None or not isinstance(name, str):
        raise ValidationError("Customer name is required.")
    cleaned = name.strip()
    if not cleaned:
        raise ValidationError("Please enter your name.")
    if len(cleaned) > 120:
        raise ValidationError("Customer name is too long.")
    return cleaned


def validate_service(service: object, service_prices: Optional[Mapping[str, Decimal]] = None) -> str:
    """Validate that service is a configured non-blank service name."""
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
    """Require a positive whole-number quantity; reject bool/float/NaN/malformed."""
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


def _non_negative_decimal(value: object, field_name: str) -> Decimal:
    """Convert a generated/stored numeric value to finite non-negative Decimal."""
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
    """Return estimated_total = documented unit_price × validated quantity."""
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


def _required_cell(row: Mapping[str, Any], field_name: str, line_number: int) -> str:
    value = row.get(field_name)
    if value is None or not str(value).strip():
        raise ValidationError(f"CSV record on line {line_number}: missing {field_name}.")
    return str(value).strip()


def _booking_from_csv_row(row: Mapping[str, Any], line_number: int) -> Booking:
    """Validate and convert one saved CSV row; invalid data is never defaulted."""
    try:
        if None in row:
            raise ValidationError(f"CSV record on line {line_number}: too many cells.")
        booking_id = _required_cell(row, "booking_id", line_number)
        customer_name = validate_customer_name(_required_cell(row, "customer_name", line_number))
        service = validate_service(_required_cell(row, "service", line_number))
        quantity = validate_quantity(_required_cell(row, "quantity", line_number))
        unit_price = _non_negative_decimal(_required_cell(row, "unit_price", line_number), "unit_price")
        estimated_total = _non_negative_decimal(
            _required_cell(row, "estimated_total", line_number), "estimated_total"
        )
        created_at = _required_cell(row, "created_at", line_number)

        try:
            rounded_unit_price = unit_price.quantize(CENT, rounding=ROUND_HALF_UP)
            rounded_estimated_total = estimated_total.quantize(CENT, rounding=ROUND_HALF_UP)
            expected_total = (unit_price * quantity).quantize(CENT, rounding=ROUND_HALF_UP)
        except InvalidOperation as exc:
            raise ValidationError(
                f"CSV record on line {line_number}: invalid or excessive numeric value."
            ) from exc
        if unit_price != rounded_unit_price:
            raise ValidationError(f"CSV record on line {line_number}: unit_price must have two decimals.")
        unit_price = rounded_unit_price
        if estimated_total != rounded_estimated_total:
            raise ValidationError(
                f"CSV record on line {line_number}: estimated_total must have two decimals."
            )
        if estimated_total != expected_total:
            raise ValidationError(
                f"CSV record on line {line_number}: incorrect estimated_total."
            )
        try:
            datetime.fromisoformat(created_at)
        except ValueError as exc:
            raise ValidationError(
                f"CSV record on line {line_number}: invalid created_at timestamp."
            ) from exc

        return Booking(
            booking_id=booking_id,
            customer_name=customer_name,
            service=service,
            quantity=quantity,
            unit_price=unit_price,
            estimated_total=estimated_total,
            created_at=created_at,
        )
    except ValidationError as exc:
        raise BookingStorageError(str(exc)) from exc


class BookingRepository:
    """Append and load Booking records in a safe CSV file."""

    def __init__(self, csv_path: Path = CSV_PATH) -> None:
        self.csv_path = Path(csv_path)

    def load(self) -> List[Booking]:
        """Return saved bookings; missing/empty/header-only CSV returns [].

        Malformed non-empty data raises BookingStorageError and is left untouched.
        """
        try:
            if not self.csv_path.exists():
                return []
            if not self.csv_path.is_file():
                raise BookingStorageError(
                    "Booking CSV path is not a regular file; no data was changed."
                )
            if self.csv_path.stat().st_size == 0:
                return []

            with self.csv_path.open("r", newline="", encoding="utf-8") as csv_file:
                reader = csv.DictReader(csv_file)
                if reader.fieldnames is None:
                    return []
                if reader.fieldnames != BOOKING_FIELDS:
                    raise BookingStorageError(
                        "Booking CSV has an invalid header; existing data was not changed."
                    )

                bookings: List[Booking] = []
                seen_ids: Set[str] = set()
                for line_number, raw_row in enumerate(reader, start=2):
                    if raw_row is None:
                        continue
                    if not any(str(value).strip() for value in raw_row.values() if value is not None):
                        continue
                    booking = _booking_from_csv_row(raw_row, line_number)
                    if booking.booking_id in seen_ids:
                        raise BookingStorageError(
                            f"CSV record on line {line_number}: duplicate booking_id."
                        )
                    seen_ids.add(booking.booking_id)
                    bookings.append(booking)
                return bookings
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

    def existing_ids(self) -> Set[str]:
        """Return all currently saved booking IDs."""
        return {booking.booking_id for booking in self.load()}

    def _validate_for_save(self, booking: Booking) -> None:
        if not isinstance(booking, Booking):
            raise ValidationError("Invalid booking object.")
        if not isinstance(booking.booking_id, str) or not booking.booking_id.strip():
            raise ValidationError("Invalid booking ID.")
        validate_customer_name(booking.customer_name)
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
        if not isinstance(booking.created_at, str) or not booking.created_at.strip():
            raise ValidationError("Created timestamp is required.")
        try:
            datetime.fromisoformat(booking.created_at)
        except ValueError as exc:
            raise ValidationError("Created timestamp is invalid.") from exc

    def save_new(self, booking: Booking) -> Booking:
        """Append one validated booking atomically without removing existing data."""
        try:
            self._validate_for_save(booking)
        except ValidationError:
            raise

        temporary_path: Optional[Path] = None
        try:
            self.csv_path.parent.mkdir(parents=True, exist_ok=True)

            currently_saved = self.load()
            if booking.booking_id in {saved.booking_id for saved in currently_saved}:
                raise ValidationError(f"Duplicate booking ID: {booking.booking_id!r}.")

            original_bytes = self.csv_path.read_bytes() if self.csv_path.exists() else b""

            output = io.StringIO(newline="")
            writer = csv.DictWriter(output, fieldnames=BOOKING_FIELDS, extrasaction="raise")
            if not original_bytes:
                writer.writeheader()
            writer.writerow(booking.to_csv_row())
            addition = output.getvalue().encode("utf-8")

            separator = b""
            if original_bytes and not original_bytes.endswith((b"\n", b"\r")):
                separator = b"\n"

            temporary_path = self.csv_path.parent / (
                f".{self.csv_path.name}.{uuid.uuid4().hex}.tmp"
            )
            temporary_path.write_bytes(original_bytes + separator + addition)
            os.replace(temporary_path, self.csv_path)
            temporary_path = None
            return booking
        except ValidationError:
            raise
        except BookingStorageError:
            raise
        except (OSError, UnicodeError, csv.Error, ValueError, TypeError) as exc:
            raise BookingStorageError(f"Could not save booking to CSV safely: {exc}") from exc
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass


class BookingCostEstimator:
    """Validate booking input, calculate cost, create confirmed saved bookings."""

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

    def _generate_booking_id(self, existing_ids: Set[str]) -> str:
        """Generate a unique, readable booking ID."""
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
    ) -> Booking:
        """Validate, calculate, save, and return one booking."""
        validated_name = validate_customer_name(customer_name)
        validated_service = self.validate_service(service)
        validated_quantity = validate_quantity(quantity)
        unit_price = _non_negative_decimal(
            self.service_prices[validated_service], "unit price"
        )
        estimated_total = self.calculate_total(validated_service, validated_quantity)
        existing_ids = self.repository.existing_ids()
        booking_id = self._generate_booking_id(existing_ids)

        booking = Booking(
            booking_id=booking_id,
            customer_name=validated_name,
            service=validated_service,
            quantity=validated_quantity,
            unit_price=unit_price.quantize(CENT, rounding=ROUND_HALF_UP),
            estimated_total=estimated_total,
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        return self.repository.save_new(booking)


# Convenience reusable module-level functions, useful for simple callers/tests.
def load_bookings(csv_path: Path = CSV_PATH) -> List[Booking]:
    return BookingRepository(csv_path).load()


def save_booking(csv_path: Path, booking: Booking) -> Booking:
    return BookingRepository(csv_path).save_new(booking)

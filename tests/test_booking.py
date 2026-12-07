"""Unit and CSV tests for Sahulat Booking Cost Estimator.

Only temporary synthetic CSV files are used. Real project data is untouched.
"""

from __future__ import annotations

import csv
import tempfile
import unittest
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from src.booking import (
    BOOKING_FIELDS,
    SERVICE_PRICES,
    Booking,
    BookingCostEstimator,
    BookingRepository,
    BookingStorageError,
    ValidationError,
    cancellation_points_deduction,
    calculate_total,
    customer_identifier,
    reward_points_balance,
    reward_points_for_amount,
    validate_customer_name,
    validate_quantity,
    validate_service,
)


SERVICE = "Home Cleaning"
UNIT_PRICE = SERVICE_PRICES[SERVICE]


def make_booking(booking_id: str = "BK-TEST001", quantity: int = 1) -> Booking:
    """Return a valid synthetic expanded Booking for repository tests."""
    unit_price = SERVICE_PRICES[SERVICE]
    estimated_total = (unit_price * quantity).quantize(Decimal("0.01"))
    return Booking(
        booking_id=booking_id,
        customer_name="Ayesha Khan",
        service=SERVICE,
        quantity=quantity,
        unit_price=unit_price,
        estimated_total=estimated_total,
        created_at="2026-12-08T12:00:00+00:00",
        mobile_number="03001234567",
        appointment_date=(date.today() + timedelta(days=1)).isoformat(),
        appointment_time="10:00",
        area="Clifton",
        address="12 Synthetic Street, Karachi",
        instructions="Synthetic test instructions",
        reward_points_earned=reward_points_for_amount(estimated_total),
    )


class CostEstimatorTests(unittest.TestCase):
    """Calculation, service, input-validation, and booking-creation checks."""

    def test_all_five_required_services_with_sample_prices(self) -> None:
        required_services = {
            "Home Cleaning",
            "Plumbing",
            "Electrician",
            "AC Repair",
            "Home Tuition",
        }
        self.assertEqual(len(SERVICE_PRICES), 5)
        self.assertEqual(set(SERVICE_PRICES), required_services)
        self.assertEqual(len(SERVICE_PRICES), len(set(SERVICE_PRICES)))
        for service_name in required_services:
            unit_price = SERVICE_PRICES[service_name]
            self.assertGreater(unit_price, Decimal("0"))
            self.assertTrue(unit_price.is_finite())
            self.assertEqual(calculate_total(service_name, 1), unit_price)
        self.assertIn(SERVICE, SERVICE_PRICES)
        self.assertEqual(SERVICE_PRICES[SERVICE], UNIT_PRICE)

    def test_correct_total(self) -> None:
        self.assertEqual(calculate_total(SERVICE, 1), UNIT_PRICE)
        self.assertEqual(calculate_total(SERVICE, 2), UNIT_PRICE * 2)
        self.assertEqual(calculate_total(SERVICE, 5), UNIT_PRICE * 5)

    def test_minimum_quantity_boundary(self) -> None:
        self.assertEqual(validate_quantity(1), 1)
        self.assertEqual(validate_quantity("1"), 1)
        self.assertEqual(calculate_total(SERVICE, 1), UNIT_PRICE)

    def test_invalid_service_rejected(self) -> None:
        for service in (None, "", "   ", "Unknown", "Sample Service", "Home Cleaning ", 123):
            # Surrounding whitespace is accepted only when the trimmed name is valid.
            if service == "Home Cleaning ":
                self.assertEqual(validate_service(service), SERVICE)
                continue
            with self.subTest(service=service), self.assertRaises(ValidationError):
                validate_service(service)

    def test_invalid_quantity_rejected(self) -> None:
        invalid_values = (
            None,
            "",
            "   ",
            0,
            -1,
            -2,
            1.5,
            "1.5",
            "abc",
            "NaN",
            "Infinity",
            float("nan"),
            float("inf"),
            True,
            False,
            [],
        )
        for quantity in invalid_values:
            with self.subTest(quantity=quantity), self.assertRaises(ValidationError):
                validate_quantity(quantity)

    def test_extremely_large_quantity_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            calculate_total(SERVICE, 10**1000)

    def test_invalid_customer_name_rejected(self) -> None:
        for name in (None, "", "   ", 123, [], {}):
            with self.subTest(name=name), self.assertRaises(ValidationError):
                validate_customer_name(name)
        self.assertEqual(validate_customer_name("  Ayesha Khan  "), "Ayesha Khan")

    def test_no_invented_price_or_extra_fields(self) -> None:
        self.assertEqual(set(make_booking().to_csv_row().keys()), set(BOOKING_FIELDS))
        self.assertNotIn("cancellation_fee", BOOKING_FIELDS)
        self.assertIn("area", BOOKING_FIELDS)
        self.assertIn("address", BOOKING_FIELDS)
        self.assertIn("mobile_number", BOOKING_FIELDS)
        self.assertIn("reward_points_deducted", BOOKING_FIELDS)


class RequiredDocumentedCases(unittest.TestCase):
    """The three original required test cases, documented in README too."""

    def test_normal_valid_booking_created_and_saved(self) -> None:
        """NORMAL CASE

        Input: synthetic customer + valid service + quantity=2.
        Expected: total=unit price × 2 sample; one row saved; reload matches.
        """
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "data" / "bookings.csv"
            repository = BookingRepository(csv_path)
            estimator = BookingCostEstimator(repository)

            booking = estimator.create_booking(
                customer_name="Ayesha Khan",   # synthetic
                mobile_number="03001234567",
                service=SERVICE,
                quantity=2,
                appointment_date=date.today() + timedelta(days=1),
                appointment_time=time(10, 0),
                area="Clifton",
                address="12 Synthetic Street, Karachi",
                instructions="Synthetic test",
            )

            self.assertEqual(booking.customer_name, "Ayesha Khan")
            self.assertEqual(booking.service, SERVICE)
            self.assertEqual(booking.quantity, 2)
            self.assertEqual(booking.unit_price, UNIT_PRICE)
            self.assertEqual(booking.estimated_total, UNIT_PRICE * 2)
            self.assertTrue(booking.booking_id.startswith("BK-"))
            self.assertTrue(booking.created_at)
            self.assertTrue(csv_path.exists())

            with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
                reader = csv.DictReader(csv_file)
                self.assertEqual(reader.fieldnames, BOOKING_FIELDS)
                rows = list(reader)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["booking_id"], booking.booking_id)
            self.assertEqual(rows[0]["estimated_total"], format(UNIT_PRICE * 2, ".2f"))

            loaded = repository.load()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0], booking)

    def test_invalid_missing_or_blank_customer_name_rejected(self) -> None:
        """INVALID CASE

        Input: whitespace-only customer name + otherwise valid fields.
        Expected: ValidationError; no row; no crash; existing data unchanged.
        """
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            estimator = BookingCostEstimator(repository)

            with self.assertRaises(ValidationError):
                estimator.create_booking(
                    customer_name="   ",
                    mobile_number="03001234567",
                    service=SERVICE,
                    quantity=1,
                    appointment_date=date.today() + timedelta(days=1),
                    appointment_time=time(10, 0),
                    area="Clifton",
                    address="12 Synthetic Street, Karachi",
                )

            self.assertFalse(csv_path.exists())
            self.assertEqual(repository.load(), [])

    def test_edge_minimum_quantity_with_missing_empty_or_header_only_csv(self) -> None:
        """EDGE CASE

        Input: quantity=1; CSV missing OR zero-byte OR header-only.
        Expected: total=unit price sample; safe create/append; no data loss.
        """
        for csv_state in ("missing", "empty", "header_only"):
            with self.subTest(csv_state=csv_state), tempfile.TemporaryDirectory() as tmp:
                csv_path = Path(tmp) / "bookings.csv"
                if csv_state == "empty":
                    csv_path.write_text("", encoding="utf-8")
                elif csv_state == "header_only":
                    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
                        writer = csv.DictWriter(csv_file, fieldnames=BOOKING_FIELDS)
                        writer.writeheader()

                repository = BookingRepository(csv_path)
                estimator = BookingCostEstimator(repository)
                self.assertEqual(repository.load(), [])

                booking = estimator.create_booking(
                    customer_name="Ali",   # synthetic
                    mobile_number="03001234567",
                    service=SERVICE,
                    quantity=1,
                    appointment_date=date.today() + timedelta(days=1),
                    appointment_time=time(10, 0),
                    area="Clifton",
                    address="12 Synthetic Street, Karachi",
                )
                self.assertEqual(booking.estimated_total, UNIT_PRICE)

                loaded = repository.load()
                self.assertEqual(len(loaded), 1)
                self.assertEqual(loaded[0], booking)


class CSVPersistenceTests(unittest.TestCase):
    """Safe CSV reading, appending, preservation, malformed data, and errors."""

    def test_create_booking_uses_single_csv_read_for_preserve_and_duplicate_check(self) -> None:
        class CountingRepository(BookingRepository):
            def __init__(self, csv_path: Path) -> None:
                super().__init__(csv_path)
                self.read_calls = 0

            def _read_document(self):
                self.read_calls += 1
                return super()._read_document()

        with tempfile.TemporaryDirectory() as tmp:
            repository = CountingRepository(Path(tmp) / "bookings.csv")
            estimator = BookingCostEstimator(repository)
            estimator.create_booking(
                customer_name="Ayesha Khan",  # synthetic
                mobile_number="03001234567",
                service=SERVICE,
                quantity=1,
                appointment_date=date.today() + timedelta(days=1),
                appointment_time=time(10, 0),
                area="Clifton",
                address="12 Synthetic Street, Karachi",
            )
            self.assertEqual(repository.read_calls, 1)

    def test_missing_empty_and_header_only_return_empty_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = BookingRepository(root / "missing.csv")
            self.assertEqual(missing.load(), [])
            self.assertFalse((root / "missing.csv").exists())

            empty_path = root / "empty.csv"
            empty_path.write_text("", encoding="utf-8")
            self.assertEqual(BookingRepository(empty_path).load(), [])

            header_path = root / "header.csv"
            with header_path.open("w", newline="", encoding="utf-8") as csv_file:
                csv.DictWriter(csv_file, fieldnames=BOOKING_FIELDS).writeheader()
            self.assertEqual(BookingRepository(header_path).load(), [])

    def test_existing_records_preserved_and_appended(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            repository.save_new(make_booking("BK-ONE", 1))
            with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
                original_rows = list(csv.DictReader(csv_file))
            repository.save_new(make_booking("BK-TWO", 2))

            loaded = repository.load()
            self.assertEqual(len(loaded), 2)
            self.assertEqual([booking.booking_id for booking in loaded], ["BK-ONE", "BK-TWO"])
            self.assertEqual(loaded[0].to_csv_row(), original_rows[0])
            self.assertEqual(loaded[1].estimated_total, UNIT_PRICE * 2)

    def test_duplicate_id_rejected_without_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            repository.save_new(make_booking("BK-DUP"))
            before = csv_path.read_bytes()
            with self.assertRaises(ValidationError):
                repository.save_new(make_booking("BK-DUP"))
            self.assertEqual(csv_path.read_bytes(), before)

    def test_malformed_non_empty_csv_rejected_and_not_truncated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            malformed = b"not,a,valid,header\n1,2,3,4\n"
            csv_path.write_bytes(malformed)
            repository = BookingRepository(csv_path)

            with self.assertRaises(BookingStorageError):
                repository.load()
            self.assertEqual(csv_path.read_bytes(), malformed)

            with self.assertRaises(BookingStorageError):
                repository.save_new(make_booking())
            self.assertEqual(csv_path.read_bytes(), malformed)

    def test_invalid_numeric_and_missing_csv_values_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            row = make_booking().to_csv_row()
            row["estimated_total"] = "not-a-number"
            with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=BOOKING_FIELDS)
                writer.writeheader()
                writer.writerow(row)
            invalid_contents = csv_path.read_bytes()
            with self.assertRaises(BookingStorageError):
                BookingRepository(csv_path).load()
            self.assertEqual(csv_path.read_bytes(), invalid_contents)

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            row = make_booking().to_csv_row()
            row["quantity"] = ""
            with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=BOOKING_FIELDS)
                writer.writeheader()
                writer.writerow(row)
            with self.assertRaises(BookingStorageError):
                BookingRepository(csv_path).load()

    def test_invalid_service_and_total_in_saved_csv_rejected(self) -> None:
        for field_name, bad_value in (("service", "Unknown"), ("estimated_total", "-1"), ("unit_price", "NaN")):
            with self.subTest(field_name=field_name), tempfile.TemporaryDirectory() as tmp:
                csv_path = Path(tmp) / "bookings.csv"
                row = make_booking().to_csv_row()
                row[field_name] = bad_value
                with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
                    writer = csv.DictWriter(csv_file, fieldnames=BOOKING_FIELDS)
                    writer.writeheader()
                    writer.writerow(row)
                with self.assertRaises(BookingStorageError):
                    BookingRepository(csv_path).load()

    def test_unicode_error_safe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            original = b"\xff\xfe\x00bad"
            csv_path.write_bytes(original)
            with self.assertRaises(BookingStorageError):
                BookingRepository(csv_path).load()
            self.assertEqual(csv_path.read_bytes(), original)

    def test_read_os_error_safe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            csv_path.mkdir()  # A directory at CSV path causes an OSError on read.
            repository = BookingRepository(csv_path)
            with self.assertRaises(BookingStorageError):
                repository.load()

    def test_write_failure_leaves_original_and_cleans_temporary_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            repository.save_new(make_booking("BK-ONE"))
            original = csv_path.read_bytes()

            with patch("src.booking.os.replace", side_effect=OSError("simulated write failure")):
                with self.assertRaises(BookingStorageError):
                    repository.save_new(make_booking("BK-TWO"))

            self.assertEqual(csv_path.read_bytes(), original)
            self.assertEqual([booking.booking_id for booking in repository.load()], ["BK-ONE"])
            self.assertEqual(list(csv_path.parent.glob("*.tmp")), [])

    def test_invalid_save_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            invalid = make_booking(quantity=1)
            invalid = Booking(
                booking_id=invalid.booking_id,
                customer_name=invalid.customer_name,
                service=invalid.service,
                quantity=1,
                unit_price=invalid.unit_price,
                estimated_total=Decimal("999.00"),
                created_at=invalid.created_at,
            )
            with self.assertRaises(ValidationError):
                repository.save_new(invalid)
            self.assertFalse(csv_path.exists())


class CancellationAndRewardPointsTests(unittest.TestCase):
    """Mandatory Confirmed→Cancelled retention + exactly-once points rules."""

    def test_reward_points_for_amount_whole_point_floor_and_invalid(self) -> None:
        self.assertEqual(reward_points_for_amount(Decimal("0.00")), 0)
        self.assertEqual(reward_points_for_amount(Decimal("99.99")), 0)
        self.assertEqual(reward_points_for_amount(Decimal("100.00")), 1)
        self.assertEqual(reward_points_for_amount(Decimal("199.99")), 1)
        self.assertEqual(reward_points_for_amount(Decimal("200.00")), 2)
        with self.assertRaises(ValidationError):
            reward_points_for_amount(Decimal("-1.00"))
        with self.assertRaises(ValidationError):
            reward_points_for_amount("not-a-number")

    def test_cancellation_points_deduction_rounding_and_boundaries(self) -> None:
        self.assertEqual(cancellation_points_deduction(0), 0)
        self.assertEqual(cancellation_points_deduction(1), 0)   # half-up 0.1 → 0
        self.assertEqual(cancellation_points_deduction(4), 0)   # half-up 0.4 → 0
        self.assertEqual(cancellation_points_deduction(5), 1)   # half-up 0.5 → 1
        self.assertEqual(cancellation_points_deduction(10), 1)
        self.assertEqual(cancellation_points_deduction(14), 1)  # half-up 1.4 → 1
        self.assertEqual(cancellation_points_deduction(15), 2)  # half-up 1.5 → 2
        self.assertEqual(cancellation_points_deduction(100), 10)
        with self.assertRaises(ValidationError):
            cancellation_points_deduction(-1)
        with self.assertRaises(ValidationError):
            cancellation_points_deduction(1.5)  # type: ignore[arg-type]

    def test_cancel_confirmed_retains_record_and_deducts_ten_percent_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            original = make_booking("BK-CANCEL", quantity=10)
            repository.save_new(original)
            before_bytes = csv_path.read_bytes()

            customer_key = customer_identifier(original.mobile_number, original.customer_name)
            self.assertTrue(customer_key)
            self.assertEqual(reward_points_balance(repository.load()), 50)
            cancelled = repository.cancel_booking(original.booking_id)

            self.assertEqual(cancelled.status, "Cancelled")
            self.assertEqual(cancelled.reward_points_earned, 50)
            self.assertEqual(cancelled.reward_points_deducted, 5)  # half-up(10% × 50)
            self.assertTrue(cancelled.cancelled_at)
            self.assertGreater(len(cancelled.cancelled_at), 0)
            for field_name in (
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
                "created_at",
                "reward_points_earned",
            ):
                self.assertEqual(getattr(cancelled, field_name), getattr(original, field_name), field_name)
            self.assertNotEqual(before_bytes, csv_path.read_bytes())  # matching Confirmed→Cancelled updated

            loaded = repository.load()
            self.assertEqual(len(loaded), 1, "Cancelled booking is retained, not deleted")
            self.assertEqual(loaded[0], cancelled)
            self.assertEqual(reward_points_balance(loaded), 45)
            self.assertEqual(reward_points_balance(loaded, customer_key), 45)

            with self.assertRaises(ValidationError):
                repository.cancel_booking(original.booking_id)
            with self.assertRaises(ValidationError):
                repository.cancel_booking("BK-DOES-NOT-EXIST")
            with self.assertRaises(ValidationError):
                repository.cancel_booking("   ")
            self.assertEqual(len(repository.load()), 1)
            self.assertEqual(repository.load()[0].reward_points_deducted, 5)

    def test_cancellation_points_cannot_make_balance_negative_or_duplicate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repository = BookingRepository(Path(tmp) / "bookings.csv")
            original = make_booking("BK-POINTS", quantity=1)
            repository.save_new(original)
            cancelled = repository.cancel_booking(original.booking_id)
            self.assertEqual(cancelled.reward_points_earned, 5)
            self.assertEqual(cancelled.reward_points_deducted, 1)  # half-up(10% × 5)=half-up(0.5)=1
            self.assertEqual(reward_points_balance(repository.load()), 4)
            with self.assertRaises(ValidationError):
                repository.cancel_booking(original.booking_id)
            self.assertEqual(repository.load()[0].reward_points_deducted, 1)

    def test_legacy_confirmed_record_read_and_cancel_preserves_original_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            legacy_header = [
                "booking_id", "customer_name", "service", "quantity",
                "unit_price", "estimated_total", "created_at",
            ]
            legacy_row = [
                "BK-LEGACY", "Synthetic Legacy", "Home Cleaning", "1",
                "500.00", "500.00", "2026-12-07T20:31:49+00:00",
            ]
            with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(legacy_header)
                writer.writerow(legacy_row)
            original_bytes = csv_path.read_bytes()

            repository = BookingRepository(csv_path)
            loaded = repository.load()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].status, "Confirmed")
            self.assertEqual(loaded[0].reward_points_earned, 5)
            self.assertEqual(csv_path.read_bytes(), original_bytes, "Reading legacy CSV must not rewrite it")

            cancelled = repository.cancel_booking("BK-LEGACY")
            self.assertEqual(cancelled.booking_id, "BK-LEGACY")
            self.assertEqual(cancelled.customer_name, "Synthetic Legacy")
            self.assertEqual(cancelled.service, "Home Cleaning")
            self.assertEqual(cancelled.quantity, 1)
            self.assertEqual(cancelled.unit_price, Decimal("500.00"))
            self.assertEqual(cancelled.estimated_total, Decimal("500.00"))
            self.assertEqual(cancelled.created_at, "2026-12-07T20:31:49+00:00")
            self.assertEqual(cancelled.status, "Cancelled")
            self.assertEqual(cancelled.reward_points_deducted, 1)
            self.assertEqual(len(repository.load()), 1)


class ExpandedValidationTests(unittest.TestCase):
    """Required customer + appointment + address + instruction checks."""

    def valid_kwargs(self, csv_path: Path) -> dict:
        return {
            "customer_name": "Ayesha Khan",
            "mobile_number": "03001234567",
            "service": SERVICE,
            "quantity": 1,
            "appointment_date": date.today() + timedelta(days=1),
            "appointment_time": time(10, 0),
            "area": "Clifton",
            "address": "12 Synthetic Street, Karachi",
            "instructions": "",
        }

    def test_other_area_allows_manual_area(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repository = BookingRepository(Path(tmp) / "bookings.csv")
            estimator = BookingCostEstimator(repository)
            kwargs = self.valid_kwargs(Path(tmp))
            kwargs["area"] = "Other"
            kwargs["other_area"] = "My Karachi Neighbourhood"
            booking = estimator.create_booking(**kwargs)
            self.assertEqual(booking.area, "My Karachi Neighbourhood")

    def test_additional_instructions_optional_missing_values_become_empty(self) -> None:
        for instructions in ("", "   ", None):
            with self.subTest(instructions=instructions), tempfile.TemporaryDirectory() as tmp:
                repository = BookingRepository(Path(tmp) / "bookings.csv")
                estimator = BookingCostEstimator(repository)
                kwargs = self.valid_kwargs(Path(tmp))
                kwargs["instructions"] = instructions
                booking = estimator.create_booking(**kwargs)
                self.assertEqual(booking.instructions, "")

    def test_invalid_expanded_inputs_rejected_and_nothing_saved(self) -> None:
        invalid_overrides = [
            {"customer_name": None},
            {"customer_name": ""},
            {"customer_name": "   "},
            {"mobile_number": None},
            {"mobile_number": ""},
            {"mobile_number": "abc"},
            {"mobile_number": "123"},
            {"service": ""},
            {"service": "Unknown"},
            {"quantity": None},
            {"quantity": ""},
            {"quantity": 0},
            {"quantity": -1},
            {"quantity": 1.5},
            {"quantity": "abc"},
            {"appointment_date": None},
            {"appointment_date": ""},
            {"appointment_date": "not-a-date"},
            {"appointment_date": date.today() - timedelta(days=1)},
            {"appointment_time": None},
            {"appointment_time": ""},
            {"appointment_time": "not-a-time"},
            {"area": None},
            {"area": ""},
            {"area": "Unknown Area"},
            {"area": "Other", "other_area": ""},
            {"address": None},
            {"address": ""},
            {"address": "   "},
            {"instructions": 123},
            {"instructions": "x" * 1001},
        ]
        for overrides in invalid_overrides:
            with self.subTest(overrides=overrides), tempfile.TemporaryDirectory() as tmp:
                csv_path = Path(tmp) / "bookings.csv"
                repository = BookingRepository(csv_path)
                estimator = BookingCostEstimator(repository)
                kwargs = self.valid_kwargs(csv_path)
                kwargs.update(overrides)
                with self.assertRaises(ValidationError):
                    estimator.create_booking(**kwargs)
                self.assertFalse(csv_path.exists())
                self.assertEqual(repository.load(), [])


if __name__ == "__main__":
    unittest.main()

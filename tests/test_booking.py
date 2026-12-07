"""Unit and CSV tests for Sahulat Booking Cost Estimator.

Only temporary synthetic CSV files are used. Real project data is untouched.
"""

from __future__ import annotations

import csv
import tempfile
import unittest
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
    calculate_total,
    validate_customer_name,
    validate_quantity,
    validate_service,
)


SERVICE = "Sample Service"
UNIT_PRICE = Decimal("100.00")


def make_booking(booking_id: str = "BK-TEST001", quantity: int = 1) -> Booking:
    """Return a valid synthetic Booking for repository tests."""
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
    )


class CostEstimatorTests(unittest.TestCase):
    """Calculation, service, input-validation, and booking-creation checks."""

    def test_sample_catalog_is_explicitly_available(self) -> None:
        self.assertIn(SERVICE, SERVICE_PRICES)
        self.assertEqual(SERVICE_PRICES[SERVICE], UNIT_PRICE)

    def test_correct_total(self) -> None:
        self.assertEqual(calculate_total(SERVICE, 1), Decimal("100.00"))
        self.assertEqual(calculate_total(SERVICE, 2), Decimal("200.00"))
        self.assertEqual(calculate_total(SERVICE, 5), Decimal("500.00"))

    def test_minimum_quantity_boundary(self) -> None:
        self.assertEqual(validate_quantity(1), 1)
        self.assertEqual(validate_quantity("1"), 1)
        self.assertEqual(calculate_total(SERVICE, 1), UNIT_PRICE)

    def test_invalid_service_rejected(self) -> None:
        for service in (None, "", "   ", "Unknown", "Sample Service ", 123):
            # Surrounding whitespace is accepted only when the trimmed name is valid.
            if service == "Sample Service ":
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
        self.assertNotIn("area", BOOKING_FIELDS)


class RequiredDocumentedCases(unittest.TestCase):
    """The three original required test cases, documented in README too."""

    def test_normal_valid_booking_created_and_saved(self) -> None:
        """NORMAL CASE

        Input: synthetic customer + valid service + quantity=2.
        Expected: total=PKR 200.00 sample; one row saved; reload matches.
        """
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "data" / "bookings.csv"
            repository = BookingRepository(csv_path)
            estimator = BookingCostEstimator(repository)

            booking = estimator.create_booking(
                customer_name="Ayesha Khan",   # synthetic
                service=SERVICE,
                quantity=2,
            )

            self.assertEqual(booking.customer_name, "Ayesha Khan")
            self.assertEqual(booking.service, SERVICE)
            self.assertEqual(booking.quantity, 2)
            self.assertEqual(booking.unit_price, UNIT_PRICE)
            self.assertEqual(booking.estimated_total, Decimal("200.00"))
            self.assertTrue(booking.booking_id.startswith("BK-"))
            self.assertTrue(booking.created_at)
            self.assertTrue(csv_path.exists())

            with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
                reader = csv.DictReader(csv_file)
                self.assertEqual(reader.fieldnames, BOOKING_FIELDS)
                rows = list(reader)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["booking_id"], booking.booking_id)
            self.assertEqual(rows[0]["estimated_total"], "200.00")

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
                    service=SERVICE,
                    quantity=1,
                )

            self.assertFalse(csv_path.exists())
            self.assertEqual(repository.load(), [])

    def test_edge_minimum_quantity_with_missing_empty_or_header_only_csv(self) -> None:
        """EDGE CASE

        Input: quantity=1; CSV missing OR zero-byte OR header-only.
        Expected: total=PKR 100.00 sample; safe create/append; no data loss.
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

                booking = estimator.create_booking("Ali", SERVICE, 1)
                self.assertEqual(booking.estimated_total, Decimal("100.00"))

                loaded = repository.load()
                self.assertEqual(len(loaded), 1)
                self.assertEqual(loaded[0], booking)


class CSVPersistenceTests(unittest.TestCase):
    """Safe CSV reading, appending, preservation, malformed data, and errors."""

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
            self.assertEqual(loaded[1].estimated_total, Decimal("200.00"))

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


if __name__ == "__main__":
    unittest.main()

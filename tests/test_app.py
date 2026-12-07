"""Streamlit + marketplace workflow regression tests.

No test reads or writes real project data. AppTest checks use temporary CSV only.
"""

from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import PAGES  # noqa: E402
from src.booking import (  # noqa: E402
    BOOKING_FIELDS,
    SERVICE_PRICES,
    BookingCostEstimator,
    BookingRepository,
    ValidationError,
)

APP_PATH = PROJECT_ROOT / "app.py"


def fill_required_booking(app: AppTest, customer_name: str = "Ayesha Khan") -> AppTest:
    """Fill required synthetic customer + appointment fields."""
    app.text_input(key="customer_name").set_value(customer_name).run(timeout=30)
    app.text_input(key="mobile_number").set_value("03001234567").run(timeout=30)
    app.selectbox(key="karachi_area").set_value("Clifton").run(timeout=30)
    app.text_area(key="address").set_value("12 Synthetic Street, Karachi").run(timeout=30)
    app.date_input(key="appointment_date").set_value(date.today() + timedelta(days=1)).run(timeout=30)
    app.time_input(key="appointment_time").set_value(time(10, 0)).run(timeout=30)
    return app


def click_button(app: AppTest, label: str) -> AppTest:
    """Find + click a rendered button by actual label on currently rendered tree."""
    for button in app.button:
        if button.label == label:
            button.click()
            app.run(timeout=30)
            return app
    raise AssertionError(
        f"Button {label!r} not found. Available: {[button.label for button in app.button]}"
    )


def make_app() -> AppTest:
    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run(timeout=30)
    if app.exception:
        raise AssertionError([str(error.value) for error in app.exception])
    return app


class MarketplaceUITests(unittest.TestCase):
    """Premium homepage, navigation, marketplace, and booking rendering."""

    def test_home_rendered_professional_content(self) -> None:
        app = make_app()
        rendered = "\n".join(
            str(item.value) for item in app.markdown
        )
        self.assertIn("Sahulat", rendered)
        self.assertIn("Your Services, Made Simple.", rendered)  # sidebar tagline
        self.assertIn("Your Everyday Services", rendered)
        self.assertIn("Explore service categories", rendered)
        self.assertIn("Why book with Sahulat?", rendered)
        self.assertIn("Sahulat · Student project", rendered)
        self.assertTrue(app.text_input)
        self.assertTrue(app.button)

    def test_all_navigation_sections_render(self) -> None:
        app = make_app()
        for page in PAGES:
            app.session_state.page = page
            app.run(timeout=30)
            self.assertEqual(app.session_state.page, page, page)
            self.assertEqual(app.exception, [], page)

    def test_sidebar_navigation_options_and_actual_navigation(self) -> None:
        app = make_app()
        # Streamlit renders sidebar radio; verify real options + actual page changes.
        navigation = next(radio for radio in app.radio if radio.label == "Navigation")
        self.assertEqual(list(navigation.options), PAGES)
        for page in PAGES:
            app.session_state.page = page
            app.run(timeout=30)
            self.assertEqual(app.session_state.page, page)
            self.assertEqual(app.exception, [], page)

    def test_book_this_service_action_opens_booking(self) -> None:
        app = make_app()
        app = click_button(app, "Book Now")
        self.assertEqual(app.session_state.page, "Book Now")
        self.assertEqual(app.session_state.booking_service, "Home Cleaning")
        self.assertTrue(any(button.label == "Review Booking" for button in app.button))

    def test_service_card_contains_name_description_sample_price_and_action(self) -> None:
        app = make_app()
        rendered = "\n".join(str(item.value) for item in app.markdown)
        self.assertIn("Home Cleaning", rendered)
        self.assertIn("Cleaning for rooms, kitchens, bathrooms", rendered)
        self.assertIn("PKR 500.00", rendered)
        self.assertIn("Illustrative sample unit price", rendered)
        self.assertIn("not an official Sahulat price", rendered)
        self.assertTrue(any(button.label == "Book Now" for button in app.button))

    def test_search_and_category_filter_actual_rendered_cards(self) -> None:
        app = make_app()
        app.session_state.page = "Services"
        app.run(timeout=30)
        search = next(text for text in app.text_input if text.label == "Search services")
        search.set_value("definitely-no-match").run(timeout=30)
        rendered = "\n".join(str(item.value) for item in app.markdown)
        self.assertIn("No matching services", rendered)
        self.assertNotIn("PKR 500.00", rendered)

        search.set_value("Home").run(timeout=30)
        rendered = "\n".join(str(item.value) for item in app.markdown)
        self.assertIn("Home Cleaning", rendered)

    def test_services_displays_all_five_with_separate_book_now_cards(self) -> None:
        required_services = [
            "Home Cleaning",
            "Plumbing",
            "Electrician",
            "AC Repair",
            "Home Tuition",
        ]
        app = make_app()
        app.session_state.page = "Services"
        app.run(timeout=30)
        rendered = "\n".join(str(item.value) for item in app.markdown)
        for service_name in required_services:
            self.assertIn(service_name, rendered)
            self.assertEqual(rendered.count(f"<h3>{service_name}</h3>"), 1)
        self.assertIn("PKR", rendered)
        book_now_buttons = [button for button in app.button if button.label == "Book Now"]
        self.assertEqual(len(book_now_buttons), 5)
        self.assertEqual(len({button.key for button in book_now_buttons}), 5)

    def test_every_service_book_now_opens_correct_booking_form(self) -> None:
        required_services = [
            "Home Cleaning",
            "Plumbing",
            "Electrician",
            "AC Repair",
            "Home Tuition",
        ]
        for service_name in required_services:
            app = make_app()
            app.session_state.page = "Services"
            app.run(timeout=30)
            matching_buttons = [
                button
                for button in app.button
                if button.label == "Book Now" and button.key and button.key.endswith(service_name)
            ]
            self.assertEqual(len(matching_buttons), 1, service_name)
            app = matching_buttons[0].click().run(timeout=30)
            self.assertEqual(app.exception, [], service_name)
            self.assertEqual(app.session_state.page, "Book Now")
            self.assertEqual(app.session_state.booking_service, service_name)
            service_selector = next(
                select for select in app.selectbox if select.label == "Selected Service *"
            )
            self.assertEqual(service_selector.value, service_name)

    def test_booking_inputs_and_price_breakdown_render(self) -> None:
        app = make_app()
        app.session_state.page = "Book Now"
        app.run(timeout=30)
        labels = {text.label for text in app.text_input}
        self.assertIn("Customer Full Name *", labels)
        self.assertTrue(any(number.label == "Quantity *" for number in app.number_input))
        self.assertTrue(any(select.label == "Selected Service *" for select in app.selectbox))
        rendered = "\n".join(str(item.value) for item in app.markdown)
        self.assertIn("Booking summary", rendered)
        self.assertIn("Sample unit price", rendered)
        self.assertIn("Estimated total", rendered)


class FullBookingWorkflowTests(unittest.TestCase):
    """Complete user input → review → confirmed saved booking → reload."""

    def render_form(self, csv_path: Path) -> AppTest:
        escaped_path = repr(str(csv_path))
        script = f"""
import sys
sys.path.insert(0, {str(PROJECT_ROOT)!r})
from src.booking import BookingRepository, SERVICE_PRICES, BookingCostEstimator
from app import render_booking_form
repository = BookingRepository({escaped_path})
estimator = BookingCostEstimator(repository, SERVICE_PRICES)
render_booking_form(estimator)
"""
        app = AppTest.from_string(script, default_timeout=30).run(timeout=30)
        if app.exception:
            raise AssertionError([str(error.value) for error in app.exception])
        return app

    def test_invalid_and_missing_values_block_review_and_saving(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            app = self.render_form(csv_path)

            app = click_button(app, "Review Booking")
            self.assertTrue(app.error)
            self.assertIn("name", "\n".join(str(error.value) for error in app.error).lower())
            self.assertFalse(csv_path.exists())
            self.assertEqual(app.session_state.booking_step, "form")

    def test_invalid_quantity_blocks_review_and_saving(self) -> None:
        from unittest.mock import patch

        from app import _handle_review
        from src.booking import BookingCostEstimator, BookingRepository, SERVICE_PRICES

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            estimator = BookingCostEstimator(BookingRepository(csv_path), SERVICE_PRICES)
            with patch("app.st.error") as error_message:
                _handle_review(
                    estimator,
                    customer_name="Ayesha Khan",  # synthetic
                    mobile_number="03001234567",
                    service="Home Cleaning",
                    quantity=0,
                    appointment_date=date.today() + timedelta(days=1),
                    appointment_time=time(10, 0),
                    area="Clifton",
                    address="12 Synthetic Street, Karachi",
                )
            error_message.assert_called_once()
            self.assertIn("quantity", str(error_message.call_args).lower())
            self.assertFalse(csv_path.exists())

    def test_review_before_saving(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            app = self.render_form(csv_path)

            app = fill_required_booking(app)
            quantity = next(number for number in app.number_input if number.label == "Quantity *")
            quantity.set_value(2).run(timeout=30)

            app = click_button(app, "Review Booking")
            self.assertEqual(app.session_state.booking_step, "review")
            self.assertFalse(csv_path.exists(), "Review must not save booking")
            rendered_review = "\n".join(str(item.value) for item in app.markdown)
            self.assertIn("Review your booking", rendered_review)
            self.assertIn("Ayesha Khan", rendered_review)
            self.assertIn("Home Cleaning", rendered_review)
            self.assertIn("PKR 1,000.00", rendered_review)
            self.assertIn("Not saved yet", rendered_review)
            self.assertIn("Customer name", rendered_review)
            self.assertIn("Mobile number", rendered_review)
            self.assertIn("Complete address", rendered_review)
            self.assertIn("Karachi area", rendered_review)
            self.assertIn("Booking date", rendered_review)
            self.assertIn("Preferred time", rendered_review)

    def test_confirmation_saved_correctly_and_duplicate_submission(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            escaped_path = repr(str(csv_path))
            app = AppTest.from_string(
                f"""
import sys
sys.path.insert(0, {str(PROJECT_ROOT)!r})
from src.booking import BookingRepository, SERVICE_PRICES, BookingCostEstimator
from app import render_booking_form
repository = BookingRepository({escaped_path})
estimator = BookingCostEstimator(repository, SERVICE_PRICES)
render_booking_form(estimator)
""",
                default_timeout=30,
            )
            appointment_date = (date.today() + timedelta(days=1)).isoformat()
            app.session_state.booking_step = "review"
            app.session_state.confirmed_booking = None
            app.session_state.processed_review_tokens = set()
            app.session_state.review_data = {
                "customer_name": "Ayesha Khan",
                "mobile_number": "03001234567",
                "service": "Home Cleaning",
                "quantity": 2,
                "appointment_date": appointment_date,
                "appointment_time": "10:00",
                "area": "Clifton",
                "address": "12 Synthetic Street, Karachi",
                "instructions": "Synthetic test",
                "unit_price": Decimal("500.00"),
                "estimated_total": Decimal("1000.00"),
                "reward_points_earned": 10,
                "submission_token": "test-review-token",
            }
            app.run(timeout=30)
            app = click_button(app, "Confirm Booking")
            self.assertEqual(app.exception, [])
            self.assertEqual(app.session_state.booking_step, "confirmed")
            self.assertTrue(csv_path.exists())
            rendered_confirmation = "\n".join(str(item.value) for item in app.markdown)
            self.assertIn("Booking Confirmation", rendered_confirmation)
            self.assertIn("Booking ID", rendered_confirmation)
            self.assertIn("PKR 1,000.00", rendered_confirmation)
            self.assertIn("Confirmed", rendered_confirmation)
            self.assertIn("Clifton", rendered_confirmation)
            self.assertIn("12 Synthetic Street, Karachi", rendered_confirmation)
            self.assertIn(appointment_date, rendered_confirmation)
            self.assertIn("10:00", rendered_confirmation)
            self.assertIn("Your booking has been successfully confirmed!", "\n".join(str(item.value) for item in app.success))

            with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
                reader = csv.DictReader(csv_file)
                self.assertEqual(reader.fieldnames, BOOKING_FIELDS)
                rows = list(reader)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["customer_name"], "Ayesha Khan")
            self.assertEqual(rows[0]["mobile_number"], "03001234567")
            self.assertEqual(rows[0]["quantity"], "2")
            self.assertEqual(rows[0]["estimated_total"], "1000.00")
            self.assertEqual(rows[0]["appointment_date"], appointment_date)
            self.assertEqual(rows[0]["appointment_time"], "10:00")
            self.assertEqual(rows[0]["area"], "Clifton")
            self.assertEqual(rows[0]["address"], "12 Synthetic Street, Karachi")
            self.assertEqual(rows[0]["instructions"], "Synthetic test")
            self.assertEqual(rows[0]["status"], "Confirmed")
            self.assertEqual(rows[0]["reward_points_earned"], "10")
            self.assertEqual(rows[0]["reward_points_deducted"], "0")
            booking_reference = rows[0]["booking_id"]
            self.assertTrue(booking_reference.startswith("BK-"))
            self.assertIn(booking_reference, rendered_confirmation)

            app.run(timeout=30)  # rerun cannot duplicate
            with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
                self.assertEqual(len(list(csv.DictReader(csv_file))), 1)

    def test_cancel_booking_requires_confirmation_and_works_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            estimator = BookingCostEstimator(repository, SERVICE_PRICES)
            booking = estimator.create_booking(
                customer_name="Ayesha Khan",   # synthetic
                mobile_number="03001234567",
                service="Home Cleaning",
                quantity=10,
                appointment_date=date.today() + timedelta(days=1),
                appointment_time=time(10, 0),
                area="Clifton",
                address="12 Synthetic Street, Karachi",
            )
            self.assertEqual(booking.reward_points_earned, 50)
            escaped_path = repr(str(csv_path))
            app = AppTest.from_string(
                f"""
import sys
sys.path.insert(0, {str(PROJECT_ROOT)!r})
from src.booking import BookingRepository
from app import render_my_bookings
render_my_bookings(BookingRepository({escaped_path}))
""",
                default_timeout=30,
            ).run(timeout=30)

            cancel_key = f"cancel_btn_{booking.booking_id}"
            confirm_key = f"confirm_cancel_{booking.booking_id}"
            cancel_button = app.button(key=cancel_key)
            self.assertEqual(cancel_button.label, "Cancel Booking")
            rendered = "\n".join(str(item.value) for item in app.markdown)
            warning_text = "\n".join(str(item.value) for item in app.warning)
            self.assertIn("Confirmed", rendered)
            self.assertIn("Cancellation confirmation", warning_text)
            self.assertIn("5 reward point(s)", warning_text)
            self.assertIn("10%", warning_text)
            self.assertIn("rounded half-up", warning_text)
            self.assertIn("no real money", warning_text.lower())
            st_info_text = "\n".join(str(item.value) for item in app.info)
            self.assertIn("cannot go negative", st_info_text.lower())
            self.assertIn("cannot be deducted twice", st_info_text.lower())

            cancel_button.click()
            app.run(timeout=30)
            error_text = "\n".join(str(item.value) for item in app.error)
            self.assertIn("confirmation box", error_text.lower())
            self.assertIn("no points were deducted", error_text.lower())
            self.assertEqual(repository.load()[0].status, "Confirmed")
            self.assertEqual(repository.load()[0].reward_points_deducted, 0)

            app.checkbox(key=confirm_key).set_value(True)
            app.run(timeout=30)
            app.button(key=cancel_key).click()
            app.run(timeout=30)
            self.assertEqual(app.exception, [])
            cancellation_notice = "\n".join(str(item.value) for item in app.success)
            self.assertIn("cancelled", cancellation_notice.lower())
            self.assertIn("Reward points deducted: 5", cancellation_notice)

            loaded = repository.load()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].status, "Cancelled")
            self.assertEqual(loaded[0].reward_points_deducted, 5)
            self.assertTrue(loaded[0].cancelled_at)
            rendered_after = "\n".join(str(item.value) for item in app.markdown)
            self.assertIn("Cancelled", rendered_after)
            self.assertIn("Points deducted:</strong> 5", rendered_after)
            with self.assertRaises(ValidationError):
                repository.cancel_booking(booking.booking_id)
            self.assertEqual(repository.load()[0].reward_points_deducted, 5)

    def test_my_bookings_rendering_and_missing_empty_invalid_csv(self) -> None:
        def render_history(csv_path: Path) -> AppTest:
            escaped_path = repr(str(csv_path))
            return AppTest.from_string(
                f"""
import sys
sys.path.insert(0, {str(PROJECT_ROOT)!r})
from src.booking import BookingRepository
from app import render_my_bookings
render_my_bookings(BookingRepository({escaped_path}))
""",
                default_timeout=30,
            ).run(timeout=30)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing_path = root / "missing.csv"
            app = render_history(missing_path)
            self.assertEqual(app.exception, [])
            self.assertIn("No bookings yet", "\n".join(str(item.value) for item in app.markdown))
            self.assertFalse(missing_path.exists(), "Reading missing CSV must not create it")

            empty_path = root / "empty.csv"
            empty_path.write_text("", encoding="utf-8")
            app = render_history(empty_path)
            self.assertEqual(app.exception, [])
            self.assertIn("No bookings yet", "\n".join(str(item.value) for item in app.markdown))
            self.assertEqual(empty_path.read_bytes(), b"", "Reading empty CSV must not rewrite it")

            invalid_path = root / "invalid.csv"
            invalid_contents = b"not,a,valid,header\n1,2,3,4\n"
            invalid_path.write_bytes(invalid_contents)
            app = render_history(invalid_path)
            self.assertEqual(app.exception, [])
            self.assertTrue(app.error)
            self.assertIn("Could not read saved bookings", str(app.error[0].value))
            self.assertEqual(invalid_path.read_bytes(), invalid_contents, "Invalid CSV must not be rewritten")

    def test_existing_csv_records_are_displayed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "bookings.csv"
            repository = BookingRepository(csv_path)
            estimator = BookingCostEstimator(repository, SERVICE_PRICES)
            booking = estimator.create_booking(
                customer_name="Ayesha Khan",   # synthetic
                mobile_number="03001234567",
                service="Home Cleaning",
                quantity=1,
                appointment_date=date.today() + timedelta(days=1),
                appointment_time=time(10, 0),
                area="Clifton",
                address="12 Synthetic Street, Karachi",
                instructions="Synthetic test",
            )
            saved = repository.load()
            self.assertEqual(len(saved), 1)

            escaped_path = repr(str(csv_path))
            app = AppTest.from_string(
                f"""
import sys
sys.path.insert(0, {str(PROJECT_ROOT)!r})
from src.booking import BookingRepository
from app import render_my_bookings
render_my_bookings(BookingRepository({escaped_path}))
""",
                default_timeout=30,
            ).run(timeout=30)
            self.assertEqual(app.exception, [])
            rendered = "\n".join(str(item.value) for item in app.markdown)
            self.assertIn(saved[0].booking_id, rendered)
            self.assertIn("Ayesha Khan", rendered)
            self.assertIn("Home Cleaning", rendered)
            self.assertIn("PKR 500.00", rendered)


if __name__ == "__main__":
    unittest.main()

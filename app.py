"""Sahulat – Booking Cost Estimator.

Simple beginner-friendly Streamlit application.

Sample service and pricing are synthetic project assumptions, not official
Sahulat prices. Booking output is saved locally in data/bookings.csv.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

import streamlit as st

from src.booking import (
    CSV_PATH,
    CURRENCY,
    SERVICE_PRICES,
    Booking,
    BookingCostEstimator,
    BookingRepository,
    BookingStorageError,
    ValidationError,
)


def format_money(amount: Decimal) -> str:
    """Format a Decimal amount for display."""
    return f"{CURRENCY} {amount:,.2f}"


def render_confirmation(booking: Booking) -> None:
    """Show details of one successfully saved booking."""
    st.success(
        f"Booking confirmed! Booking ID: {booking.booking_id}. "
        "Saved successfully."
    )
    st.table(
        [
            {
                "Booking ID": booking.booking_id,
                "Customer name": booking.customer_name,
                "Service": booking.service,
                "Quantity": booking.quantity,
                "Unit price (sample)": format_money(booking.unit_price),
                "Estimated total (sample)": format_money(booking.estimated_total),
                "Created at": booking.created_at,
            }
        ]
    )


def render_booking_history(repository: BookingRepository) -> None:
    """Load and display saved booking records safely."""
    st.subheader("Previous Bookings")
    try:
        bookings: List[Booking] = repository.load()
    except BookingStorageError as exc:
        st.error(f"Could not read saved bookings safely. No data was changed. {exc}")
        return
    except OSError as exc:
        st.error(f"Could not read booking file. No data was changed. {exc}")
        return
    except Exception:
        st.error("Could not read saved bookings. No data was changed.")
        return

    if not bookings:
        st.info("No bookings yet. Your confirmed bookings will appear here.")
        return

    st.table(
        [
            {
                "Booking ID": booking.booking_id,
                "Customer name": booking.customer_name,
                "Service": booking.service,
                "Quantity": booking.quantity,
                "Unit price (sample)": format_money(booking.unit_price),
                "Estimated total (sample)": format_money(booking.estimated_total),
                "Created at": booking.created_at,
            }
            for booking in bookings
        ]
    )


def render_booking_form(estimator: BookingCostEstimator) -> None:
    """Render input, live estimate, validation, confirmation, and saving."""
    st.subheader("Book a Service")

    customer_name = st.text_input(
        "Customer name *",
        placeholder="Enter your name",
        help="Required. Use a synthetic name for testing.",
    )
    service = st.selectbox("Service *", list(estimator.service_prices.keys()))
    quantity_value = st.number_input(
        "Quantity *",
        min_value=1,
        value=1,
        step=1,
        help="Enter a whole number greater than 0.",
    )

    try:
        validated_quantity = estimator.validate_quantity(quantity_value)
        estimated_total = estimator.calculate_total(service, validated_quantity)
    except ValidationError as exc:
        st.warning(str(exc))
        estimated_total = Decimal("0.00")

    st.metric("Estimated total (sample pricing)", format_money(estimated_total))
    st.caption(
        "Automatic estimate: unit price × quantity. Service and price shown are "
        "synthetic sample project assumptions, not official Sahulat prices."
    )

    confirm_booking = st.button("Confirm Booking", type="primary")

    if not confirm_booking:
        return

    try:
        booking = estimator.create_booking(
            customer_name=customer_name,
            service=service,
            quantity=estimator.validate_quantity(quantity_value),
        )
    except ValidationError as exc:
        st.error(f"Please check your booking details. {exc}")
        return
    except BookingStorageError as exc:
        st.error(f"Could not save your booking safely. Booking was not saved. {exc}")
        return
    except OSError as exc:
        st.error(f"Could not access booking file. Booking was not saved. {exc}")
        return
    except (ValueError, TypeError):
        st.error("Invalid input. Please check your details. Booking was not saved.")
        return
    except Exception:
        st.error("Something went wrong. Booking was not saved. Please try again.")
        return

    render_confirmation(booking)


def main() -> None:
    """Run the Sahulat Streamlit application."""
    st.set_page_config(
        page_title="Sahulat Booking Cost Estimator",
        page_icon="📋",
        layout="centered",
    )

    st.title("Sahulat – Booking Cost Estimator")
    st.write(
        "Choose a service, enter quantity, see an automatic estimated total, "
        "and confirm a synthetic booking saved to CSV."
    )
    st.caption("Basic student project • Validation + CSV • No unrelated features")
    st.divider()

    repository = BookingRepository(CSV_PATH)
    estimator = BookingCostEstimator(repository, SERVICE_PRICES)

    render_booking_form(estimator)
    st.divider()
    render_booking_history(repository)

    st.caption("Saved booking data: data/bookings.csv in the project data folder")


if __name__ == "__main__":
    main()

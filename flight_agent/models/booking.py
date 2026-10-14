"""Booking and payment data models.

This module provides Pydantic data structures for passenger information,
reservation records, payment transactions, and booking state transitions.
"""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class BookingStatus(str, Enum):
    """Lifecycle status of a seat booking."""

    HOLD = "HOLD"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class PassengerDetails(BaseModel):
    """Passenger biographical and contact data.

    Attributes:
        full_name: Passenger legal full name as shown on passport/national ID.
        email: Contact email for ticket delivery.
        phone: Optional contact phone number.
    """

    model_config = ConfigDict(frozen=True)

    full_name: str = Field(..., min_length=2, description="Passenger legal full name")
    email: str = Field(..., description="Notification and receipt email")
    phone: str | None = Field(default=None, description="Contact phone number")


class PaymentDetails(BaseModel):
    """Payment transaction record.

    Attributes:
        transaction_id: Unique payment gateway transaction reference.
        booking_code: Identifier of the booking this transaction settled.
        amount_vnd: Transacted currency amount in VND.
        payment_method: Mode of payment (e.g. 'credit_card', 'bank_transfer').
        paid_at: Timestamp of payment settlement in ISO format.
    """

    model_config = ConfigDict(frozen=True)

    transaction_id: str = Field(..., description="Unique payment transaction reference")
    booking_code: str = Field(..., description="Associated booking reservation code")
    amount_vnd: int = Field(..., ge=0, description="Settled amount in VND")
    payment_method: str = Field(default="credit_card", description="Payment method")
    paid_at: str = Field(..., description="Payment completion timestamp")


class BookingRecord(BaseModel):
    """Immutable record of a held or confirmed flight reservation.

    Attributes:
        booking_code: System reservation code (e.g., 'VN122-RES-7A9B').
        flight_number: Target flight number.
        origin: Route origin airport code.
        destination: Route destination airport code.
        departure_time: Departure time in ISO format.
        passenger: Validated passenger details.
        assigned_seat: Assigned aircraft seat code (e.g., '12A').
        amount_vnd: Total payable amount in VND.
        status: Current lifecycle state of the booking.
        is_paid: Boolean flag indicating monetary settlement.
        created_at: ISO timestamp when hold was created.
        paid_at: Optional ISO timestamp when payment was cleared.
    """

    booking_code: str = Field(..., description="Unique booking reservation reference")
    flight_number: str = Field(..., description="Booked flight number")
    origin: str = Field(..., description="Origin airport code")
    destination: str = Field(..., description="Destination airport code")
    departure_time: str = Field(..., description="Departure ISO timestamp")
    passenger: PassengerDetails = Field(..., description="Passenger info")
    assigned_seat: str = Field(default="12A", description="Seat identifier")
    amount_vnd: int = Field(..., ge=0, description="Total fare amount in VND")
    status: BookingStatus = Field(
        default=BookingStatus.HOLD, description="Booking status"
    )
    is_paid: bool = Field(
        default=False, description="Whether reservation has been paid"
    )
    created_at: str = Field(..., description="Hold creation ISO timestamp")
    paid_at: str | None = Field(default=None, description="Settlement ISO timestamp")

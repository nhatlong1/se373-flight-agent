"""Booking and payment data models.

This module provides Pydantic data structures for passenger information,
reservation records, payment transactions, and booking state transitions.
"""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

ISO_TIMESTAMP_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}"
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class BookingStatus(str, Enum):
    """Lifecycle status of a seat booking."""

    HOLD = "HOLD"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class PaymentMethod(str, Enum):
    """Supported payment settlement instruments."""

    CREDIT_CARD = "credit_card"
    BANK_TRANSFER = "bank_transfer"


class PaymentStatus(str, Enum):
    """Settlement state of a payment transaction."""

    SETTLED = "SETTLED"
    REFUNDED = "REFUNDED"


class PassengerDetails(BaseModel):
    """Passenger biographical and contact data.

    Attributes:
        full_name: Passenger legal full name as shown on passport/national ID.
        email: Contact email for ticket delivery.
        phone: Optional contact phone number.
    """

    model_config = ConfigDict(frozen=True)

    full_name: str = Field(..., min_length=2, description="Passenger legal full name")
    email: str = Field(
        ..., pattern=EMAIL_PATTERN, description="Notification and receipt email"
    )
    phone: str | None = Field(default=None, description="Contact phone number")


class PaymentDetails(BaseModel):
    """Payment transaction record.

    Attributes:
        transaction_id: Unique payment gateway transaction reference.
        booking_code: Identifier of the booking this transaction settled.
        amount_vnd: Transacted currency amount in VND.
        payment_method: Mode of payment (e.g. 'credit_card', 'bank_transfer').
        status: Settlement lifecycle state of the payment transaction.
        paid_at: Timestamp of payment settlement in ISO format.
    """

    model_config = ConfigDict(frozen=True)

    transaction_id: str = Field(..., description="Unique payment transaction reference")
    booking_code: str = Field(..., description="Associated booking reservation code")
    amount_vnd: int = Field(..., ge=0, description="Settled amount in VND")
    payment_method: PaymentMethod = Field(
        default=PaymentMethod.CREDIT_CARD, description="Payment method"
    )
    status: PaymentStatus = Field(
        default=PaymentStatus.SETTLED, description="Payment settlement status"
    )
    paid_at: str = Field(
        ..., pattern=ISO_TIMESTAMP_PATTERN, description="Payment completion timestamp"
    )


class BookingRecord(BaseModel):
    """Immutable record of a held or confirmed flight reservation (PNR-lite).

    Attributes:
        booking_code: System reservation code (e.g., 'VN122-RES-1001').
        flight_number: Referenced flight number.
        passenger: Validated passenger details.
        assigned_seat: Assigned aircraft seat code (e.g., '12A').
        amount_vnd: Locked fare amount in VND.
        status: Current lifecycle state of the booking.
        is_paid: Boolean flag indicating monetary settlement.
        created_at: ISO timestamp when hold was created.
        paid_at: Optional ISO timestamp when payment was cleared.
        expires_at: Optional ISO timestamp when hold expires.
        cancelled_at: Optional ISO timestamp when reservation was cancelled.
        cancellation_reason: Optional reason recorded upon cancellation.
        payment: Optional payment transaction record.
    """

    model_config = ConfigDict(frozen=True)

    booking_code: str = Field(..., description="Unique booking reservation reference")
    flight_number: str = Field(..., description="Booked flight number")
    passenger: PassengerDetails = Field(..., description="Passenger info")
    assigned_seat: str = Field(default="12A", description="Seat identifier")
    amount_vnd: int = Field(..., ge=0, description="Locked fare amount in VND")
    status: BookingStatus = Field(
        default=BookingStatus.HOLD, description="Booking status"
    )
    is_paid: bool = Field(
        default=False, description="Whether reservation has been paid"
    )
    created_at: str = Field(
        ..., pattern=ISO_TIMESTAMP_PATTERN, description="Hold creation ISO timestamp"
    )
    paid_at: str | None = Field(
        default=None,
        pattern=ISO_TIMESTAMP_PATTERN,
        description="Settlement ISO timestamp",
    )
    expires_at: str | None = Field(
        default=None,
        pattern=ISO_TIMESTAMP_PATTERN,
        description="Hold expiration timestamp",
    )
    cancelled_at: str | None = Field(
        default=None,
        pattern=ISO_TIMESTAMP_PATTERN,
        description="Cancellation ISO timestamp",
    )
    cancellation_reason: str | None = Field(
        default=None, description="Reason for booking cancellation"
    )
    payment: PaymentDetails | None = Field(
        default=None, description="Payment transaction record"
    )

    @model_validator(mode="after")
    def _validate_settlement_invariants(self) -> "BookingRecord":
        """Enforces consistency between status, is_paid, paid_at, and payment details."""
        if self.status == BookingStatus.CONFIRMED and not self.is_paid:
            raise ValueError("CONFIRMED booking must have is_paid=True.")
        if self.status in (BookingStatus.HOLD, BookingStatus.EXPIRED) and self.is_paid:
            raise ValueError(
                f"Booking in status '{self.status.value}' cannot have is_paid=True."
            )
        if self.payment is not None:
            if self.payment.booking_code != self.booking_code:
                raise ValueError(
                    f"Payment booking_code '{self.payment.booking_code}' does not match '{self.booking_code}'."
                )
            if self.payment.amount_vnd != self.amount_vnd:
                raise ValueError(
                    f"Payment amount {self.payment.amount_vnd} does not match booking amount {self.amount_vnd}."
                )
            if self.paid_at is not None and self.payment.paid_at != self.paid_at:
                raise ValueError(
                    "Booking paid_at timestamp must match payment.paid_at."
                )
        return self

"""Flight data models and search structures.

This module defines the core Pydantic schemas representing flights, routes,
cabin classes, and search query/response containers used across the harness.
"""

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class CabinClass(str, Enum):
    """Enumeration of standard airline cabin classes."""

    ECONOMY = "Economy"
    PREMIUM_ECONOMY = "Premium Economy"
    BUSINESS = "Business"
    FIRST = "First"


class Flight(BaseModel):
    """Schema representing an individual flight listing.

    Attributes:
        flight_number: Unique IATA/ICAO airline flight code (e.g., 'VN122').
        airline: Full official name of the operating airline carrier.
        origin: 3-letter IATA code of origin airport (e.g., 'SGN').
        destination: 3-letter IATA code of destination airport (e.g., 'DAD').
        departure_time: ISO-8601 formatted departure timestamp (YYYY-MM-DDTHH:MM:SS).
        arrival_time: ISO-8601 formatted arrival timestamp (YYYY-MM-DDTHH:MM:SS).
        price_vnd: Ticket fare in Vietnamese Dong (VND).
        available_seats: Number of vacant bookable seats in specified cabin.
        cabin_class: Cabin class categorization.
        baggage_allowance_kg: Checked baggage entitlement in kilograms.
    """

    model_config = ConfigDict(frozen=True)

    flight_number: str = Field(..., description="Airline flight number, e.g. 'VN122'")
    airline: str = Field(..., description="Operating airline name")
    origin: str = Field(..., description="Origin airport IATA code, e.g. 'SGN'")
    destination: str = Field(
        ..., description="Destination airport IATA code, e.g. 'DAD'"
    )
    departure_time: str = Field(..., description="Departure ISO timestamp")
    arrival_time: str = Field(..., description="Arrival ISO timestamp")
    price_vnd: int = Field(..., ge=0, description="Ticket fare in VND")
    available_seats: int = Field(..., ge=0, description="Remaining available seats")
    cabin_class: CabinClass = Field(
        default=CabinClass.ECONOMY, description="Cabin class"
    )
    baggage_allowance_kg: int = Field(
        default=23, ge=0, description="Checked baggage in kg"
    )

    @property
    def departure_date(self) -> str:
        """Extracts the date portion (YYYY-MM-DD) from departure_time.

        Returns:
            The ISO date string of departure.
        """
        return self.departure_time[:10]

    @property
    def departure_clock(self) -> str:
        """Extracts the clock time portion (HH:MM) from departure_time.

        Returns:
            The 24-hour departure time string.
        """
        return self.departure_time[11:16]


class FlightSearchQuery(BaseModel):
    """Structured query schema for flight searches.

    Attributes:
        origin: 3-letter origin airport code.
        destination: 3-letter destination airport code.
        date: Flight date formatted as YYYY-MM-DD.
        max_price_vnd: Optional upper ceiling for price filter.
    """

    origin: str = Field(
        ..., min_length=3, max_length=3, description="Origin 3-letter IATA"
    )
    destination: str = Field(
        ..., min_length=3, max_length=3, description="Destination 3-letter IATA"
    )
    date: str = Field(
        ..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="Flight date YYYY-MM-DD"
    )
    max_price_vnd: int | None = Field(
        default=None, ge=0, description="Maximum fare budget"
    )


class FlightSearchResult(BaseModel):
    """Container for flight search tool responses.

    Attributes:
        status: Operation status code ('ok', 'empty', or 'error').
        total_found: Number of matching flight records returned.
        flights: List of validated Flight objects matching criteria.
        message: Informative human-readable status message.
    """

    status: str = Field(..., description="Execution status")
    total_found: int = Field(default=0, ge=0, description="Count of flights found")
    flights: list[Flight] = Field(
        default_factory=list, description="Found flights list"
    )
    message: str = Field(default="", description="Descriptive status note")

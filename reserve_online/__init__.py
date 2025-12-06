"""
Reserve-Online Room Availability Search Library

A Python library to search room availability on reserve-online.net properties,
returning structured dataclasses with pricing and capacity information.
"""

from reserve_online.models import (
    Price,
    Room,
    SearchResult,
    SearchError,
    DateAvailability,
    CalendarResult,
    PropertyInfo,
    Location,
    ChildrenAgeRange,
)
from reserve_online.client import search, search_calendar, get_property_info

__version__ = "1.0.0"

__all__ = [
    "search",
    "search_calendar",
    "get_property_info",
    "Price",
    "Room",
    "SearchResult",
    "SearchError",
    "DateAvailability",
    "CalendarResult",
    "PropertyInfo",
    "Location",
    "ChildrenAgeRange",
    "__version__",
]

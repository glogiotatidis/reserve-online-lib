"""Data models for reserve-online search library."""

from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class Price:
    """Represents a monetary amount with currency.
    
    Attributes:
        amount: Numeric price value (using Decimal for financial accuracy)
        currency: ISO 4217 currency code (e.g., EUR, USD, GBP)
    """
    amount: Decimal
    currency: str
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "amount": float(self.amount),
            "currency": self.currency,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Price":
        """Create Price from dictionary."""
        return cls(
            amount=Decimal(str(data["amount"])),
            currency=data["currency"],
        )


@dataclass(frozen=True)
class Room:
    """Represents an available room option.
    
    Attributes:
        name: Room type name (e.g., "Deluxe Double Room")
        description: Room description text
        max_adults: Maximum adult capacity
        max_children: Maximum children capacity
        price: Total price for the stay
        features: Room features/amenities list
        booking_url: Direct link to book this room
    """
    name: str
    description: str
    max_adults: int
    max_children: int
    price: Price
    features: tuple[str, ...] = field(default_factory=tuple)
    booking_url: str | None = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "name": self.name,
            "description": self.description,
            "max_adults": self.max_adults,
            "max_children": self.max_children,
            "price": self.price.to_dict(),
            "features": list(self.features),
        }
        if self.booking_url:
            result["booking_url"] = self.booking_url
        return result
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Room":
        """Create Room from dictionary."""
        return cls(
            name=data["name"],
            description=data.get("description", ""),
            max_adults=data["max_adults"],
            max_children=data["max_children"],
            price=Price.from_dict(data["price"]),
            features=tuple(data.get("features", [])),
            booking_url=data.get("booking_url"),
        )


@dataclass
class SearchResult:
    """Represents a successful search response.
    
    Attributes:
        success: Always True for SearchResult
        rooms: Available rooms (empty list = no availability)
        property: Property that was searched
        search_params: Echo of search parameters used
        searched_at: UTC timestamp of when search was performed
    """
    success: bool
    rooms: list[Room]
    property: str
    search_params: dict[str, Any]
    searched_at: datetime
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "rooms": [room.to_dict() for room in self.rooms],
            "property": self.property,
            "search_params": self.search_params,
            "searched_at": self.searched_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SearchResult":
        """Create SearchResult from dictionary."""
        return cls(
            success=data["success"],
            rooms=[Room.from_dict(r) for r in data["rooms"]],
            property=data["property"],
            search_params=data["search_params"],
            searched_at=datetime.fromisoformat(data["searched_at"]),
        )


@dataclass(frozen=True)
class DateAvailability:
    """Represents availability for a single date.
    
    Attributes:
        date: The check-in date
        available: Whether rooms are available for this date
        price: Minimum price for this date (if available)
        currency: Price currency code
        restriction: Any restriction (e.g., 'min_stay_3', 'closed')
    """
    date: date
    available: bool
    price: Decimal | None = None
    currency: str = "EUR"
    restriction: str | None = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "date": self.date.isoformat(),
            "available": self.available,
        }
        if self.price is not None:
            result["price"] = float(self.price)
            result["currency"] = self.currency
        if self.restriction:
            result["restriction"] = self.restriction
        return result
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DateAvailability":
        """Create DateAvailability from dictionary."""
        return cls(
            date=date.fromisoformat(data["date"]) if isinstance(data["date"], str) else data["date"],
            available=data["available"],
            price=Decimal(str(data["price"])) if data.get("price") is not None else None,
            currency=data.get("currency", "EUR"),
            restriction=data.get("restriction"),
        )


@dataclass
class CalendarResult:
    """Represents a calendar availability response.
    
    Attributes:
        success: Always True for CalendarResult
        dates: List of DateAvailability for each date
        property: Property that was searched
        search_params: Echo of search parameters used
        searched_at: UTC timestamp of when search was performed
    """
    success: bool
    dates: list[DateAvailability]
    property: str
    search_params: dict[str, Any]
    searched_at: datetime
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "dates": [d.to_dict() for d in self.dates],
            "property": self.property,
            "search_params": self.search_params,
            "searched_at": self.searched_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CalendarResult":
        """Create CalendarResult from dictionary."""
        return cls(
            success=data["success"],
            dates=[DateAvailability.from_dict(d) for d in data["dates"]],
            property=data["property"],
            search_params=data["search_params"],
            searched_at=datetime.fromisoformat(data["searched_at"]),
        )
    
    def filter_flexible(self, target_date: date, days: int = 5) -> list[DateAvailability]:
        """Filter dates within ±days of target date.
        
        Args:
            target_date: Center date for flexible search
            days: Number of days before/after (default: 5)
            
        Returns:
            List of DateAvailability within range
        """
        return [
            d for d in self.dates
            if abs((d.date - target_date).days) <= days
        ]
    
    def filter_month(self, year: int, month: int) -> list[DateAvailability]:
        """Filter dates for a specific month.
        
        Args:
            year: Year (e.g., 2026)
            month: Month (1-12)
            
        Returns:
            List of DateAvailability for the month
        """
        return [
            d for d in self.dates
            if d.date.year == year and d.date.month == month
        ]
    
    def get_cheapest(self, only_available: bool = True) -> DateAvailability | None:
        """Get the date with the lowest price.
        
        Args:
            only_available: Only consider available dates (default: True)
            
        Returns:
            DateAvailability with lowest price, or None
        """
        candidates = [
            d for d in self.dates
            if d.price is not None and (not only_available or d.available)
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda d: d.price)


@dataclass(frozen=True)
class Location:
    """Geographic coordinates.
    
    Attributes:
        latitude: GPS latitude
        longitude: GPS longitude
    """
    latitude: float
    longitude: float
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "latitude": self.latitude,
            "longitude": self.longitude,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Location":
        """Create Location from dictionary."""
        return cls(
            latitude=data["latitude"],
            longitude=data["longitude"],
        )


@dataclass(frozen=True)
class ChildrenAgeRange:
    """Age range for children pricing.
    
    Attributes:
        min_age: Minimum age for children rate
        max_age: Maximum age for children rate
    """
    min_age: int
    max_age: int
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "min_age": self.min_age,
            "max_age": self.max_age,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChildrenAgeRange":
        """Create ChildrenAgeRange from dictionary."""
        return cls(
            min_age=data["min_age"],
            max_age=data["max_age"],
        )


@dataclass
class PropertyInfo:
    """Information about a property.
    
    Attributes:
        success: Always True for PropertyInfo
        property: Property subdomain
        property_code: Internal property code
        name: Property name
        description: Short description
        currency: Default currency code
        location: GPS coordinates
        children_age_range: Age range for children pricing
        product_type: Type of accommodation (Room, Suite, etc.)
        logo_url: URL to property logo
        gallery_images: List of gallery image URLs
        total_gallery_images: Total number of gallery images
        about: List of about/description paragraphs
        phone: Contact phone number
        email: Contact email
        website: Property website URL
    """
    success: bool
    property: str
    property_code: str | None = None
    name: str | None = None
    description: str | None = None
    currency: str = "EUR"
    location: Location | None = None
    children_age_range: ChildrenAgeRange | None = None
    product_type: str | None = None
    logo_url: str | None = None
    gallery_images: tuple[str, ...] = ()
    total_gallery_images: int = 0
    about: tuple[str, ...] = ()
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "success": self.success,
            "property": self.property,
        }
        if self.property_code:
            result["property_code"] = self.property_code
        if self.name:
            result["name"] = self.name
        if self.description:
            result["description"] = self.description
        result["currency"] = self.currency
        if self.location:
            result["location"] = self.location.to_dict()
        if self.children_age_range:
            result["children_age_range"] = self.children_age_range.to_dict()
        if self.product_type:
            result["product_type"] = self.product_type
        if self.logo_url:
            result["logo_url"] = self.logo_url
        if self.gallery_images:
            result["gallery_images"] = list(self.gallery_images)
            result["total_gallery_images"] = self.total_gallery_images
        if self.about:
            result["about"] = list(self.about)
        if self.phone:
            result["phone"] = self.phone
        if self.email:
            result["email"] = self.email
        if self.website:
            result["website"] = self.website
        return result
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PropertyInfo":
        """Create PropertyInfo from dictionary."""
        return cls(
            success=data["success"],
            property=data["property"],
            property_code=data.get("property_code"),
            name=data.get("name"),
            description=data.get("description"),
            currency=data.get("currency", "EUR"),
            location=Location.from_dict(data["location"]) if data.get("location") else None,
            children_age_range=ChildrenAgeRange.from_dict(data["children_age_range"]) if data.get("children_age_range") else None,
            product_type=data.get("product_type"),
            logo_url=data.get("logo_url"),
            gallery_images=tuple(data.get("gallery_images", [])),
            total_gallery_images=data.get("total_gallery_images", 0),
            about=tuple(data.get("about", [])),
            phone=data.get("phone"),
            email=data.get("email"),
            website=data.get("website"),
        )


@dataclass
class SearchError:
    """Represents an error condition.
    
    Attributes:
        error_type: One of: validation, network, not_found, rate_limit, parsing
        message: Human-readable error message
        details: Additional context (optional)
    """
    error_type: str
    message: str
    details: dict[str, Any] | None = None
    
    # Valid error types
    VALIDATION = "validation"
    NETWORK = "network"
    NOT_FOUND = "not_found"
    RATE_LIMIT = "rate_limit"
    PARSING = "parsing"
    
    # For compatibility with SearchResult interface
    success: bool = field(default=False, init=False)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "success": self.success,
            "error_type": self.error_type,
            "message": self.message,
        }
        if self.details:
            result["details"] = self.details
        return result
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SearchError":
        """Create SearchError from dictionary."""
        return cls(
            error_type=data["error_type"],
            message=data["message"],
            details=data.get("details"),
        )

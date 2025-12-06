"""Unit tests for data models."""

import pytest
from datetime import datetime, timezone
from decimal import Decimal

from reserve_online.models import Price, Room, SearchResult, SearchError


class TestPrice:
    """Tests for Price dataclass."""
    
    def test_create_price(self):
        """Test creating a Price object."""
        price = Price(amount=Decimal("150.00"), currency="EUR")
        assert price.amount == Decimal("150.00")
        assert price.currency == "EUR"
    
    def test_price_is_frozen(self):
        """Test that Price is immutable."""
        price = Price(amount=Decimal("150.00"), currency="EUR")
        with pytest.raises(AttributeError):
            price.amount = Decimal("200.00")
    
    def test_price_to_dict(self):
        """Test Price.to_dict() method."""
        price = Price(amount=Decimal("150.50"), currency="EUR")
        result = price.to_dict()
        assert result == {"amount": 150.50, "currency": "EUR"}
        assert isinstance(result["amount"], float)
    
    def test_price_from_dict(self):
        """Test Price.from_dict() method."""
        data = {"amount": 150.50, "currency": "EUR"}
        price = Price.from_dict(data)
        assert price.amount == Decimal("150.5")
        assert price.currency == "EUR"
    
    def test_price_roundtrip(self):
        """Test Price to_dict/from_dict roundtrip."""
        original = Price(amount=Decimal("99.99"), currency="USD")
        reconstructed = Price.from_dict(original.to_dict())
        assert reconstructed.amount == original.amount
        assert reconstructed.currency == original.currency


class TestRoom:
    """Tests for Room dataclass."""
    
    def test_create_room(self, sample_price):
        """Test creating a Room object."""
        room = Room(
            name="Deluxe Room",
            description="Nice room",
            max_adults=2,
            max_children=1,
            price=sample_price,
            features=("WiFi", "AC"),
        )
        assert room.name == "Deluxe Room"
        assert room.max_adults == 2
        assert room.features == ("WiFi", "AC")
    
    def test_room_is_frozen(self, sample_price):
        """Test that Room is immutable."""
        room = Room(
            name="Deluxe Room",
            description="Nice room",
            max_adults=2,
            max_children=1,
            price=sample_price,
        )
        with pytest.raises(AttributeError):
            room.name = "New Name"
    
    def test_room_default_features(self, sample_price):
        """Test Room default features is empty tuple."""
        room = Room(
            name="Basic Room",
            description="",
            max_adults=1,
            max_children=0,
            price=sample_price,
        )
        assert room.features == ()
    
    def test_room_to_dict(self, sample_room):
        """Test Room.to_dict() method."""
        result = sample_room.to_dict()
        assert result["name"] == "Deluxe Double Room"
        assert result["max_adults"] == 2
        assert result["price"]["amount"] == 150.00
        assert result["features"] == ["Free WiFi", "Breakfast included", "Balcony"]
    
    def test_room_with_booking_url(self, sample_price):
        """Test Room with booking_url."""
        room = Room(
            name="Test Room",
            description="Test",
            max_adults=2,
            max_children=0,
            price=sample_price,
            booking_url="https://test.reserve-online.net/?checkin=2026-01-01&rate=123",
        )
        result = room.to_dict()
        assert result["booking_url"] == "https://test.reserve-online.net/?checkin=2026-01-01&rate=123"
    
    def test_room_without_booking_url(self, sample_price):
        """Test Room without booking_url (not in dict)."""
        room = Room(
            name="Test Room",
            description="Test",
            max_adults=2,
            max_children=0,
            price=sample_price,
        )
        result = room.to_dict()
        assert "booking_url" not in result
    
    def test_room_from_dict(self):
        """Test Room.from_dict() method."""
        data = {
            "name": "Suite",
            "description": "Luxury suite",
            "max_adults": 4,
            "max_children": 2,
            "price": {"amount": 300.00, "currency": "EUR"},
            "features": ["Jacuzzi", "Sea view"],
        }
        room = Room.from_dict(data)
        assert room.name == "Suite"
        assert room.max_adults == 4
        assert room.price.amount == Decimal("300")


class TestSearchResult:
    """Tests for SearchResult dataclass."""
    
    def test_create_search_result(self, sample_room):
        """Test creating a SearchResult object."""
        result = SearchResult(
            success=True,
            rooms=[sample_room],
            property="grand-forest",
            search_params={"nights": 3},
            searched_at=datetime(2025, 12, 5, 10, 30, 0),
        )
        assert result.success is True
        assert len(result.rooms) == 1
        assert result.property == "grand-forest"
    
    def test_search_result_empty_rooms(self):
        """Test SearchResult with empty rooms list (no availability)."""
        result = SearchResult(
            success=True,
            rooms=[],
            property="grand-forest",
            search_params={},
            searched_at=datetime.now(timezone.utc),
        )
        assert result.success is True
        assert result.rooms == []
    
    def test_search_result_to_dict(self, sample_search_result):
        """Test SearchResult.to_dict() method."""
        result = sample_search_result.to_dict()
        assert result["success"] is True
        assert isinstance(result["rooms"], list)
        assert result["property"] == "grand-forest"
        assert "searched_at" in result
    
    def test_search_result_from_dict(self):
        """Test SearchResult.from_dict() method."""
        data = {
            "success": True,
            "rooms": [],
            "property": "test-hotel",
            "search_params": {"nights": 2},
            "searched_at": "2025-12-05T10:30:00",
        }
        result = SearchResult.from_dict(data)
        assert result.success is True
        assert result.property == "test-hotel"


class TestSearchError:
    """Tests for SearchError dataclass."""
    
    def test_create_search_error(self):
        """Test creating a SearchError object."""
        error = SearchError(
            error_type=SearchError.VALIDATION,
            message="Invalid date",
            details={"field": "checkin"},
        )
        assert error.error_type == "validation"
        assert error.message == "Invalid date"
        assert error.details == {"field": "checkin"}
    
    def test_search_error_success_is_false(self):
        """Test SearchError.success is always False."""
        error = SearchError(
            error_type=SearchError.NETWORK,
            message="Connection failed",
        )
        assert error.success is False
    
    def test_search_error_types(self):
        """Test SearchError type constants."""
        assert SearchError.VALIDATION == "validation"
        assert SearchError.NETWORK == "network"
        assert SearchError.NOT_FOUND == "not_found"
        assert SearchError.RATE_LIMIT == "rate_limit"
        assert SearchError.PARSING == "parsing"
    
    def test_search_error_to_dict(self, sample_search_error):
        """Test SearchError.to_dict() method."""
        result = sample_search_error.to_dict()
        assert result["success"] is False
        assert result["error_type"] == "validation"
        assert result["message"] == "Check-in date cannot be in the past"
        assert result["details"] == {"field": "checkin"}
    
    def test_search_error_to_dict_no_details(self):
        """Test SearchError.to_dict() without details."""
        error = SearchError(
            error_type=SearchError.NETWORK,
            message="Connection timeout",
        )
        result = error.to_dict()
        assert "details" not in result
    
    def test_search_error_from_dict(self):
        """Test SearchError.from_dict() method."""
        data = {
            "error_type": "network",
            "message": "Timeout",
            "details": {"timeout": 30},
        }
        error = SearchError.from_dict(data)
        assert error.error_type == "network"
        assert error.message == "Timeout"
        assert error.details == {"timeout": 30}

"""Unit tests for input validators."""

import pytest
from datetime import date, timedelta

from reserve_online.validators import (
    validate_property,
    validate_checkin,
    validate_nights,
    validate_rooms,
    validate_adults,
    validate_children,
    validate_language,
    validate_search_params,
)
from reserve_online.exceptions import ValidationError


class TestValidateProperty:
    """Tests for property validation."""
    
    def test_valid_property(self):
        """Test valid property names."""
        assert validate_property("grand-forest") == "grand-forest"
        assert validate_property("portariahotel") == "portariahotel"
        assert validate_property("hotel-123") == "hotel-123"
    
    def test_property_lowercase(self):
        """Test property name is lowercased."""
        assert validate_property("Grand-Forest") == "grand-forest"
        assert validate_property("HOTEL") == "hotel"
    
    def test_property_stripped(self):
        """Test property name is stripped."""
        assert validate_property("  grand-forest  ") == "grand-forest"
    
    def test_empty_property(self):
        """Test empty property name raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_property("")
        assert exc_info.value.field == "property"
        assert "empty" in str(exc_info.value).lower()
    
    def test_invalid_property_characters(self):
        """Test invalid characters in property name."""
        with pytest.raises(ValidationError) as exc_info:
            validate_property("grand_forest")  # underscore not allowed
        assert exc_info.value.field == "property"
        
        with pytest.raises(ValidationError):
            validate_property("grand.forest")  # dot not allowed
        
        with pytest.raises(ValidationError):
            validate_property("grand forest")  # space not allowed


class TestValidateCheckin:
    """Tests for check-in date validation."""
    
    def test_valid_future_date(self):
        """Test valid future check-in date."""
        future = date.today() + timedelta(days=30)
        assert validate_checkin(future) == future
    
    def test_valid_today(self):
        """Test today is valid check-in date."""
        today = date.today()
        assert validate_checkin(today) == today
    
    def test_past_date(self):
        """Test past date raises error."""
        past = date.today() - timedelta(days=1)
        with pytest.raises(ValidationError) as exc_info:
            validate_checkin(past)
        assert exc_info.value.field == "checkin"
        assert "past" in str(exc_info.value).lower()
    
    def test_invalid_type(self):
        """Test non-date type raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_checkin("2025-12-01")
        assert exc_info.value.field == "checkin"


class TestValidateNights:
    """Tests for nights validation."""
    
    def test_valid_nights(self):
        """Test valid number of nights."""
        assert validate_nights(1) == 1
        assert validate_nights(7) == 7
        assert validate_nights(30) == 30
    
    def test_zero_nights(self):
        """Test zero nights raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_nights(0)
        assert exc_info.value.field == "nights"
    
    def test_negative_nights(self):
        """Test negative nights raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_nights(-1)
        assert exc_info.value.field == "nights"
    
    def test_invalid_type(self):
        """Test non-integer type raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_nights(2.5)
        assert exc_info.value.field == "nights"


class TestValidateRooms:
    """Tests for rooms validation."""
    
    def test_valid_rooms(self):
        """Test valid number of rooms."""
        assert validate_rooms(1) == 1
        assert validate_rooms(5) == 5
    
    def test_zero_rooms(self):
        """Test zero rooms raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_rooms(0)
        assert exc_info.value.field == "rooms"
    
    def test_negative_rooms(self):
        """Test negative rooms raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_rooms(-1)
        assert exc_info.value.field == "rooms"


class TestValidateAdults:
    """Tests for adults validation."""
    
    def test_valid_adults(self):
        """Test valid number of adults."""
        assert validate_adults(1) == 1
        assert validate_adults(4) == 4
    
    def test_zero_adults(self):
        """Test zero adults raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_adults(0)
        assert exc_info.value.field == "adults"
        assert "at least one adult" in str(exc_info.value).lower()
    
    def test_negative_adults(self):
        """Test negative adults raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_adults(-1)
        assert exc_info.value.field == "adults"


class TestValidateChildren:
    """Tests for children validation."""
    
    def test_valid_children(self):
        """Test valid number of children."""
        assert validate_children(0) == 0
        assert validate_children(3) == 3
    
    def test_negative_children(self):
        """Test negative children raises error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_children(-1)
        assert exc_info.value.field == "children"


class TestValidateLanguage:
    """Tests for language validation."""
    
    def test_valid_languages(self):
        """Test valid language codes."""
        assert validate_language("en") == "en"
        assert validate_language("el") == "el"
        assert validate_language("de") == "de"
        assert validate_language("fr") == "fr"
    
    def test_language_lowercase(self):
        """Test language code is lowercased."""
        assert validate_language("EN") == "en"
        assert validate_language("El") == "el"
    
    def test_invalid_language_length(self):
        """Test invalid language code length."""
        with pytest.raises(ValidationError) as exc_info:
            validate_language("eng")
        assert exc_info.value.field == "language"
        
        with pytest.raises(ValidationError):
            validate_language("e")
    
    def test_unknown_language(self):
        """Test unknown language code."""
        with pytest.raises(ValidationError) as exc_info:
            validate_language("xx")
        assert exc_info.value.field == "language"


class TestValidateSearchParams:
    """Tests for combined search parameter validation."""
    
    def test_valid_params(self):
        """Test valid search parameters."""
        checkin = date.today() + timedelta(days=30)
        result = validate_search_params(
            property_name="grand-forest",
            checkin=checkin,
            nights=3,
            rooms=1,
            adults=2,
            children=0,
            language="en",
        )
        assert result["property"] == "grand-forest"
        assert result["checkin"] == checkin
        assert result["nights"] == 3
        assert result["adults"] == 2
    
    def test_invalid_property_stops_validation(self):
        """Test validation stops on first error."""
        with pytest.raises(ValidationError) as exc_info:
            validate_search_params(
                property_name="",
                checkin=date.today(),
                nights=3,
                rooms=1,
                adults=2,
                children=0,
                language="en",
            )
        assert exc_info.value.field == "property"

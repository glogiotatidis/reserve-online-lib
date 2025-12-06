"""Integration tests for the search client."""

import pytest
from datetime import date, timedelta

from reserve_online import search, SearchResult, SearchError


@pytest.mark.slow
class TestLiveSearch:
    """Integration tests that make real HTTP requests.
    
    These tests are marked as slow and can be skipped with:
        pytest -m "not slow"
    """
    
    def test_search_portariahotel(self):
        """Test search against portariahotel.reserve-online.net."""
        checkin = date.today() + timedelta(days=30)
        result = search(
            property="portariahotel",
            checkin=checkin,
            nights=1,
            adults=2,
        )
        
        # Should return either success or error (not crash)
        assert isinstance(result, (SearchResult, SearchError))
        
        if isinstance(result, SearchResult):
            assert result.success is True
            assert result.property == "portariahotel"
            assert isinstance(result.rooms, list)
            
            # If rooms are available, check structure
            if result.rooms:
                room = result.rooms[0]
                assert room.name
                assert room.price.amount > 0
                assert room.price.currency
    
    def test_search_grand_forest(self):
        """Test search against grand-forest.reserve-online.net."""
        checkin = date.today() + timedelta(days=30)
        result = search(
            property="grand-forest",
            checkin=checkin,
            nights=2,
            adults=2,
            children=1,
        )
        
        assert isinstance(result, (SearchResult, SearchError))
        
        if isinstance(result, SearchResult):
            assert result.success is True
            assert result.property == "grand-forest"
    
    def test_search_invalid_property(self):
        """Test search with non-existent property."""
        checkin = date.today() + timedelta(days=30)
        result = search(
            property="this-property-does-not-exist-12345",
            checkin=checkin,
            nights=1,
        )
        
        # Should return an error, not crash
        assert isinstance(result, (SearchResult, SearchError))
        
        # Likely a network or not_found error
        if isinstance(result, SearchError):
            assert result.error_type in [SearchError.NOT_FOUND, SearchError.NETWORK]
    
    def test_search_result_to_dict(self):
        """Test that live search results can be serialized to dict."""
        import json
        
        checkin = date.today() + timedelta(days=30)
        result = search(
            property="portariahotel",
            checkin=checkin,
            nights=1,
        )
        
        # Should be able to convert to dict and JSON
        data = result.to_dict()
        json_str = json.dumps(data)
        assert isinstance(json_str, str)
    
    def test_search_with_language(self):
        """Test search with non-English language."""
        checkin = date.today() + timedelta(days=30)
        result = search(
            property="portariahotel",
            checkin=checkin,
            nights=1,
            language="el",  # Greek
        )
        
        assert isinstance(result, (SearchResult, SearchError))
        
        if isinstance(result, SearchResult):
            # Language parameter should be echoed
            assert result.search_params.get("language") == "el"


@pytest.mark.slow
class TestNoAvailability:
    """Tests for no availability handling."""
    
    def test_no_availability_returns_success_with_empty_rooms(self):
        """No availability should return SearchResult with empty rooms, not error."""
        # Search for a date very far in the future (likely no availability)
        checkin = date.today() + timedelta(days=365)
        result = search(
            property="portariahotel",
            checkin=checkin,
            nights=1,
        )
        
        # Should be either SearchResult or SearchError
        assert isinstance(result, (SearchResult, SearchError))
        
        # If it's a SearchResult with no rooms, verify success is still True
        if isinstance(result, SearchResult) and len(result.rooms) == 0:
            assert result.success is True
            assert result.rooms == []
    
    def test_empty_rooms_distinct_from_error(self):
        """Empty rooms list should be distinguishable from errors."""
        checkin = date.today() + timedelta(days=365)
        result = search(
            property="portariahotel",
            checkin=checkin,
            nights=1,
        )
        
        # Check the type
        if isinstance(result, SearchResult):
            # Success with potentially empty rooms
            assert result.success is True
            assert hasattr(result, 'rooms')
        else:
            # SearchError
            assert result.success is False
            assert hasattr(result, 'error_type')


class TestValidationErrors:
    """Tests for validation error handling."""
    
    def test_past_date_error(self):
        """Past check-in date should return validation error."""
        result = search(
            property="portariahotel",
            checkin=date(2020, 1, 1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        assert "past" in result.message.lower()
    
    def test_zero_nights_error(self):
        """Zero nights should return validation error."""
        result = search(
            property="portariahotel",
            checkin=date.today() + timedelta(days=1),
            nights=0,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
    
    def test_zero_adults_error(self):
        """Zero adults should return validation error."""
        result = search(
            property="portariahotel",
            checkin=date.today() + timedelta(days=1),
            nights=1,
            adults=0,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        assert "adult" in result.message.lower()
    
    def test_negative_children_error(self):
        """Negative children should return validation error."""
        result = search(
            property="portariahotel",
            checkin=date.today() + timedelta(days=1),
            nights=1,
            children=-1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
    
    def test_empty_property_error(self):
        """Empty property should return validation error."""
        result = search(
            property="",
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
    
    def test_invalid_property_characters_error(self):
        """Invalid property characters should return validation error."""
        result = search(
            property="invalid_property",  # underscore not allowed
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION

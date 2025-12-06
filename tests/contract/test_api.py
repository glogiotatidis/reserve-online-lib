"""Contract tests for the public API."""

import pytest
from datetime import date, timedelta
from decimal import Decimal

from reserve_online import search, SearchResult, SearchError, Room, Price


class TestSearchContract:
    """Contract tests for the search() function."""
    
    def test_search_returns_search_result_or_error(self):
        """Search must return either SearchResult or SearchError."""
        checkin = date.today() + timedelta(days=30)
        result = search(
            property="grand-forest",
            checkin=checkin,
            nights=1,
        )
        assert isinstance(result, (SearchResult, SearchError))
    
    def test_search_result_has_required_fields(self):
        """SearchResult must have all required fields."""
        checkin = date.today() + timedelta(days=30)
        result = search(
            property="grand-forest",
            checkin=checkin,
            nights=1,
        )
        
        if isinstance(result, SearchResult):
            assert hasattr(result, 'success')
            assert hasattr(result, 'rooms')
            assert hasattr(result, 'property')
            assert hasattr(result, 'search_params')
            assert hasattr(result, 'searched_at')
            assert result.success is True
            assert isinstance(result.rooms, list)
    
    def test_search_error_has_required_fields(self):
        """SearchError must have all required fields."""
        # Use past date to trigger validation error
        result = search(
            property="grand-forest",
            checkin=date(2020, 1, 1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert hasattr(result, 'success')
        assert hasattr(result, 'error_type')
        assert hasattr(result, 'message')
        assert result.success is False
        assert result.error_type in ['validation', 'network', 'not_found', 'rate_limit', 'parsing']
    
    def test_room_has_required_fields(self):
        """Room objects must have all required fields."""
        # This is a contract test for the Room dataclass
        price = Price(amount=Decimal("100"), currency="EUR")
        room = Room(
            name="Test Room",
            description="A test room",
            max_adults=2,
            max_children=1,
            price=price,
        )
        
        assert hasattr(room, 'name')
        assert hasattr(room, 'description')
        assert hasattr(room, 'max_adults')
        assert hasattr(room, 'max_children')
        assert hasattr(room, 'price')
        assert hasattr(room, 'features')
    
    def test_search_result_to_dict_is_json_serializable(self):
        """SearchResult.to_dict() must return JSON-serializable dict."""
        import json
        from datetime import datetime, timezone
        
        price = Price(amount=Decimal("100"), currency="EUR")
        room = Room(
            name="Test Room",
            description="Test",
            max_adults=2,
            max_children=0,
            price=price,
        )
        result = SearchResult(
            success=True,
            rooms=[room],
            property="test",
            search_params={"nights": 1},
            searched_at=datetime.now(timezone.utc),
        )
        
        data = result.to_dict()
        # Should not raise
        json_str = json.dumps(data)
        assert isinstance(json_str, str)
    
    def test_search_error_to_dict_is_json_serializable(self):
        """SearchError.to_dict() must return JSON-serializable dict."""
        import json
        
        error = SearchError(
            error_type=SearchError.VALIDATION,
            message="Test error",
            details={"field": "test"},
        )
        
        data = error.to_dict()
        # Should not raise
        json_str = json.dumps(data)
        assert isinstance(json_str, str)
    
    def test_search_validates_before_network_request(self):
        """Validation errors must be caught before making network requests."""
        # Invalid property
        result = search(
            property="",
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        
        # Past date
        result = search(
            property="grand-forest",
            checkin=date.today() - timedelta(days=1),
            nights=1,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        
        # Zero adults
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
            adults=0,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION

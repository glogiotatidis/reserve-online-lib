"""Unit tests for the search client."""

import pytest
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

from reserve_online.client import search, _fetch_availability, build_url
from reserve_online.models import SearchResult, SearchError
from reserve_online.exceptions import NetworkError, NotFoundError, RateLimitError, ParsingError


class TestBuildUrl:
    """Tests for build_url function."""
    
    def test_basic_url(self):
        """Test basic URL building."""
        checkin = date(2026, 1, 2)
        url = build_url(
            property_name="grand-forest",
            checkin=checkin,
            nights=3,
        )
        assert url == "https://grand-forest.reserve-online.net/?checkin=2026-01-02&nights=3&rooms=1&adults=2"
    
    def test_url_with_children(self):
        """Test URL with children parameter."""
        checkin = date(2026, 1, 2)
        url = build_url(
            property_name="grand-forest",
            checkin=checkin,
            nights=3,
            children=2,
        )
        assert "children=2" in url
    
    def test_url_with_language(self):
        """Test URL with non-English language."""
        checkin = date(2026, 1, 2)
        url = build_url(
            property_name="grand-forest",
            checkin=checkin,
            nights=3,
            language="el",
        )
        assert "lang=el" in url
    
    def test_url_default_language_not_included(self):
        """Test default language 'en' is not included in URL."""
        checkin = date(2026, 1, 2)
        url = build_url(
            property_name="grand-forest",
            checkin=checkin,
            nights=3,
            language="en",
        )
        assert "lang=" not in url


class TestSearchErrorHandling:
    """Tests for search error handling."""
    
    def test_validation_error_invalid_property(self):
        """Test validation error for invalid property."""
        result = search(
            property="invalid_property",  # underscore not allowed
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        assert result.details.get("field") == "property"
    
    def test_validation_error_past_date(self):
        """Test validation error for past check-in date."""
        result = search(
            property="grand-forest",
            checkin=date.today() - timedelta(days=1),
            nights=1,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        assert result.details.get("field") == "checkin"
    
    def test_validation_error_zero_nights(self):
        """Test validation error for zero nights."""
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=0,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        assert result.details.get("field") == "nights"
    
    def test_validation_error_negative_rooms(self):
        """Test validation error for negative rooms."""
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
            rooms=-1,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
    
    def test_validation_error_zero_adults(self):
        """Test validation error for zero adults."""
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
            adults=0,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
        assert "adult" in result.message.lower()
    
    def test_validation_error_negative_children(self):
        """Test validation error for negative children."""
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
            children=-1,
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION
    
    def test_validation_error_invalid_language(self):
        """Test validation error for invalid language."""
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
            language="xxx",
        )
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.VALIDATION


class TestSearchWithMockedNetwork:
    """Tests with mocked network calls."""
    
    @patch('reserve_online.client._fetch_availability')
    def test_network_error_returned_as_search_error(self, mock_fetch):
        """Test network error is returned as SearchError."""
        mock_fetch.side_effect = NetworkError("Connection failed")
        
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.NETWORK
        assert "connection" in result.message.lower()
    
    @patch('reserve_online.client._fetch_availability')
    def test_not_found_error_returned_as_search_error(self, mock_fetch):
        """Test not found error is returned as SearchError."""
        mock_fetch.side_effect = NotFoundError("invalid-hotel")
        
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.NOT_FOUND
    
    @patch('reserve_online.client._fetch_availability')
    def test_rate_limit_error_returned_as_search_error(self, mock_fetch):
        """Test rate limit error is returned as SearchError."""
        mock_fetch.side_effect = RateLimitError()
        
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.RATE_LIMIT
    
    @patch('reserve_online.client._fetch_availability')
    def test_parsing_error_returned_as_search_error(self, mock_fetch):
        """Test parsing error is returned as SearchError."""
        mock_fetch.side_effect = ParsingError("Invalid HTML", html_snippet="<broken>")
        
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        
        assert isinstance(result, SearchError)
        assert result.error_type == SearchError.PARSING
    
    @patch('reserve_online.client._fetch_availability')
    def test_success_returns_search_result(self, mock_fetch):
        """Test successful fetch returns SearchResult."""
        from reserve_online.models import Room, Price
        from decimal import Decimal
        
        mock_fetch.return_value = [
            Room(
                name="Test Room",
                description="Test",
                max_adults=2,
                max_children=0,
                price=Price(amount=Decimal("100"), currency="EUR"),
            )
        ]
        
        result = search(
            property="grand-forest",
            checkin=date.today() + timedelta(days=1),
            nights=1,
        )
        
        assert isinstance(result, SearchResult)
        assert result.success is True
        assert len(result.rooms) == 1

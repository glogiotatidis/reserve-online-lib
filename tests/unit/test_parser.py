"""Unit tests for HTML parser."""

import pytest
from decimal import Decimal

from datetime import date

from reserve_online.parser import (
    parse_availability_html,
    SearchContext,
    _extract_price,
    _extract_capacity,
    _extract_features,
)
from reserve_online.models import Price
from reserve_online.exceptions import ParsingError


class TestParseAvailabilityHtml:
    """Tests for parse_availability_html function."""
    
    def test_empty_html_returns_empty_list(self):
        """Empty HTML should return empty list."""
        assert parse_availability_html("") == []
        assert parse_availability_html("   ") == []
    
    def test_no_table_returns_empty_list(self):
        """HTML without room table returns empty list."""
        html = "<html><body><p>No rooms</p></body></html>"
        assert parse_availability_html(html) == []
    
    def test_parses_room_with_price(self):
        """Should parse room with price correctly."""
        html = """
        <table class="rmtbl">
            <tbody>
                <tr class="room">
                    <td class="name">Deluxe Room</td>
                </tr>
                <tr data-rate="123" data-room="DLX">
                    <td class="spec">
                        <span class="title"><a>Standard Rate</a></span>
                        <p>Includes breakfast</p>
                    </td>
                    <td class="price">€150</td>
                </tr>
            </tbody>
        </table>
        """
        rooms = parse_availability_html(html)
        assert len(rooms) == 1
        assert "Deluxe Room" in rooms[0].name
        assert rooms[0].price.amount == Decimal("150")
        assert rooms[0].price.currency == "EUR"
    
    def test_parses_multiple_rooms(self):
        """Should parse multiple rooms correctly."""
        html = """
        <table class="rmtbl">
            <tbody>
                <tr class="room">
                    <td class="name">Standard Room</td>
                </tr>
                <tr data-rate="1">
                    <td class="spec"><span class="title"><a>Rate 1</a></span></td>
                    <td class="price">€100</td>
                </tr>
            </tbody>
            <tbody>
                <tr class="room">
                    <td class="name">Deluxe Room</td>
                </tr>
                <tr data-rate="2">
                    <td class="spec"><span class="title"><a>Rate 2</a></span></td>
                    <td class="price">€200</td>
                </tr>
            </tbody>
        </table>
        """
        rooms = parse_availability_html(html)
        assert len(rooms) == 2
    
    def test_skips_rows_without_price(self):
        """Should skip rate rows without price."""
        html = """
        <table class="rmtbl">
            <tbody>
                <tr class="room">
                    <td class="name">Room</td>
                </tr>
                <tr data-rate="1">
                    <td class="spec"><span class="title"><a>No Price Rate</a></span></td>
                    <td class="price"></td>
                </tr>
                <tr data-rate="2">
                    <td class="spec"><span class="title"><a>Has Price</a></span></td>
                    <td class="price">€100</td>
                </tr>
            </tbody>
        </table>
        """
        rooms = parse_availability_html(html)
        assert len(rooms) == 1
        assert rooms[0].price.amount == Decimal("100")
    
    def test_handles_error_response(self):
        """Should raise ParsingError for error responses."""
        html = """
        <div class="avl-warn">
            <h2>Error</h2>
            <p>Something went wrong</p>
        </div>
        """
        with pytest.raises(ParsingError):
            parse_availability_html(html)


class TestSearchContext:
    """Tests for SearchContext class."""
    
    def test_build_booking_url_basic(self):
        """Test building basic booking URL."""
        context = SearchContext(
            property_name="grand-forest",
            checkin=date(2026, 1, 2),
            nights=3,
            rooms=1,
            adults=2,
            children=0,
        )
        url = context.build_booking_url()
        assert "https://grand-forest.reserve-online.net/" in url
        assert "checkin=2026-01-02" in url
        assert "nights=3" in url
        assert "adults=2" in url
    
    def test_build_booking_url_with_rate(self):
        """Test building URL with rate ID."""
        context = SearchContext(
            property_name="grand-forest",
            checkin=date(2026, 1, 2),
            nights=3,
            rooms=1,
            adults=2,
            children=0,
        )
        url = context.build_booking_url(rate_id="12345")
        assert "rate=12345" in url
    
    def test_build_booking_url_with_room_and_rate(self):
        """Test building URL with room and rate ID."""
        context = SearchContext(
            property_name="grand-forest",
            checkin=date(2026, 1, 2),
            nights=3,
            rooms=1,
            adults=2,
            children=1,
        )
        url = context.build_booking_url(rate_id="12345", room_id="DLX")
        assert "rate=12345" in url
        assert "room=DLX" in url
        assert "children=1" in url


class TestParseWithContext:
    """Tests for parsing with SearchContext."""
    
    def test_parse_includes_booking_url(self):
        """Should include booking URL when context is provided."""
        html = """
        <table class="rmtbl">
            <tbody>
                <tr class="room">
                    <td class="name">Deluxe Room</td>
                </tr>
                <tr data-rate="123" data-room="DLX">
                    <td class="spec">
                        <span class="title"><a>Standard Rate</a></span>
                    </td>
                    <td class="price">€150</td>
                </tr>
            </tbody>
        </table>
        """
        context = SearchContext(
            property_name="grand-forest",
            checkin=date(2026, 1, 2),
            nights=3,
            rooms=1,
            adults=2,
            children=0,
        )
        rooms = parse_availability_html(html, context=context)
        assert len(rooms) == 1
        assert rooms[0].booking_url is not None
        assert "grand-forest.reserve-online.net" in rooms[0].booking_url
        assert "rate=123" in rooms[0].booking_url
        assert "room=DLX" in rooms[0].booking_url
    
    def test_parse_without_context_no_url(self):
        """Should not include booking URL when no context."""
        html = """
        <table class="rmtbl">
            <tbody>
                <tr class="room">
                    <td class="name">Deluxe Room</td>
                </tr>
                <tr data-rate="123" data-room="DLX">
                    <td class="spec">
                        <span class="title"><a>Standard Rate</a></span>
                    </td>
                    <td class="price">€150</td>
                </tr>
            </tbody>
        </table>
        """
        rooms = parse_availability_html(html)
        assert len(rooms) == 1
        assert rooms[0].booking_url is None


class TestNoAvailability:
    """Tests for no availability handling."""
    
    def test_no_availability_message_returns_empty(self):
        """Should return empty list for no availability message."""
        html = """
        <table class="rmtbl">
            <tbody>
                <tr>
                    <td class="no-availability">
                        No rooms available for selected dates.
                    </td>
                </tr>
            </tbody>
        </table>
        """
        rooms = parse_availability_html(html)
        assert rooms == []
    
    def test_empty_table_returns_empty(self):
        """Should return empty list for empty table."""
        html = """
        <table class="rmtbl">
            <tbody>
            </tbody>
        </table>
        """
        rooms = parse_availability_html(html)
        assert rooms == []
    
    def test_avl_no_results_class_returns_empty(self):
        """Should return empty list for avl-no-results class."""
        html = """
        <div class="avl-no-results">
            <p>No availability</p>
        </div>
        """
        rooms = parse_availability_html(html)
        assert rooms == []


class TestExtractPrice:
    """Tests for _extract_price function."""
    
    def test_extracts_euro_price(self):
        """Should extract EUR price."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="price">€150</td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        price = _extract_price(row)
        assert price is not None
        assert price.amount == Decimal("150")
        assert price.currency == "EUR"
    
    def test_extracts_dollar_price(self):
        """Should extract USD price."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="price">$200.50</td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        price = _extract_price(row)
        assert price is not None
        assert price.amount == Decimal("200.50")
        assert price.currency == "USD"
    
    def test_extracts_pound_price(self):
        """Should extract GBP price."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="price">£99</td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        price = _extract_price(row)
        assert price is not None
        assert price.amount == Decimal("99")
        assert price.currency == "GBP"
    
    def test_handles_price_with_extra_text(self):
        """Should extract price even with extra text."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="price">€110Includes all taxes</td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        price = _extract_price(row)
        assert price is not None
        assert price.amount == Decimal("110")
    
    def test_returns_none_for_no_price(self):
        """Should return None when no price found."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="price"></td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        price = _extract_price(row)
        assert price is None


class TestExtractCapacity:
    """Tests for _extract_capacity function."""
    
    def test_default_capacity(self):
        """Should return default capacity when not specified."""
        from bs4 import BeautifulSoup
        html = '<tr></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        adults, children = _extract_capacity(row)
        assert adults == 2
        assert children == 0
    
    def test_extracts_from_occ_cell(self):
        """Should extract capacity from occupancy cell."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="occ">3 adults, 2 children</td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        adults, children = _extract_capacity(row)
        assert adults == 3
        assert children == 2
    
    def test_uses_context_for_minimum_capacity(self):
        """Should use search context for minimum capacity."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="spec">Some rate</td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        # Context with 2 adults + 2 children
        context = SearchContext(
            property_name="test",
            checkin=date(2026, 1, 1),
            nights=1,
            rooms=1,
            adults=2,
            children=2,
        )
        
        adults, children = _extract_capacity(row, context)
        assert adults >= 2
        assert children >= 2
    
    def test_extracts_from_up_to_guests_pattern(self):
        """Should extract from 'Up to X guests' pattern."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="spec">Up to 4 guests are allowed</td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        adults, children = _extract_capacity(row)
        # 4 guests with default 2 adults = 2 children
        assert adults == 2
        assert children == 2


class TestExtractFeatures:
    """Tests for _extract_features function."""
    
    def test_empty_when_no_features(self):
        """Should return empty list when no features."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="spec"><p>Basic rate</p></td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        features = _extract_features(row)
        assert features == []
    
    def test_detects_breakfast_in_description(self):
        """Should detect breakfast from description."""
        from bs4 import BeautifulSoup
        html = '<tr><td class="spec"><p>Includes breakfast daily</p></td></tr>'
        soup = BeautifulSoup(html, 'lxml')
        row = soup.find('tr')
        
        features = _extract_features(row)
        assert "Breakfast included" in features

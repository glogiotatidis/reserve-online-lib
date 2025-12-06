"""Pytest fixtures for reserve-online tests."""

import pytest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from reserve_online.models import Price, Room, SearchResult, SearchError


@pytest.fixture
def sample_price():
    """Sample Price object."""
    return Price(amount=Decimal("150.00"), currency="EUR")


@pytest.fixture
def sample_room(sample_price):
    """Sample Room object."""
    return Room(
        name="Deluxe Double Room",
        description="Spacious room with forest view",
        max_adults=2,
        max_children=2,
        price=sample_price,
        features=("Free WiFi", "Breakfast included", "Balcony"),
    )


@pytest.fixture
def sample_search_params():
    """Sample search parameters."""
    return {
        "property": "grand-forest",
        "checkin": date.today() + timedelta(days=30),
        "nights": 3,
        "rooms": 1,
        "adults": 2,
        "children": 0,
        "language": "en",
    }


@pytest.fixture
def sample_search_result(sample_room, sample_search_params):
    """Sample SearchResult object."""
    return SearchResult(
        success=True,
        rooms=[sample_room],
        property="grand-forest",
        search_params={
            "checkin": sample_search_params["checkin"].isoformat(),
            "nights": 3,
            "rooms": 1,
            "adults": 2,
            "children": 0,
            "language": "en",
        },
        searched_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def sample_search_error():
    """Sample SearchError object."""
    return SearchError(
        error_type=SearchError.VALIDATION,
        message="Check-in date cannot be in the past",
        details={"field": "checkin"},
    )


@pytest.fixture
def mock_html_with_rooms():
    """Mock HTML response with room availability."""
    return """
    <!DOCTYPE html>
    <html>
    <head><title>Grand Forest Hotel</title></head>
    <body>
        <div class="room-list">
            <div class="room-item" data-room-id="1">
                <h3 class="room-name">Deluxe Double Room</h3>
                <p class="room-description">Spacious room with forest view</p>
                <span class="room-capacity" data-adults="2" data-children="2">2 Adults, 2 Children</span>
                <div class="room-price">
                    <span class="amount">150.00</span>
                    <span class="currency">EUR</span>
                </div>
                <ul class="room-features">
                    <li>Free WiFi</li>
                    <li>Breakfast included</li>
                    <li>Balcony</li>
                </ul>
            </div>
            <div class="room-item" data-room-id="2">
                <h3 class="room-name">Standard Single Room</h3>
                <p class="room-description">Cozy room for solo travelers</p>
                <span class="room-capacity" data-adults="1" data-children="0">1 Adult</span>
                <div class="room-price">
                    <span class="amount">80.00</span>
                    <span class="currency">EUR</span>
                </div>
                <ul class="room-features">
                    <li>Free WiFi</li>
                </ul>
            </div>
        </div>
    </body>
    </html>
    """


@pytest.fixture
def mock_html_no_availability():
    """Mock HTML response with no room availability."""
    return """
    <!DOCTYPE html>
    <html>
    <head><title>Grand Forest Hotel</title></head>
    <body>
        <div class="room-list">
            <div class="no-availability">
                <p>Sorry, no rooms available for the selected dates.</p>
            </div>
        </div>
    </body>
    </html>
    """


@pytest.fixture
def mock_html_malformed():
    """Mock malformed HTML response."""
    return """
    <!DOCTYPE html>
    <html>
    <head><title>Error</title></head>
    <body>
        <div class="unexpected-structure">
            <p>Something went wrong</p>
        </div>
    </body>
    </html>
    """

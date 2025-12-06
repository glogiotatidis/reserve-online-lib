# Reserve-Online Room Availability Search

[![PyPI version](https://badge.fury.io/py/reserve-online.svg)](https://badge.fury.io/py/reserve-online)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A Python library and CLI to search room availability on [reserve-online.net](https://reserve-online.net) (WebHotelier) hotel booking properties. Returns structured data with pricing, capacity, and property information.

## Features

- 🔍 Search room availability on any reserve-online.net property
- 📅 Flexible dates: Find best prices across ±N days or full month
- 🏨 Property info: Get hotel details, location, contact info, gallery images
- 📦 Structured Python dataclasses with full type hints
- 🖥️ Command-line interface with JSON output
- 🌐 Multi-language support
- 🔒 Browser TLS fingerprint impersonation to avoid bot detection
- ✅ Comprehensive error handling

## Installation

```bash
pip install reserve-online
```

**Requirements**: Python 3.11+

## Quick Start

### Python Library

```python
from datetime import date
from reserve_online import search

# Search for room availability
result = search(
    property="grand-forest",      # Property subdomain
    checkin=date(2026, 1, 2),     # Check-in date
    nights=3,                      # Number of nights
    adults=2,                      # Number of adults
    children=1                     # Number of children
)

# Check if search succeeded
if result.success:
    print(f"Found {len(result.rooms)} available rooms")
    
    for room in result.rooms:
        print(f"  {room.name}")
        print(f"    Price: {room.price.amount} {room.price.currency}")
        print(f"    Capacity: {room.max_adults} adults, {room.max_children} children")
        print(f"    Book: {room.booking_url}")
else:
    # Handle error
    print(f"Error ({result.error_type}): {result.message}")
```

### Convert to JSON

```python
import json

result = search(property="grand-forest", checkin=date(2026, 1, 2), nights=3)
print(json.dumps(result.to_dict(), indent=2))
```

### Command Line

```bash
# Basic search
reserve-online search -p grand-forest -c 2026-01-02 -n 3

# With all options
reserve-online search \
  --property portariahotel \
  --checkin 2025-12-10 \
  --nights 2 \
  --rooms 1 \
  --adults 2 \
  --children 1 \
  --language en \
  --pretty

# Save to file
reserve-online search -p grand-forest -c 2026-01-02 -n 3 -o results.json
```

### Flexible Dates / Calendar

Search with flexible dates to find the best prices:

**Python:**
```python
from datetime import date
from reserve_online import search_calendar

# Get ~31 days of availability (fast)
result = search_calendar(
    property="grand-forest",
    nights=2,
    adults=2
)

# Or check specific date range (any future dates)
result = search_calendar(
    property="grand-forest",
    nights=2,
    adults=2,
    start_date=date(2026, 5, 1),
    end_date=date(2026, 5, 31)
)

if result.success:
    # Get ±5 days around a target date
    flexible = result.filter_flexible(date(2026, 5, 15), days=5)
    for d in flexible:
        if d.available:
            print(f"{d.date}: €{d.price}")
    
    # Find the cheapest date
    cheapest = result.get_cheapest()
    if cheapest:
        print(f"Cheapest: {cheapest.date} at €{cheapest.price}")
    
    # Filter by month
    may_dates = result.filter_month(2026, 5)
```

**CLI:**
```bash
# Get calendar for next ~31 days (fast)
reserve-online calendar -p grand-forest -n 2

# Check a full month (any future month)
reserve-online calendar -p grand-forest -n 2 -m 2026-05

# Check specific date range
reserve-online calendar -p grand-forest -n 2 -s 2026-05-10 -e 2026-05-20

# Find the cheapest date in a month
reserve-online calendar -p grand-forest -n 2 -m 2026-05 --cheapest

# Flexible dates: ±5 days around a specific date
reserve-online calendar -p grand-forest -n 2 --flexible 2025-12-15

# Show only available dates
reserve-online calendar -p grand-forest -n 2 --available-only
```

### Property Information

Get detailed information about a property:

**Python:**
```python
from reserve_online import get_property_info

info = get_property_info("grand-forest")

if info.success:
    print(f"Hotel: {info.name}")
    print(f"Description: {info.description}")
    print(f"Location: {info.location.latitude}, {info.location.longitude}")
    print(f"Currency: {info.currency}")
    print(f"Phone: {info.phone}")
    print(f"Website: {info.website}")
    print(f"Gallery: {info.total_gallery_images} images")
    
    # About paragraphs
    for paragraph in info.about:
        print(paragraph)
```

**CLI:**
```bash
# Get property info
reserve-online info -p grand-forest

# Pretty print
reserve-online info -p portariahotel --pretty

# Save to file
reserve-online info -p grand-forest -o hotel-info.json
```

## API Reference

### `search()`

```python
def search(
    property: str,           # Property subdomain (e.g., 'grand-forest')
    checkin: date,           # Check-in date (must be today or future)
    nights: int,             # Number of nights (>= 1)
    rooms: int = 1,          # Number of rooms (>= 1)
    adults: int = 2,         # Number of adults (>= 1)
    children: int = 0,       # Number of children (>= 0)
    language: str = "en",    # Language code (ISO 639-1)
) -> SearchResult | SearchError
```

### Response Types

#### `SearchResult`

```python
@dataclass
class SearchResult:
    success: bool           # Always True
    rooms: list[Room]       # Available rooms (may be empty)
    property: str           # Property searched
    search_params: dict     # Echo of search parameters
    searched_at: datetime   # UTC timestamp
```

#### `SearchError`

```python
@dataclass
class SearchError:
    success: bool           # Always False
    error_type: str         # One of: validation, network, not_found, rate_limit, parsing
    message: str            # Human-readable error message
    details: dict | None    # Additional context
```

#### `Room`

```python
@dataclass
class Room:
    name: str               # Room type name
    description: str        # Room description
    max_adults: int         # Maximum adult capacity
    max_children: int       # Maximum children capacity
    price: Price            # Total price for the stay
    features: tuple[str]    # Room features/amenities
    booking_url: str | None # Direct link to book this room
```

#### `Price`

```python
@dataclass
class Price:
    amount: Decimal         # Numeric price value
    currency: str           # ISO 4217 currency code (EUR, USD, etc.)
```

#### `DateAvailability`

```python
@dataclass
class DateAvailability:
    date: date              # Check-in date
    available: bool         # Whether rooms are available
    price: Decimal | None   # Minimum price (if available)
    currency: str           # Price currency code
    restriction: str | None # e.g., 'min_stay_3', 'closed', 'sold_out'
```

#### `CalendarResult`

```python
@dataclass
class CalendarResult:
    success: bool                   # Always True
    dates: list[DateAvailability]   # Availability for each date
    property: str                   # Property searched
    search_params: dict             # Echo of search parameters
    searched_at: datetime           # UTC timestamp
    
    # Helper methods:
    def filter_flexible(target_date, days=5)  # ±days around target
    def filter_month(year, month)             # Filter by month
    def get_cheapest(only_available=True)     # Find lowest price
```

#### `PropertyInfo`

```python
@dataclass
class PropertyInfo:
    success: bool                       # Always True
    property: str                       # Property subdomain
    property_code: str | None           # Internal code (e.g., "GFOREST")
    name: str | None                    # Hotel name
    description: str | None             # Short description
    currency: str                       # Default currency (EUR, USD, etc.)
    location: Location | None           # GPS coordinates
    children_age_range: ChildrenAgeRange | None  # Age range for children pricing
    product_type: str | None            # "Room", "Suite", etc.
    logo_url: str | None                # URL to hotel logo
    gallery_images: tuple[str, ...]     # Gallery image URLs (up to 20)
    total_gallery_images: int           # Total gallery images available
    about: tuple[str, ...]              # About/description paragraphs
    phone: str | None                   # Contact phone
    email: str | None                   # Contact email
    website: str | None                 # Hotel website URL
```

#### `Location`

```python
@dataclass
class Location:
    latitude: float                 # GPS latitude
    longitude: float                # GPS longitude
```

## Error Handling

The library returns `SearchError` instead of raising exceptions:

```python
result = search(property="invalid-hotel", checkin=date(2026, 1, 1), nights=1)

if not result.success:
    match result.error_type:
        case "validation":
            print(f"Invalid input: {result.message}")
        case "network":
            print(f"Connection failed: {result.message}")
        case "not_found":
            print(f"Property not found: {result.message}")
        case "rate_limit":
            print("Rate limited - try again later")
        case "parsing":
            print(f"Unexpected response: {result.message}")
```

## CLI Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Validation error |
| 2 | Network error |
| 3 | Property not found |
| 4 | Rate limited |
| 5 | Parsing error |

## Known Properties

The library works with any property on reserve-online.net. Example properties:

- `grand-forest` - Grand Forest Hotel
- `portariahotel` - Portaria Hotel

## Development

```bash
# Clone and setup
git clone https://github.com/glogiotatidis/booking.git
cd booking
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run tests
pytest tests/

# Run without slow integration tests
pytest tests/ -m "not slow"
```

## Disclaimer

This library is not affiliated with or endorsed by WebHotelier or reserve-online.net. It is an independent tool for searching publicly available room availability data. Please use responsibly and respect the terms of service of the websites you access.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

MIT License - see [LICENSE](LICENSE) for details.

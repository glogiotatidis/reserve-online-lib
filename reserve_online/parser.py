"""HTML response parser for reserve-online.net."""

import re
from datetime import date
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

from bs4 import BeautifulSoup

from reserve_online.models import Room, Price, DateAvailability, PropertyInfo, Location, ChildrenAgeRange
from reserve_online.exceptions import ParsingError


class SearchContext:
    """Context for building booking URLs and inferring capacity."""
    
    def __init__(
        self,
        property_name: str,
        checkin: date,
        nights: int,
        rooms: int,
        adults: int,
        children: int,
    ):
        self.property_name = property_name
        self.checkin = checkin
        self.nights = nights
        self.rooms = rooms
        self.adults = adults
        self.children = children
    
    def build_booking_url(self, rate_id: str | None = None, room_id: str | None = None) -> str:
        """Build a booking URL for a specific rate."""
        base_url = f"https://{self.property_name}.reserve-online.net/"
        
        params = {
            "checkin": self.checkin.strftime("%Y-%m-%d"),
            "nights": str(self.nights),
            "rooms": str(self.rooms),
            "adults": str(self.adults),
        }
        
        if self.children > 0:
            params["children"] = str(self.children)
        
        if rate_id:
            params["rate"] = rate_id
        
        if room_id:
            params["room"] = room_id
        
        return base_url + "?" + urlencode(params)
    
    def get_min_capacity(self) -> tuple[int, int]:
        """Get minimum capacity from search parameters.
        
        If a room is returned as available, it must support at least
        the searched adults and children count.
        
        Returns:
            Tuple of (min_adults, min_children)
        """
        return self.adults, self.children


def parse_availability_html(
    html: str,
    context: SearchContext | None = None,
) -> list[Room]:
    """Parse availability HTML and extract room data.
    
    Args:
        html: HTML string from the /avl endpoint
        context: Optional search context for building booking URLs
        
    Returns:
        List of Room objects with availability data
        
    Raises:
        ParsingError: If HTML cannot be parsed
    """
    if not html or not html.strip():
        return []
    
    try:
        soup = BeautifulSoup(html, 'lxml')
    except Exception as e:
        raise ParsingError(f"Failed to parse HTML: {e}", html_snippet=html[:200])
    
    # Check for error messages
    error_div = soup.select_one('.avl-warn')
    if error_div:
        error_text = error_div.get_text(strip=True)
        if 'error' in error_text.lower():
            raise ParsingError(f"Server returned error: {error_text}")
    
    # Check for no availability message
    no_avail = soup.select_one('.no-availability, .avl-no-results')
    if no_avail:
        return []
    
    rooms = []
    current_room_name = None
    current_room_description = ""
    
    # Process all table rows
    table = soup.select_one('table.rmtbl')
    if not table:
        # No table means no availability
        return []
    
    # Each tbody typically contains one room type with its rates
    tbodies = table.select('tbody')
    
    for tbody in tbodies:
        rows = tbody.select('tr')
        room_name = None
        
        for row in rows:
            # Check if this is a room header row
            if 'room' in row.get('class', []):
                name_cell = row.select_one('td.name')
                if name_cell:
                    room_name = name_cell.get_text(strip=True)
                continue
            
            # Check if this is a rate row
            if row.get('data-rate'):
                room = _parse_rate_row(row, room_name, context)
                if room:
                    rooms.append(room)
    
    return rooms


def _parse_rate_row(
    row,
    room_name: str | None,
    context: SearchContext | None = None,
) -> Room | None:
    """Parse a single rate row into a Room object.
    
    Args:
        row: BeautifulSoup element for the rate row
        room_name: Name of the room type from the header
        context: Optional search context for building booking URL
        
    Returns:
        Room object or None if row cannot be parsed
    """
    try:
        # Get rate and room IDs for booking URL
        rate_id = row.get('data-rate')
        room_id = row.get('data-room')
        
        # Get rate name/title
        title_el = row.select_one('td.spec .title a')
        rate_name = title_el.get_text(strip=True) if title_el else ""
        
        # Combine room name and rate name
        if room_name and rate_name:
            full_name = f"{room_name} - {rate_name}"
        elif room_name:
            full_name = room_name
        elif rate_name:
            full_name = rate_name
        else:
            full_name = "Room"
        
        # Get description
        desc_el = row.select_one('td.spec p')
        description = desc_el.get_text(strip=True) if desc_el else ""
        
        # Get price
        price = _extract_price(row)
        if price is None:
            # No price available for this rate
            return None
        
        # Get capacity info (use context to infer minimum from search params)
        max_adults, max_children = _extract_capacity(row, context)
        
        # Get features (from the rate description or additional info)
        features = _extract_features(row)
        
        # Build booking URL if context is available
        booking_url = None
        if context:
            booking_url = context.build_booking_url(rate_id=rate_id, room_id=room_id)
        
        return Room(
            name=full_name,
            description=description,
            max_adults=max_adults,
            max_children=max_children,
            price=price,
            features=tuple(features),
            booking_url=booking_url,
        )
    except Exception:
        # Skip rows that can't be parsed
        return None


def _extract_price(row) -> Price | None:
    """Extract price from a rate row.
    
    Args:
        row: BeautifulSoup element for the rate row
        
    Returns:
        Price object or None if no price found
    """
    price_cell = row.select_one('td.price')
    if not price_cell:
        return None
    
    price_text = price_cell.get_text(strip=True)
    if not price_text:
        return None
    
    # Try to extract amount and currency
    # Common patterns: "€110", "$150", "110 EUR", "EUR 110"
    
    # Pattern for € symbol
    euro_match = re.search(r'€\s*([\d,\.]+)', price_text)
    if euro_match:
        amount_str = euro_match.group(1).replace(',', '')
        try:
            return Price(amount=Decimal(amount_str), currency="EUR")
        except:
            pass
    
    # Pattern for $ symbol
    dollar_match = re.search(r'\$\s*([\d,\.]+)', price_text)
    if dollar_match:
        amount_str = dollar_match.group(1).replace(',', '')
        try:
            return Price(amount=Decimal(amount_str), currency="USD")
        except:
            pass
    
    # Pattern for £ symbol
    pound_match = re.search(r'£\s*([\d,\.]+)', price_text)
    if pound_match:
        amount_str = pound_match.group(1).replace(',', '')
        try:
            return Price(amount=Decimal(amount_str), currency="GBP")
        except:
            pass
    
    # Pattern with currency code: "110 EUR" or "EUR 110"
    code_match = re.search(r'([\d,\.]+)\s*([A-Z]{3})|([A-Z]{3})\s*([\d,\.]+)', price_text)
    if code_match:
        if code_match.group(1):
            amount_str = code_match.group(1).replace(',', '')
            currency = code_match.group(2)
        else:
            amount_str = code_match.group(4).replace(',', '')
            currency = code_match.group(3)
        try:
            return Price(amount=Decimal(amount_str), currency=currency)
        except:
            pass
    
    return None


def _extract_capacity(row, context: SearchContext | None = None) -> tuple[int, int]:
    """Extract guest capacity from a rate row.
    
    Args:
        row: BeautifulSoup element for the rate row
        context: Search context with minimum capacity from search params
        
    Returns:
        Tuple of (max_adults, max_children)
    """
    # Start with default capacity
    max_adults = 2
    max_children = 0
    
    # If context is provided and this room is available for the search,
    # use the search params as minimum capacity
    if context:
        min_adults, min_children = context.get_min_capacity()
        max_adults = max(max_adults, min_adults)
        max_children = max(max_children, min_children)
    
    # Get all text from the spec cell for capacity parsing
    spec_cell = row.select_one('td.spec')
    spec_text = spec_cell.get_text(strip=True).lower() if spec_cell else ""
    
    # Try to find explicit capacity in spec text
    # Pattern: "Up to X guests are allowed"
    guests_match = re.search(r'up to (\d+) guests', spec_text)
    if guests_match:
        total_guests = int(guests_match.group(1))
        # If total guests is specified, use it to adjust capacity
        # Assume adults take priority, remaining can be children
        if total_guests > max_adults:
            max_children = total_guests - max_adults
    
    # Pattern: "Maximum adults: X" 
    adults_match = re.search(r'maximum adults[:\s]*(\d+)', spec_text)
    if adults_match:
        max_adults = max(max_adults, int(adults_match.group(1)))
    
    # Pattern: "X adults" or "X adult"
    adults_pattern = re.search(r'(\d+)\s*adults?(?:\s+(?:and|,|\+)\s*(\d+)\s*child)?', spec_text)
    if adults_pattern:
        max_adults = max(max_adults, int(adults_pattern.group(1)))
        if adults_pattern.group(2):
            max_children = max(max_children, int(adults_pattern.group(2)))
    
    # Try to find occupancy cell (some templates have it)
    occ_cell = row.select_one('td.occ')
    if occ_cell:
        occ_text = occ_cell.get_text(strip=True).lower()
        
        adult_match = re.search(r'(\d+)\s*adult', occ_text)
        if adult_match:
            max_adults = max(max_adults, int(adult_match.group(1)))
        
        child_match = re.search(r'(\d+)\s*child', occ_text)
        if child_match:
            max_children = max(max_children, int(child_match.group(1)))
    
    # Check for data attributes
    occ_data = row.get('data-occ')
    if occ_data:
        try:
            max_adults = max(max_adults, int(occ_data))
        except:
            pass
    
    return max_adults, max_children


def _extract_features(row) -> list[str]:
    """Extract room features/amenities from a rate row.
    
    Args:
        row: BeautifulSoup element for the rate row
        
    Returns:
        List of feature strings
    """
    features = []
    
    # Look for feature lists
    feature_list = row.select('ul.features li, .amenities li, .room-features li')
    for item in feature_list:
        feature = item.get_text(strip=True)
        if feature:
            features.append(feature)
    
    # Look for included items in description
    desc_el = row.select_one('td.spec')
    if desc_el:
        desc_text = desc_el.get_text(strip=True).lower()
        
        # Common features to detect
        feature_keywords = [
            ('breakfast', 'Breakfast included'),
            ('wifi', 'Free WiFi'),
            ('parking', 'Free parking'),
            ('spa', 'Spa access'),
            ('pool', 'Pool access'),
        ]
        
        for keyword, feature_name in feature_keywords:
            if keyword in desc_text and feature_name not in features:
                features.append(feature_name)
    
    return features


def parse_calendar_html(html: str, default_currency: str = "EUR") -> list[DateAvailability]:
    """Parse calendar HTML and extract date availability.
    
    Args:
        html: HTML string from the /calendar endpoint
        default_currency: Default currency code (default: EUR)
        
    Returns:
        List of DateAvailability objects
        
    Raises:
        ParsingError: If HTML cannot be parsed
    """
    if not html or not html.strip():
        return []
    
    try:
        soup = BeautifulSoup(html, 'lxml')
    except Exception as e:
        raise ParsingError(f"Failed to parse calendar HTML: {e}", html_snippet=html[:200])
    
    availability = []
    
    # Find all date elements
    date_els = soup.select('[data-date]')
    
    for el in date_els:
        date_str = el.get('data-date')
        if not date_str:
            continue
        
        try:
            check_date = date.fromisoformat(date_str)
        except ValueError:
            continue
        
        classes = el.get('class', [])
        text = el.get_text(strip=True)
        
        # Determine availability from class
        is_available = 'avl' in classes
        
        # Extract price from text like "5Stay total:€99" or "€99"
        price = None
        currency = default_currency
        
        # Try € symbol first
        price_match = re.search(r'€\s*([\d,]+(?:\.\d+)?)', text)
        if price_match:
            try:
                price = Decimal(price_match.group(1).replace(',', ''))
                currency = "EUR"
            except:
                pass
        
        # Try $ symbol
        if price is None:
            price_match = re.search(r'\$\s*([\d,]+(?:\.\d+)?)', text)
            if price_match:
                try:
                    price = Decimal(price_match.group(1).replace(',', ''))
                    currency = "USD"
                except:
                    pass
        
        # Try £ symbol
        if price is None:
            price_match = re.search(r'£\s*([\d,]+(?:\.\d+)?)', text)
            if price_match:
                try:
                    price = Decimal(price_match.group(1).replace(',', ''))
                    currency = "GBP"
                except:
                    pass
        
        # Check for restrictions
        restriction = None
        text_upper = text.upper()
        
        if 'MINSTAY' in text_upper:
            min_stay_match = re.search(r'MINSTAY\s*(\d+)', text_upper)
            if min_stay_match:
                restriction = f"min_stay_{min_stay_match.group(1)}"
        elif 'CLOSED' in text_upper:
            restriction = "closed"
        elif 'SOLD' in text_upper or 'SOLDOUT' in text_upper:
            restriction = "sold_out"
        elif 'na' in classes and not is_available and not restriction:
            # Generic not available
            restriction = "not_available"
        
        availability.append(DateAvailability(
            date=check_date,
            available=is_available,
            price=price,
            currency=currency,
            restriction=restriction,
        ))
    
    # Sort by date
    availability.sort(key=lambda x: x.date)
    
    return availability


def parse_property_info(
    property_name: str,
    main_html: str,
    about_html: str | None = None,
    contact_html: str | None = None,
) -> PropertyInfo:
    """Parse property information from HTML pages.
    
    Args:
        property_name: Property subdomain
        main_html: HTML from the main page
        about_html: HTML from the /about page (optional)
        contact_html: HTML from the /contact page (optional)
        
    Returns:
        PropertyInfo object with extracted data
        
    Raises:
        ParsingError: If HTML cannot be parsed
    """
    import json
    
    try:
        soup = BeautifulSoup(main_html, 'lxml')
    except Exception as e:
        raise ParsingError(f"Failed to parse main HTML: {e}", html_snippet=main_html[:200])
    
    # Extract Data JavaScript object
    data = {}
    match = re.search(r'Data\s*=\s*(\{.*?\});', main_html, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    
    # Extract name from title
    name = None
    title_el = soup.select_one('title')
    if title_el:
        title_text = title_el.get_text()
        # Remove common suffixes like "| Book Now"
        name = title_text.split('|')[0].strip()
        if ' - ' in name:
            name = name.split(' - ')[0].strip()
    
    # Extract description from meta tag
    description = None
    meta_desc = soup.select_one('meta[name="description"]')
    if meta_desc:
        description = meta_desc.get('content', '')
    
    # Extract location
    location = None
    if data.get('latitude') and data.get('longitude'):
        location = Location(
            latitude=float(data['latitude']),
            longitude=float(data['longitude']),
        )
    
    # Extract children age range
    children_age_range = None
    if data.get('children'):
        children_data = data['children']
        if isinstance(children_data, dict) and 'from' in children_data and 'to' in children_data:
            children_age_range = ChildrenAgeRange(
                min_age=int(children_data['from']),
                max_age=int(children_data['to']),
            )
    
    # Extract logo URL
    logo_url = None
    logo_el = soup.select_one('.logo img, header img, img[alt*="logo" i]')
    if logo_el:
        logo_url = logo_el.get('src', '')
    
    # Extract website from about page
    website = None
    about_paragraphs = []
    gallery_images = []
    
    if about_html:
        try:
            about_soup = BeautifulSoup(about_html, 'lxml')
            
            # Extract gallery images - look for actual photos, not icons
            for img in about_soup.select('img'):
                src = img.get('src', '') or img.get('data-src', '')
                # Only include actual hotel photos from CDN
                if 'cdn.webhotelier.net/photos' in src:
                    # Exclude logos, flags, icons, and integration images
                    if not any(x in src.lower() for x in ['logo', 'flag', 'icon', 'brand', 'svg']):
                        # Prefer full-size images (w=1920)
                        if '/w=' in src or '/h=' in src:
                            gallery_images.append(src)
            
            # Extract about paragraphs
            for p in about_soup.select('.content-layout p, .about p, .description p'):
                text = p.get_text(strip=True)
                # Filter out URLs and very short text
                if text and len(text) > 50 and not text.startswith('http'):
                    about_paragraphs.append(text)
            
            # Try to find website URL
            for a in about_soup.select('a[href*="http"]'):
                href = a.get('href', '')
                if href and 'reserve-online' not in href and 'webhotelier' not in href:
                    # Check if it looks like a hotel website
                    if any(x in href for x in ['.gr', '.com', '.eu', '.net', '.hotel']):
                        website = href
                        break
        except:
            pass
    
    # Extract contact info
    phone = None
    email = None
    
    if contact_html:
        try:
            contact_text = BeautifulSoup(contact_html, 'lxml').get_text()
            
            # Find phone number
            phone_match = re.search(r'(\+?\d[\d\s\-\.]{8,}\d)', contact_text)
            if phone_match:
                phone = phone_match.group(1).strip()
            
            # Find email
            email_match = re.search(r'[\w.-]+@[\w.-]+\.\w{2,}', contact_text)
            if email_match:
                email = email_match.group(0)
        except:
            pass
    
    return PropertyInfo(
        success=True,
        property=property_name,
        property_code=data.get('property'),
        name=name,
        description=description,
        currency=data.get('currency', 'EUR'),
        location=location,
        children_age_range=children_age_range,
        product_type=data.get('product'),
        logo_url=logo_url,
        gallery_images=tuple(gallery_images[:20]),  # Limit to 20
        total_gallery_images=len(gallery_images),
        about=tuple(about_paragraphs[:5]),  # Limit to 5
        phone=phone,
        email=email,
        website=website,
    )

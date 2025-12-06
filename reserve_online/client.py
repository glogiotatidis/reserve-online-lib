"""Main search client for reserve-online.net."""

import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from bs4 import BeautifulSoup
from curl_cffi import requests
from curl_cffi.requests import Session

from reserve_online.models import SearchResult, SearchError, Room, CalendarResult, DateAvailability, PropertyInfo
from reserve_online.parser import parse_availability_html, parse_calendar_html, parse_property_info, SearchContext
from reserve_online import validators
from reserve_online.validators import validate_search_params
from reserve_online.exceptions import (
    ValidationError,
    NetworkError,
    NotFoundError,
    RateLimitError,
    ParsingError,
)

logger = logging.getLogger(__name__)


def search(
    property: str,
    checkin: date,
    nights: int,
    rooms: int = 1,
    adults: int = 2,
    children: int = 0,
    language: str = "en",
) -> SearchResult | SearchError:
    """Search for room availability on a reserve-online.net property.
    
    Args:
        property: Property subdomain (e.g., 'grand-forest', 'portariahotel')
        checkin: Check-in date (must be today or future)
        nights: Number of nights to stay (>= 1)
        rooms: Number of rooms needed (>= 1, default: 1)
        adults: Total number of adults (>= 1, default: 2)
        children: Total number of children (>= 0, default: 0)
        language: Language code for results (default: 'en')
        
    Returns:
        SearchResult on success (rooms list may be empty if no availability)
        SearchError on failure with error_type, message, and details
    """
    # Validate inputs
    try:
        validated = validate_search_params(
            property_name=property,
            checkin=checkin,
            nights=nights,
            rooms=rooms,
            adults=adults,
            children=children,
            language=language,
        )
    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        return SearchError(
            error_type=SearchError.VALIDATION,
            message=str(e),
            details={"field": e.field} if e.field else None,
        )
    
    # Build search params dict for echo
    search_params = {
        "checkin": checkin.isoformat(),
        "nights": nights,
        "rooms": rooms,
        "adults": adults,
        "children": children,
        "language": language,
    }
    
    # Execute search
    try:
        room_list = _fetch_availability(
            property_name=validated["property"],
            checkin=validated["checkin"],
            nights=validated["nights"],
            rooms=validated["rooms"],
            adults=validated["adults"],
            children=validated["children"],
            language=validated["language"],
        )
        
        return SearchResult(
            success=True,
            rooms=room_list,
            property=validated["property"],
            search_params=search_params,
            searched_at=datetime.now(timezone.utc),
        )
        
    except NotFoundError as e:
        logger.warning(f"Property not found: {e}")
        return SearchError(
            error_type=SearchError.NOT_FOUND,
            message=str(e),
            details={"property": e.property_name},
        )
    except RateLimitError as e:
        logger.warning(f"Rate limited: {e}")
        return SearchError(
            error_type=SearchError.RATE_LIMIT,
            message=str(e),
        )
    except NetworkError as e:
        logger.error(f"Network error: {e}")
        return SearchError(
            error_type=SearchError.NETWORK,
            message=str(e),
            details={"cause": str(e.cause)} if e.cause else None,
        )
    except ParsingError as e:
        logger.error(f"Parsing error: {e}")
        return SearchError(
            error_type=SearchError.PARSING,
            message=str(e),
            details={"html_snippet": e.html_snippet[:200]} if e.html_snippet else None,
        )


def _fetch_availability(
    property_name: str,
    checkin: date,
    nights: int,
    rooms: int,
    adults: int,
    children: int,
    language: str,
) -> list[Room]:
    """Fetch availability from reserve-online.net.
    
    Args:
        property_name: Validated property subdomain
        checkin: Validated check-in date
        nights: Number of nights
        rooms: Number of rooms
        adults: Number of adults
        children: Number of children
        language: Language code
        
    Returns:
        List of Room objects
        
    Raises:
        NotFoundError: If property doesn't exist
        RateLimitError: If rate limited
        NetworkError: If connection fails
        ParsingError: If response cannot be parsed
    """
    base_url = f"https://{property_name}.reserve-online.net"
    
    try:
        # Create session with browser impersonation
        session = Session()
        
        # First request to establish session (with language param)
        initial_url = f"{base_url}/?lang={language}"
        logger.debug(f"Establishing session: {initial_url}")
        
        try:
            init_response = session.get(initial_url, impersonate="chrome", timeout=30)
        except Exception as e:
            raise NetworkError(f"Failed to connect to {property_name}.reserve-online.net", cause=e)
        
        # Check for 404 (property not found)
        if init_response.status_code == 404:
            raise NotFoundError(property_name)
        
        # Check for rate limiting
        if init_response.status_code == 429:
            raise RateLimitError()
        
        # Check for other HTTP errors
        if init_response.status_code >= 400:
            raise NetworkError(
                f"HTTP {init_response.status_code} from {property_name}.reserve-online.net"
            )
        
        # POST to /avl endpoint for availability
        avl_url = f"{base_url}/avl"
        data = {
            "fromd": checkin.strftime("%Y-%m-%d"),
            "checkin": checkin.strftime("%Y-%m-%d"),
            "nights": str(nights),
            "rooms": str(rooms),
            "adults": str(adults),
            "children": str(children),
        }
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
        }
        
        logger.debug(f"Fetching availability: {avl_url}")
        
        try:
            avl_response = session.post(
                avl_url,
                data=data,
                headers=headers,
                impersonate="chrome",
                timeout=30,
            )
        except Exception as e:
            raise NetworkError(f"Failed to fetch availability: {e}", cause=e)
        
        # Check for rate limiting
        if avl_response.status_code == 429:
            raise RateLimitError()
        
        # Check for HTTP errors
        if avl_response.status_code >= 400:
            raise NetworkError(f"HTTP {avl_response.status_code} from availability endpoint")
        
        # Parse JSON response
        try:
            response_data = avl_response.json()
        except Exception as e:
            raise ParsingError(
                f"Invalid JSON response: {e}",
                html_snippet=avl_response.text[:500],
            )
        
        # Extract HTML from response
        html = response_data.get("html", "")
        if not html:
            # No HTML means no availability data
            return []
        
        # Create search context for building booking URLs
        context = SearchContext(
            property_name=property_name,
            checkin=checkin,
            nights=nights,
            rooms=rooms,
            adults=adults,
            children=children,
        )
        
        # Parse HTML to extract rooms
        return parse_availability_html(html, context=context)
        
    finally:
        # Clean up session
        try:
            session.close()
        except:
            pass


def build_url(
    property_name: str,
    checkin: date,
    nights: int,
    rooms: int = 1,
    adults: int = 2,
    children: int = 0,
    language: str = "en",
) -> str:
    """Build a reserve-online.net search URL.
    
    Args:
        property_name: Property subdomain
        checkin: Check-in date
        nights: Number of nights
        rooms: Number of rooms
        adults: Number of adults
        children: Number of children
        language: Language code
        
    Returns:
        Full URL string for the search
    """
    base_url = f"https://{property_name}.reserve-online.net/"
    params = [
        f"checkin={checkin.strftime('%Y-%m-%d')}",
        f"nights={nights}",
        f"rooms={rooms}",
        f"adults={adults}",
    ]
    
    if children > 0:
        params.append(f"children={children}")
    
    if language != "en":
        params.append(f"lang={language}")
    
    return base_url + "?" + "&".join(params)


def search_calendar(
    property: str,
    nights: int,
    rooms: int = 1,
    adults: int = 2,
    children: int = 0,
    start_date: date | None = None,
    end_date: date | None = None,
) -> CalendarResult | SearchError:
    """Get calendar availability for a property.
    
    By default, uses the fast calendar endpoint which returns ~31 days
    from today. For dates further in the future, specify start_date/end_date
    to use individual availability checks (slower but works for any date).
    
    Args:
        property: Property subdomain (e.g., 'grand-forest', 'portariahotel')
        nights: Number of nights to stay (>= 1)
        rooms: Number of rooms needed (>= 1, default: 1)
        adults: Total number of adults (>= 1, default: 2)
        children: Total number of children (>= 0, default: 0)
        start_date: Start of date range to check (optional, for future dates)
        end_date: End of date range to check (optional, for future dates)
        
    Returns:
        CalendarResult on success with list of DateAvailability
        SearchError on failure with error_type, message, and details
        
    Example:
        >>> # Fast calendar for next ~31 days
        >>> result = search_calendar("grand-forest", nights=2, adults=2)
        
        >>> # Check specific date range (any future dates)
        >>> from datetime import date
        >>> result = search_calendar(
        ...     "grand-forest", nights=2, adults=2,
        ...     start_date=date(2026, 5, 1),
        ...     end_date=date(2026, 5, 31)
        ... )
        
        >>> if result.success:
        ...     cheapest = result.get_cheapest()
    """
    # Validate inputs
    try:
        validated_property = validators.validate_property(property)
        validated_nights = validators.validate_nights(nights)
        validated_rooms = validators.validate_rooms(rooms)
        validated_adults = validators.validate_adults(adults)
        validated_children = validators.validate_children(children)
    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        return SearchError(
            error_type=SearchError.VALIDATION,
            message=str(e),
            details={"field": e.field} if e.field else None,
        )
    
    # Build search params dict for echo
    search_params = {
        "nights": nights,
        "rooms": rooms,
        "adults": adults,
        "children": children,
    }
    if start_date:
        search_params["start_date"] = start_date.isoformat()
    if end_date:
        search_params["end_date"] = end_date.isoformat()
    
    # Execute calendar fetch
    try:
        # If date range specified, use individual date checks
        if start_date or end_date:
            dates = _fetch_calendar_range(
                property_name=validated_property,
                nights=validated_nights,
                rooms=validated_rooms,
                adults=validated_adults,
                children=validated_children,
                start_date=start_date,
                end_date=end_date,
            )
        else:
            # Use fast calendar endpoint for ~31 days from today
            dates = _fetch_calendar(
                property_name=validated_property,
                nights=validated_nights,
                rooms=validated_rooms,
                adults=validated_adults,
                children=validated_children,
            )
        
        return CalendarResult(
            success=True,
            dates=dates,
            property=validated_property,
            search_params=search_params,
            searched_at=datetime.now(timezone.utc),
        )
        
    except NotFoundError as e:
        logger.warning(f"Property not found: {e}")
        return SearchError(
            error_type=SearchError.NOT_FOUND,
            message=str(e),
            details={"property": e.property_name},
        )
    except RateLimitError as e:
        logger.warning(f"Rate limited: {e}")
        return SearchError(
            error_type=SearchError.RATE_LIMIT,
            message=str(e),
        )
    except NetworkError as e:
        logger.error(f"Network error: {e}")
        return SearchError(
            error_type=SearchError.NETWORK,
            message=str(e),
            details={"cause": str(e.cause)} if e.cause else None,
        )
    except ParsingError as e:
        logger.error(f"Parsing error: {e}")
        return SearchError(
            error_type=SearchError.PARSING,
            message=str(e),
            details={"html_snippet": e.html_snippet[:200]} if e.html_snippet else None,
        )


def _fetch_calendar_range(
    property_name: str,
    nights: int,
    rooms: int,
    adults: int,
    children: int,
    start_date: date | None,
    end_date: date | None,
) -> list[DateAvailability]:
    """Fetch availability for a date range by checking each date individually.
    
    This is slower than _fetch_calendar but works for any date range.
    
    Args:
        property_name: Validated property subdomain
        nights: Number of nights
        rooms: Number of rooms
        adults: Number of adults
        children: Number of children
        start_date: Start of date range (defaults to today)
        end_date: End of date range (defaults to start_date + 30 days)
        
    Returns:
        List of DateAvailability objects
        
    Raises:
        NotFoundError: If property doesn't exist
        RateLimitError: If rate limited
        NetworkError: If connection fails
    """
    from datetime import timedelta
    
    # Default date range
    today = date.today()
    if start_date is None:
        start_date = today
    if end_date is None:
        end_date = start_date + timedelta(days=30)
    
    # Validate date range
    if start_date < today:
        start_date = today
    if end_date < start_date:
        end_date = start_date + timedelta(days=30)
    
    # Limit to 60 days to avoid too many requests
    max_days = 60
    if (end_date - start_date).days > max_days:
        end_date = start_date + timedelta(days=max_days)
    
    base_url = f"https://{property_name}.reserve-online.net"
    availability = []
    
    try:
        # Create session with browser impersonation
        session = Session()
        
        # First request to establish session
        logger.debug(f"Establishing session: {base_url}")
        
        try:
            init_response = session.get(f"{base_url}/", impersonate="chrome", timeout=30)
        except Exception as e:
            raise NetworkError(f"Failed to connect to {property_name}.reserve-online.net", cause=e)
        
        # Check for 404 (property not found)
        if init_response.status_code == 404:
            raise NotFoundError(property_name)
        
        # Check for rate limiting
        if init_response.status_code == 429:
            raise RateLimitError()
        
        # Check for other HTTP errors
        if init_response.status_code >= 400:
            raise NetworkError(
                f"HTTP {init_response.status_code} from {property_name}.reserve-online.net"
            )
        
        # Check each date in range
        current_date = start_date
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
        }
        
        while current_date <= end_date:
            logger.debug(f"Checking availability for {current_date}")
            
            data = {
                "fromd": current_date.strftime("%Y-%m-%d"),
                "checkin": current_date.strftime("%Y-%m-%d"),
                "nights": str(nights),
                "rooms": str(rooms),
                "adults": str(adults),
                "children": str(children),
            }
            
            try:
                avl_response = session.post(
                    f"{base_url}/avl",
                    data=data,
                    headers=headers,
                    impersonate="chrome",
                    timeout=30,
                )
                
                # Check for rate limiting
                if avl_response.status_code == 429:
                    raise RateLimitError()
                
                if avl_response.status_code == 200:
                    try:
                        result = avl_response.json()
                        html = result.get("html", "")
                        
                        # Parse to check if rooms are available
                        soup = BeautifulSoup(html, 'lxml')
                        rates = soup.select('tr[data-rate]')
                        
                        if rates:
                            # Find minimum price
                            min_price = None
                            currency = "EUR"
                            
                            for rate in rates:
                                price_el = rate.select_one('td.price')
                                if price_el:
                                    price_text = price_el.get_text(strip=True)
                                    # Extract price
                                    import re
                                    price_match = re.search(r'€\s*([\d,]+(?:\.\d+)?)', price_text)
                                    if price_match:
                                        try:
                                            price = Decimal(price_match.group(1).replace(',', ''))
                                            if min_price is None or price < min_price:
                                                min_price = price
                                                currency = "EUR"
                                        except:
                                            pass
                                    else:
                                        # Try $ symbol
                                        price_match = re.search(r'\$\s*([\d,]+(?:\.\d+)?)', price_text)
                                        if price_match:
                                            try:
                                                price = Decimal(price_match.group(1).replace(',', ''))
                                                if min_price is None or price < min_price:
                                                    min_price = price
                                                    currency = "USD"
                                            except:
                                                pass
                            
                            availability.append(DateAvailability(
                                date=current_date,
                                available=True,
                                price=min_price,
                                currency=currency,
                                restriction=None,
                            ))
                        else:
                            # No availability
                            availability.append(DateAvailability(
                                date=current_date,
                                available=False,
                                price=None,
                                currency="EUR",
                                restriction="sold_out",
                            ))
                    except:
                        # Error parsing response
                        availability.append(DateAvailability(
                            date=current_date,
                            available=False,
                            price=None,
                            currency="EUR",
                            restriction="error",
                        ))
                else:
                    # HTTP error for this date
                    availability.append(DateAvailability(
                        date=current_date,
                        available=False,
                        price=None,
                        currency="EUR",
                        restriction="error",
                    ))
                    
            except RateLimitError:
                raise
            except Exception as e:
                logger.warning(f"Error checking {current_date}: {e}")
                availability.append(DateAvailability(
                    date=current_date,
                    available=False,
                    price=None,
                    currency="EUR",
                    restriction="error",
                ))
            
            current_date += timedelta(days=1)
        
        return availability
        
    finally:
        # Clean up session
        try:
            session.close()
        except:
            pass


def _fetch_calendar(
    property_name: str,
    nights: int,
    rooms: int,
    adults: int,
    children: int,
) -> list[DateAvailability]:
    """Fetch calendar availability from reserve-online.net (fast, ~31 days from today).
    
    Args:
        property_name: Validated property subdomain
        nights: Number of nights
        rooms: Number of rooms
        adults: Number of adults
        children: Number of children
        
    Returns:
        List of DateAvailability objects
        
    Raises:
        NotFoundError: If property doesn't exist
        RateLimitError: If rate limited
        NetworkError: If connection fails
        ParsingError: If response cannot be parsed
    """
    base_url = f"https://{property_name}.reserve-online.net"
    
    try:
        # Create session with browser impersonation
        session = Session()
        
        # First request to establish session
        logger.debug(f"Establishing session: {base_url}")
        
        try:
            init_response = session.get(f"{base_url}/", impersonate="chrome", timeout=30)
        except Exception as e:
            raise NetworkError(f"Failed to connect to {property_name}.reserve-online.net", cause=e)
        
        # Check for 404 (property not found)
        if init_response.status_code == 404:
            raise NotFoundError(property_name)
        
        # Check for rate limiting
        if init_response.status_code == 429:
            raise RateLimitError()
        
        # Check for other HTTP errors
        if init_response.status_code >= 400:
            raise NetworkError(
                f"HTTP {init_response.status_code} from {property_name}.reserve-online.net"
            )
        
        # GET calendar endpoint
        calendar_url = f"{base_url}/calendar"
        params = {
            "nights": str(nights),
            "rooms": str(rooms),
            "adults": str(adults),
        }
        if children > 0:
            params["children"] = str(children)
        
        logger.debug(f"Fetching calendar: {calendar_url}")
        
        try:
            cal_response = session.get(
                calendar_url,
                params=params,
                impersonate="chrome",
                timeout=30,
            )
        except Exception as e:
            raise NetworkError(f"Failed to fetch calendar: {e}", cause=e)
        
        # Check for rate limiting
        if cal_response.status_code == 429:
            raise RateLimitError()
        
        # Check for HTTP errors
        if cal_response.status_code >= 400:
            raise NetworkError(f"HTTP {cal_response.status_code} from calendar endpoint")
        
        # Parse HTML response
        return parse_calendar_html(cal_response.text)
        
    finally:
        # Clean up session
        try:
            session.close()
        except:
            pass


def get_property_info(property: str) -> PropertyInfo | SearchError:
    """Get detailed information about a property.
    
    Fetches property metadata including name, description, location,
    contact info, and gallery images.
    
    Args:
        property: Property subdomain (e.g., 'grand-forest', 'portariahotel')
        
    Returns:
        PropertyInfo on success with property details
        SearchError on failure with error_type, message, and details
        
    Example:
        >>> info = get_property_info("grand-forest")
        >>> if info.success:
        ...     print(f"Hotel: {info.name}")
        ...     print(f"Location: {info.location.latitude}, {info.location.longitude}")
        ...     print(f"Phone: {info.phone}")
    """
    # Validate property
    try:
        validated_property = validators.validate_property(property)
    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        return SearchError(
            error_type=SearchError.VALIDATION,
            message=str(e),
            details={"field": e.field} if e.field else None,
        )
    
    # Fetch property info
    try:
        return _fetch_property_info(validated_property)
        
    except NotFoundError as e:
        logger.warning(f"Property not found: {e}")
        return SearchError(
            error_type=SearchError.NOT_FOUND,
            message=str(e),
            details={"property": e.property_name},
        )
    except RateLimitError as e:
        logger.warning(f"Rate limited: {e}")
        return SearchError(
            error_type=SearchError.RATE_LIMIT,
            message=str(e),
        )
    except NetworkError as e:
        logger.error(f"Network error: {e}")
        return SearchError(
            error_type=SearchError.NETWORK,
            message=str(e),
            details={"cause": str(e.cause)} if e.cause else None,
        )
    except ParsingError as e:
        logger.error(f"Parsing error: {e}")
        return SearchError(
            error_type=SearchError.PARSING,
            message=str(e),
            details={"html_snippet": e.html_snippet[:200]} if e.html_snippet else None,
        )


def _fetch_property_info(property_name: str) -> PropertyInfo:
    """Fetch property information from reserve-online.net.
    
    Args:
        property_name: Validated property subdomain
        
    Returns:
        PropertyInfo object
        
    Raises:
        NotFoundError: If property doesn't exist
        RateLimitError: If rate limited
        NetworkError: If connection fails
        ParsingError: If response cannot be parsed
    """
    base_url = f"https://{property_name}.reserve-online.net"
    
    try:
        # Create session with browser impersonation
        session = Session()
        
        # Fetch main page
        logger.debug(f"Fetching main page: {base_url}")
        
        try:
            main_response = session.get(f"{base_url}/", impersonate="chrome", timeout=30)
        except Exception as e:
            raise NetworkError(f"Failed to connect to {property_name}.reserve-online.net", cause=e)
        
        # Check for 404 (property not found)
        if main_response.status_code == 404:
            raise NotFoundError(property_name)
        
        # Check for rate limiting
        if main_response.status_code == 429:
            raise RateLimitError()
        
        # Check for other HTTP errors
        if main_response.status_code >= 400:
            raise NetworkError(
                f"HTTP {main_response.status_code} from {property_name}.reserve-online.net"
            )
        
        main_html = main_response.text
        
        # Fetch /about page (optional)
        about_html = None
        try:
            about_response = session.get(f"{base_url}/about", impersonate="chrome", timeout=30)
            if about_response.status_code == 200:
                about_html = about_response.text
        except:
            pass
        
        # Fetch /contact page (optional)
        contact_html = None
        try:
            contact_response = session.get(f"{base_url}/contact", impersonate="chrome", timeout=30)
            if contact_response.status_code == 200:
                contact_html = contact_response.text
        except:
            pass
        
        # Parse and return property info
        return parse_property_info(
            property_name=property_name,
            main_html=main_html,
            about_html=about_html,
            contact_html=contact_html,
        )
        
    finally:
        # Clean up session
        try:
            session.close()
        except:
            pass

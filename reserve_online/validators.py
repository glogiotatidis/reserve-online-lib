"""Input validation for search parameters."""

import re
from datetime import date
from typing import Any

from reserve_online.exceptions import ValidationError


# Valid property subdomain pattern
PROPERTY_PATTERN = re.compile(r"^[a-z0-9-]+$")

# Valid ISO 639-1 language codes (common ones)
VALID_LANGUAGES = {
    "en", "el", "de", "fr", "es", "it", "pt", "nl", "ru", "zh", "ja", "ko",
    "ar", "tr", "pl", "cs", "sv", "da", "no", "fi", "hu", "ro", "bg", "hr",
    "sk", "sl", "et", "lv", "lt", "uk", "he", "th", "vi", "id", "ms",
}


def validate_property(property_name: str) -> str:
    """Validate property identifier.
    
    Args:
        property_name: Property subdomain to validate
        
    Returns:
        Validated property name (lowercase)
        
    Raises:
        ValidationError: If property name is invalid
    """
    if not property_name:
        raise ValidationError("Property name cannot be empty", field="property")
    
    property_lower = property_name.lower().strip()
    
    if not PROPERTY_PATTERN.match(property_lower):
        raise ValidationError(
            f"Property name '{property_name}' is invalid. "
            "Must contain only lowercase letters, numbers, and hyphens.",
            field="property"
        )
    
    return property_lower


def validate_checkin(checkin: date) -> date:
    """Validate check-in date.
    
    Args:
        checkin: Check-in date to validate
        
    Returns:
        Validated check-in date
        
    Raises:
        ValidationError: If check-in date is in the past
    """
    if not isinstance(checkin, date):
        raise ValidationError(
            f"Check-in must be a date object, got {type(checkin).__name__}",
            field="checkin"
        )
    
    today = date.today()
    if checkin < today:
        raise ValidationError(
            f"Check-in date {checkin} cannot be in the past",
            field="checkin"
        )
    
    return checkin


def validate_nights(nights: int) -> int:
    """Validate number of nights.
    
    Args:
        nights: Number of nights to validate
        
    Returns:
        Validated number of nights
        
    Raises:
        ValidationError: If nights is not positive
    """
    if not isinstance(nights, int):
        raise ValidationError(
            f"Nights must be an integer, got {type(nights).__name__}",
            field="nights"
        )
    
    if nights < 1:
        raise ValidationError(
            f"Number of nights must be at least 1, got {nights}",
            field="nights"
        )
    
    return nights


def validate_rooms(rooms: int) -> int:
    """Validate number of rooms.
    
    Args:
        rooms: Number of rooms to validate
        
    Returns:
        Validated number of rooms
        
    Raises:
        ValidationError: If rooms is not positive
    """
    if not isinstance(rooms, int):
        raise ValidationError(
            f"Rooms must be an integer, got {type(rooms).__name__}",
            field="rooms"
        )
    
    if rooms < 1:
        raise ValidationError(
            f"Number of rooms must be at least 1, got {rooms}",
            field="rooms"
        )
    
    return rooms


def validate_adults(adults: int) -> int:
    """Validate number of adults.
    
    Args:
        adults: Number of adults to validate
        
    Returns:
        Validated number of adults
        
    Raises:
        ValidationError: If adults is not positive
    """
    if not isinstance(adults, int):
        raise ValidationError(
            f"Adults must be an integer, got {type(adults).__name__}",
            field="adults"
        )
    
    if adults < 1:
        raise ValidationError(
            f"At least one adult is required, got {adults}",
            field="adults"
        )
    
    return adults


def validate_children(children: int) -> int:
    """Validate number of children.
    
    Args:
        children: Number of children to validate
        
    Returns:
        Validated number of children
        
    Raises:
        ValidationError: If children is negative
    """
    if not isinstance(children, int):
        raise ValidationError(
            f"Children must be an integer, got {type(children).__name__}",
            field="children"
        )
    
    if children < 0:
        raise ValidationError(
            f"Number of children cannot be negative, got {children}",
            field="children"
        )
    
    return children


def validate_language(language: str) -> str:
    """Validate language code.
    
    Args:
        language: ISO 639-1 language code to validate
        
    Returns:
        Validated language code (lowercase)
        
    Raises:
        ValidationError: If language code is invalid
    """
    if not isinstance(language, str):
        raise ValidationError(
            f"Language must be a string, got {type(language).__name__}",
            field="language"
        )
    
    lang_lower = language.lower().strip()
    
    if len(lang_lower) != 2:
        raise ValidationError(
            f"Language code must be 2 characters (ISO 639-1), got '{language}'",
            field="language"
        )
    
    if lang_lower not in VALID_LANGUAGES:
        raise ValidationError(
            f"Unknown language code '{language}'",
            field="language"
        )
    
    return lang_lower


def validate_search_params(
    property_name: str,
    checkin: date,
    nights: int,
    rooms: int,
    adults: int,
    children: int,
    language: str,
) -> dict[str, Any]:
    """Validate all search parameters.
    
    Args:
        property_name: Property subdomain
        checkin: Check-in date
        nights: Number of nights
        rooms: Number of rooms
        adults: Number of adults
        children: Number of children
        language: Language code
        
    Returns:
        Dictionary of validated parameters
        
    Raises:
        ValidationError: If any parameter is invalid
    """
    return {
        "property": validate_property(property_name),
        "checkin": validate_checkin(checkin),
        "nights": validate_nights(nights),
        "rooms": validate_rooms(rooms),
        "adults": validate_adults(adults),
        "children": validate_children(children),
        "language": validate_language(language),
    }

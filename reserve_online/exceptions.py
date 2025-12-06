"""Custom exceptions for reserve-online library."""


class ReserveOnlineError(Exception):
    """Base exception for reserve-online library."""
    pass


class ValidationError(ReserveOnlineError):
    """Raised when input validation fails."""
    
    def __init__(self, message: str, field: str | None = None):
        self.field = field
        super().__init__(message)


class NetworkError(ReserveOnlineError):
    """Raised when network communication fails."""
    
    def __init__(self, message: str, cause: Exception | None = None):
        self.cause = cause
        super().__init__(message)


class NotFoundError(ReserveOnlineError):
    """Raised when property is not found."""
    
    def __init__(self, property_name: str):
        self.property_name = property_name
        super().__init__(f"Property '{property_name}' not found")


class RateLimitError(ReserveOnlineError):
    """Raised when rate limited by the server."""
    
    def __init__(self, message: str = "Rate limited by server. Try again later."):
        super().__init__(message)


class ParsingError(ReserveOnlineError):
    """Raised when HTML parsing fails."""
    
    def __init__(self, message: str, html_snippet: str | None = None):
        self.html_snippet = html_snippet
        super().__init__(message)

"""Command-line interface for reserve-online search."""

import json
import sys
from datetime import datetime, date

import click

from reserve_online.client import search, search_calendar, get_property_info
from reserve_online.models import SearchResult, SearchError, CalendarResult, PropertyInfo


# Exit codes
EXIT_SUCCESS = 0
EXIT_VALIDATION = 1
EXIT_NETWORK = 2
EXIT_NOT_FOUND = 3
EXIT_RATE_LIMIT = 4
EXIT_PARSING = 5


def get_exit_code(error_type: str) -> int:
    """Get exit code for error type."""
    return {
        SearchError.VALIDATION: EXIT_VALIDATION,
        SearchError.NETWORK: EXIT_NETWORK,
        SearchError.NOT_FOUND: EXIT_NOT_FOUND,
        SearchError.RATE_LIMIT: EXIT_RATE_LIMIT,
        SearchError.PARSING: EXIT_PARSING,
    }.get(error_type, 1)


@click.group()
@click.version_option(version="1.0.0", prog_name="reserve-online")
def main():
    """Search for room availability on reserve-online.net properties."""
    pass


@main.command()
@click.option(
    "--property", "-p",
    required=True,
    help="Property subdomain (e.g., grand-forest, portariahotel)"
)
@click.option(
    "--checkin", "-c",
    required=True,
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="Check-in date (YYYY-MM-DD)"
)
@click.option(
    "--nights", "-n",
    required=True,
    type=int,
    help="Number of nights"
)
@click.option(
    "--rooms", "-r",
    default=1,
    type=int,
    help="Number of rooms (default: 1)"
)
@click.option(
    "--adults", "-a",
    default=2,
    type=int,
    help="Number of adults (default: 2)"
)
@click.option(
    "--children",
    default=0,
    type=int,
    help="Number of children (default: 0)"
)
@click.option(
    "--language", "-l",
    default="en",
    help="Language code (default: en)"
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    help="Output file path (default: stdout)"
)
@click.option(
    "--pretty",
    is_flag=True,
    help="Pretty-print JSON output"
)
def search_cmd(property, checkin, nights, rooms, adults, children, language, output, pretty):
    """Search for available rooms.
    
    Examples:
    
        reserve-online search -p grand-forest -c 2026-01-02 -n 3
        
        reserve-online search -p portariahotel -c 2025-12-10 -n 1 -a 2 --pretty
        
        reserve-online search -p grand-forest -c 2026-01-02 -n 3 -o results.json
    """
    # Convert datetime to date
    checkin_date = checkin.date()
    
    # Execute search
    result = search(
        property=property,
        checkin=checkin_date,
        nights=nights,
        rooms=rooms,
        adults=adults,
        children=children,
        language=language,
    )
    
    # Convert to dict for JSON output
    data = result.to_dict()
    
    # Format JSON
    if pretty:
        json_output = json.dumps(data, indent=2, default=str)
    else:
        json_output = json.dumps(data, default=str)
    
    # Output
    if output:
        with open(output, 'w') as f:
            f.write(json_output)
            f.write('\n')
        click.echo(f"Results written to {output}", err=True)
    else:
        click.echo(json_output)
    
    # Exit code based on result
    if isinstance(result, SearchError):
        sys.exit(get_exit_code(result.error_type))
    else:
        sys.exit(EXIT_SUCCESS)


@main.command()
@click.option(
    "--property", "-p",
    required=True,
    help="Property subdomain (e.g., grand-forest, portariahotel)"
)
@click.option(
    "--nights", "-n",
    required=True,
    type=int,
    help="Number of nights"
)
@click.option(
    "--rooms", "-r",
    default=1,
    type=int,
    help="Number of rooms (default: 1)"
)
@click.option(
    "--adults", "-a",
    default=2,
    type=int,
    help="Number of adults (default: 2)"
)
@click.option(
    "--children",
    default=0,
    type=int,
    help="Number of children (default: 0)"
)
@click.option(
    "--start-date", "-s",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="Start date for availability check (YYYY-MM-DD). Required for future dates beyond ~31 days."
)
@click.option(
    "--end-date", "-e",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="End date for availability check (YYYY-MM-DD). Used with --start-date."
)
@click.option(
    "--flexible", "-f",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="Show ±5 days around this date (YYYY-MM-DD)"
)
@click.option(
    "--flexible-days",
    default=5,
    type=int,
    help="Number of days before/after for flexible search (default: 5)"
)
@click.option(
    "--month", "-m",
    type=str,
    help="Search full month (YYYY-MM format, e.g., 2026-05)"
)
@click.option(
    "--cheapest",
    is_flag=True,
    help="Show only the cheapest available date"
)
@click.option(
    "--available-only",
    is_flag=True,
    help="Show only available dates"
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    help="Output file path (default: stdout)"
)
@click.option(
    "--pretty",
    is_flag=True,
    help="Pretty-print JSON output"
)
def calendar(property, nights, rooms, adults, children, start_date, end_date, flexible, flexible_days, month, cheapest, available_only, output, pretty):
    """Get calendar availability with flexible dates.
    
    By default shows ~31 days from today. For future dates, use --month
    or --start-date/--end-date.
    
    Examples:
    
        # Get calendar for next ~31 days (fast)
        reserve-online calendar -p grand-forest -n 2
        
        # Check a full month
        reserve-online calendar -p grand-forest -n 2 -m 2026-05
        
        # Check specific date range
        reserve-online calendar -p grand-forest -n 2 -s 2026-05-10 -e 2026-05-20
        
        # Show ±5 days around a date
        reserve-online calendar -p grand-forest -n 2 --flexible 2025-12-15
        
        # Find the cheapest date in a month
        reserve-online calendar -p grand-forest -n 2 -m 2026-05 --cheapest
        
        # Show only available dates
        reserve-online calendar -p grand-forest -n 2 --available-only
    """
    # Convert datetime to date if provided
    start_date_val = start_date.date() if start_date else None
    end_date_val = end_date.date() if end_date else None
    
    # If month is specified, calculate start and end dates for that month
    if month:
        try:
            year, mon = map(int, month.split('-'))
            import calendar as cal_module
            last_day = cal_module.monthrange(year, mon)[1]
            # Use month dates unless explicitly overridden
            if not start_date_val:
                start_date_val = date(year, mon, 1)
            if not end_date_val:
                end_date_val = date(year, mon, last_day)
        except ValueError:
            click.echo(f"Invalid month format: {month}. Use YYYY-MM.", err=True)
            sys.exit(EXIT_VALIDATION)
    
    # Execute calendar search
    result = search_calendar(
        property=property,
        nights=nights,
        rooms=rooms,
        adults=adults,
        children=children,
        start_date=start_date_val,
        end_date=end_date_val,
    )
    
    # Handle error
    if isinstance(result, SearchError):
        data = result.to_dict()
        if pretty:
            json_output = json.dumps(data, indent=2, default=str)
        else:
            json_output = json.dumps(data, default=str)
        
        if output:
            with open(output, 'w') as f:
                f.write(json_output)
                f.write('\n')
        else:
            click.echo(json_output)
        
        sys.exit(get_exit_code(result.error_type))
    
    # Apply filters
    dates = result.dates
    
    if flexible:
        target_date = flexible.date()
        dates = [d for d in dates if abs((d.date - target_date).days) <= flexible_days]
    
    if month:
        try:
            year, mon = map(int, month.split('-'))
            dates = [d for d in dates if d.date.year == year and d.date.month == mon]
        except ValueError:
            click.echo(f"Invalid month format: {month}. Use YYYY-MM.", err=True)
            sys.exit(EXIT_VALIDATION)
    
    if available_only:
        dates = [d for d in dates if d.available]
    
    if cheapest:
        available_with_price = [d for d in dates if d.available and d.price is not None]
        if available_with_price:
            cheapest_date = min(available_with_price, key=lambda d: d.price)
            dates = [cheapest_date]
        else:
            dates = []
    
    # Build output
    output_data = {
        "success": True,
        "dates": [d.to_dict() for d in dates],
        "property": result.property,
        "search_params": result.search_params,
        "searched_at": result.searched_at.isoformat(),
        "total_dates": len(dates),
        "available_dates": sum(1 for d in dates if d.available),
    }
    
    # Format JSON
    if pretty:
        json_output = json.dumps(output_data, indent=2, default=str)
    else:
        json_output = json.dumps(output_data, default=str)
    
    # Output
    if output:
        with open(output, 'w') as f:
            f.write(json_output)
            f.write('\n')
        click.echo(f"Results written to {output}", err=True)
    else:
        click.echo(json_output)
    
    sys.exit(EXIT_SUCCESS)


@main.command()
@click.option(
    "--property", "-p",
    required=True,
    help="Property subdomain (e.g., grand-forest, portariahotel)"
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    help="Output file path (default: stdout)"
)
@click.option(
    "--pretty",
    is_flag=True,
    help="Pretty-print JSON output"
)
def info(property, output, pretty):
    """Get property information.
    
    Fetches hotel metadata including name, description, location,
    contact details, and gallery images.
    
    Examples:
    
        # Get property info
        reserve-online info -p grand-forest
        
        # Pretty print
        reserve-online info -p portariahotel --pretty
        
        # Save to file
        reserve-online info -p grand-forest -o hotel-info.json
    """
    # Execute property info fetch
    result = get_property_info(property=property)
    
    # Handle error
    if isinstance(result, SearchError):
        data = result.to_dict()
        if pretty:
            json_output = json.dumps(data, indent=2, default=str)
        else:
            json_output = json.dumps(data, default=str)
        
        if output:
            with open(output, 'w') as f:
                f.write(json_output)
                f.write('\n')
        else:
            click.echo(json_output)
        
        sys.exit(get_exit_code(result.error_type))
    
    # Build output
    output_data = result.to_dict()
    
    # Format JSON
    if pretty:
        json_output = json.dumps(output_data, indent=2, default=str)
    else:
        json_output = json.dumps(output_data, default=str)
    
    # Output
    if output:
        with open(output, 'w') as f:
            f.write(json_output)
            f.write('\n')
        click.echo(f"Results written to {output}", err=True)
    else:
        click.echo(json_output)
    
    sys.exit(EXIT_SUCCESS)


if __name__ == "__main__":
    main()

"""
utils/formatters.py - Output formatting for CLI display of results

This module provides functions to format parsed logs, aggregated data, 
and statistical outputs in a user-friendly manner suitable for terminal display.
"""

import sys
from typing import Any, Dict, List, Optional, Union
from datetime import datetime


# ANSI color codes with fallback detection
class Colors:
    """ANSI color codes with automatic platform detection."""
    
    # Platform detection
    _is_windows = sys.platform.startswith('win') and not ('TERM' in str(sys.stdout.encoding) or 'CONSOLE' in str(sys.stdin))
    
    if _is_windows:
        import ctypes
        try:
            kernel32 = ctypes.windll.kernel32
            ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 
                                   kernel32.GetStdHandle(-11) | ENABLE_VIRTUAL_TERMINAL_PROCESSING)
        except Exception:
            pass
    
    # Color codes
    RESET = '\033[0m'
    
    BOLD = '\033[1m'
    DIM = '\033[2m'
    
    COLORS = {
        'reset': RESET,
        'bold': BOLD,
        'dim': DIM,
        'black': '\033[30m',
        'red': '\033[31m',
        'green': '\033[32m',
        'yellow': '\033[33m',
        'blue': '\033[34m',
        'purple': '\033[35m',
        'cyan': '\033[36m',
        'white': '\033[37m',
    }
    
    @classmethod
    def is_enabled(cls) -> bool:
        """Check if color output should be enabled."""
        return not cls._is_windows or sys.stdout.isatty()


def format_timestamp(timestamp_str: str, fmt: str = '%Y-%m-%d %H:%M:%S') -> str:
    """Format a timestamp string to the specified format.
    
    Args:
        timestamp_str: ISO 8601 formatted timestamp or similar
        fmt: Output date/time format (default: YYYY-MM-DD HH:MM:SS)
        
    Returns:
        Formatted datetime string, or original if parsing fails
    """
    try:
        dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        return dt.strftime(fmt).rstrip('+00:00')
    except (ValueError, TypeError):
        # Return as-is if not a valid timestamp
        return str(timestamp_str)


def format_log_level(level: str, default_color: bool = True) -> tuple[str, str]:
    """Format log level with appropriate color.
    
    Args:
        level: Log level string (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        default_color: Whether to use colors by default
        
    Returns:
        Tuple of formatted text and ANSI escape code for reset
    """
    if not Colors.is_enabled() or not default_color:
        return f"[{level}]", ""
    
    level_upper = level.upper().strip()
    
    color_map = {
        'DEBUG': (Colors.COLORS['dim'], ''),
        'INFO': (Colors.COLORS['blue'], ''),
        'WARNING': (Colors.COLORS['yellow'], Colors.COLORS['reset']),
        'ERROR': (Colors.COLORS['red'], Colors.COLORS['reset']),
        'CRITICAL': (Colors.COLORS['bold'] + Colors.COLORS['red'], 
                     Colors.COLORS['reset']),
    }
    
    color, reset = color_map.get(level_upper, ('', ''))
    return f"{color}[{level}]{reset}", ""


def truncate_string(text: str, max_length: int = 80, suffix: str = '...') -> str:
    """Truncate a string to maximum length with optional suffix.
    
    Args:
        text: String to truncate
        max_length: Maximum length before truncation (default: 80)
        suffix: Suffix appended when truncated (default: '...')
        
    Returns:
        Truncated or original string
    """
    if len(text) <= max_length:
        return text
    
    # Find last space to truncate at word boundary
    truncation_point = max_length - len(suffix)
    for i in range(truncation_point, 0, -1):
        if ' ' in text[:i]:
            return text[:text.rfind(' ', 0, i)] + suffix
    
    # No space found, truncate at limit
    return text[:max_length] + suffix


def format_log_entry(entry: Dict[str, Any], verbose: bool = False) -> str:
    """Format a single parsed log entry for display.
    
    Args:
        entry: Dictionary containing parsed log fields
        verbose: Whether to include additional details
        
    Returns:
        Formatted string representation of the log entry
    """
    # Basic format (always shown)
    level_color, reset = format_log_level(entry.get('level', 'INFO'), True)
    
    timestamp = format_timestamp(
        str(entry.get('timestamp', '')), 
        '%Y-%m-%d %H:%M:%S' if entry.get('is_datetime') else None
    )
    
    # Build basic output
    lines = []
    prefix = f"{level_color}{reset}" + level
    
    if verbose:
        # Include additional metadata in verbose mode
        extra_fields = [
            ('source', entry.get('source')),
            ('file', entry.get('filename')),
            ('line', str(entry.get('lineno'))),
            ('thread', str(entry.get('thread_id'))),
            ('process', str(entry.get('pid'))),
        ]
        
        extra_parts = []
        for field_name, value in extra_fields:
            if value is not None and value != '':
                formatted_value = truncate_string(str(value), 30)
                extra_parts.append(f"{field_name.upper()}: {formatted_value}")
        
        if extra_parts:
            lines.append('')
            lines.append('  Metadata:')
            for part in extra_parts:
                lines.append(f'    • {part}')
    
    # Main message line
    message = entry.get('message', '') or ''
    truncated_message = truncate_string(message, max_length=200) if verbose else message
    
    output_lines = [f"{prefix} [{timestamp}] {truncated_message}{reset}", ""]
    
    return '\n'.join(output_lines).rstrip()


def format_table(headers: List[str], rows: List[List[Any]], 
                 column_widths: Optional[List[int]] = None,
                 separator: str = '|') -> str:
    """Format data as an ASCII table.
    
    Args:
        headers: Column header names
        rows: Data rows (each row is a list of values)
        column_widths: Pre-calculated widths for each column (optional)
        separator: Character to separate columns
        
    Returns:
        Formatted string representation of the table
    """
    if not headers or not rows:
        return ''
    
    # Calculate column widths
    if column_widths is None:
        widths = []
        for i, header in enumerate(headers):
            max_width = len(str(header))
            
            # Find maximum width across all rows
            for row in rows:
                cell_value = str(row[i]) if i < len(row) else ''
                max_width = max(max_width, len(cell_value))
            
            widths.append(min(max_width + 2, 50))  # Cap at 50 chars
    
    # Build header line
    lines = []
    
    # Header row with separator
    header_row = [str(h).ljust(widths[i]) for i, h in enumerate(headers)]
    lines.append(separator.join(header_row))
    lines.append('-' * len(lines[-1]))
    
    # Data rows
    for row in rows:
        formatted_row = []
        for i, value in enumerate(row):
            cell_value = str(value) if value is not None else ''
            truncated = truncate_string(cell_value, widths[i])
            formatted_row.append(truncated.ljust(widths[i]))
        
        lines.append(separator.join(formatted_row))
    
    # Add separator after last row
    lines.append('-' * len(lines[-2]))
    
    return '\n'.join(lines)


def format_statistics(stats: Dict[str, Any]) -> str:
    """Format statistical summary data for display.
    
    Args:
        stats: Dictionary containing various statistics
        
    Returns:
        Formatted string with all statistics
    """
    lines = []
    
    # Title
    title_color = Colors.COLORS['bold'] + Colors.COLORS['cyan']
    reset = Colors.RESET
    
    if 'title' in stats and stats['title']:
        lines.append(f"{title_color}{stats['title']}")
        lines.append('-' * len(stats['title']))
    
    # Group related statistics together
    groups = {
        'counts': ['total', 'unique_ips', 'unique_users'],
        'time_range': ['start_time', 'end_time', 'duration'],
        'levels': ['debug_count', 'info_count', 'warning_count', 
                   'error_count', 'critical_count'],
        'top_entries': ['most_common_message', 'least_common_source'],
    }
    
    for group_name, keys in groups.items():
        if not any(stats.get(key) is not None for key in keys):
            continue
        
        lines.append('')
        lines.append(f"{Colors.BOLD}{group_name.upper()}:")
        
        for key in keys:
            value = stats.get(key)
            if value is None:
                continue
            
            # Format different types of values appropriately
            if isinstance(value, (int, float)):
                formatted_value = f"{value:,}"
                unit = ''
                
                # Add units where appropriate
                if key == 'total':
                    unit = ' entries'
                elif key in ['debug_count', 'info_count', 'warning_count']:
                    unit = ' DEBUG|INFO|WARN messages'
                elif key in ['error_count', 'critical_count']:
                    unit = ' ERROR|CRITICAL messages'
                
                lines.append(f"  {key}: {formatted_value}{unit}")
            elif isinstance(value, str):
                truncated = truncate_string(str(value), max_length=60) if len(value) > 60 else value
                lines.append(f"  • {truncated}")
    
    # Add percentage breakdown for levels if available
    total_count = stats.get('total', 1) or 1
    
    level_colors = {
        'debug': Colors.COLORS['dim'],
        'info': Colors.COLORS['blue'],
        'warning': Colors.COLORS['yellow'],
        'error': Colors.COLORS['red'],
        'critical': Colors.COLORS['bold'] + Colors.COLORS['red'],
    }
    
    if any(stats.get(f'{key}_count') is not None for key in ['debug', 'info', 'warning', 'error']):
        lines.append('')
        lines.append(Colors.BOLD + 'Level Distribution:')
        
        level_data = [
            ('DEBUG', stats.get('debug_count', 0)),
            ('INFO', stats.get('info_count', 0)),
            ('WARNING', stats.get('warning_count', 0)),
            ('ERROR', stats.get('error_count', 0)),
            ('CRITICAL', stats.get('critical_count', 0)),
        ]
        
        for level, count in level_data:
            if count == 0:
                continue
                
            color = level_colors.get(level.lower(), '')
            percentage = (count / total_count) * 100
            
            lines.append(f"    {color}{level}:")
            lines.append(f"      Count: {count:,} ({percentage:.1f}%){reset}")
    
    # Footer with timestamp if available
    if 'generated_at' in stats and stats['generated_at']:
        generated = format_timestamp(stats['generated_at'])
        footer_color = Colors.COLORS['dim']
        lines.append('')
        lines.append(f"{footer_color}Report generated at {generated}{reset}")
    
    return '\n'.join(lines).rstrip()


def format_progress(current: int, total: int, description: str = '', 
                   bar_length: int = 40) -> str:
    """Format a progress indicator.
    
    Args:
        current: Current count/position
        total: Total count/position
        description: Optional text to display alongside the bar
        bar_length: Length of the progress bar
        
    Returns:
        Formatted string with progress bar and statistics
    """
    if total == 0:
        return f"Processing... {description}"
    
    percentage = (current / total) * 100
    filled = int(bar_length * current // max(total, 1))
    empty = bar_length - filled
    
    # Use different colors for filled vs empty portions
    if Colors.is_enabled():
        filled_bar = Colors.COLORS['green'] + '=' * filled
        empty_bar = '-' * empty
    else:
        filled_bar = '>' * filled
        empty_bar = '.' * empty
    
    bar = f"[{filled_bar}{empty_bar}]"
    
    output_parts = [bar]
    
    if description:
        truncated_desc = truncate_string(description, max_length=50)
        output_parts.append(f" {truncated_desc}")
    
    stats_str = f"{current}/{total} ({percentage:.1f}%)"
    output_parts.append(stats_str)
    
    return ' '.join(output_parts).rstrip()


def format_error_summary(errors: List[Dict[str, Any]]) -> str:
    """Format a summary of errors found during processing.
    
    Args:
        errors: List of error dictionaries with details
        
    Returns:
        Formatted string showing error summary and samples
    """
    if not errors:
        return ''
    
    lines = []
    
    # Header
    header_color = Colors.COLORS['bold'] + Colors.COLORS['red']
    reset = Colors.RESET
    
    total_errors = len(errors)
    unique_messages = set(e.get('message', '') for e in errors)
    
    lines.append(f"{header_color}Error Summary{reset}")
    lines.append('-' * 40)
    lines.append(f"Total Errors: {total_errors:,}")
    lines.append(f"Unique Messages: {len(unique_messages)}")
    lines.append('')
    
    # Group errors by message type
    error_groups = {}
    for error in errors:
        msg_key = truncate_string(str(error.get('message', '')), max_length=50)
        if msg_key not in error_groups:
            error_groups[msg_key] = []
        error_groups[msg_key].append(error)
    
    # Display each group with sample details
    for i, (msg, samples) in enumerate(sorted(error_groups.items()), 1):
        lines.append(f"{Colors.BOLD}{i}. {reset}")
        lines.append(f"   Message: {truncate_string(msg, max_length=80)}")
        
        # Show count and some sample details
        if Colors.is_enabled():
            color = Colors.COLORS['dim']
        else:
            color = ''
        
        samples_str = f"{len(samples):,} occurrences"
        lines.append(f"   {color}{samples_str}{reset}")
        
        # Show first 2 sample details (truncate after)
        for j, sample in enumerate(sorted(samples)[:2]):
            if Colors.is_enabled():
                detail_color = Colors.COLORS['yellow'] + Colors.BOLD
            else:
                detail_color = ''
            
            lines.append(f"   {detail_color}{reset}  - {sample.get('source',
"""Query commands for aggregated log data via SQLite database."""

import sqlite3
from datetime import datetime
from typing import Optional, List, Dict, Any
import click


def get_connection(db_path: str) -> sqlite3.Connection:
    """Get or create database connection with proper settings."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # Enable dictionary-like access to rows
    return conn


def execute_query(conn, query: str, params: Optional[Dict[str, Any]] = None):
    """Safely execute a SQL query with parameters."""
    cursor = conn.cursor()
    try:
        if params:
            cursor.execute(query, tuple(params.values()))
        else:
            cursor.execute(query)
        
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))
        return results
    except sqlite3.Error as e:
        raise click.ClickException(f"Database query error: {str(e)}")


def format_timestamp(ts_str) -> str:
    """Format ISO timestamp to readable datetime string."""
    try:
        dt = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except (ValueError, TypeError):
        return ts_str


def query_by_level(conn, level: str) -> List[Dict[str, Any]]:
    """Query logs filtered by log level."""
    if not level or level.lower() == 'all':
        # Return all levels with counts
        query = '''
            SELECT 
                COALESCE(level, 'UNKNOWN') as level,
                COUNT(*) as count
            FROM parsed_logs
            GROUP BY level
            ORDER BY count DESC
        '''
        return execute_query(conn, query)
    else:
        # Filter by specific level
        query = '''
            SELECT 
                timestamp,
                source,
                message,
                log_level as level
            FROM parsed_logs
            WHERE COALESCE(log_level, 'UNKNOWN') = ?
            ORDER BY timestamp DESC
            LIMIT 100
        '''
        return execute_query(conn, query, {'level': level.upper()})


def query_by_date_range(
    conn, 
    start_date: str, 
    end_date: str,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """Query logs within a date range."""
    # Parse dates (accept YYYY-MM-DD format)
    try:
        start_dt = datetime.strptime(start_date.split()[0], '%Y-%m-%d') if ' ' in start_date else datetime.fromisoformat(start_date.replace('Z', '+00:00'))
        end_dt = datetime.strptime(end_date.split()[0], '%Y-%m-%d') if ' ' in end_date else datetime.fromisoformat(end_date.replace('Z', '+00:00'))
    except (ValueError, TypeError):
        raise click.ClickException("Invalid date format. Use YYYY-MM-DD or ISO 8601.")

    query = '''
        SELECT 
            timestamp,
            source,
            message,
            log_level as level
        FROM parsed_logs
        WHERE datetime(timestamp) BETWEEN ? AND ?
        ORDER BY timestamp DESC
        LIMIT ?
    '''
    return execute_query(conn, query, (start_dt.isoformat(), end_dt.isoformat(), limit))


def query_by_source(conn, source: str) -> List[Dict[str, Any]]:
    """Query logs filtered by source component."""
    if not source or source.lower() == 'all':
        # Return all sources with counts
        query = '''
            SELECT 
                COALESCE(source, 'UNKNOWN') as source,
                COUNT(*) as count
            FROM parsed_logs
            GROUP BY source
            ORDER BY count DESC
        '''
        return execute_query(conn, query)
    else:
        # Filter by specific source
        query = '''
            SELECT 
                timestamp,
                source,
                message,
                log_level as level
            FROM parsed_logs
            WHERE COALESCE(source, 'UNKNOWN') LIKE ?
            ORDER BY timestamp DESC
            LIMIT 100
        '''
        return execute_query(conn, query, {'source': f'%{source}%'})


def query_by_keyword(conn, keyword: str) -> List[Dict[str, Any]]:
    """Query logs containing a specific keyword in message."""
    if not keyword or keyword.lower() == 'empty':
        # Return all entries with counts per source
        query = '''
            SELECT 
                COALESCE(source, 'UNKNOWN') as source,
                COUNT(*) as count
            FROM parsed_logs
            GROUP BY source
            ORDER BY count DESC
        '''
        return execute_query(conn, query)
    else:
        # Search in message field (case-insensitive partial match)
        keyword_escaped = keyword.replace('%', '%%').replace('_', '\\%')
        query = f'''
            SELECT 
                timestamp,
                source,
                SUBSTR(message, 1, 200) as truncated_message,
                log_level as level
            FROM parsed_logs
            WHERE LOWER(COALESCE(message, '')) LIKE ? ESCAPE '\\'
            ORDER BY timestamp DESC
            LIMIT 50
        '''
        return execute_query(conn, query, {'keyword': f'%{keyword_escaped}%'})


def get_statistics(conn) -> Dict[str, Any]:
    """Get overall statistics about the log database."""
    stats = {}

    # Total count
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as total FROM parsed_logs")
    stats['total_entries'] = cursor.fetchone()['total']

    # Date range
    cursor.execute("""
        SELECT 
            MIN(datetime(timestamp)) as earliest,
            MAX(datetime(timestamp)) as latest
        FROM parsed_logs
    """)
    row = cursor.fetchone()
    stats['earliest_timestamp'] = format_timestamp(row['earliest']) if row['earliest'] else None
    stats['latest_timestamp'] = format_timestamp(row['latest']) if row['latest'] else None

    # Level distribution
    query = '''
        SELECT 
            COALESCE(level, 'UNKNOWN') as level,
            COUNT(*) as count
        FROM parsed_logs
        GROUP BY level
        ORDER BY count DESC
    '''
    cursor.execute(query)
    stats['level_distribution'] = {row['level']: row['count'] for row in cursor.fetchall()}

    # Source distribution
    query = '''
        SELECT 
            COALESCE(source, 'UNKNOWN') as source,
            COUNT(*) as count
        FROM parsed_logs
        GROUP BY source
        ORDER BY count DESC
    '''
    cursor.execute(query)
    stats['source_distribution'] = {row['source']: row['count'] for row in cursor.fetchall()}

    # Top error messages (if any errors exist)
    query = f'''
        SELECT 
            SUBSTR(message, 1, 200) as message_preview,
            COUNT(*) as occurrences
        FROM parsed_logs
        WHERE COALESCE(log_level, 'UNKNOWN') IN ('ERROR', 'CRITICAL', 'FATAL')
        GROUP BY message
        ORDER BY occurrences DESC
        LIMIT 5
    '''
    cursor.execute(query)
    stats['top_errors'] = [dict(zip([desc[0] for desc in cursor.description], row)) 
                          for row in cursor.fetchall()]

    return stats


@click.group()
def query_group():
    """Query aggregated log data from SQLite database."""
    pass


@query_group.command('stats')
def show_stats(db_path: str = None):
    """Display overall statistics about the parsed logs."""
    if not db_path:
        raise click.ClickException("No database path specified. Use --db or set DB_PATH environment variable.")

    try:
        conn = get_connection(db_path)
        stats = get_statistics(conn)
        
        print("=" * 60)
        print("LOG DATABASE STATISTICS")
        print("=" * 60)
        print(f"\nTotal Log Entries: {stats['total_entries']:,}")
        print(f"Date Range: {stats.get('earliest_timestamp', 'N/A')} to {stats.get('latest_timestamp', 'N/A')}")
        
        if stats['level_distribution']:
            print("\n--- Level Distribution ---")
            for level, count in sorted(stats['level_distribution'].items(), key=lambda x: -x[1]):
                bar = "█" * min(count // 50, 40)
                print(f"{level:>12}: {bar} ({count:,})")

        if stats['source_distribution']:
            print("\n--- Source Distribution ---")
            for source, count in sorted(stats['source_distribution'].items(), key=lambda x: -x[1]):
                bar = "█" * min(count // 50, 40)
                print(f"{source:>20}: {bar} ({count:,})")

        if stats.get('top_errors'):
            print("\n--- Top Error Messages ---")
            for error in stats['top_errors']:
                preview = error['message_preview'][:150] + "..." if len(error['message_preview']) > 150 else error['message_preview']
                print(f"  [{error['occurrences']}x] {preview}")

        conn.close()
    except sqlite3.Error as e:
        raise click.ClickException(f"Database error: {str(e)}")


@query_group.command('level')
@click.argument('level', default='all', required=False)
@click.option('--limit', '-l', type=int, default=100, help='Limit number of results (default: 100)')
def logs_by_level(level: str, limit: int):
    """Display log entries filtered by level."""
    db_path = click.get_current_context().obj.db_path if hasattr(click.get_current_context(), 'obj') else None
    
    # Use default database path from config or environment
    import os
    from pathlib import Path
    CONFIG_DIR = Path.home() / '.logparser' / 'data'
    DEFAULT_DB = (CONFIG_DIR / 'logs.sqlite').resolve() if not db_path else db_path

    conn = get_connection(DEFAULT_DB)
    
    try:
        results = query_by_level(conn, level)
        
        print(f"--- Logs with Level '{level}' ---")
        print(f"Showing {len(results)} of approximately 100 entries\n")
        
        for entry in results[:limit]:
            timestamp_str = format_timestamp(entry['timestamp']) if entry.get('timestamp') else 'N/A'
            level_display = entry.get('level', 'UNKNOWN').upper()
            
            print(f"[{timestamp_str}] [{level_display:<10}] {entry.get('source', 'unknown'):25} |")
            message = entry.get('message', '')[:80] if entry.get('message') else ''
            if len(message) > 80:
                message += "..."
            print(f"    {message}")
        
        conn.close()
    except sqlite3.Error as e:
        raise click.ClickException(f"Database error: {str(e)}")


@query_group.command('date')
@click.argument('start_date', required=False)
@click.argument('end_date', required=False)
@click.option('--limit', '-l', type=int, default=50, help='Limit number of results (default: 50)')
def logs_by_date(start_date: str = None, end_date: str = None, limit: int = 50):
    """Display log entries within a date range."""
    db_path = click.get_current_context().obj.db_path if hasattr(click.get_current_context(), 'obj') else None
    
    import os
    from pathlib import Path
    CONFIG_DIR = Path.home() / '.logparser' / 'data'
    DEFAULT_DB = (CONFIG_DIR / 'logs.sqlite').resolve() if not db_path else db_path

    conn = get_connection(DEFAULT_DB)
    
    try:
        # Default to last 7 days if no dates provided
        now = datetime.now()
        end_dt = now.replace(hour=23, minute=59, second=59)
        
        if start_date and end_date:
            query_results = query_by_date_range(conn, start_date, end_date, limit)
        else:
            # Query last 7 days by default
            seven_days_ago = (now - datetime.timedelta(days=7)).isoformat()
            query_results = query_by_date_range(conn, seven_days_ago, end_dt.isoformat(), limit)

        print(f"--- Logs from {start_date or 'last 7 days'} to {end_date or now.strftime('%Y-%m-%d')} ---")
        print(f"\nShowing {len(query
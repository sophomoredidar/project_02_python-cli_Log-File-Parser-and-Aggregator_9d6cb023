"""CLI commands for aggregating parsed logs into various reports."""

import click
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from data.storage import DatabaseManager
from data.models import LogEntry, AggregatedMetrics


class AggregateCommand:
    """Handles aggregation of log data into comprehensive reports."""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def generate_summary_report(self) -> Dict[str, Any]:
        """Generate a high-level summary report with key metrics."""
        query = """
            SELECT 
                COUNT(*) as total_entries,
                MIN(timestamp) as first_entry,
                MAX(timestamp) as last_entry,
                AVG(duration_ms) as avg_duration,
                SUM(errors) as total_errors,
                (SUM(errors)::float / NULLIF(COUNT(*), 0)) * 100 as error_rate_percent
            FROM logs;
        """
        
        result = self.db.execute_query(query)[0]
        
        return {
            'total_entries': int(result[0]),
            'time_range': str(result[1]) if result[1] else None,
            'avg_duration_ms': float(result[2]) if result[2] else 0.0,
            'total_errors': int(result[3]),
            'error_rate_percent': round(float(result[4]), 2) if result[4] else 0.0
        }
    
    def generate_time_series_report(self, 
                                   granularity: str = 'hour',
                                   days_back: int = 7) -> List[Dict[str, Any]]:
        """Generate time-based statistics report."""
        
        now = datetime.now()
        start_date = (now - timedelta(days=days_back)).isoformat() + "Z"
        
        granularity_map = {
            'minute': '%Y-%m-%d %H:%M',
            'hour': '%Y-%m-%d %H:00',
            'day': '%Y-%m-%d'
        }
        
        query = f"""
            SELECT 
                strftime('{granularity_map.get(granularity, granularity)}', timestamp) as period,
                COUNT(*) as count,
                SUM(errors) as errors,
                AVG(duration_ms) as avg_duration
            FROM logs
            WHERE timestamp >= datetime('{start_date}')
            GROUP BY period
            ORDER BY period;
        """
        
        return self.db.execute_query(query)
    
    def generate_level_distribution_report(self) -> Dict[str, int]:
        """Generate report showing log level distribution."""
        query = "SELECT level, COUNT(*) as count FROM logs GROUP BY level;"
        results = {row[0]: row[1] for row in self.db.execute_query(query)}
        
        # Add zero counts for missing levels
        all_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        for level in all_levels:
            if level not in results:
                results[level] = 0
        
        return dict(sorted(results.items()))
    
    def generate_source_report(self) -> List[Dict[str, Any]]:
        """Generate report showing logs by source/origin."""
        query = """
            SELECT 
                COALESCE(source, 'unknown') as source,
                COUNT(*) as count,
                SUM(errors) as errors,
                AVG(duration_ms) as avg_duration
            FROM logs
            GROUP BY source
            ORDER BY count DESC;
        """
        
        return self.db.execute_query(query)
    
    def generate_error_analysis_report(self) -> Dict[str, Any]:
        """Analyze error patterns and hotspots."""
        query = """
            SELECT 
                level as error_level,
                COUNT(*) as error_count,
                GROUP_CONCAT(DISTINCT source) as affected_sources,
                MIN(timestamp) as first_occurrence,
                MAX(timestamp) as last_occurrence
            FROM logs
            WHERE errors > 0 AND level IN ('ERROR', 'CRITICAL')
            GROUP BY level;
        """
        
        results = self.db.execute_query(query)[0] if self.db.execute_query(query) else {}
        
        return {
            'error_level': str(results[0]) if results.get(0) else None,
            'error_count': int(results[1]) if results.get(1) else 0,
            'affected_sources': [s.strip() for s in results.get(2, '').split(',')] or [],
            'first_occurrence': str(results[3]),
            'last_occurrence': str(results[4])
        }
    
    def generate_top_errors_report(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Identify the most common error messages."""
        query = f"""
            SELECT 
                message as error_message,
                COUNT(*) as frequency,
                MIN(timestamp) as first_seen,
                MAX(timestamp) as last_seen
            FROM logs
            WHERE errors > 0 AND level IN ('ERROR', 'CRITICAL')
            GROUP BY message
            ORDER BY frequency DESC
            LIMIT {limit};
        """
        
        return self.db.execute_query(query)
    
    def generate_performance_report(self, 
                                   percentiles: List[int] = [50, 90, 95, 99]) -> Dict[str, Any]:
        """Generate performance statistics with percentile analysis."""
        query = f"""
            SELECT 
                AVG(duration_ms) as avg_duration,
                MIN(duration_ms) as min_duration,
                MAX(duration_ms) as max_duration,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY duration_ms) as p50,
                PERCENTILE_CONT({','.join(map(str, percentiles))}) 
                    WITHIN GROUP (ORDER BY duration_ms) as percentile_values;
        """
        
        results = self.db.execute_query(query)[0] if self.db.execute_query(query) else {}
        
        return {
            'avg_duration_ms': float(results.get('avg_duration', 0)),
            'min_duration_ms': float(results.get('min_duration', 0)),
            'max_duration_ms': float(results.get('max_duration', 0)),
            **{f'p{int(p)}_ms': results[f'percentile_values'][-1] for p in percentiles} if len(percentiles) > 0 else {}
        }


@click.group()
def aggregate():
    """Aggregate parsed logs into various reports."""
    pass


@aggregate.command('summary')
@click.option('--output', '-o', type=click.Path(), default=None, help='Output file path (default: stdout)')
@click.option('--format', '-f', 'fmt', 
              type=click.Choice(['text', 'json', 'csv']), 
              default='text', show_default=True)
def summary_command(output: Optional[str], fmt: str):
    """Generate a high-level summary report."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        report_data = aggregator.generate_summary_report()
        
        if output:
            with open(output, 'w') as f:
                _write_formatted_output(report_data, fmt, f)
        else:
            _print_formatted_output(report_data, fmt)
            
    except Exception as e:
        click.echo(f"Error generating summary report: {e}", err=True)


@aggregate.command('time-series')
@click.option('--granularity', '-g', 
              type=click.Choice(['minute', 'hour', 'day']), 
              default='hour', show_default=True, help='Time granularity for grouping')
@click.option('--days-back', '-d', type=int, default=7, show_default=True)
@click.option('--output', '-o', type=click.Path(), default=None)
def time_series_command(granularity: str, days_back: int, output: Optional[str]):
    """Generate time-based statistics report."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        data = aggregator.generate_time_series_report(
            granularity=granularity, 
            days_back=days_back
        )
        
        if output:
            with open(output, 'w') as f:
                _write_formatted_output(data, 'json', f)
        else:
            click.echo(_format_json_output(data))
            
    except Exception as e:
        click.echo(f"Error generating time series report: {e}", err=True)


@aggregate.command('levels')
@click.option('--output', '-o', type=click.Path(), default=None)
def levels_command(output: Optional[str]):
    """Generate log level distribution report."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        data = aggregator.generate_level_distribution_report()
        
        if output:
            with open(output, 'w') as f:
                _write_formatted_output(data, 'csv', f)
        else:
            click.echo(_format_csv_header('Level', 'Count'))
            for level, count in sorted(data.items()):
                click.echo(f"{level},{count}")
                
    except Exception as e:
        click.echo(f"Error generating levels report: {e}", err=True)


@aggregate.command('sources')
@click.option('--limit', '-l', type=int, default=20, show_default=True)
@click.option('--output', '-o', type=click.Path(), default=None)
def sources_command(limit: int, output: Optional[str]):
    """Generate source distribution report."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        data = aggregator.generate_source_report()[:limit]
        
        if output:
            with open(output, 'w') as f:
                _write_formatted_output(data, 'json', f)
        else:
            click.echo(_format_json_output(data))
            
    except Exception as e:
        click.echo(f"Error generating sources report: {e}", err=True)


@aggregate.command('errors')
@click.option('--output', '-o', type=click.Path(), default=None)
def errors_command(output: Optional[str]):
    """Generate error analysis and hotspots report."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        data = aggregator.generate_error_analysis_report()
        
        if output:
            with open(output, 'w') as f:
                _write_formatted_output(data, 'json', f)
        else:
            click.echo(_format_json_output(data))
            
    except Exception as e:
        click.echo(f"Error generating errors report: {e}", err=True)


@aggregate.command('top-errors')
@click.option('--limit', '-l', type=int, default=10, show_default=True)
@click.option('--output', '-o', type=click.Path(), default=None)
def top_errors_command(limit: int, output: Optional[str]):
    """Identify the most common error messages."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        data = aggregator.generate_top_errors_report(limit=limit)
        
        if output:
            with open(output, 'w') as f:
                _write_formatted_output(data, 'json', f)
        else:
            click.echo(_format_json_output(data))
            
    except Exception as e:
        click.echo(f"Error generating top errors report: {e}", err=True)


@aggregate.command('performance')
@click.option('--percentiles', '-p', type=str, default='50,90,95,99', show_default=True)
@click.option('--output', '-o', type=click.Path(), default=None)
def performance_command(percentiles: str, output: Optional[str]):
    """Generate performance statistics with percentile analysis."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        p_list = [int(p.strip()) for p in percentiles.split(',')]
        data = aggregator.generate_performance_report(percentiles=p_list)
        
        if output:
            with open(output, 'w') as f:
                _write_formatted_output(data, 'json', f)
        else:
            click.echo(_format_json_output(data))
            
    except Exception as e:
        click.echo(f"Error generating performance report: {e}", err=True)


@aggregate.command('all')
@click.option('--output-dir', '-d', type=click.Path(), default='reports/')
@click.option('--format', '-f', 'fmt', 
              type=click.Choice(['text', 'json', 'csv']), 
              default='json', show_default=True)
def all_reports_command(output_dir: str, fmt: str):
    """Generate all available reports."""
    db_manager = DatabaseManager()
    aggregator = AggregateCommand(db_manager)
    
    try:
        import os
        
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        
        report_functions = [
            ('summary', 'Summary Report'),
            ('time-series', f'Time Series (hourly)', {'granularity': 'hour'}),
            ('levels', 'Level Distribution'),
            ('sources', 'Source Distribution'),
            ('errors', 'Error Analysis'),
            ('top-errors', 'Top Errors'),
        ]
        
        for name, title, kwargs in report_functions:
            click.echo(f"\nGenerating {title}...", nl=False)
            
            try:
                data = aggregator.generate_time_series_report(
                    granularity='hour' if name == 'time-series' else None,
                    **kwargs
                ) if name == 'time-series' else getattr(aggregator, f'generate_{name}_report')()
                
                filename = os.path.join(output_dir, f"{title.replace(' ', '_').lower()}")
                
                with open(filename + '.json', 'w') as json_f:
                    import json
                    json.dump(data if isinstance(data, list) else [data], json_f, indent=2)
                    
            except Exception as e:
                click.echo(f"Failed for {name}: {e}", err=True)
        
        # Generate performance report separately with default percentiles
        data = aggregator.generate_performance_report()
        filename = os.path.join(output_dir, 'performance')
        with open(filename + '.json', 'w') as f:
            import json
            json.dump(data, f, indent=2)
        
        click.echo(f"\nAll reports generated in '{output_dir}'")
            
    except Exception as e:
        click.echo(f"Error generating all reports: {e}", err=True)


def _format_json_output(data: Any) -> str:
    """Format data as JSON string."""
    import json
    return json.dumps(data, indent=2, default=str)


def _write_formatted_output(data: Any, fmt: str, f):
    """Write formatted output to file based on format type."""
    if fmt == 'json':
        import json
        json.dump(data if isinstance(data, list) else [data], f, indent=2, default=str)
    elif fmt == 'csv':
        _write_csv_output(data, f)
    else:  # text
        _write_text_output(data, f)


def _format_csv_header(*headers):
    """Create CSV header line."""
    return ','.join(headers)


def _write_csv_output(data: List[Dict], file_obj):
    """Write data as CSV format."""
    if not isinstance(data, list) or len(data) == 0:
        return
    
    headers = list(data[0].keys())
    
    # Write header
    file_obj.write(_format_csv_header(*headers))
    file_obj.write('\n')
    
    # Write data rows
    for row in data:
        values = [str(row.get(h, '')) for h in headers]
        file_obj.write(','.join(values) + '\n')


def _write_text_output(data: Any, f):
    """Write human-readable text output."""
    if isinstance(data, dict):
        import json
        f.write(json.dumps(data, indent=2, default=str))
    elif isinstance(data, list):
        for item in data:
            f.write(_format_json_output(item) +
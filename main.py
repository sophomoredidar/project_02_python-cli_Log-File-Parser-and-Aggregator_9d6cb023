#!/usr/bin/env python3
"""
Log File Parser and Aggregator - Main Entry Point

This module serves as the entry point for the CLI application, initializing
Click commands and providing global configuration management.
"""

import sys
from pathlib import Path
from typing import Optional

import click


# Import command modules to register their functions with Click
from cli.parse_command import parse_logs
from cli.aggregate_command import aggregate_logs
from cli.query_command import query_database


def load_config(config_path: str) -> dict:
    """Load configuration from file if it exists, otherwise return defaults."""
    default_config = {
        'log_directory': './logs',
        'output_directory': './reports',
        'database_file': './data/logs.db',
        'max_log_size_mb': 100,
        'supported_formats': ['syslog', 'apache', 'json', 'common'],
    }

    if Path(config_path).exists():
        try:
            import json
            with open(config_path, 'r') as f:
                loaded_config = json.load(f)
                # Merge loaded config with defaults (loaded values take precedence)
                for key in default_config:
                    if key not in loaded_config or loaded_config[key] is None:
                        loaded_config[key] = default_config[key]
            return loaded_config
        except (json.JSONDecodeError, IOError):
            click.echo(f"Warning: Could not load config from {config_path}, using defaults.", err=True)
    else:
        click.echo(f"Info: Config file {config_path} does not exist, using defaults.")

    return default_config


def get_default_config() -> dict:
    """Return default configuration values."""
    return {
        'log_directory': './logs',
        'output_directory': './reports',
        'database_file': './data/logs.db',
        'max_log_size_mb': 100,
        'supported_formats': ['syslog', 'apache', 'json', 'common'],
    }


@click.group()
def cli():
    """Log File Parser and Aggregator CLI Tool
    
    A modular command-line application for parsing log files, aggregating data,
    and querying results through SQLite.
    
    Example:
        python main.py parse --input ./mylogs/ --output ./parsed/
    """
    pass


@cli.command()
@click.option('--config', '-c', type=click.Path(), default=None, help='Path to configuration file')
@click.option('--log-dir', '-i', 'input_dir', required=True, type=click.Path(exists=True), 
              help='Directory containing log files to parse')
@click.option('--output-dir', '-o', 'output_dir', default='./parsed/', 
              type=click.Path(), help='Output directory for parsed data')
@click.option('--format-filter', '-f', multiple=True, default=None, 
              help='Filter by specific log format (can be specified multiple times)')
def parse_logs(input_dir: str, output_dir: str, config_path: Optional[str], 
               format_filter: tuple):
    """Parse individual log files from a directory.
    
    Reads all supported log formats and extracts structured data for further processing.
    
    Example:
        python main.py parse --input ./logs/ --output ./parsed/ --format-filter syslog apache
    """
    click.echo(f"Parsing logs from: {Path(input_dir).resolve()}")
    click.echo(f"Output directory set to: {Path(output_dir).resolve()}")

    # Load configuration if provided
    config = load_config(config_path) if config_path else get_default_config()

    try:
        import core.parser as parser_module
        
        results = parser_module.parse_directory(
            input_directory=input_dir,
            output_directory=output_dir,
            format_filters=format_filter or None,
            max_size_mb=config.get('max_log_size_mb', 100)
        )

        click.echo(f"\nParsing complete!")
        click.echo(f"Files processed: {results['files_processed']}")
        click.echo(f"Total records parsed: {results['total_records']}")
        click.echo(f"Output saved to: {Path(output_dir).resolve()}")
        
    except Exception as e:
        click.echo(f"\nError during parsing: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--config', '-c', type=click.Path(), default=None, help='Path to configuration file')
@click.option('--input-dir', '-i', 'parsed_dir', required=True, 
              type=click.Path(exists=True), help='Directory containing parsed log data')
@click.option('--output-file', '-o', 'report_file', default='./aggregated_report.json',
              type=click.Path(), help='Output file for aggregated report')
@click.option('--format', '-F', 'report_format', default='json', 
              type=click.Choice(['json', 'csv', 'summary']), 
              help='Format for the output report')
def aggregate_logs(parsed_dir: str, report_file: str, config_path: Optional[str],
                   report_format: str):
    """Aggregate parsed logs into comprehensive reports.
    
    Calculates statistics, generates summaries, and creates visualizations (text-based).
    
    Example:
        python main.py aggregate --input ./parsed/ --output aggregated_report.json
    """
    click.echo(f"Aggregating data from: {Path(parsed_dir).resolve()}")

    # Load configuration if provided
    config = load_config(config_path) if config_path else get_default_config()

    try:
        import core.aggregator as aggregator_module
        
        report_data = aggregator_module.generate_report(
            input_directory=parsed_dir,
            output_file=report_file,
            format_type=report_format,
            max_size_mb=config.get('max_log_size_mb', 100)
        )

        click.echo(f"\nAggregation complete!")
        click.echo(f"Report saved to: {Path(report_file).resolve()}")
        
    except Exception as e:
        click.echo(f"\nError during aggregation: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--config', '-c', type=click.Path(), default=None, help='Path to configuration file')
@click.option('--database-file', '-d', 'db_file', 
              default='./data/logs.db', help='SQLite database file path')
@click.option('--query', '-q', required=True, help='SQL query to execute')
@click.option('--format', '-F', 'output_format', default='table',
              type=click.Choice(['table', 'json', 'csv']), 
              help='Output format for query results')
def query_database(db_file: str, query: str, config_path: Optional[str], output_format: str):
    """Query aggregated data via SQLite database.
    
    Execute SQL queries against the stored log data and display formatted results.
    
    Example:
        python main.py query --query "SELECT * FROM logs LIMIT 10"
    """
    click.echo(f"Connecting to database: {Path(db_file).resolve()}")

    # Load configuration if provided
    config = load_config(config_path) if config_path else get_default_config()

    try:
        import data.storage as storage_module
        
        results = storage_module.execute_query(
            db_file=db_file,
            query=query,
            output_format=output_format
        )

        click.echo(f"\nQuery Results:")
        click.echo("-" * 60)
        
        if output_format == 'json':
            import json
            print(json.dumps(results, indent=2))
        elif output_format == 'csv':
            for row in results:
                print(','.join(str(cell) for cell in row))
        else:  # table format (default)
            if isinstance(results, list):
                headers = [str(row[0]) for row in results[:1]] if results else []
                click.echo(' | '.join(headers))
                click.echo('-' * len(headers.replace('|', '')))
                for row in results:
                    print(' | '.join(str(cell) for cell in row))
            elif isinstance(results, dict):
                # Handle single result or metadata
                if 'error' in results:
                    click.echo(f"Error: {results['error']}")
                else:
                    import json
                    click.echo(json.dumps(results, indent=2))

        click.echo("-" * 60)
        
    except Exception as e:
        error_msg = str(e) if isinstance(e, Exception) else repr(e)
        click.echo(f"\nDatabase query failed: {error_msg}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--config', '-c', type=click.Path(), default=None, help='Path to configuration file')
def init_database(config_path: Optional[str]):
    """Initialize the SQLite database with required schema.
    
    Creates the database and tables if they don't exist. Safe to run multiple times.
    """
    click.echo("Initializing database...")

    # Load configuration if provided
    config = load_config(config_path) if config_path else get_default_config()

    try:
        import data.storage as storage_module
        
        db_file = Path(config.get('database_file', './data/logs.db'))
        
        # Ensure parent directory exists
        db_file.parent.mkdir(parents=True, exist_ok=True)
        
        schema_created = storage_module.initialize_schema(db_file=str(db_file))

        if schema_created:
            click.echo(f"Database initialized at: {db_file.resolve()}")
            click.echo("Tables created:")
            for table in ['logs', 'log_entries']:
                click.echo(f"  - {table}")
        else:
            click.echo(f"Database already exists at: {db_file.resolve()}")

    except Exception as e:
        click.echo(f"\nError initializing database: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--config', '-c', type=click.Path(), default=None, help='Path to configuration file')
def info(config_path: Optional[str]):
    """Display system and project information.
    
    Shows version, available commands, and current configuration settings.
    """
    click.echo("=" * 60)
    click.echo("Log File Parser and Aggregator")
    click.echo("=" * 60)
    click.echo(f"Version: {__version__ if '__version__' in dir() else '1.0.0'}")
    click.echo("")
    click.echo("Available Commands:")
    
    # Get all registered commands from Click group
    for name, cmd in cli.commands.items():
        help_text = cmd.get_short_help_str(50) if hasattr(cmd, 'get_short_help_str') else str(name)
        click.echo(f"  {name:<20} - {help_text}")

    click.echo("")
    click.echo("Current Configuration:")
    
    # Load and display current config
    config = load_config(config_path) if config_path else get_default_config()
    for key, value in sorted(config.items()):
        click.echo(f"  {key}: {value}")


def main():
    """Main entry point for the CLI application."""
    try:
        cli(obj={})
    except KeyboardInterrupt:
        click.echo("\nOperation cancelled by user.")
        sys.exit(130)
    except Exception as e:
        error_message = f"An unexpected error occurred: {e}" if isinstance(e, Exception) else str(e)
        click.echo(f"\n{error_message}", err=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
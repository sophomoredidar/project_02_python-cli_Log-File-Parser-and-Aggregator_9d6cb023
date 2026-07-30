import click
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from core.parser import LogParser, detect_format as detect_log_format
from utils.formatters import format_parsed_logs
from config.settings import get_settings


@click.command(name='parse')
@click.argument('log_file', type=click.Path(exists=True))
@click.option('--format/', '-f', 'output_format', 
              default=None, help='Output format: json|csv|text (default: text)')
@click.option('--verbose/-v', is_flag=True, default=False,
              help='Show detailed parsing information')
@click.option('--preview/--no-preview', '-p', default=True,
              help='Preview first N lines instead of full file')
def parse_command(log_file: str, output_format: Optional[str], 
                  verbose: bool, preview: bool) -> None:
    """Parse a log file and display results."""
    
    settings = get_settings()
    path = Path(log_file).resolve()
    
    if not path.is_file():
        click.echo(f"Error: File '{path}' does not exist.", err=True)
        return
    
    parser = LogParser(settings=settings, verbose=verbose)
    
    try:
        # Detect log format automatically or use provided setting
        detected_format = detect_log_format(path.read_text(errors='ignore')) if preview else None
        
        parsed_data = list(parser.parse_file(str(path), 
                                           max_lines=settings.preview_limit if preview else None))
        
        total_lines = len(parsed_data)
        valid_entries = sum(1 for entry in parsed_data if entry.get('parsed', False))
        invalid_count = total_lines - valid_entries
        
        # Display summary header
        click.echo(f"Log File: {path}")
        click.echo("-" * 40)
        
        if verbose or preview:
            click.echo(f"Total lines processed: {total_lines}")
            click.echo(f"Valid entries parsed: {valid_entries}")
            click.echo(f"Invalid/unparseable: {invalid_count}")
            
            # Show first few examples in text format by default
            display_format = 'json' if output_format == 'json' else \
                           ('csv' if output_format == 'csv' else 'text')
            formatted_output = format_parsed_logs(parsed_data, 
                                                  format_type=display_format)
            
            # Truncate for preview mode
            max_preview_lines = settings.preview_limit or 10
            
            click.echo("-" * 40)
            click.echo("Sample entries:")
            click.echo("=" * 60)
            
            if formatted_output:
                lines = formatted_output.split('\n')[:max_preview_lines]
                for line in lines:
                    # Truncate very long lines
                    if len(line) > settings.max_line_length:
                        line = line[:settings.max_line_length - 3] + "..."
                    click.echo(f"  {line}")
            
            if preview and not output_format == 'json':
                click.echo("=" * 60)
                remaining = total_lines - max_preview_lines
                if remaining > 0:
                    click.echo(f"... ({remaining} more entries)")
        
        # Exit with appropriate code based on parsing success
        exit_code = 0 if valid_entries > 0 else 1
        
    except Exception as e:
        click.echo(f"Error processing file '{path}': {e}", err=True)
        return 2
    
    return exit_code


if __name__ == '__main__':
    parse_command()
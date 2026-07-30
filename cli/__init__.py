"""CLI package initialization with command registration.

This module sets up the Click application structure and registers all subcommands
from their respective modules to create a cohesive CLI interface.
"""

import click


def register_commands(cli_group):
    """Register all available commands with the main CLI group."""
    
    # Import each command module - this executes the registration logic in each file
    from cli.parse_command import parse_logs  # noqa: F401
    from cli.aggregate_command import aggregate_logs  # noqa: F401
    from cli.query_command import query_database  # noqa: F401
    
    return cli_group


@click.group()
def main():
    """Log File Parser and Aggregator CLI Tool.
    
    A command-line interface for parsing, aggregating, and querying log files.
    
    Usage examples:
        python -m main parse --input logs/app.log
        python -m main aggregate --output report.json
        python -m main query "SELECT * FROM parsed_logs"
    """
    pass


# Register all commands with the main CLI group
main = register_commands(main)

if __name__ == '__main__':
    # Allow running as standalone script for testing purposes
    cli_group = click.group()
    
    from cli.parse_command import parse_logs  # noqa: F401
    from cli.aggregate_command import aggregate_logs  # noqa: F401
    from cli.query_command import query_database  # noqa: F401
    
    main = register_commands(cli_group)
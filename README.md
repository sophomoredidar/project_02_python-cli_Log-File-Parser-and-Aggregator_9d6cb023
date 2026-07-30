<file name="README.md">
# Log File Parser and Aggregator

A modular Python CLI application for parsing log files from various formats, aggregating data into reports, and querying aggregated results through SQLite storage.

## Features

- **Multi-format Parsing**: Automatically detect and parse multiple common log file formats (syslog, Apache/Nginx access logs, JSON logs)
- **Aggregation Engine**: Calculate statistics including error rates, request counts, response time distributions, IP address analysis
- **SQLite Storage**: Persistent storage of parsed data with indexed queries for fast retrieval
- **Rich CLI Interface**: Colorized output with tabular and graphical representations using Click framework
- **Configurable Settings**: User-overridable configuration through environment variables or config files

## Installation

### Prerequisites

```bash
python3.8+  # Python 3.8 or higher recommended
pip       # Package manager
sqlite3   # SQLite database engine (usually pre-installed)
```

### Setup Steps

1. Clone the repository:
```bash
git clone <repository-url>
cd log-parser-aggregator
```

2. Create a virtual environment (recommended):
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install click sqlite3 python-dateutil colorama tabulate
```

4. Verify installation with a test run:
```bash
python main.py --help
```

## Usage Overview

### Quick Start Example

Parse and aggregate logs from the current directory, then query results:

```bash
# Parse all log files in current directory
python main.py parse .

# Aggregate data into reports
python main.py aggregate

# Query aggregated data (e.g., top IPs by request count)
python main.py query "SELECT ip_address, COUNT(*) as requests FROM logs GROUP BY ip_address ORDER BY requests DESC LIMIT 10"
```

### Command Reference

#### Parse Logs

Parse individual or multiple log files:

```bash
# Single file with format detection
python main.py parse /path/to/access.log

# Multiple files in directory
python main.py parse ./logs/

# Specify output format (json, csv)
python main.py parse --format json ./app.log > parsed.json

# Parse with custom date range filter
python main.py parse --start "2024-01-01" --end "2024-01-31" ./server.log
```

**Options:**
| Option | Description | Default |
|--------|-------------|---------|
| `--format` | Output format (auto, json, csv) | auto |
| `--start` | Start date filter (YYYY-MM-DD) | None |
| `--end` | End date filter (YYYY-MM-DD) | None |
| `--verbose` | Show parsing progress and detected formats | False |

#### Aggregate Data

Generate aggregated reports:

```bash
# Generate all default aggregations
python main.py aggregate

# Specific aggregation types only
python main.py aggregate --metrics error-rate,ip-stats,response-times

# Output to file with pretty formatting
python main.py aggregate --output report.json --pretty

# Include time-series data (hourly buckets)
python main.py aggregate --time-bucket hourly
```

**Available Metrics:**
- `basic`: Total requests, unique IPs, date range
- `errors`: Error rate, HTTP status code distribution
- `ip-stats`: Top N IP addresses by request count and error frequency
- `response-times`: Latency percentiles (p50, p90, p99)
- `paths`: Most requested endpoints with average response times

#### Query Data

Query stored data using SQL:

```bash
# Simple query
python main.py query "SELECT COUNT(*) as total_requests FROM logs"

# Complex aggregation query
python main.py query \
  "SELECT DATE(timestamp) as date, 
         SUM(CASE WHEN status >= 400 THEN 1 ELSE 0 END) as errors,
         AVG(response_time_ms) as avg_response_ms
   FROM logs 
   GROUP BY DATE(timestamp)"

# Export query results to CSV
python main.py query --format csv "SELECT * FROM ip_stats LIMIT 20" > top_ips.csv

# Interactive SQL shell (requires sqlite3 module)
python main.py query --shell
```

#### View Reports

Display formatted reports:

```bash
# Show latest aggregation report in terminal
python main.py view

# Export specific metrics to file
python main.py export ip-stats response-times > exports.json

# Generate HTML visualization
python main.py visualize --output web_report.html
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `LOG_PARSER_DB_PATH` | SQLite database path | `.log_parser.db` |
| `LOG_PARSER_OUTPUT_DIR` | Output directory for reports | `./reports/` |
| `LOG_PARSER_MAX_LOG_SIZE_MB` | Maximum log file size to process (per file) | 1024 |

### Config File Format

Create a config file at `~/.log_parser_config.json`:

```json
{
    "database": {
        "path": "/var/log/parser.db",
        "max_connections": 5,
        "enable_wal_mode": true
    },
    "parsing": {
        "default_encoding": "utf-8",
        "error_handling": "skip",
        "chunk_size": 1024 * 1024
    },
    "aggregation": {
        "enable_time_series": true,
        "time_bucket_default": "hourly"
    }
}
```

## Supported Log Formats

### Apache/Nginx Combined Format

```
192.168.1.1 - john [01/Jan/2024:10:30:45 +0000] "GET /api/users HTTP/1.1" 200 1234 "-" "Mozilla/5.0"
```

### Syslog Format

```
Jan  1 10:30:45 server1 app[1234]: [error] Connection failed to database
```

### JSON Log Format

```json
{"timestamp": "2024-01-01T10:30:45Z", "level": "INFO", "message": "Request processed", "ip": "192.168.1.1"}
```

### Custom Delimited Format (CSV-like)

```
timestamp,level,message,ip,status,response_time_ms
2024-01-01T10:30:45Z,INFO,"Request completed",192.168.1.1,200,45
```

## Project Structure

```
log-parser-aggregator/
├── main.py                 # CLI entry point with Click commands
├── cli/                    # Command modules
│   ├── __init__.py        # Package initialization
│   ├── parse_command.py   # Parse log files command
│   ├── aggregate_command.py# Aggregation reports generation
│   └── query_command.py   # SQL querying interface
├── core/                   # Core business logic
│   ├── parser.py          # Format detection and parsing engine
│   └── aggregator.py      # Statistics calculation algorithms
├── data/                   # Data persistence layer
│   ├── storage.py         # SQLite database operations
│   └── models.py          # Database schema definitions
├── config/settings.py      # Configuration management
├── utils/formatters.py     # CLI output formatting utilities
├── tests/                  # Unit test suite
│   ├── __init__.py        # Test package init
│   ├── test_parser.py     # Parser unit tests
│   └── test_aggregator.py # Aggregation algorithm tests
├── README.md               # This documentation file
└── requirements.txt        # Python dependencies (auto-generated)
```

## Testing

Run the complete test suite:

```bash
# Run all tests with coverage report
pytest --cov=. --cov-report=html

# Run specific test module
python -m pytest tests/test_parser.py -v

# Quick sanity check
python main.py parse ./tests/sample_logs/ && python main.py aggregate
```

## API Reference (CLI)

### Parse Command Module (`cli.parse_command`)

The `parse` command handles log file ingestion:

- **Format Detection**: Uses heuristic analysis to identify log format automatically
- **Incremental Parsing**: Supports processing large files in chunks with memory efficiency
- **Error Handling**: Gracefully skips malformed lines and logs warnings
- **Batch Processing**: Parallel parsing of multiple files when enabled

### Aggregate Command Module (`cli.aggregate_command`)

The `aggregate` command generates statistical reports:

- **Metrics Calculation**: Computes error rates, percentiles, distributions
- **Time Series Support**: Optional hourly/daily bucketing for trend analysis
- **Output Formats**: JSON, CSV, or pretty-printed terminal output
- **Report Generation**: Creates human-readable HTML/Markdown summaries

### Query Command Module (`cli.query_command`)

The `query` command provides SQL access to stored data:

- **SQL Interface**: Full SQLite compatibility with prepared statements
- **Query Optimization**: Automatic indexing on frequently queried columns
- **Result Formatting**: Tabular output, CSV export, or JSON serialization
- **Interactive Shell**: Built-in REPL for ad-hoc exploration

## Troubleshooting

### Common Issues and Solutions

**Issue: "Database locked" error when running multiple instances**

```bash
# Solution 1: Use WAL mode (recommended)
python main.py --config /path/to/config.json parse ...

# Or set environment variable before starting
export LOG_PARSER_DB_PATH=/tmp/parser.db
```

**Issue: Memory errors on large log files (>50GB)**

```bash
# Reduce chunk size in configuration
echo '{"parsing": {"chunk_size": 1048576}}' > ~/.log_parser_config.json

# Or use streaming mode with --stream flag if available in future versions
```

**Issue: Permission denied when writing to database directory**

```bash
# Ensure write permissions on parent directory
sudo chmod -R u+rwX /path/to/database/directory
```

### Debug Mode

Enable verbose logging for troubleshooting:

```bash
LOG_PARSER_DEBUG=1 python main.py parse ./app.log --verbose
```

This outputs detailed parsing progress, detected formats, and any errors encountered.

## Performance Considerations

- **Large Files**: For files larger than 1GB, consider splitting into chunks or using streaming mode (planned)
- **Concurrent Access**: Use WAL database mode for better concurrent read/write performance
- **Indexing**: Automatic indexes created on `timestamp`, `ip_address`, and `status` columns

## Contributing

Contributions welcome! Please follow these guidelines:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes following existing code style (PEP 8)
4. Write tests for new functionality in `tests/` directory
5. Run test suite to ensure no regressions: `pytest --cov=.`
6. Submit a pull request with detailed description

## License

MIT License - See LICENSE file for details

## Acknowledgments

- Click library for CLI framework
- Python logging module inspiration
- Apache Commons Logging format specifications

---

**Version**: 1.0.0  
**Last Updated**: January 2024  
</file>
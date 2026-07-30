"""
Log File Parser Module

Provides robust log line parsing with automatic format detection and extensible parser architecture.

Supported formats:
- Apache Combined/NCSA Common Log Format
- Nginx Access Log (similar to Apache)
- Syslog/RSyslog format  
- JSON logs (single-line or newline-delimited)
- CSV log files
- Simple key-value pairs
"""

import re
import json
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, field


@dataclass
class ParsedLogEntry:
    """Represents a single parsed log entry with metadata."""
    
    raw_line: str = ""
    timestamp: Optional[str] = None
    level: Optional[str] = None
    message: Optional[str] = None
    source_ip: Optional[str] = None
    user_agent: Optional[str] = None
    request_url: Optional[str] = None
    status_code: Optional[int] = None
    response_size: Optional[int] = None
    referrer: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert entry to dictionary for serialization."""
        return {k: v for k, v in self.__dict__.items() if v is not None}


class LogParserError(Exception):
    """Base exception for parser-related errors."""
    pass


@dataclass 
class ParserConfig:
    """Configuration options for a specific log format parser."""
    
    name: str = ""
    field_mappings: Dict[str, str] = field(default_factory=dict)
    regex_pattern: Optional[re.Pattern] = None
    default_timestamp_format: str = "%Y-%m-%d %H:%M:%S"


class BaseLogParser:
    """Base class for all log format parsers."""
    
    def __init__(self, config: ParserConfig):
        self.config = config
    
    def parse(self, line: str) -> Optional[ParsedLogEntry]:
        raise NotImplementedError
    
    @classmethod 
    def detect_format(cls, sample_lines: List[str]) -> bool:
        """Check if this parser can handle the given lines."""
        return False


class ApacheCombinedParser(BaseLogParser):
    """Parses Apache Combined/NCSA Common Log Format."""
    
    DEFAULT_CONFIG = ParserConfig(
        name="apache_combined",
        field_mappings={
            "timestamp": "%d/%b/%Y:%H:%M:%S %z",
            "source_ip": 0,
            "request_url": 6,
            "status_code": 9,
            "response_size": 10,
            "referrer": 7,
            "user_agent": 8
        }
    )
    
    # Regex for Apache combined log format
    PATTERN = re.compile(
        r'^(?P<ip>\S+)\s+'                          # IP address
        r'\[(?P<timestamp>[^\]]+)\]\s+'             # Timestamp in brackets
        r'"(?P<method>\w+)\s+(?P:url)[^"]*"\s+'    # Request line
        r'(?P<status>\d{3})\s+'                     # Status code
        r'(?P<size>\S+)\s*'                         # Response size
        r'(?:http/(?P<protocol>[^\s]+)\s*)?'        # Protocol (optional)
        r'"?(?P<referrer)[^"]*"?'\s*'              # Referrer
        r'"?(?P"user_agent)[^"]*"?\s*$'             # User agent
    )
    
    def __init__(self):
        super().__init__(ApacheCombinedParser.DEFAULT_CONFIG)
    
    def parse(self, line: str) -> Optional[ParsedLogEntry]:
        """Parse a single Apache combined log format line."""
        if not line.strip():
            return None
            
        match = self.PATTERN.match(line)
        if not match:
            return None
        
        groups = match.groupdict()
        
        # Parse timestamp
        try:
            ts_str = groups.get('timestamp', '')
            from datetime import datetime, timezone
            dt = datetime.strptime(ts_str.strip(), "%d/%b/%Y:%H:%M:%S %z")
            self.config.default_timestamp_format = str(dt)
        except (ValueError, TypeError):
            pass
        
        # Parse response size (- means 0 bytes)
        try:
            if groups.get('size', '').lower() == '-':
                status_code = int(groups['status'])
                response_size = None
            else:
                status_code = int(groups['status'])
                response_size = int(groups['size']) if groups['size'] != '-' else 0
        except (ValueError, TypeError):
            pass
        
        return ParsedLogEntry(
            raw_line=line.strip(),
            timestamp=groups.get('timestamp'),
            source_ip=groups.get('ip'),
            request_url=groups.get('url'),
            status_code=status_code if 'status' in groups else None,
            response_size=response_size,
            referrer=groups.get('referrer') or '',
            user_agent=groups.get('user_agent') or ''
        )


class NginxAccessParser(BaseLogParser):
    """Parses Nginx access log format (similar to Apache)."""
    
    DEFAULT_CONFIG = ParserConfig(
        name="nginx_access",
        field_mappings={
            "timestamp": "%d/%b/%Y:%H:%M:%S %z",
            "source_ip": 0,
            "request_url": 6,
            "status_code": 9,
            "response_size": 10,
            "referrer": 7,
            "user_agent": 8
        }
    )
    
    PATTERN = re.compile(
        r'^(?P<ip>\S+)\s+'                          # IP address
        r'\[(?P<timestamp>[^\]]+)\]\s+'             # Timestamp in brackets  
        r'"(?P<method>\w+)\s+(?P:url)[^"]*"\s+'    # Request line
        r'(?P<status>\d{3})\s+'                     # Status code
        r'(?P<size>\S+)\s*'                         # Response size
        r'(?:http/(?P<protocol>[^\s]+)\s*)?'        # Protocol (optional)
        r'"?(?P<referrer)[^"]*"?'\s*'              # Referrer
        r'"?(?P"user_agent)[^"]*"?\s*$'             # User agent
    )
    
    def __init__(self):
        super().__init__(NginxAccessParser.DEFAULT_CONFIG)
    
    def parse(self, line: str) -> Optional[ParsedLogEntry]:
        """Parse a single Nginx access log format line."""
        if not line.strip():
            return None
            
        match = self.PATTERN.match(line)
        if not match:
            return None
        
        groups = match.groupdict()
        
        # Parse timestamp
        try:
            ts_str = groups.get('timestamp', '')
            from datetime import datetime, timezone
            dt = datetime.strptime(ts_str.strip(), "%d/%b/%Y:%H:%M:%S %z")
            self.config.default_timestamp_format = str(dt)
        except (ValueError, TypeError):
            pass
        
        # Parse response size (- means 0 bytes)
        try:
            if groups.get('size', '').lower() == '-':
                status_code = int(groups['status'])
                response_size = None
            else:
                status_code = int(groups['status'])
                response_size = int(groups['size']) if groups['size'] != '-' else 0
        except (ValueError, TypeError):
            pass
        
        return ParsedLogEntry(
            raw_line=line.strip(),
            timestamp=groups.get('timestamp'),
            source_ip=groups.get('ip'),
            request_url=groups.get('url'),
            status_code=status_code if 'status' in groups else None,
            response_size=response_size,
            referrer=groups.get('referrer') or '',
            user_agent=groups.get('user_agent') or ''
        )


class SyslogParser(BaseLogParser):
    """Parses standard syslog/rsyslog format."""
    
    DEFAULT_CONFIG = ParserConfig(
        name="syslog",
        field_mappings={
            "timestamp": "%b %d %H:%M:%S"
        }
    )
    
    # Common syslog patterns with facility and severity
    PATTERNS = [
        re.compile(r'^<(?P<facility>\d+)> (?P<message>.*)$'),  # Standard format
        re.compile(r'^(?P<timestamp>[\w\s:]+)\s+(?P<priority>[0-9a-zA-Z/]+)\s*(?P<message>.*)$', flags=re.DOTALL),  # rsyslog extended
    ]
    
    SEVERITY_MAP = {
        'emerg': 0, 'alert': 1, 'crit': 2, 'err': 3, 
        'warning': 4, 'notice': 5, 'info': 6, 'debug': 7
    }
    
    def __init__(self):
        super().__init__(SyslogParser.DEFAULT_CONFIG)
    
    def parse(self, line: str) -> Optional[ParsedLogEntry]:
        """Parse a syslog format line."""
        if not line.strip():
            return None
        
        # Try standard syslog pattern first
        match = self.PATTERNS[0].match(line)
        if match:
            groups = match.groupdict()
            
            # Extract severity from priority field (e.g., "3" or "<14>" format)
            priority_str = groups.get('priority', '')
            level = None
            if priority_str and not priority_str.startswith('<'):
                try:
                    sev_num = int(priority_str.strip())
                    for name, num in self.SEVERITY_MAP.items():
                        if num == sev_num % 8:
                            level = name
                            break
                except (ValueError, TypeError):
                    pass
            
            return ParsedLogEntry(
                raw_line=line.strip(),
                timestamp=groups.get('timestamp'),
                message=groups.get('message', '').strip()
            )
        
        # Try rsyslog extended format
        match = self.PATTERNS[1].match(line)
        if match:
            groups = match.groupdict()
            
            # Extract severity from priority field (e.g., "<14>" or "3")
            priority_str = groups.get('priority', '')
            level = None
            if priority_str and not priority_str.startswith('<'):
                try:
                    sev_num = int(priority_str.strip())
                    for name, num in self.SEVERITY_MAP.items():
                        if num == sev_num % 8:
                            level = name
                            break
                except (ValueError, TypeError):
                    pass
            
            return ParsedLogEntry(
                raw_line=line.strip(),
                timestamp=groups.get('timestamp'),
                message=groups.get('message', '').strip()
            )
        
        # Try to extract any recognizable pattern as fallback
        match = re.search(r'(\w{3}\s+\d+\s+[\d:]+)\s+(?:<\d+>)?\s*(.*)$', line)
        if match:
            return ParsedLogEntry(
                raw_line=line.strip(),
                timestamp=match.group(1),
                message=match.group(2).strip()
            )
        
        return None


class JSONLogParser(BaseLogParser):
    """Parses newline-delimited or single-line JSON log formats."""
    
    DEFAULT_CONFIG = ParserConfig(name="json")
    
    def __init__(self, timestamp_field: str = "timestamp", level_field: str = "level"):
        super().__init__(JSONLogParser.DEFAULT_CONFIG)
        self.timestamp_field = timestamp_field
        self.level_field = level_field
    
    def parse(self, line: str) -> Optional[ParsedLogEntry]:
        """Parse a JSON log line."""
        if not line.strip():
            return None
        
        try:
            data = json.loads(line)
            
            # Extract common fields with fallbacks
            entry = ParsedLogEntry(
                raw_line=line.strip(),
                timestamp=str(data.get(self.timestamp_field, '')),
                level=data.get(self.level_field),
                message=str(data.get('message', str(data)))
            )
            
            # Try to extract additional common fields if present
            for field in ['source_ip', 'ip', 'client_ip', 'remote_addr']:
                value = data.get(field)
                if value:
                    entry.source_ip = str(value)
                    break
            
            for field in ['status_code', 'status', 'code', 'http_status']:
                value = data.get(field)
                if value:
                    try:
                        entry.status_code = int(str(value))
                    except (ValueError, TypeError):
                        pass
                        
            return entry
            
        except json.JSONDecodeError:
            # Not valid JSON, treat as unknown format
            return None


class CSVLogParser(BaseLogParser):
    """Parses simple comma-separated value log files."""
    
    DEFAULT_CONFIG = ParserConfig(name="csv")
    
    def __init__(self, delimiter: str = ',', quotechar: str = '"'):
        super().__init__(CSVLogParser.DEFAULT_CONFIG)
        self.delimiter = delimiter
        self.quotechar = quotechar
    
    def parse(self, line: str) -> Optional[ParsedLogEntry]:
        """Parse a CSV log line."""
        if not line.strip():
            return None
        
        try:
            import csv as stdlib_csv
            reader = stdlib_csv.reader([line], delimiter=self.delimiter, 
                                      quotechar=self.quotechar)
            fields = next(reader)
            
            # Try to infer field names from common patterns or use indices
            if len(fields) >= 4:
                return ParsedLogEntry(
                    raw_line=line.strip(),
                    timestamp=fields[0] if fields else None,
                    source_ip=fields[1] if len(fields) > 1 else None,
                    request_url=fields[2] if len(fields) > 2 else None,
                    status_code=int(fields[3]) if len(fields) > 3 and fields[3].isdigit() else None
                )
            elif len(fields) == 1:
                # Single field - likely just a message or timestamp
                return ParsedLogEntry(
                    raw_line=line.strip(),
                    message=fields[0] if fields else None
                )
            
        except Exception:
            pass
        
        return None


class KeyValueParser(BaseLogParser):
    """Parses simple key=value space-separated log lines."""
    
    DEFAULT_CONFIG = ParserConfig(name="key_value")
    
    def parse(self, line: str) -> Optional[ParsedLogEntry]:
        """Parse a key=value style log line."""
        if not line.strip():
            return None
        
        entry = ParsedLogEntry(raw_line=line.strip())
        
        # Split by space and process each token as potential key=value pair
        tokens = line.split()
        for token in tokens:
            if '=' in token:
                key, value = token.split('=', 1)
                key = key.strip().strip('"\'')
                
                # Map common keys to entry fields
                field_map = {
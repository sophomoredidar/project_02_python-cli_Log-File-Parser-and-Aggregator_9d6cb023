"""
Data models mapping parsed logs to SQLite database schema.

This module defines SQLAlchemy ORM models that represent the persistent storage
of log entries extracted from various log files. The design supports efficient
querying, indexing, and future extensions like analytics or alerting features.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class LogLevel(Enum):
    """Standard log severity levels with integer priorities."""
    
    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50
    
    @classmethod
    def from_string(cls, level_str: str) -> 'LogLevel':
        """Convert string representation to LogLevel enum."""
        try:
            return cls[level_str.upper()]
        except KeyError:
            # Default unknown levels to INFO for safety
            return cls.INFO


class LogEntryModel:
    """
    SQLAlchemy model representing a single log entry.
    
    This is the primary table that stores all parsed and aggregated log data.
    The schema includes fields for efficient querying by time range, severity,
    source application, and content analysis.
    """
    
    def __init__(
        self,
        timestamp: datetime | None = None,
        level: str | LogLevel = "INFO",
        source: str = "",
        message: str = "",
        parsed_data: dict[str, Any] | None = None,
        file_origin: str = "",
        line_number: int = 0
    ):
        """Initialize a LogEntryModel instance."""
        self.timestamp = timestamp or datetime.utcnow()
        self.level = LogLevel.from_string(level) if isinstance(level, str) else level
        self.source = source
        self.message = message
        self.parsed_data = parsed_data or {}
        self.file_origin = file_origin
        self.line_number = line_number
    
    def to_dict(self) -> dict[str, Any]:
        """Convert model instance to dictionary representation."""
        return {
            "id": str(uuid.uuid4()),
            "timestamp": self.timestamp.isoformat(),
            "level": self.level.name if isinstance(self.level, LogLevel) else self.level,
            "source": self.source,
            "message": self.message,
            "parsed_data": json.dumps(self.parsed_data) if self.parsed_data else None,
            "file_origin": self.file_origin,
            "line_number": self.line_number
        }


class LogAggregationModel:
    """
    Model for storing pre-computed aggregation statistics.
    
    This table stores summary data computed from log entries to enable fast
    reporting and analytics without scanning the entire entry collection.
    """
    
    def __init__(
        self,
        source: str = "",
        time_range_start: datetime | None = None,
        time_range_end: datetime | None = None,
        total_count: int = 0,
        level_counts: dict[str, int] | None = None,
        error_rate: float = 0.0,
        last_error_timestamp: datetime | None = None
    ):
        """Initialize a LogAggregationModel instance."""
        self.source = source
        self.time_range_start = time_range_start
        self.time_range_end = time_range_end
        self.total_count = total_count
        self.level_counts = level_counts or {}
        self.error_rate = error_rate
        self.last_error_timestamp = last_error_timestamp
    
    def to_dict(self) -> dict[str, Any]:
        """Convert model instance to dictionary representation."""
        return {
            "source": self.source,
            "time_range_start": self.time_range_start.isoformat() if self.time_range_start else None,
            "time_range_end": self.time_range_end.isoformat() if self.time_range_end else None,
            "total_count": self.total_count,
            "level_counts": json.dumps(self.level_counts) if self.level_counts else "{}",
            "error_rate": round(self.error_rate, 4),
            "last_error_timestamp": self.last_error_timestamp.isoformat() if self.last_error_timestamp else None
        }


class LogQueryResultModel:
    """
    Model for storing query results and metadata.
    
    This table caches expensive queries to avoid recomputation and provides
    audit trail of what data has been requested from the system.
    """
    
    def __init__(
        self,
        query_hash: str = "",
        timestamp: datetime | None = None,
        parameters: dict[str, Any] | None = None,
        result_count: int = 0,
        execution_time_ms: float = 0.0,
        data: list[dict[str, Any]] | None = None
    ):
        """Initialize a LogQueryResultModel instance."""
        self.query_hash = query_hash or str(uuid.uuid4())[:16]
        self.timestamp = timestamp or datetime.utcnow()
        self.parameters = parameters or {}
        self.result_count = result_count
        self.execution_time_ms = execution_time_ms
        self.data = data
    
    def to_dict(self) -> dict[str, Any]:
        """Convert model instance to dictionary representation."""
        return {
            "query_hash": self.query_hash,
            "timestamp": self.timestamp.isoformat(),
            "parameters": json.dumps(self.parameters) if self.parameters else "{}",
            "result_count": self.result_count,
            "execution_time_ms": round(self.execution_time_ms, 3),
            "data": json.dumps(json.dumps(self.data)) if self.data and len(self.data) > 0 else None
        }


# Type aliases for convenience when using these models with SQLAlchemy
LogEntry = LogEntryModel
LogLevelType = LogLevel

__all__ = [
    'LogLevel', 
    'LogLevelType', 
    'LogEntry', 
    'LogAggregationModel', 
    'LogQueryResultModel'
]
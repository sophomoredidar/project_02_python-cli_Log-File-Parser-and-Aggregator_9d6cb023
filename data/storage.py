"""SQLite database operations for persistent storage of parsed logs."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path
from typing import Optional, List, Dict, Any, Iterator, Tuple
import logging

logger = logging.getLogger(__name__)


class DatabaseConnection:
    """Manages SQLite database connections with connection pooling."""
    
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path).resolve()
        self._connection_pool: List[sqlite3.Connection] = []
        
    @property
    def path(self) -> Path:
        return self.db_path
    
    def _create_connection(self) -> sqlite3.Connection:
        """Create a new database connection."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row  # Enable dict-like access to rows
        conn.execute("PRAGMA foreign_keys = ON")
        
        # Configure for better performance with large datasets
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
        
        return conn
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get a connection from the pool or create new one."""
        if not self._connection_pool:
            return self._create_connection()
        
        try:
            return self._connection_pool.pop(0)
        except IndexError:
            # Pool exhausted, create new connection
            return self._create_connection()
    
    def _return_to_pool(self, conn: sqlite3.Connection) -> None:
        """Return a connection to the pool."""
        if len(self._connection_pool) < 10:  # Max pool size of 10
            try:
                conn.close()
                self._connection_pool.append(conn)
            except Exception as e:
                logger.warning(f"Failed to return connection to pool: {e}")
    
    @contextmanager
    def get_connection(self):
        """Context manager for safe database access."""
        conn = None
        try:
            conn = self._get_connection()
            yield conn
        finally:
            if conn is not None and conn in (self._connection_pool + [conn]):
                # Only return to pool if we still own this connection
                pass
    
    def close_all(self) -> None:
        """Close all pooled connections."""
        for conn in self._connection_pool:
            try:
                conn.close()
            except Exception as e:
                logger.warning(f"Error closing connection: {e}")
        self._connection_pool.clear()


class DatabaseSchema:
    """Manages database schema creation and migrations."""
    
    SCHEMA_VERSION = 1
    
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path).resolve()
        
    @property
    def path(self) -> Path:
        return self.db_path
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get a connection for schema operations."""
        conn = sqlite3.connect(str(self.path))
        try:
            yield conn
        finally:
            conn.close()
    
    @contextmanager
    def get_schema_connection(self):
        """Context manager for schema operations with auto-rollback on error."""
        conn = None
        cursor = None
        try:
            conn = self._get_connection()
            yield conn, cursor := conn.cursor()
        except Exception as e:
            logger.error(f"Schema operation failed: {e}")
            raise
        finally:
            if cursor is not None:
                cursor.close()
    
    def create_tables(self) -> bool:
        """Create all necessary tables."""
        with self.get_schema_connection() as (conn, cursor):
            try:
                # Logs table - stores individual parsed log entries
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT NOT NULL,
                        level TEXT NOT NULL DEFAULT 'INFO',
                        source_file TEXT NOT NULL,
                        line_number INTEGER,
                        raw_message TEXT NOT NULL,
                        parsed_data JSONB,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(timestamp, source_file, line_number)
                    )
                """)
                
                # Aggregates table - stores pre-computed aggregations for faster queries
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS aggregates (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        time_range_start TEXT NOT NULL,
                        time_range_end TEXT NOT NULL,
                        log_count INTEGER DEFAULT 0,
                        error_count INTEGER DEFAULT 0,
                        warning_count INTEGER DEFAULT 0,
                        info_count INTEGER DEFAULT 0,
                        debug_count INTEGER DEFAULT 0,
                        unique_sources INTEGER DEFAULT 0,
                        total_bytes INTEGER DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(time_range_start, time_range_end)
                    )
                """)
                
                # Indexes for efficient querying
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp)
                """)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_logs_level ON logs(level)
                """)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_logs_source ON logs(source_file)
                """)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_aggregates_time_range 
                    ON aggregates(time_range_start, time_range_end)
                """)
                
                conn.commit()
                logger.info("Database tables created successfully")
                return True
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to create tables: {e}")
                raise
    
    def drop_tables(self) -> bool:
        """Drop all tables (for testing purposes)."""
        with self.get_schema_connection() as (conn, cursor):
            try:
                cursor.execute("DROP TABLE IF EXISTS logs")
                cursor.execute("DROP TABLE IF EXISTS aggregates")
                conn.commit()
                logger.info("All database tables dropped successfully")
                return True
            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to drop tables: {e}")
                raise
    
    def get_schema_version(self) -> int:
        """Get the current schema version."""
        with self.get_schema_connection() as (conn, cursor):
            try:
                cursor.execute("SELECT value FROM sqlite_master WHERE name='schema_version'")
                result = cursor.fetchone()
                return result[0] if result else 1
            except Exception as e:
                logger.warning(f"Could not read schema version: {e}")
                return 1


class LogStorage:
    """Main storage class for log data operations."""
    
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path).resolve()
        self.schema_manager = DatabaseSchema(str(self.db_path))
        self.connection_manager = DatabaseConnection(str(self.db_path))
        
    @property
    def path(self) -> Path:
        return self.db_path
    
    def initialize_database(self, create_tables: bool = True) -> None:
        """Initialize the database with schema."""
        if not self.path.exists():
            logger.info(f"Creating new database at {self.path}")
            
        # Always ensure tables exist (allows for migrations in future)
        if create_tables or not any(
            t.startswith('logs') or t.startswith('aggregates') 
            for t in self.schema_manager.get_all_tables()
        ):
            self.schema_manager.create_tables()
    
    def get_connection(self):
        """Get a database connection."""
        return self.connection_manager.get_connection()
    
    # CRUD Operations
    
    def insert_log_entry(
        self, 
        timestamp: str, 
        level: str, 
        source_file: str, 
        line_number: Optional[int] = None,
        raw_message: str = "",
        parsed_data: Optional[Dict[str, Any]] = None
    ) -> int:
        """Insert a single log entry and return its ID."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Escape JSON data if needed (SQLite 3.9+ supports native JSON)
            json_data = parsed_data 
            if isinstance(json_data, dict):
                import json
                try:
                    json_str = json.dumps(parsed_data, default=str)
                except Exception as e:
                    logger.warning(f"Failed to serialize parsed data: {e}")
                    json_str = str(parsed_data)
            
            cursor.execute("""
                INSERT INTO logs (timestamp, level, source_file, line_number, raw_message, parsed_data)
                VALUES (?, ?, ?, ?, ?, ?)
            """, 
                timestamp, level, source_file, line_number, raw_message, json_data
            )
            
            conn.commit()
            return cursor.lastrowid
    
    def insert_log_entries(self, entries: List[Dict[str, Any]]) -> int:
        """Insert multiple log entries efficiently."""
        if not entries:
            return 0
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Batch insert for better performance
            data_tuples = []
            for entry in entries:
                json_data = entry.get('parsed_data')
                if isinstance(json_data, dict):
                    import json
                    try:
                        json_str = json.dumps(json_data, default=str)
                    except Exception as e:
                        logger.warning(f"Failed to serialize parsed data: {e}")
                        json_str = str(json_data)
                
                data_tuples.append((
                    entry['timestamp'], 
                    entry.get('level', 'INFO'),
                    entry['source_file'],
                    entry.get('line_number'),
                    entry.get('raw_message', ''),
                    json_str
                ))
            
            cursor.executemany("""
                INSERT INTO logs (timestamp, level, source_file, line_number, raw_message, parsed_data)
                VALUES (?, ?, ?, ?, ?, ?)
            """, data_tuples)
            
            conn.commit()
            return len(entries)
    
    def get_logs(
        self, 
        start_time: Optional[str] = None, 
        end_time: Optional[str] = None,
        level: Optional[str] = None,
        source_file: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Query logs with optional filters."""
        query_parts = ["SELECT id, timestamp, level, source_file, line_number, raw_message"]
        
        conditions = []
        params = []
        
        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time)
        if end_time:
            conditions.append("timestamp <= ?")
            params.append(end_time)
        if level:
            conditions.append("level = ?")
            params.append(level.upper())
        if source_file:
            conditions.append("source_file LIKE ?")
            params.append(f"%{source_file}%")
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"SELECT {', '.join(query_parts)} FROM logs {where_clause} ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_logs_aggregated(
        self, 
        start_time: Optional[str] = None, 
        end_time: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get pre-computed aggregations."""
        query = """
            SELECT * FROM aggregates 
            WHERE time_range_start <= ? AND time_range_end >= ?
            ORDER BY time_range_start DESC
        """
        
        params = [end_time or datetime.now().isoformat(), start_time] if (start_time and end_time) else []
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_log_count(
        self, 
        start_time: Optional[str] = None, 
        end_time: Optional[str] = None,
        level: Optional[str] = None
    ) -> int:
        """Get count of logs with optional filters."""
        conditions = []
        params = []
        
        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time)
        if end_time:
            conditions.append("timestamp <= ?")
            params.append(end_time)
        if level:
            conditions.append("level = ?")
            params.append(level.upper())
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"SELECT COUNT(*) FROM logs {where_clause}"
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchone()[0]
    
    def get_unique_sources(self, start_time: Optional[str] = None, end_time: Optional[str] = None) -> int:
        """Get count of unique source files."""
        conditions = []
        params = []
        
        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time)
        if end_time:
            conditions.append("timestamp <= ?")
            params.append(end_time)
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"SELECT COUNT(DISTINCT source_file) FROM logs {where_clause}"
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchone()[0]
    
    def get_level_distribution(
        self, 
        start_time: Optional[str] = None, 
        end_time: Optional[str] = None
    ) -> Dict[str, int]:
        """Get count of logs per level."""
        conditions = []
        params = []
        
        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time)
        if end_time:
            conditions.append("timestamp <= ?")
            params.append(end_time)
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        
        query = f"""
            SELECT level, COUNT(*) as count 
            FROM logs {where_clause} 
            GROUP BY level 
            ORDER BY count DESC
        """
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            
            rows = cursor.fetchall()
            return {row['level']: row['count'] for row in rows}
    
    def get_logs_by_source(
        self, 
        source_file: str, 
        start_time: Optional[str] = None, 
        end_time: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get logs from a specific source file."""
        conditions = []
        params = [source_file]
        
        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time)
        if end_time:
            conditions.append("timestamp <= ?")
            params.append(end_time)
        
        where_clause = "WHERE source_file = ? AND (" + " OR ".join(conditions) + ")" if conditions else ""
        
        query = f"SELECT id, timestamp, level, raw_message FROM logs {where_clause} ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_error_logs(
        self, 
        start_time: Optional[str] = None, 
        end_time: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]
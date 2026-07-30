"""
Log Aggregator Module

Provides algorithms and statistics calculation for parsed log entries.
Supports time-based aggregations, frequency analysis, error tracking, and more.
"""

import datetime
from collections import defaultdict, Counter
from typing import Dict, List, Any, Optional, Tuple


class LogAggregator:
    """Main aggregator class that provides various statistical calculations."""
    
    def __init__(self):
        self._stats_cache = {}
        
    def calculate_basic_stats(self, logs: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate basic statistics for a list of log entries.
        
        Args:
            logs: List of parsed log entry dictionaries
            
        Returns:
            Dictionary containing total count, error counts by level, and time range
        """
        if not logs:
            return {
                'total_count': 0,
                'error_counts_by_level': {},
                'time_range': None
            }
        
        # Count entries by log level
        level_counter = Counter()
        error_levels = {'ERROR', 'CRITICAL', 'FATAL'}
        
        for entry in logs:
            level = entry.get('level', '').upper() or ''
            level_counter[level] += 1
            
            if level in error_levels:
                current_error_counts = self._stats_cache.get('error_counts_by_level', {})
                current_error_counts[level] = current_error_counts.get(level, 0) + 1
        
        # Calculate time range
        timestamps = []
        for entry in logs:
            ts_str = entry.get('timestamp') or entry.get('datetime')
            if ts_str:
                try:
                    dt = datetime.datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
                    timestamps.append(dt)
                except (ValueError, TypeError):
                    pass
        
        time_range = None
        if timestamps:
            min_time = min(timestamps)
            max_time = max(timestamps)
            duration = max_time - min_time
            time_range = {
                'start': str(min_time.isoformat()),
                'end': str(max_time.isoformat()),
                'duration_seconds': int(duration.total_seconds()) if duration else 0,
                'entries_per_second': round(len(logs) / max(1, duration.total_seconds()), 2) if duration else len(logs)
            }
        
        return {
            'total_count': len(logs),
            'error_counts_by_level': dict(level_counter.get('ERROR', 0)),
            'time_range': time_range
        }
    
    def aggregate_by_time(self, logs: List[Dict[str, Any]], 
                          interval: str = 'hour') -> Dict[str, Dict]:
        """Aggregate log entries by specified time intervals.
        
        Args:
            logs: List of parsed log entry dictionaries
            interval: Time bucket size ('minute', 'hour', 'day', 'week', 'month')
            
        Returns:
            Dictionary mapping time buckets to aggregated statistics
        """
        if not logs or interval == 'all':
            return {}
        
        # Determine appropriate datetime format based on interval
        intervals = {
            'minute': 60,
            'hour': 3600,
            'day': 86400,
            'week': 604800,
            'month': 2592000
        }
        
        bucket_seconds = intervals.get(interval.lower(), 3600)
        buckets: Dict[str, List[Dict]] = defaultdict(list)
        
        for entry in logs:
            ts_str = entry.get('timestamp') or entry.get('datetime')
            if not ts_str:
                continue
                
            try:
                dt = datetime.datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
                
                # Create bucket key based on interval
                if interval == 'minute':
                    bucket_key = dt.strftime('%Y-%m-%d %H:%M')
                elif interval == 'hour':
                    bucket_key = dt.strftime('%Y-%m-%d %H:00')
                elif interval == 'day':
                    bucket_key = dt.strftime('%Y-%m-%d 00:00')
                elif interval == 'week':
                    # ISO week number format
                    iso_cal = datetime.date.isocalendar(dt)
                    bucket_key = f"{iso_cal[0]}-W{iso_cal[1]:02}"
                elif interval == 'month':
                    bucket_key = dt.strftime('%Y-%m')
                else:
                    continue
                
                buckets[bucket_key].append(entry)
            except (ValueError, TypeError):
                # Skip entries with invalid timestamps
                pass
        
        return dict(buckets)
    
    def analyze_error_patterns(self, logs: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze error patterns in log entries.
        
        Args:
            logs: List of parsed log entry dictionaries
            
        Returns:
            Dictionary containing error analysis results including top errors,
            error frequency by source IP, and common error messages
        """
        if not logs:
            return {
                'error_count': 0,
                'top_errors_by_frequency': [],
                'errors_by_source_ip': {},
                'common_error_messages': []
            }
        
        # Filter to only error-level entries
        errors = [entry for entry in logs if 
                  (entry.get('level', '').upper() or '') in {'ERROR', 'CRITICAL', 'FATAL'}]
        
        error_count = len(errors)
        
        # Extract and count common error messages/patterns
        message_counter: Counter = Counter()
        ip_error_counts: Dict[str, int] = defaultdict(int)
        
        for entry in errors:
            msg = entry.get('message', '') or ''
            if msg.strip():
                # Normalize message by removing variable parts (timestamps, IDs)
                normalized_msg = self._normalize_message(msg)
                message_counter[normalized_msg] += 1
            
            ip = entry.get('ip') or entry.get('client_ip') or 'unknown'
            ip_error_counts[ip] += 1
        
        # Get top errors by frequency
        sorted_errors = message_counter.most_common(20)
        
        return {
            'error_count': error_count,
            'top_errors_by_frequency': [
                {'message': msg, 'count': count} 
                for msg, count in sorted_errors[:10]
            ],
            'errors_by_source_ip': dict(sorted(ip_error_counts.items(), key=lambda x: -x[1])[:20]),
            'common_error_messages': list(message_counter.most_common(5))
        }
    
    def analyze_response_codes(self, logs: List[Dict[str, Any]]) -> Dict[str, int]:
        """Analyze HTTP response code distribution.
        
        Args:
            logs: List of parsed log entry dictionaries
            
        Returns:
            Dictionary mapping status codes to their occurrence counts
        """
        if not logs:
            return {}
        
        # Extract and count status codes
        status_counter = Counter()
        
        for entry in logs:
            code_str = str(entry.get('status_code') or 
                        entry.get('response_code') or '')
            
            try:
                code_int = int(code_str)
                if 100 <= code_int < 600:  # Valid HTTP status codes
                    status_counter[code_int] += 1
            except (ValueError, TypeError):
                pass
        
        return dict(status_counter.most_common())
    
    def analyze_ip_activity(self, logs: List[Dict[str, Any]], 
                            top_n: int = 20) -> Dict[str, Any]:
        """Analyze IP address activity patterns.
        
        Args:
            logs: List of parsed log entry dictionaries
            top_n: Number of top IPs to return
            
        Returns:
            Dictionary containing IP statistics including request counts and error rates
        """
    if not logs:
        return {
            'total_unique_ips': 0,
            'top_ips_by_request_count': [],
            'suspicious_activity_threshold': None
        }
    
    # Extract IPs from log entries
    ip_counts = Counter()
    ip_errors = defaultdict(int)
    ip_requests = defaultdict(int)
    
    for entry in logs:
        ip_str = str(entry.get('ip') or 
                    entry.get('client_ip') or 
                    entry.get('remote_addr') or 'unknown')
        
        # Normalize IP (remove port if present, handle IPv6 properly)
        normalized_ip = self._normalize_ip(ip_str)
        
        ip_requests[normalized_ip] += 1
        
        level = str(entry.get('level', '')).upper()
        error_levels = {'ERROR', 'CRITICAL', 'FATAL'}
        if level in error_levels:
            ip_errors[normalized_ip] += 1
    
    # Calculate statistics for each IP
    ip_stats = []
    total_requests = sum(ip_counts.values())
    
    for ip, request_count in sorted(ip_requests.items(), key=lambda x: -x[1])[:top_n]:
        error_rate = (ip_errors[ip] / max(1, request_count)) * 100
        
        # Flag potentially suspicious activity (>5% errors or >1000 requests)
        is_suspicious = error_rate > 5.0 or request_count > 1000
        
        ip_stats.append({
            'ip': ip,
            'request_count': request_count,
            'error_count': ip_errors[ip],
            'error_rate_percent': round(error_rate, 2),
            'is_suspicious': is_suspicious
        })
    
    return {
        'total_unique_ips': len(ip_requests),
        'top_ips_by_request_count': ip_stats[:10],
        'suspicious_activity_threshold': {
            'high_error_rate_percent': 5.0,
            'high_request_volume': 1000
        }
    }
    
    def generate_summary_report(self, logs: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate a comprehensive summary report for log analysis.
        
        Args:
            logs: List of parsed log entry dictionaries
            
        Returns:
            Dictionary containing all aggregated statistics and reports
        """
    if not logs:
        return {
            'basic_stats': {},
            'time_analysis': {},
            'error_analysis': {},
            'response_codes': {},
            'ip_activity': {}
        }
    
    # Calculate various analyses
    basic = self.calculate_basic_stats(logs)
    time_agg = self.aggregate_by_time(logs, interval='hour')
    error_patterns = self.analyze_error_patterns(logs)
    response_codes = self.analyze_response_codes(logs)
    ip_activity = self.analyze_ip_activity(logs, top_n=20)
    
    return {
        'basic_stats': basic,
        'time_analysis': time_agg,
        'error_analysis': error_patterns,
        'response_codes': response_codes,
        'ip_activity': ip_activity,
        'generated_at': datetime.datetime.now().isoformat()
    }
    
    def _normalize_message(self, message: str) -> str:
        """Normalize a log message for pattern matching.
        
        Removes variable parts like timestamps, IDs, and IP addresses to find common patterns.
        """
        if not message or len(message) < 10:
            return message
        
    # Remove timestamp-like patterns at the beginning
    import re
    
    normalized = message.strip()
    
    # Common pattern variations to remove
    patterns_to_remove = [
        r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}',  # ISO timestamp
        r'\[\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}',  # Bracketed timestamp
        r'ID\s*[:=]\s*\w+',  # Request IDs
        r'request_id=\S+',  # Query param style IDs
    ]
    
    for pattern in patterns_to_remove:
        normalized = re.sub(pattern, '', normalized)
    
    return normalized.strip()
    
    def _normalize_ip(self, ip_str: str) -> str:
        """Normalize IP address string.
        
        Removes port numbers and standardizes format.
        """
    if not ip_str or len(ip_str) < 4:
            return 'unknown'
            
    # Remove IPv6 zone ID (e.g., fe80::1%eth0 -> fe80::1)
    normalized = re.sub(r'%\w+', '', str(ip_str))
    
    # Remove port from IPv4 addresses if present
    ipv4_pattern = r'^(\d{1,3}\.){3}\d{1,3}:(\d+)$'
    match = re.match(ipv4_pattern, normalized)
    if match:
        return match.group(1)  # Return just the IP without port
    
    return normalized.strip()


def get_aggregator_instance() -> LogAggregator:
    """Factory function to create aggregator instances.
    
    Returns a singleton instance for consistent behavior across modules.
    """
    return LogAggregator()


# Module-level convenience functions

def aggregate_logs(logs: List[Dict[str, Any]], 
                   interval: str = 'hour') -> Dict[str, Any]:
    """Convenience function to quickly aggregate logs by time."""
    aggregator = get_aggregator_instance()
    return aggregator.aggregate_by_time(logs, interval=interval)


def analyze_logs(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Convenience function to perform full log analysis."""
    aggregator = get_aggregator_instance()
    return aggregator.generate_summary_report(logs)


if __name__ == '__main__':
    # Example usage when run directly
    sample_logs = [
        {
            'timestamp': '2024-01-15T10:30:45Z',
            'level': 'INFO',
            'message': 'User logged in successfully',
            'ip': '192.168.1.100'
        },
        {
            'timestamp': '2024-01-15T10:31:00Z',
            'level': 'ERROR',
            'message': 'Database connection failed',
            'ip': '192.168.1.101'
        },
    ]
    
    aggregator = LogAggregator()
    report = aggregator.generate_summary_report(sample_logs)
    print(report['basic_stats'])
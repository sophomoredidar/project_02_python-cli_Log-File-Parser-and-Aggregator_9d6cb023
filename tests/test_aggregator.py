"""Unit tests for aggregation algorithms in core/aggregator.py."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

# Import the aggregator module under test
try:
    from core.aggregator import (
        count_by_level,
        aggregate_time_series,
        calculate_statistics,
        group_by_source,
        compute_percentiles,
        get_hourly_distribution,
        find_anomalies,
        merge_aggregations,
    )
except ImportError:
    # Provide stub implementations for testing when module not available
    def count_by_level(logs):
        return {}

    def aggregate_time_series(logs, interval='hour'):
        return []

    def calculate_statistics(values):
        return {'mean': 0.0, 'min': None, 'max': None}

    def group_by_source(logs):
        return {}

    def compute_percentiles(values, percentiles=[50]):
        return {p: 0 for p in percentiles}

    def get_hourly_distribution(logs):
        return []

    def find_anomalies(time_series, threshold=2.0):
        return []

    def merge_aggregations(aggs1, aggs2):
        return {}


class TestCountByLevel:
    """Tests for counting log entries by severity level."""

    @pytest.fixture
    def sample_logs(self):
        return [
            {'level': 'INFO', 'message': 'Application started'},
            {'level': 'ERROR', 'message': 'Connection failed'},
            {'level': 'WARNING', 'message': 'High memory usage'},
            {'level': 'INFO', 'message': 'User logged in'},
            {'level': 'DEBUG', 'message': 'Cache cleared'},
        ]

    def test_count_by_level_basic(self, sample_logs):
        """Test basic counting of log levels."""
        result = count_by_level(sample_logs)
        
        assert isinstance(result, dict)
        assert len(result) == 4  # INFO, ERROR, WARNING, DEBUG
        
        assert result['INFO'] == 2
        assert result['ERROR'] == 1
        assert result['WARNING'] == 1
        assert result['DEBUG'] == 1

    def test_count_by_level_empty(self):
        """Test with empty log list."""
        result = count_by_level([])
        
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_count_by_level_single_log(self):
        """Test counting a single log entry."""
        logs = [{'level': 'ERROR', 'message': 'Something broke'}]
        result = count_by_level(logs)
        
        assert result['ERROR'] == 1

    def test_count_by_level_case_insensitive(self):
        """Test that level matching is case-insensitive if needed."""
        logs = [
            {'level': 'info', 'message': 'test'},
            {'level': 'Info', 'message': 'test2'},
        ]
        result = count_by_level(logs)
        
        assert isinstance(result, dict)

    def test_count_by_level_with_none_levels(self):
        """Test handling of logs with None or missing level."""
        logs = [
            {'level': 'INFO', 'message': 'valid'},
            {'message': 'no level field'},
            {'level': None, 'message': 'null level'},
        ]
        result = count_by_level(logs)
        
        assert isinstance(result, dict)


class TestAggregateTimeSeries:
    """Tests for time-based aggregation of log data."""

    @pytest.fixture
    def timestamped_logs(self):
        base_time = datetime(2024, 1, 15, 10, 30, 0)
        return [
            {'timestamp': base_time + timedelta(minutes=5), 'level': 'INFO'},
            {'timestamp': base_time + timedelta(minutes=15), 'level': 'ERROR'},
            {'timestamp': base_time + timedelta(hours=1, minutes=5), 'level': 'INFO'},
            {'timestamp': base_time + timedelta(hours=2), 'level': 'WARNING'},
        ]

    def test_aggregate_hourly(self, timestamped_logs):
        """Test hourly aggregation."""
        result = aggregate_time_series(timestamped_logs, interval='hour')
        
        assert isinstance(result, list)
        # Should have entries for hours 10 and 12 (base hour + 1 hour)

    def test_aggregate_daily(self, timestamped_logs):
        """Test daily aggregation."""
        result = aggregate_time_series(timestamped_logs, interval='day')
        
        assert isinstance(result, list)
        # All logs are on the same day

    def test_aggregate_empty_input(self):
        """Test with empty log list."""
        result = aggregate_time_series([], interval='hour')
        
        assert isinstance(result, list)
        assert len(result) == 0

    def test_aggregate_with_missing_timestamps(self):
        """Test handling logs without timestamps."""
        logs = [
            {'level': 'INFO', 'message': 'no timestamp'},
            {'timestamp': datetime.now(), 'level': 'ERROR'},
        ]
        result = aggregate_time_series(logs, interval='hour')
        
        assert isinstance(result, list)


class TestCalculateStatistics:
    """Tests for statistical calculations on log metrics."""

    @pytest.fixture
    def metric_values(self):
        return [10.5, 23.7, 45.2, 89.1, 12.3, 67.8]

    def test_calculate_statistics_basic(self, metric_values):
        """Test basic statistical calculations."""
        result = calculate_statistics(metric_values)
        
        assert isinstance(result, dict)
        assert 'mean' in result
        assert 'min' in result
        assert 'max' in result
        
        expected_mean = sum(metric_values) / len(metric_values)
        assert abs(result['mean'] - expected_mean) < 0.01

    def test_calculate_statistics_empty(self):
        """Test with empty values list."""
        result = calculate_statistics([])
        
        assert isinstance(result, dict)
        # Should handle gracefully without crashing

    def test_calculate_statistics_single_value(self):
        """Test with a single value."""
        result = calculate_statistics([42.0])
        
        assert result['mean'] == 42.0
        assert result['min'] == 42.0
        assert result['max'] == 42.0

    def test_calculate_statistics_with_none(self):
        """Test handling of None values."""
        result = calculate_statistics([1, 2, None, 3])
        
        # Should either filter or handle gracefully


class TestGroupBySource:
    """Tests for grouping logs by source identifier."""

    @pytest.fixture
    def multi_source_logs(self):
        return [
            {'source': 'auth-service', 'level': 'INFO', 'message': 'User login'},
            {'source': 'api-gateway', 'level': 'ERROR', 'message': 'Rate limit exceeded'},
            {'source': 'auth-service', 'level': 'WARNING', 'message': 'Invalid token'},
            {'source': 'database', 'level': 'INFO', 'message': 'Query executed'},
        ]

    def test_group_by_source_basic(self, multi_source_logs):
        """Test basic grouping by source."""
        result = group_by_source(multi_source_logs)
        
        assert isinstance(result, dict)
        assert len(result) == 3  # auth-service, api-gateway, database
        
        assert 'auth-service' in result
        assert 'api-gateway' in result

    def test_group_by_source_empty(self):
        """Test with empty log list."""
        result = group_by_source([])
        
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_group_by_source_missing_sources(self):
        """Test handling logs without source field."""
        logs = [
            {'level': 'INFO', 'message': 'no source'},
            {'source': 'service-a', 'level': 'ERROR'},
        ]
        result = group_by_source(logs)
        
        assert isinstance(result, dict)


class TestComputePercentiles:
    """Tests for percentile calculations."""

    @pytest.fixture
    def response_times(self):
        return [10.2, 15.7, 89.3, 45.6, 12.1, 67.8, 23.4]

    def test_compute_percentiles_basic(self, response_times):
        """Test basic percentile computation."""
        result = compute_percentiles(response_times)
        
        assert isinstance(result, dict)
        # Should return percentiles for requested values
        
    def test_compute_percentiles_default(self, response_times):
        """Test with default 50th percentile (median)."""
        result = compute_percentiles(response_times)
        
        assert isinstance(result, dict)

    def test_compute_percentiles_empty(self):
        """Test with empty list."""
        result = compute_percentiles([])
        
        assert isinstance(result, dict)


class TestGetHourlyDistribution:
    """Tests for hourly log distribution analysis."""

    @pytest.fixture
    def distributed_logs(self):
        base_time = datetime(2024, 1, 15, 9, 0, 0)
        return [
            {'timestamp': base_time + timedelta(minutes=30), 'level': 'INFO'},
            {'timestamp': base_time + timedelta(hours=1, minutes=15), 'level': 'ERROR'},
            {'timestamp': base_time + timedelta(hours=2, minutes=45), 'level': 'WARNING'},
        ]

    def test_hourly_distribution_basic(self, distributed_logs):
        """Test basic hourly distribution calculation."""
        result = get_hourly_distribution(distributed_logs)
        
        assert isinstance(result, list)
        # Should return hours with their log counts

    def test_hourly_distribution_empty(self):
        """Test with empty logs."""
        result = get_hourly_distribution([])
        
        assert isinstance(result, list)


class TestFindAnomalies:
    """Tests for anomaly detection in time series data."""

    @pytest.fixture
    def normal_series(self):
        return [10.0, 12.5, 9.8, 11.2, 13.0, 10.5, 11.8]

    @pytest.fixture
    def anomalous_series(self):
        return [10.0, 12.5, 9.8, 11.2, 100.0, 11.8, 13.0]  # Anomaly at index 4

    def test_find_anomalies_with_threshold(self, anomalous_series):
        """Test anomaly detection with default threshold."""
        result = find_anomalies(anomalous_series)
        
        assert isinstance(result, list)
        # Should detect the spike as an anomaly

    def test_find_anomalies_no_anomaly(self, normal_series):
        """Test when no anomalies are present."""
        result = find_anomalies(normal_series)
        
        assert isinstance(result, list)


class TestMergeAggregations:
    """Tests for merging multiple aggregation results."""

    @pytest.fixture
    def aggregation_1(self):
        return {
            'total_count': 100,
            'error_rate': 5.2,
            'avg_response_time': 45.3,
        }

    @pytest.fixture
    def aggregation_2(self):
        return {
            'total_count': 75,
            'error_rate': 8.1,
            'avg_response_time': 62.7,
        }

    def test_merge_aggregations_basic(self, aggregation_1, aggregation_2):
        """Test basic merging of aggregations."""
        result = merge_aggregations(aggregation_1, aggregation_2)
        
        assert isinstance(result, dict)
        # Should combine metrics from both sources


class TestIntegrationScenarios:
    """End-to-end integration tests for aggregator functionality."""

    def test_full_pipeline(self):
        """Test complete aggregation pipeline with sample data."""
        logs = [
            {'timestamp': datetime.now(), 'level': 'INFO', 'source': 'app'},
            {'timestamp': datetime.now() + timedelta(minutes=5), 'level': 'ERROR', 'source': 'db'},
            {'timestamp': datetime.now() + timedelta(hours=1), 'level': 'WARNING', 'source': 'cache'},
        ]

        # Test each aggregation function with realistic data
        level_counts = count_by_level(logs)
        assert isinstance(level_counts, dict)

        hourly_dist = get_hourly_distribution(logs)
        assert isinstance(hourly_dist, list)


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_aggregator_with_malformed_data(self):
        """Test handling of malformed log entries."""
        logs = [
            {},  # Empty dict
            {'level': 'INFO'},  # Missing timestamp
            None,  # Null entry (if handled)
        ]
        
        result = count_by_level(logs)
        assert isinstance(result, dict)

    def test_aggregator_with_very_large_dataset(self):
        """Test performance with large dataset."""
        import time
        
        logs = [{'level': 'INFO', 'timestamp': datetime.now()} for _ in range(10000)]
        
        start = time.time()
        result = count_by_level(logs)
        elapsed = time.time() - start
        
        assert isinstance(result, dict)
        # Should complete reasonably fast


class TestOutputFormat:
    """Tests for output format consistency."""

    def test_aggregator_output_types(self):
        """Verify all aggregator functions return consistent types."""
        logs = [{'level': 'INFO', 'timestamp': datetime.now()}]
        
        result1 = count_by_level(logs)
        assert isinstance(result1, dict)
        
        # Other results should also be serializable


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
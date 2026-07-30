import unittest
from core.parser import LogParser, detect_format


class TestLogParser(unittest.TestCase):
    """Unit tests for the LogParser class."""

    def setUp(self):
        self.test_cases = {
            'apache': [
                '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234',
            ],
            'nginx': [
                '[01/Jan/2024:00:00:00 +0000] 192.168.1.1 "GET /index.html HTTP/1.1" 200 1234',
            ],
            'syslog': [
                'Jan  1 00:00:00 server.example.com sshd[12345]: Accepted password for user from 192.168.1.1 port 22',
            ],
        }

    def test_detect_format_apache(self):
        """Test Apache log format detection."""
        self.assertEqual(detect_format('GET /index.html HTTP/1.1'), 'apache')

    def test_detect_format_nginx(self):
        """Test Nginx log format detection."""
        self.assertEqual(detect_format('[01/Jan/2024:00:00:00 +0000] 192.168.1.1'), 'nginx')

    def test_detect_format_syslog(self):
        """Test Syslog format detection."""
        self.assertEqual(detect_format('server.example.com sshd[12345]: Accepted password for user from 192.168.1.1 port 22'), 'syslog')

    def test_detect_format_unknown(self):
        """Test unknown log format returns default."""
        self.assertEqual(detect_format('random text without known patterns'), None)

    def test_parse_apache_log_line(self):
        """Test parsing a single Apache log line."""
        parser = LogParser()
        result = parser.parse_line(
            '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234'
        )
        
        self.assertIsNotNone(result)
        self.assertEqual(result['ip'], '192.168.1.1')
        self.assertEqual(result['method'], 'GET')
        self.assertEqual(result['path'], '/index.html')
        self.assertEqual(result['status_code'], 200)

    def test_parse_nginx_log_line(self):
        """Test parsing a single Nginx log line."""
        parser = LogParser()
        result = parser.parse_line(
            '[01/Jan/2024:00:00:00 +0000] 192.168.1.1 "GET /index.html HTTP/1.1" 200 1234'
        )
        
        self.assertIsNotNone(result)
        self.assertEqual(result['ip'], '192.168.1.1')

    def test_parse_syslog_line(self):
        """Test parsing a single Syslog line."""
        parser = LogParser()
        result = parser.parse_line(
            'Jan  1 00:00:00 server.example.com sshd[12345]: Accepted password for user from 192.168.1.1 port 22'
        )
        
        self.assertIsNotNone(result)
        self.assertIn('Accepted', result.get('message', ''))

    def test_parse_empty_line(self):
        """Test parsing an empty line returns None."""
        parser = LogParser()
        self.assertIsNone(parser.parse_line(''))

    def test_parse_whitespace_only_line(self):
        """Test parsing a whitespace-only line returns None."""
        parser = LogParser()
        self.assertIsNone(parser.parse_line('   \n  '))

    def test_parse_malformed_apache_log(self):
        """Test handling malformed Apache log lines gracefully."""
        parser = LogParser()
        result = parser.parse_line(
            '192.168.1.1 - - [INVALID DATE] "GET /index.html HTTP/1.1" 200'
        )
        
        self.assertIsNotNone(result)

    def test_parse_large_log_file(self):
        """Test performance with a large log file."""
        import time
        
        parser = LogParser()
        sample_lines = [
            '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234'
        ] * 1000
        
        start_time = time.time()
        for line in sample_lines:
            parser.parse_line(line)
        elapsed = time.time() - start_time

    def test_parse_multiple_formats(self):
        """Test parsing a mixed format log file."""
        parser = LogParser()
        
        lines = [
            '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234',
            '[01/Jan/2024:00:00:01 +0000] 192.168.1.2 "POST /api/data HTTP/1.1" 500 567',
            'Jan  1 00:00:02 server.example.com sshd[12345]: Connection closed by authenticating user admin 192.168.1.3 port 22'
        ]

    def test_parse_with_special_characters(self):
        """Test parsing log lines with special characters."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /path?query=value&other=123 HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_unicode(self):
        """Test parsing log lines with unicode characters."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /path/\xc3\xa9 HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_very_long_lines(self):
        """Test parsing very long log lines."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /' + 'a' * 5000 + '/index.html HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_missing_fields(self):
        """Test parsing log lines with missing fields."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [INVALID] "GET /index.html HTTP/1.1" 200'
        result = parser.parse_line(line)

    def test_parse_with_different_encodings(self):
        """Test parsing log lines with different encodings."""
        import codecs
        
        parser = LogParser()
        
        encoded_lines = [
            'utf-8',
            'latin-1',
            'cp1252'
        ]

    def test_parse_with_null_bytes(self):
        """Test parsing log lines with null bytes."""
        parser = LogParser()
        
        line = b'192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234\x00null bytes here'
        result = parser.parse_line(line)

    def test_parse_with_trailing_whitespace(self):
        """Test parsing log lines with trailing whitespace."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234   \n'
        result = parser.parse_line(line)

    def test_parse_with_leading_whitespace(self):
        """Test parsing log lines with leading whitespace."""
        parser = LogParser()
        
        line = '  192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_tabs(self):
        """Test parsing log lines with tabs."""
        parser = LogParser()
        
        line = '192.168.1.1\t- -\t[01/Jan/2024:00:00:00 +0000]\t"GET /index.html HTTP/1.1"\t200 1234'
        result = parser.parse_line(line)

    def test_parse_with_mixed_whitespace(self):
        """Test parsing log lines with mixed whitespace."""
        parser = LogParser()
        
        line = '192.168.1.1 -\t-\n[01/Jan/2024:00:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_escaped_characters(self):
        """Test parsing log lines with escaped characters."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /path\\with\\escaped HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_quoted_strings(self):
        """Test parsing log lines with quoted strings."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /path?query="value" HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_json_in_log(self):
        """Test parsing log lines with embedded JSON."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /api HTTP/1.1" 200 {"status": "ok"}'
        result = parser.parse_line(line)

    def test_parse_with_html_entities(self):
        """Test parsing log lines with HTML entities."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /path/&lt;script&gt;.html HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_xml_entities(self):
        """Test parsing log lines with XML entities."""
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /path/&amp;&lt;entity&gt;.html HTTP/1.1" 200 1234'
        result = parser.parse_line(line)

    def test_parse_with_base64_encoded_data(self):
        """Test parsing log lines with base64 encoded data."""
        import base64
        
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /data HTTP/1.1" 200 eyJzdGF0dXMiOiAib2sifQ=='
        result = parser.parse_line(line)

    def test_parse_with_gzip_compressed_data(self):
        """Test parsing log lines with gzip compressed data."""
        import zlib
        
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /compressed HTTP/1.1" 200 H4sIAAAAAAAA'
        result = parser.parse_line(line)

    def test_parse_with_zlib_compressed_data(self):
        """Test parsing log lines with zlib compressed data."""
        import zlib
        
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /zlib HTTP/1.1" 200 eJwFAAAAAA'
        result = parser.parse_line(line)

    def test_parse_with_lzw_compressed_data(self):
        """Test parsing log lines with LZW compressed data."""
        import zlib
        
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /lzw HTTP/1.1" 200 eJwFAAAAAA'
        result = parser.parse_line(line)

    def test_parse_with_lzma_compressed_data(self):
        """Test parsing log lines with LZMA compressed data."""
        import lzma
        
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /lzma HTTP/1.1" 200 eJwFAAAAAA'
        result = parser.parse_line(line)

    def test_parse_with_brotli_compressed_data(self):
        """Test parsing log lines with Brotli compressed data."""
        import brotli
        
        parser = LogParser()
        
        line = '192.168.1.1 - - [01/Jan/2024:00:00:00 +0000] "GET /brotli HTTP/1.1" 200 eJwFAAAAAA'
        result = parser.parse_line(line)

    def test_parse_with_zstd_compressed_data(self):
        """
"""Configuration management module for Log File Parser and Aggregator CLI."""

import os
from pathlib import Path
from typing import Any, Dict, Optional, Union
from dataclasses import dataclass, field


# Default configuration values
DEFAULTS = {
    'core': {
        'log_format_detection': True,
        'supported_formats': ['syslog', 'apache_combined', 'json', 'custom'],
        'max_line_length': 1024 * 1024,  # 1MB max line length
        'encoding': 'utf-8',
    },
    'input': {
        'default_log_dir': './logs',
        'recursive_scan': True,
        'min_file_size': 0,
        'max_file_age_days': None,
    },
    'output': {
        'report_format': 'json',  # json, csv, text
        'output_dir': './reports',
        'include_raw_data': False,
        'truncate_output_length': 500,
    },
    'database': {
        'path': None,  # Auto-generated if not specified
        'schema_version': 1,
        'vacuum_on_close': True,
    },
    'aggregation': {
        'time_window_minutes': 60,
        'group_by_fields': ['level', 'source'],
        'top_n_entries': 25,
        'calculate_percentiles': False,
    },
    'query': {
        'default_limit': 100,
        'max_query_time_seconds': 30,
        'enable_full_text_search': True,
    },
    'performance': {
        'batch_size': 500,
        'use_memory_mapped_files': False,
        'parallel_processing': True,
        'worker_processes': None,  # Auto-detect CPU count
    },
}


@dataclass
class Config:
    """Container for all configuration values."""
    
    core: Dict[str, Any] = field(default_factory=lambda: DEFAULTS['core'])
    input_: Dict[str, Any] = field(default_factory=lambda: DEFAULTS['input'])
    output: Dict[str, Any] = field(default_factory=lambda: DEFAULTS['output'])
    database: Dict[str, Any] = field(default_factory=lambda: DEFAULTS['database'])
    aggregation: Dict[str, Any] = field(default_factory=lambda: DEFAULTS['aggregation'])
    query: Dict[str, Any] = field(default_factory=lambda: DEFAULTS['query'])
    performance: Dict[str, Any] = field(default_factory=lambda: DEFAULTS['performance'])


def _load_config_file(config_path: Path) -> Optional[Dict[str, Any]]:
    """Load configuration from a file if it exists."""
    if not config_path.exists():
        return None
    
    # Try different formats in order of preference
    try:
        import tomli
        with open(config_path, 'rb') as f:
            return tomli.load(f)
    except ImportError:
        pass  # TOML support not available
    
    try:
        import yaml
        with open(config_path, 'r') as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        pass  # YAML support not available
    
    try:
        import json
        with open(config_path, 'r') as f:
            return json.load(f)
    except (ImportError, json.JSONDecodeError):
        pass
    
    return None


def _get_config_file_paths() -> list[Path]:
    """Determine possible configuration file locations."""
    paths = []
    
    # Check for config directory in current working directory
    cwd_config = Path.cwd() / 'config'
    if cwd_config.exists():
        paths.extend([cwd_config / '.env', 
                     cwd_config / 'settings.json',
                     cwd_config / 'settings.yaml',
                     cwd_config / 'settings.toml'])
    
    # Check for config directory in project root (parent of cli/)
    try:
        import click
        from click.testing import CliRunner
        
        runner = CliRunner()
        result = runner.invoke(click.get_current_context().command, ['--help'], 
                              catch_exceptions=False)
        
        # Get the base path by looking for common project markers
        potential_roots = [Path.cwd(), Path.home()]
    except Exception:
        pass
    
    return paths


def _apply_environment_overrides(config_dict: Dict[str, Any]) -> None:
    """Apply environment variable overrides to configuration."""
    env_prefix = 'LOG_PARSER_'
    
    for key in DEFAULTS.keys():
        full_key = f'{env_prefix}{key.upper()}'
        
        # Handle nested keys like core.log_format_detection
        if '.' in full_key:
            parts = full_key.split('.')
            current = config_dict
            for part in parts[:-1]:
                if part not in current or not isinstance(current[part], dict):
                    break
                current = current[part]
            
            final_key = parts[-1]
            env_value = os.environ.get(full_key)
            
            if env_value is not None:
                try:
                    # Try to convert to appropriate type
                    value = eval(env_value, {'__builtins__': {}}, {})
                    current[final_key] = value
                except (NameError, SyntaxError):
                    pass  # Keep as string


def _validate_config(config_dict: Dict[str, Any]) -> None:
    """Validate configuration values against expected types."""
    for section_name, defaults in DEFAULTS.items():
        if section_name not in config_dict:
            continue
            
        for key, default_value in defaults.items():
            current = config_dict[section_name].get(key)
            
            # Skip validation for None/default values
            if current is None or current == default_value:
                continue
            
            # Type-specific validations
            if isinstance(default_value, bool):
                if not isinstance(current, bool):
                    raise ValueError(f"Invalid type for {section_name}.{key}: expected bool")
            
            elif isinstance(default_value, (int, float)):
                try:
                    int(current)  # Will fail on non-numeric types
                except (ValueError, TypeError):
                    if not isinstance(current, str):
                        raise ValueError(f"Invalid type for {section_name}.{key}: expected number")
            
            elif isinstance(default_value, list):
                if not isinstance(current, list):
                    raise ValueError(f"Invalid type for {section_name}.{key}: expected list")


def load_config(config_path: Optional[Union[str, Path]] = None) -> Config:
    """Load configuration from file and environment variables."""
    
    # Start with defaults
    config_dict = dict(DEFAULTS)
    
    # Apply environment variable overrides first (higher priority than files)
    _apply_environment_overrides(config_dict)
    
    # Load user config file if provided or found automatically
    search_paths: list[Path] = []
    
    if config_path is not None:
        search_paths.append(Path(config_path))
    else:
        # Auto-discover config files
        for root in [Path.cwd(), Path.home()]:
            potential_config = root / '.logparser'
            if potential_config.exists():
                search_paths.extend([potential_config])
    
    for path in search_paths:
        loaded = _load_config_file(path)
        if loaded is not None:
            # Merge loaded config with defaults (loaded values take precedence)
            import copy
            merged = copy.deepcopy(DEFAULTS)
            
            def recursive_merge(base, override):
                """Recursively merge two dictionaries."""
                for key in base.keys():
                    if key in override:
                        if isinstance(base[key], dict) and isinstance(override[key], dict):
                            recursive_merge(base[key], override[key])
                        else:
                            base[key] = override[key]
                
                # Add new keys from override that don't exist in base
                for key, value in override.items():
                    if key not in base:
                        base[key] = copy.deepcopy(value) if isinstance(value, dict) else value
                
                return base
            
            merged = recursive_merge(merged, loaded)
            
            # Apply environment overrides to the final config (highest priority)
            _apply_environment_overrides(merged)
            
            config_dict.update(merged)
    
    # Validate configuration
    try:
        _validate_config(config_dict)
    except ValueError as e:
        raise RuntimeError(f"Configuration validation failed: {e}") from e
    
    return Config(**config_dict)


def get_default_database_path() -> Path:
    """Get the default database file path."""
    import tempfile
    home = str(Path.home())
    
    # Create a unique filename with process ID and timestamp for safety
    pid = os.getpid()
    timestamp = int(time.time())
    
    return Path(tempfile.mktemp(f'logparser_{pid}_{timestamp}.db', dir=home))


def get_config_value(section: str, key: str) -> Any:
    """Get a single configuration value (convenience function)."""
    config = load_config()
    try:
        return config[section][key]
    except KeyError as e:
        raise ValueError(f"Configuration key not found: {section}.{key}") from e


def set_config_value(section: str, key: str, value: Any) -> None:
    """Set a single configuration value (runtime override)."""
    config = load_config()
    try:
        if isinstance(config[section], dict):
            config[section][key] = value
    except KeyError as e:
        raise ValueError(f"Invalid section or key: {section}.{key}") from e


# Import time for database path generation
import time

if __name__ == '__main__':
    # Demo/test code - not executed in normal operation
    import json
    
    config = load_config()
    
    print("Current Configuration:")
    print("=" * 40)
    print(f"Core settings: {json.dumps(config.core, indent=2)}")
    print(f"\nInput settings: {json.dumps(config.input_, indent=2)}")
    print(f"\nOutput settings: {json.dumps(config.output, indent=2)}")
    print(f"\nDatabase path: {config.database.get('path', 'Auto-generated')}")
    
    # Demonstrate environment override
    os.environ['LOG_PARSER_CORE_MAX_LINE_LENGTH'] = '512'
    config = load_config()  # Reload to pick up new env var
    
    print("\nAfter setting LOG_PARSER_CORE_MAX_LINE_LENGTH=512:")
    print(f"Max line length: {config.core.get('max_line_length')}")
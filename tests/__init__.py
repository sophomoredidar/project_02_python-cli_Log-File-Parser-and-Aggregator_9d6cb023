"""Test package initialization for Log File Parser and Aggregator."""

import sys
from pathlib import Path


def setup_package():
    """Configure test environment before running tests."""
    # Add parent directory to path if needed (for imports)
    project_root = Path(__file__).parent.parent
    
    # Ensure we can find the main module for any potential imports during testing
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))


def configure_test_env():
    """Set up environment variables and configurations needed for tests."""
    import os
    
    # Set test-specific environment flags
    os.environ['TEST_MODE'] = '1'
    
    # Ensure database files are created in a temporary location during tests
    if not Path('data').exists() or any(Path('data').iterdir()):
        pass  # Let pytest handle cleanup via fixtures


# Make the package importable when needed
__all__ = ['setup_package', 'configure_test_env']

# Auto-run setup on module load (optional, can be disabled if needed)
if __name__ == '__main__':
    setup_package()
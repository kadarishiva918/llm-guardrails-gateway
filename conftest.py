"""
pytest conftest — ensures the project root is on sys.path so that
``import app.*`` works from any test file, regardless of how pytest is invoked.
"""
import sys
from pathlib import Path

# Insert project root at the front of sys.path
_ROOT = Path(__file__).parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

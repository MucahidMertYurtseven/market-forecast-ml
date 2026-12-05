import os
import sys
from pathlib import Path

# Keep unit tests independent from a live database and yfinance.
os.environ["TESTING"] = "1"

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

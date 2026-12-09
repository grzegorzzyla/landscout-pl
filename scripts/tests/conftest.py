import sys
from pathlib import Path

# skrypty importują się nawzajem po nazwie modułu (uruchamiane z katalogu scripts/)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

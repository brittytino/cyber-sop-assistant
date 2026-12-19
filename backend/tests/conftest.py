"""
Test setup. The unit tests are hermetic: no database server, no model download, no network.

* Required settings are given dummy values before the app is imported.
* Heavy third-party packages (chromadb, sentence-transformers) are replaced with stubs.
"""
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("GROQ_API_KEY", "test-groq-key")
os.environ.setdefault("OPENROUTER_API_KEY", "test-openrouter-key")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ["JWT_SECRET_KEY"] = "unit-test-secret-not-for-production"

for heavy in ("chromadb", "sentence_transformers"):
    sys.modules.setdefault(heavy, MagicMock())

"""Point d'entrée WSGI pour le déploiement sur PythonAnywhere."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.server import RouterApp, make_wsgi_app  # noqa: E402

router = RouterApp(require_auth=True)
application = make_wsgi_app(router)


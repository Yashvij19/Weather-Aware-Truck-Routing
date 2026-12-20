from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure backend root is on sys.path so `config` and `apps` import cleanly on Vercel.
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

from django.core.wsgi import get_wsgi_application  # noqa: E402

# Vercel Python runtime looks for `app` (or `application`).
app = get_wsgi_application()
application = app

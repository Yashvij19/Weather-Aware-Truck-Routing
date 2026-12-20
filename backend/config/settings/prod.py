import os

from .base import *  # noqa: F403

DEBUG = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Allow Vercel frontend previews/deployments if CORS_ALLOWED_ORIGINS is not explicitly overridden.
CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^https://.*\.vercel\.app$",
]

# If deploying to Vercel without a Mapbox key, allow fake providers automatically unless overridden.
if "FAKE_PROVIDERS" not in os.environ and not os.environ.get("MAPBOX_ACCESS_TOKEN"):
    FAKE_PROVIDERS = True

import os

from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
# Default to fake providers in dev if no Mapbox token is supplied.
if "FAKE_PROVIDERS" not in os.environ and not os.environ.get("MAPBOX_ACCESS_TOKEN"):
    FAKE_PROVIDERS = True

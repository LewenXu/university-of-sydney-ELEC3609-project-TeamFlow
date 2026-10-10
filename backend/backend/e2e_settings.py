"""Disposable browser-test settings, selected only by scripts/run_e2e.py.

Functional browser suites repeatedly authenticate several roles from localhost.
Their login budget is separate from default-settings security/throttling tests.
"""
import os

from .settings import *  # noqa: F403

if os.environ.get("TEAMFLOW_E2E_RUN") != "1" or not os.environ.get("TEAMFLOW_DB_PATH"):
    raise RuntimeError("Browser-test settings require the isolated scripts/run_e2e.py environment.")

if IS_PRODUCTION:  # noqa: F405
    raise RuntimeError("Browser-test settings cannot run in production.")

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        **REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],  # noqa: F405
        "login": "1000/minute",
        "register": "1000/hour",
    },
}

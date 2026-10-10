"""TeamFlow intentionally uses its independent, role-limited control panel.

The built-in Django admin application and URL are not enabled in production or
development, so operational users never receive framework-level model access.
"""

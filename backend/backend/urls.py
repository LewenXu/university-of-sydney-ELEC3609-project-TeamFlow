from django.urls import include, path

from core import interoperability
from core.template_views import ServiceIndexView
from core.views import CsrfCookieView, HealthView


urlpatterns = [
    path("api/", include("core.urls")),
    path("api/admin/", include("administration_panel.urls")),
    path("api/csrf/", CsrfCookieView.as_view(), name="csrf-cookie"),
    path("api/health/", HealthView.as_view(), name="health"),
    path("services/", ServiceIndexView.as_view(), name="service-index"),
    path("services/league.xml", interoperability.league_xml, name="league-xml"),
    path("services/league.soap", interoperability.league_soap, name="league-soap"),
]

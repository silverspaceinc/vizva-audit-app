from django.urls import path

from .views import audit_dashboard, debug_actor, ping_write

urlpatterns = [
    path("dashboard/", audit_dashboard, name="audit_dashboard"),
    path("debug-actor/", debug_actor, name="audit_debug_actor"),
    path("ping-write/", ping_write, name="audit_ping_write"),
]

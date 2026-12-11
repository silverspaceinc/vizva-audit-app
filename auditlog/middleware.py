from __future__ import annotations

import uuid
from typing import Optional

from django.db import connection
from django.utils.deprecation import MiddlewareMixin


def _client_ip(request) -> Optional[str]:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class AuditActorMiddleware(MiddlewareMixin):
    """
    Ensure Postgres session vars are available to DB triggers.

    Use process_view so this runs as close as possible to the view execution.
    Use set_config(..., false) so it persists for the lifetime of the DB session.
    (With CONN_MAX_AGE=0 the session is short-lived anyway.)
    """

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = getattr(request, "user", None)

        actor_user_id = ""
        actor_username = ""
        if user is not None and getattr(user, "is_authenticated", False):
            actor_user_id = str(user.id)
            actor_username = user.get_username()

        client_ip = _client_ip(request) or ""
        user_agent = request.META.get("HTTP_USER_AGENT", "") or ""
        request_id = request.META.get("HTTP_X_REQUEST_ID") or str(uuid.uuid4())

        # Force a real connection, then set vars on that same session.
        connection.ensure_connection()

        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('app.actor_user_id', %s, false)", [actor_user_id])
            cursor.execute("SELECT set_config('app.actor_username', %s, false)", [actor_username])
            cursor.execute("SELECT set_config('app.client_ip', %s, false)", [client_ip])
            cursor.execute("SELECT set_config('app.user_agent', %s, false)", [user_agent])
            cursor.execute("SELECT set_config('app.request_id', %s, false)", [request_id])

        return None

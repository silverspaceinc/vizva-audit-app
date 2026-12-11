import json
from zoneinfo import ZoneInfo

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone



US_TIME_ZONE = ZoneInfo("America/New_York")
US_TIME_LABEL = "ET"


def _to_us_time(value):
    if not value:
        return value
    if timezone.is_naive(value):
        value = timezone.make_aware(value, ZoneInfo("UTC"))
    return timezone.localtime(value, US_TIME_ZONE)


def _get_setting(cursor, key: str) -> str:
    cursor.execute("SELECT current_setting(%s, true)", [key])
    val = cursor.fetchone()[0]
    return val or ""


def _as_dict(value):
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except Exception:
            return {}
    return {}


def _get_candidate(cursor, candidate_id=None, fallback=None):
    fallback = fallback or {}

    if candidate_id:
        cursor.execute(
            "SELECT id, name, email, phone_number FROM public.app_candidate WHERE id=%s",
            [candidate_id],
        )
        row = cursor.fetchone()
        if row:
            cid, name, email, phone = row
            return {"id": cid, "name": name or "", "email": email or "", "phone": phone or ""}

    return {
        "id": fallback.get("candidate_id") or fallback.get("id") or "",
        "name": fallback.get("name") or "",
        "email": fallback.get("email") or fallback.get("candidate_email") or "",
        "phone": fallback.get("phone_number") or fallback.get("candidate_phone") or "",
    }


def _format_candidate(candidate):
    candidate_id = candidate.get("id")
    name = candidate.get("name")
    email = candidate.get("email")
    phone = candidate.get("phone")

    parts = []
    if name:
        parts.append(str(name))
    if email:
        parts.append(str(email))
    if phone:
        parts.append(str(phone))

    label = " | ".join(parts) if parts else "Unknown candidate"
    return f"#{candidate_id} - {label}" if candidate_id else label


def _get_company_name(cursor, company_id):
    if not company_id:
        return ""
    cursor.execute("SELECT company_name FROM public.app_company WHERE id=%s", [company_id])
    row = cursor.fetchone()
    return row[0] if row else ""


def _get_technology_name(cursor, technology_id):
    if not technology_id:
        return ""
    cursor.execute("SELECT technology_name FROM public.app_technology WHERE id=%s", [technology_id])
    row = cursor.fetchone()
    return row[0] if row else ""


def _get_expert_name(cursor, expert_id):
    if not expert_id:
        return ""
    cursor.execute("SELECT name FROM public.app_expert WHERE id=%s", [expert_id])
    row = cursor.fetchone()
    return row[0] if row else ""


def _get_marketing_name(cursor, recruiter_id):
    if not recruiter_id:
        return ""
    cursor.execute("SELECT name FROM public.app_marketingteam WHERE id=%s", [recruiter_id])
    row = cursor.fetchone()
    return row[0] if row else ""


def _get_user_name(cursor, user_id):
    if not user_id:
        return ""
    cursor.execute(
        """
        SELECT COALESCE(NULLIF(TRIM(CONCAT(first_name, ' ', last_name)), ''), username)
        FROM public.auth_user
        WHERE id=%s
        """,
        [user_id],
    )
    row = cursor.fetchone()
    return row[0] if row else ""


def _get_task_status(cursor, task_id):
    if not task_id:
        return ""
    cursor.execute("SELECT task_status FROM public.app_task WHERE id=%s", [task_id])
    row = cursor.fetchone()
    return row[0] if row else ""


def _get_round_name(cursor, round_id):
    if not round_id:
        return ""
    cursor.execute("SELECT round_name FROM public.app_round WHERE id=%s", [round_id])
    row = cursor.fetchone()
    return row[0] if row else ""


def _get_support_name(cursor, support_type_id):
    if not support_type_id:
        return ""
    cursor.execute("SELECT support_name FROM public.app_supporttype WHERE id=%s", [support_type_id])
    row = cursor.fetchone()
    return row[0] if row else ""


def _field_label(key):
    labels = {
        "candidate_id": "Candidate",
        "candidate_technology": "Technology",
        "candidate_email": "Candidate Email",
        "candidate_phone": "Candidate Phone",
        "date": "Date",
        "start_time": "Start Time",
        "end_time": "End Time",
        "status": "Status",
        "company_id": "Company",
        "expert_id": "Expert",
        "filled_by_id": "Filled By",
        "round_id": "Round",
        "support_type_id": "Support Type",
        "task_id": "Task",
        "technology_id": "Technology",
        "team_lead_id": "Team Lead",
        "recruiter_id": "Recruiter",
        "name": "Name",
        "email": "Email",
        "phone_number": "Phone",
        "po_type": "PO Type",
    }
    return labels.get(key, key.replace("_", " ").title())


def _format_value(cursor, key, value):
    if value is None or value == "":
        return "Empty"

    if key == "candidate_id":
        candidate = _get_candidate(cursor, value)
        return candidate.get("name") or candidate.get("email") or f"Candidate #{value}"

    if key == "company_id":
        return _get_company_name(cursor, value) or f"Company #{value}"

    if key == "expert_id":
        return _get_expert_name(cursor, value) or f"Expert #{value}"

    if key == "team_lead_id":
        return _get_expert_name(cursor, value) or f"Team Lead #{value}"

    if key == "filled_by_id":
        return _get_user_name(cursor, value) or f"User #{value}"

    if key == "task_id":
        return _get_task_status(cursor, value) or f"Task #{value}"

    if key == "round_id":
        return _get_round_name(cursor, value) or f"Round #{value}"

    if key == "support_type_id":
        return _get_support_name(cursor, value) or f"Support Type #{value}"

    if key == "technology_id":
        return _get_technology_name(cursor, value) or f"Technology #{value}"

    if key == "recruiter_id":
        return _get_marketing_name(cursor, value) or f"Recruiter #{value}"

    text = str(value).replace("\n", " ").replace("\r", " ").strip()
    return text[:140] + "..." if len(text) > 140 else text


def _change_details(cursor, before_data, after_data, action):
    before_dict = _as_dict(before_data)
    after_dict = _as_dict(after_data)

    ignored = {
        "id",
        "JOB_DES",
        "feedback",
        "resume",
        "candidate_resume",
        "password",
        "last_login",
    }

    if action == "INSERT":
        return [{"field": "Record", "before": "-", "after": "Created"}]

    if action == "DELETE":
        return [{"field": "Record", "before": "Existing", "after": "Deleted"}]

    if action != "UPDATE" or not before_dict or not after_dict:
        return [{"field": "Record", "before": "-", "after": "Updated"}]

    details = []

    for key in sorted(set(before_dict.keys()) | set(after_dict.keys())):
        if key in ignored:
            continue

        before_value = before_dict.get(key)
        after_value = after_dict.get(key)

        if before_value != after_value:
            details.append(
                {
                    "field": _field_label(key),
                    "before": _format_value(cursor, key, before_value),
                    "after": _format_value(cursor, key, after_value),
                }
            )

    if not details:
        return [{"field": "Record", "before": "-", "after": "No visible field-level change found"}]

    return details


def _changed_summary(cursor, entity_table, before_data, after_data, action):
    details = _change_details(cursor, before_data, after_data, action)

    if action == "INSERT":
        if entity_table == "app_case":
            return "Case created"
        if entity_table == "app_candidate":
            return "Candidate created"
        if entity_table == "app_ph":
            return "Placement created"
        return "Record created"

    if action == "DELETE":
        if entity_table == "app_case":
            return "Case deleted"
        if entity_table == "app_candidate":
            return "Candidate deleted"
        if entity_table == "app_ph":
            return "Placement deleted"
        return "Record deleted"

    task_change = next((d for d in details if d["field"] == "Task"), None)
    if task_change:
        return f"Task updated to: {task_change['after']}"

    status_change = next((d for d in details if d["field"] == "Status"), None)
    if status_change:
        return f"Status updated to: {status_change['after']}"

    expert_change = next((d for d in details if d["field"] == "Expert"), None)
    if expert_change:
        return f"Expert updated to: {expert_change['after']}"

    if len(details) == 1:
        return f"{details[0]['field']} updated"

    if len(details) > 1:
        return f"{len(details)} fields updated"

    return "Record updated"


def _build_case_summary(cursor, entity_pk, row_data):
    case_id = entity_pk or row_data.get("id")

    cursor.execute(
        """
        SELECT id, candidate_id, status, date, candidate_technology, company_id, expert_id, filled_by_id, task_id
        FROM public.app_case
        WHERE id=%s
        """,
        [case_id],
    )
    current = cursor.fetchone()

    if current:
        case_id, candidate_id, status, case_date, technology, company_id, expert_id, filled_by_id, task_id = current
    else:
        candidate_id = row_data.get("candidate_id")
        status = row_data.get("status")
        case_date = row_data.get("date")
        technology = row_data.get("candidate_technology")
        company_id = row_data.get("company_id")
        expert_id = row_data.get("expert_id")
        filled_by_id = row_data.get("filled_by_id")
        task_id = row_data.get("task_id")

    candidate = _get_candidate(cursor, candidate_id, row_data)
    company = _get_company_name(cursor, company_id)
    assigned_expert = _get_expert_name(cursor, expert_id)
    filled_by = _get_user_name(cursor, filled_by_id)
    task_status = _get_task_status(cursor, task_id)

    case_meta = []
    if status:
        case_meta.append(f"Status: {status}")
    if task_status:
        case_meta.append(f"Task: {task_status}")
    if case_date:
        case_meta.append(f"Date: {case_date}")
    if technology:
        case_meta.append(f"Tech: {technology}")
    if company:
        case_meta.append(f"Company: {company}")

    return {
        "target": "Case",
        "case_main": f"Case #{case_id}",
        "case_meta": " | ".join(case_meta),
        "candidate": _format_candidate(candidate),
        "assigned_lines": [
            {"label": "Expert", "value": assigned_expert or "Not assigned"},
            {"label": "Filled By", "value": filled_by or "Not available"},
        ],
    }


def _build_candidate_summary(cursor, entity_pk, row_data):
    candidate_id = entity_pk or row_data.get("id")

    cursor.execute(
        "SELECT id, name, email, phone_number, expert_id, recruiter_id FROM public.app_candidate WHERE id=%s",
        [candidate_id],
    )
    current = cursor.fetchone()

    if current:
        cid, name, email, phone, expert_id, recruiter_id = current
        candidate = {"id": cid, "name": name or "", "email": email or "", "phone": phone or ""}
    else:
        candidate = _get_candidate(cursor, candidate_id, row_data)
        expert_id = row_data.get("expert_id")
        recruiter_id = row_data.get("recruiter_id")

    return {
        "target": "Candidate",
        "case_main": "-",
        "case_meta": "",
        "candidate": _format_candidate(candidate),
        "assigned_lines": [
            {"label": "Expert", "value": _get_expert_name(cursor, expert_id) or "Not assigned"},
            {"label": "Recruiter", "value": _get_marketing_name(cursor, recruiter_id) or "Not assigned"},
        ],
    }


def _build_ph_summary(cursor, entity_pk, row_data):
    ph_id = entity_pk or row_data.get("id")

    cursor.execute(
        """
        SELECT id, candidate_id, company_id, technology_id, expert_id, team_lead_id, po_type, date
        FROM public.app_ph
        WHERE id=%s
        """,
        [ph_id],
    )
    current = cursor.fetchone()

    if current:
        ph_id, candidate_id, company_id, technology_id, expert_id, team_lead_id, po_type, ph_date = current
    else:
        candidate_id = row_data.get("candidate_id")
        company_id = row_data.get("company_id")
        technology_id = row_data.get("technology_id")
        expert_id = row_data.get("expert_id")
        team_lead_id = row_data.get("team_lead_id")
        po_type = row_data.get("po_type")
        ph_date = row_data.get("date")

    candidate = _get_candidate(cursor, candidate_id, row_data)
    company = _get_company_name(cursor, company_id)
    technology = _get_technology_name(cursor, technology_id)

    case_meta = []
    if po_type:
        case_meta.append(f"PO: {po_type}")
    if ph_date:
        case_meta.append(f"Date: {ph_date}")
    if company:
        case_meta.append(f"Company: {company}")
    if technology:
        case_meta.append(f"Tech: {technology}")

    return {
        "target": "Placement",
        "case_main": f"Placement #{ph_id}",
        "case_meta": " | ".join(case_meta),
        "candidate": _format_candidate(candidate),
        "assigned_lines": [
            {"label": "Expert", "value": _get_expert_name(cursor, expert_id) or "Not assigned"},
            {"label": "Team Lead", "value": _get_expert_name(cursor, team_lead_id) or "Not assigned"},
        ],
    }


@login_required
def debug_actor(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        db_user = cursor.fetchone()[0]

        data = {
            "is_authenticated": True,
            "django_user_id": request.user.id,
            "django_username": request.user.get_username(),
            "db_user": db_user,
            "actor_user_id": _get_setting(cursor, "app.actor_user_id"),
            "actor_username": _get_setting(cursor, "app.actor_username"),
            "client_ip": _get_setting(cursor, "app.client_ip"),
            "user_agent": _get_setting(cursor, "app.user_agent"),
            "request_id": _get_setting(cursor, "app.request_id"),
        }

    return JsonResponse(data)


@login_required
def ping_write(request):
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO public.audit_test_write(note) VALUES (%s) RETURNING id",
            [f"ping from user_id={request.user.id} username={request.user.get_username()}"],
        )
        new_id = cursor.fetchone()[0]

    return JsonResponse({"ok": True, "inserted_id": new_id})


@staff_member_required
def audit_dashboard(request):
    table_filter = request.GET.get("table", "").strip()
    action_filter = request.GET.get("action", "").strip()
    entity_pk_filter = request.GET.get("entity_pk", "").strip()
    candidate_search = request.GET.get("candidate", "").strip().lower()
    meaningful_only = request.GET.get("meaningful") == "1"

    sql = """
        SELECT
            id,
            occurred_at,
            to_char(occurred_at AT TIME ZONE 'America/New_York', 'Mon DD, YYYY') AS occurred_date_us,
            to_char(occurred_at AT TIME ZONE 'America/New_York', 'FMHH12:MI AM') || ' ET' AS occurred_time_us,
            action,
            entity_table,
            entity_pk,
            actor_user_id,
            actor_username,
            before_data,
            after_data
        FROM public.audit_log
        WHERE entity_table IN ('app_case', 'app_candidate', 'app_ph')
    """

    params = []

    if table_filter:
        sql += " AND entity_table = %s"
        params.append(table_filter)

    if action_filter:
        sql += " AND action = %s"
        params.append(action_filter)

    if entity_pk_filter:
        sql += " AND entity_pk = %s"
        params.append(entity_pk_filter)

    if meaningful_only:
        sql += " AND (action <> 'UPDATE' OR before_data::jsonb IS DISTINCT FROM after_data::jsonb)"

    sql += " ORDER BY occurred_at DESC LIMIT 1000"

    display_rows = []

    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        rows = cursor.fetchall()

        for row in rows:
            log_id, occurred_at, occurred_date_us, occurred_time_us, action, entity_table, entity_pk, actor_user_id, actor_username, before_data, after_data = row

            after_dict = _as_dict(after_data)
            before_dict = _as_dict(before_data)
            row_data = after_dict if action != "DELETE" else before_dict

            if entity_table == "app_case":
                summary = _build_case_summary(cursor, entity_pk, row_data)
            elif entity_table == "app_candidate":
                summary = _build_candidate_summary(cursor, entity_pk, row_data)
            elif entity_table == "app_ph":
                summary = _build_ph_summary(cursor, entity_pk, row_data)
            else:
                summary = {
                    "target": entity_table,
                    "case_main": f"{entity_table} #{entity_pk}",
                    "case_meta": "",
                    "candidate": "-",
                    "assigned_lines": [{"label": "Assigned", "value": "Not available"}],
                }

            details = _change_details(cursor, before_data, after_data, action)
            changed_text = _changed_summary(cursor, entity_table, before_data, after_data, action)

            item = {
                "id": log_id,
                "occurred_at": occurred_at,
                "occurred_date_us": occurred_date_us,
                "occurred_time_us": occurred_time_us,
                "action": action,
                "target": summary["target"],
                "case_main": summary["case_main"],
                "case_meta": summary["case_meta"],
                "candidate": summary["candidate"],
                "assigned_lines": summary["assigned_lines"],
                "changed": changed_text,
                "change_details": details,
                "action_done_by": actor_username or "System",
            }

            if candidate_search:
                assigned_text = " ".join([line["value"] for line in item["assigned_lines"]])
                detail_text = " ".join([f"{d['field']} {d['before']} {d['after']}" for d in details])
                searchable = f"{item['candidate']} {item['case_main']} {item['case_meta']} {assigned_text} {detail_text}".lower()
                if candidate_search not in searchable:
                    continue

            display_rows.append(item)

    paginator = Paginator(display_rows, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    meaningful_query_params = query_params.copy()
    meaningful_query_params["meaningful"] = "1"

    all_query_params = query_params.copy()
    all_query_params.pop("meaningful", None)

    return render(
        request,
        "auditlog/dashboard.html",
        {
            "page_obj": page_obj,
            "table_filter": table_filter,
            "action_filter": action_filter,
            "entity_pk_filter": entity_pk_filter,
            "candidate_search": request.GET.get("candidate", ""),
            "meaningful_only": meaningful_only,
            "meaningful_query": meaningful_query_params.urlencode(),
            "all_query": all_query_params.urlencode(),
            "base_query": query_params.urlencode(),
        },
    )

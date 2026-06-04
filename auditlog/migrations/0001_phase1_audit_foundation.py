from django.db import migrations


CREATE_AUDIT_LOG_SQL = r"""
CREATE TABLE IF NOT EXISTS public.audit_log (
  id               bigserial PRIMARY KEY,
  occurred_at      timestamptz NOT NULL DEFAULT now(),

  -- Who
  actor_user_id    integer NULL,
  actor_username   text NULL,

  -- What happened
  action           text NOT NULL CHECK (action IN ('INSERT','UPDATE','DELETE')),
  entity_table     text NOT NULL,
  entity_pk        text NULL,

  -- What changed
  before_data      jsonb NULL,
  after_data       jsonb NULL,

  -- Optional request context (Phase 3 will populate)
  client_ip        inet NULL,
  user_agent       text NULL,
  request_id       text NULL
);

CREATE INDEX IF NOT EXISTS audit_log_occurred_at_idx ON public.audit_log (occurred_at);
CREATE INDEX IF NOT EXISTS audit_log_entity_idx      ON public.audit_log (entity_table, entity_pk);
CREATE INDEX IF NOT EXISTS audit_log_actor_idx       ON public.audit_log (actor_user_id);
"""


CREATE_TRIGGER_FUNCTION_SQL = r"""
CREATE OR REPLACE FUNCTION public.fn_audit_row_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
  v_actor_user_id integer;
  v_actor_username text;
  v_client_ip inet;
  v_user_agent text;
  v_request_id text;

  v_entity_pk text;
BEGIN
  -- Pull "who" from session variables (Phase 3 will SET these per request)
  v_actor_user_id := NULLIF(current_setting('app.actor_user_id', true), '')::integer;
  v_actor_username := NULLIF(current_setting('app.actor_username', true), '');

  v_client_ip := NULLIF(current_setting('app.client_ip', true), '')::inet;
  v_user_agent := NULLIF(current_setting('app.user_agent', true), '');
  v_request_id := NULLIF(current_setting('app.request_id', true), '');

  -- Most ERP tables use "id" as PK
  IF (TG_OP = 'DELETE') THEN
    v_entity_pk := to_jsonb(OLD)->>'id';
  ELSE
    v_entity_pk := to_jsonb(NEW)->>'id';
  END IF;

  IF (TG_OP = 'INSERT') THEN
    INSERT INTO public.audit_log(action, entity_table, entity_pk, before_data, after_data,
                                 actor_user_id, actor_username, client_ip, user_agent, request_id)
    VALUES ('INSERT', TG_TABLE_NAME, v_entity_pk, NULL, to_jsonb(NEW),
            v_actor_user_id, v_actor_username, v_client_ip, v_user_agent, v_request_id);
    RETURN NEW;

  ELSIF (TG_OP = 'UPDATE') THEN
    INSERT INTO public.audit_log(action, entity_table, entity_pk, before_data, after_data,
                                 actor_user_id, actor_username, client_ip, user_agent, request_id)
    VALUES ('UPDATE', TG_TABLE_NAME, v_entity_pk, to_jsonb(OLD), to_jsonb(NEW),
            v_actor_user_id, v_actor_username, v_client_ip, v_user_agent, v_request_id);
    RETURN NEW;

  ELSIF (TG_OP = 'DELETE') THEN
    INSERT INTO public.audit_log(action, entity_table, entity_pk, before_data, after_data,
                                 actor_user_id, actor_username, client_ip, user_agent, request_id)
    VALUES ('DELETE', TG_TABLE_NAME, v_entity_pk, to_jsonb(OLD), NULL,
            v_actor_user_id, v_actor_username, v_client_ip, v_user_agent, v_request_id);
    RETURN OLD;
  END IF;

  RETURN NULL;
END;
$$;
"""


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.RunSQL(
            sql=CREATE_AUDIT_LOG_SQL,
            reverse_sql="DROP TABLE IF EXISTS public.audit_log;",
        ),
        migrations.RunSQL(
            sql=CREATE_TRIGGER_FUNCTION_SQL,
            reverse_sql="DROP FUNCTION IF EXISTS public.fn_audit_row_change();",
        ),
    ]

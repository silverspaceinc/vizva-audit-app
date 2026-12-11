from django.db import migrations

SQL = r"""
CREATE TABLE IF NOT EXISTS public.audit_test_write (
  id bigserial PRIMARY KEY,
  touched_at timestamptz NOT NULL DEFAULT now(),
  note text NULL
);
"""

REVERSE_SQL = r"""
DROP TABLE IF EXISTS public.audit_test_write;
"""

class Migration(migrations.Migration):
    dependencies = [
        ("auditlog", "0001_phase1_audit_foundation"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL, reverse_sql=REVERSE_SQL),
    ]

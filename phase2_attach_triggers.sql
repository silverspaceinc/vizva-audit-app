BEGIN;

-- Safety: drop if already exists (re-runnable)
DROP TRIGGER IF EXISTS audit_row_change_app_case      ON public.app_case;
DROP TRIGGER IF EXISTS audit_row_change_app_candidate ON public.app_candidate;
DROP TRIGGER IF EXISTS audit_row_change_app_ph        ON public.app_ph;

-- Attach triggers (AFTER so the write succeeds even if audit insert fails)
-- If you prefer "STRICT" auditing, we can switch to BEFORE and/or raise on errors later.
CREATE TRIGGER audit_row_change_app_case
AFTER INSERT OR UPDATE OR DELETE ON public.app_case
FOR EACH ROW
EXECUTE FUNCTION public.fn_audit_row_change();

CREATE TRIGGER audit_row_change_app_candidate
AFTER INSERT OR UPDATE OR DELETE ON public.app_candidate
FOR EACH ROW
EXECUTE FUNCTION public.fn_audit_row_change();

CREATE TRIGGER audit_row_change_app_ph
AFTER INSERT OR UPDATE OR DELETE ON public.app_ph
FOR EACH ROW
EXECUTE FUNCTION public.fn_audit_row_change();

COMMIT;

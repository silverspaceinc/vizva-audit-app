BEGIN;

DROP TRIGGER IF EXISTS audit_row_change_audit_test_write ON public.audit_test_write;

CREATE TRIGGER audit_row_change_audit_test_write
AFTER INSERT OR UPDATE OR DELETE ON public.audit_test_write
FOR EACH ROW
EXECUTE FUNCTION public.fn_audit_row_change();

COMMIT;

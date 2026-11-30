CREATE TABLE public.workspace_alerts (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL,
  enquiry_id varchar(36) NOT NULL,
  recipient_id varchar(64) REFERENCES public.users(id),
  kind varchar(40) NOT NULL CHECK (kind IN ('website_received', 'enquiry_assigned')),
  created_at timestamptz NOT NULL,
  UNIQUE (organization_id, id),
  FOREIGN KEY (organization_id, enquiry_id) REFERENCES public.workspace_enquiries(organization_id, id)
);
CREATE INDEX ix_workspace_alerts_firm_date ON public.workspace_alerts (organization_id, created_at);
CREATE TABLE public.workspace_alert_receipts (
  organization_id varchar(64) NOT NULL,
  alert_id varchar(36) NOT NULL,
  user_id varchar(64) NOT NULL REFERENCES public.users(id),
  PRIMARY KEY (organization_id, alert_id, user_id),
  FOREIGN KEY (organization_id, alert_id) REFERENCES public.workspace_alerts (organization_id, id)
);
ALTER TABLE public.workspace_alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_alerts FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_alerts_firm ON public.workspace_alerts
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
ALTER TABLE public.workspace_alert_receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_alert_receipts FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_alert_receipts_firm ON public.workspace_alert_receipts
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_alerts, public.workspace_alert_receipts FROM PUBLIC, anon, authenticated;

ALTER TABLE public.workspace_website_intake ADD COLUMN assigned_user_id varchar(64) REFERENCES public.users(id);

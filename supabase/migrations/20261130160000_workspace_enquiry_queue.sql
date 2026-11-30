ALTER TABLE public.workspace_enquiries ADD COLUMN assigned_user_id varchar(64) REFERENCES public.users(id);
ALTER TABLE public.workspace_enquiries ADD COLUMN due_at timestamptz;
CREATE INDEX ix_workspace_enquiries_firm_due ON public.workspace_enquiries (organization_id, due_at)
  WHERE stage <> 'closed';

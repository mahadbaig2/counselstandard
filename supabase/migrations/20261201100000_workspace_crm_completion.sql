CREATE TABLE public.workspace_organisations (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  name varchar(255) NOT NULL,
  registration_number varchar(100),
  version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, id)
);
CREATE INDEX ix_workspace_organisations_firm ON public.workspace_organisations (organization_id, name);
ALTER TABLE public.workspace_organisations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_organisations FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_organisations_firm ON public.workspace_organisations
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_organisations FROM PUBLIC, anon, authenticated;

ALTER TABLE public.workspace_contacts
  ADD COLUMN organisation_id varchar(36),
  ADD COLUMN preferred_channel varchar(30),
  ADD COLUMN consent_whatsapp boolean NOT NULL DEFAULT false,
  ADD COLUMN consent_email boolean NOT NULL DEFAULT false,
  ADD COLUMN consent_updated_at timestamptz,
  ADD COLUMN opted_out_at timestamptz,
  ADD COLUMN normalized_email varchar(255),
  ADD COLUMN normalized_phone varchar(50),
  ADD COLUMN merged_into_id varchar(36),
  ADD FOREIGN KEY (organization_id, organisation_id) REFERENCES public.workspace_organisations(organization_id, id),
  ADD FOREIGN KEY (organization_id, merged_into_id) REFERENCES public.workspace_contacts(organization_id, id);

CREATE INDEX ix_workspace_contacts_norm_email ON public.workspace_contacts (organization_id, normalized_email);
CREATE INDEX ix_workspace_contacts_norm_phone ON public.workspace_contacts (organization_id, normalized_phone);

ALTER TABLE public.workspace_contacts NO FORCE ROW LEVEL SECURITY;

UPDATE public.workspace_contacts
SET normalized_email = CASE WHEN email IS NOT NULL AND trim(email) <> '' THEN lower(trim(email)) ELSE NULL END,
    normalized_phone = CASE
      WHEN phone IS NOT NULL AND regexp_replace(phone, '[^0-9]', '', 'g') <> ''
      THEN (CASE WHEN trim(phone) LIKE '+%' THEN '+' ELSE '' END) || regexp_replace(phone, '[^0-9]', '', 'g')
      ELSE NULL
    END;

ALTER TABLE public.workspace_contacts FORCE ROW LEVEL SECURITY;

CREATE TABLE public.workspace_contact_merge_proposals (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(64) NOT NULL REFERENCES public.organizations(id),
  survivor_id varchar(36) NOT NULL,
  merged_id varchar(36) NOT NULL,
  survivor_version integer NOT NULL,
  merged_version integer NOT NULL,
  status varchar(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  created_by varchar(64) NOT NULL REFERENCES public.users(id),
  reviewed_by varchar(64) REFERENCES public.users(id),
  reviewed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (survivor_id <> merged_id),
  FOREIGN KEY (organization_id, survivor_id) REFERENCES public.workspace_contacts(organization_id, id),
  FOREIGN KEY (organization_id, merged_id) REFERENCES public.workspace_contacts(organization_id, id)
);
CREATE INDEX ix_workspace_merge_proposals_firm ON public.workspace_contact_merge_proposals (organization_id, created_at);
ALTER TABLE public.workspace_contact_merge_proposals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_contact_merge_proposals FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_merge_proposals_firm ON public.workspace_contact_merge_proposals
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_contact_merge_proposals FROM PUBLIC, anon, authenticated;

ALTER TABLE public.workspace_enquiries
  ADD COLUMN service_id varchar(36),
  ADD COLUMN priority varchar(20) NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
  ADD COLUMN blocker text,
  ADD COLUMN awaiting_client boolean NOT NULL DEFAULT false,
  ADD COLUMN first_response_at timestamptz,
  ADD FOREIGN KEY (organization_id, service_id) REFERENCES public.workspace_services(organization_id, id);

ALTER TABLE public.workspace_matters
  ADD COLUMN handoff_note text;

ALTER TABLE public.workspace_documents
  ADD UNIQUE (organization_id, id);

CREATE TABLE public.workspace_matter_evidence (
  organization_id varchar(64) NOT NULL,
  matter_id varchar(36) NOT NULL,
  document_id varchar(36) NOT NULL,
  added_by varchar(64) NOT NULL REFERENCES public.users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (organization_id, matter_id, document_id),
  FOREIGN KEY (organization_id, matter_id) REFERENCES public.workspace_matters(organization_id, id),
  FOREIGN KEY (organization_id, document_id) REFERENCES public.workspace_documents(organization_id, id)
);
ALTER TABLE public.workspace_matter_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workspace_matter_evidence FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_matter_evidence_firm ON public.workspace_matter_evidence
  USING (organization_id = current_setting('counsel.organization_id', true))
  WITH CHECK (organization_id = current_setting('counsel.organization_id', true));
REVOKE ALL ON public.workspace_matter_evidence FROM PUBLIC, anon, authenticated;

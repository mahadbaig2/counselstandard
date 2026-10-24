-- Keep histories intact while allowing a new active thread for the same sender.
ALTER TABLE public.enquiries ADD COLUMN IF NOT EXISTS archived_at timestamptz;
ALTER TABLE public.conversations ADD COLUMN IF NOT EXISTS archived_at timestamptz;
ALTER TABLE public.conversations DROP CONSTRAINT IF EXISTS uq_conversation_whatsapp_identity;
CREATE UNIQUE INDEX IF NOT EXISTS uq_conversation_whatsapp_active
ON public.conversations(phone_number_id, wa_id) WHERE archived_at IS NULL;

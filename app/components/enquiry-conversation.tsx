"use client";

import { WhatsAppInbox } from "./whatsapp-inbox";

export function EnquiryConversation(props: {
  enquiryId: string; userId: string; canAssign: boolean; canApprove: boolean;
}) {
  return <WhatsAppInbox {...props} revision={0} />;
}

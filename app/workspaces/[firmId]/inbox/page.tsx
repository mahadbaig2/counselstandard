"use client";

import { use } from "react";
import { FirmInbox } from "../firm-inbox";

export default function InboxRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmInbox key={`inbox-${firmId}`} firmId={firmId} />;
}

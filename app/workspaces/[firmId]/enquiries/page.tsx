"use client";

import { use } from "react";
import { FirmCrm } from "../firm-crm";

export default function EnquiriesRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmCrm key={firmId} firmId={firmId} />;
}

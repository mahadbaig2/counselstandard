"use client";

import { use } from "react";
import { FirmBilling } from "../firm-billing";

export default function BillingRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmBilling key={`billing-${firmId}`} firmId={firmId} />;
}

"use client";

import { use } from "react";
import { FirmOperations } from "../firm-operations";

export default function OperationsRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmOperations key={`ops-${firmId}`} firmId={firmId} />;
}

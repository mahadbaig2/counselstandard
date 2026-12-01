"use client";

import { use } from "react";
import { FirmKnowledge } from "../firm-knowledge";

export default function KnowledgeRoute({ params }: { params: Promise<{ firmId: string }> }) {
  const { firmId } = use(params);
  return <FirmKnowledge key={`knowledge-${firmId}`} firmId={firmId} />;
}

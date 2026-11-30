interface AutomationRunRecord {
  id: string;
  workflow: string;
  reference: string;
  enquiry_id: string;
  client_name: string;
  status: "completed" | "failed";
  duration: string;
  timestamp: string;
  summary: string;
}

export const AUTOMATION_RUNS: AutomationRunRecord[] = [
  {
    id: "run-9842",
    workflow: "Document text extraction",
    reference: "DEMO-ENQ-0003",
    enquiry_id: "enq-demo-0003",
    client_name: "Marcus Vance",
    status: "completed",
    duration: "1.4s",
    timestamp: "2026-10-29T13:40:00Z",
    summary: "Extracted 2 pages from Shareholders_Agreement_Extract_Executed.pdf.",
  },
  {
    id: "run-9841",
    workflow: "Inbound enquiry capture & contact matching",
    reference: "DEMO-ENQ-0002",
    enquiry_id: "enq-demo-0002",
    client_name: "Sarah Jenkins",
    status: "completed",
    duration: "0.8s",
    timestamp: "2026-10-29T13:15:00Z",
    summary: "Matched contact Sarah Jenkins and linked WhatsApp enquiry thread.",
  },
  {
    id: "run-9840",
    workflow: "SharePoint document filing",
    reference: "DEMO-ENQ-0014",
    enquiry_id: "enq-demo-0014",
    client_name: "Fiona Gallagher",
    status: "failed",
    duration: "4.2s",
    timestamp: "2026-10-29T12:10:00Z",
    summary: "Upload interrupted. Ready to retry.",
  },
  {
    id: "run-9839",
    workflow: "Preliminary document reading",
    reference: "DEMO-ENQ-0001",
    enquiry_id: "enq-demo-0001",
    client_name: "David Sterling",
    status: "completed",
    duration: "2.1s",
    timestamp: "2026-10-29T11:30:00Z",
    summary: "Prepared preliminary reading for Share Purchase Agreement.",
  },
  {
    id: "run-9838",
    workflow: "Asana task sync",
    reference: "DEMO-ENQ-0007",
    enquiry_id: "enq-demo-0007",
    client_name: " Tariq Al-Mansoor".trim(),
    status: "completed",
    duration: "1.1s",
    timestamp: "2026-10-29T10:45:00Z",
    summary: "Updated Asana task stage to Meeting Booked.",
  },
];

import { label } from "../../lib/crm";

interface StatusBadgeProps {
  status: string;
  label?: string;
  variant?: "positive" | "attention" | "error" | "neutral" | "info";
  size?: "sm" | "md";
}

export function StatusBadge({ status, label: customLabel, variant, size = "md" }: StatusBadgeProps) {
  // Determine variant automatically if not explicitly provided
  let computedVariant = variant;
  if (!computedVariant) {
    if (["verified", "completed", "closed", "approved", "ready", "synced", "reached"].includes(status.toLowerCase())) {
      computedVariant = "positive";
    } else if (["pending", "review", "needs_review", "awaiting_info", "qualification_pending", "contact_in_progress", "overdue"].includes(status.toLowerCase())) {
      computedVariant = "attention";
    } else if (["failed", "rejected", "blocked", "withdrawn", "closed_unqualified"].includes(status.toLowerCase())) {
      computedVariant = "error";
    } else {
      computedVariant = "neutral";
    }
  }

  const styles = {
    positive: "bg-[#F0FDF4] text-[#166534] border border-green-200/80",
    attention: "bg-[#FEFCE8] text-[#854D0E] border border-yellow-200/80",
    error: "bg-[#FEF2F2] text-[#B91C1C] border border-red-200/80",
    neutral: "bg-[#F1F5F9] text-[#526174] border border-slate-200",
    info: "bg-[#EDF3FF] text-[#1648D8] border border-blue-200",
  }[computedVariant];

  const sizeClasses = size === "sm" ? "text-[11px] px-1.5 py-0.5" : "text-xs px-2 py-0.5";

  return (
    <span
      className={`inline-flex items-center gap-1 font-medium rounded ${sizeClasses} ${styles} whitespace-nowrap`}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full ${
          computedVariant === "positive"
            ? "bg-[#166534]"
            : computedVariant === "attention"
            ? "bg-[#854D0E]"
            : computedVariant === "error"
            ? "bg-[#B91C1C]"
            : "bg-[#526174]"
        }`}
      />
      {customLabel || label(status)}
    </span>
  );
}

import Link from "next/link";

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  badge?: { text: string; variant?: "positive" | "attention" | "error" | "neutral" };
  action?: { label: string; href?: string; onClick?: () => void };
  icon?: React.ReactNode;
}

export function StatCard({
  title,
  value,
  subtitle,
  badge,
  action,
  icon,
}: StatCardProps) {
  const badgeClasses = {
    positive: "bg-[#F0FDF4] text-[#166534] border border-green-200",
    attention: "bg-[#FEFCE8] text-[#854D0E] border border-yellow-200",
    error: "bg-[#FEF2F2] text-[#B91C1C] border border-red-200",
    neutral: "bg-[#EDF3FF] text-[#1648D8] border border-blue-200",
  }[badge?.variant || "neutral"];

  return (
    <div className="bg-white rounded border border-[#DCE2EA] p-4 flex flex-col justify-between shadow-xs hover:border-[#CBD5E1] transition-all">
      <div>
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-[11px] font-semibold tracking-wider text-[#526174] uppercase">
            {title}
          </span>
          {icon || (
            <div className="w-4 h-4 rounded-full border border-gray-300 text-gray-400 text-[10px] flex items-center justify-center font-serif">
              i
            </div>
          )}
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-2xl font-bold text-[#172334] tracking-tight">
            {value}
          </span>
          {badge && (
            <span
              className={`text-[10px] font-medium px-1.5 py-0.5 rounded ${badgeClasses}`}
            >
              {badge.text}
            </span>
          )}
        </div>
        {subtitle && (
          <p className="text-xs text-[#526174] mt-1 line-clamp-1">{subtitle}</p>
        )}
      </div>

      {action && (
        <div className="mt-3 pt-2.5 border-t border-[#F1F5F9] flex justify-end">
          {action.href ? (
            <Link
              href={action.href}
              className="text-xs font-semibold text-[#1648D8] hover:text-[#1039B2] transition-colors"
            >
              {action.label} →
            </Link>
          ) : (
            <button
              onClick={action.onClick}
              className="text-xs font-semibold text-[#1648D8] hover:text-[#1039B2] transition-colors"
            >
              {action.label} →
            </button>
          )}
        </div>
      )}
    </div>
  );
}

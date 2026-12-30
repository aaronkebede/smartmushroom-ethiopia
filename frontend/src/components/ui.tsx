import React from "react";
import { X } from "lucide-react";

export function StatCard({
  label,
  value,
  subtext,
  icon,
  tone = "default",
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: React.ReactNode;
  tone?: "default" | "forest" | "coffee" | "amber" | "blue" | "red";
}) {
  const toneStyles: Record<string, string> = {
    default: "bg-[#F3F1EA] text-[#1F4E3D]",
    forest: "bg-forest-50 text-forest-700",
    coffee: "bg-coffee-50 text-coffee-600",
    amber: "bg-amber-50 text-amber-700",
    blue: "bg-sky-50 text-sky-700",
    red: "bg-red-50 text-red-700",
  };
  return (
    <div className="card p-4 flex flex-col justify-between gap-2 transition hover:border-[#CFCAC0]">
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-[#5C6661] leading-snug">{label}</span>
        {icon && <div className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 ${toneStyles[tone]}`}>{icon}</div>}
      </div>
      <div>
        <div className="text-2xl font-display font-bold tracking-tight text-[#1C2421] tabular-nums">{value}</div>
        {subtext && <p className="text-[11px] text-[#6E7A74] mt-0.5 leading-snug">{subtext}</p>}
      </div>
    </div>
  );
}

export function Badge({
  children,
  variant = "neutral",
}: {
  children: React.ReactNode;
  variant?: "neutral" | "forest" | "coffee" | "amber" | "red" | "blue";
}) {
  const map: Record<string, string> = {
    neutral: "bg-[#EFECE4] text-[#4A5550]",
    forest: "bg-forest-50 text-forest-700 border border-forest-200/70",
    coffee: "bg-coffee-50 text-coffee-700 border border-coffee-200/80",
    amber: "bg-amber-50 text-amber-800 border border-amber-200/80",
    red: "bg-red-50 text-red-700 border border-red-200/80",
    blue: "bg-sky-50 text-sky-700 border border-sky-200/80",
  };
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium whitespace-nowrap ${map[variant]}`}>
      {children}
    </span>
  );
}

export function SectionHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-5">
      <div>
        <h1 className="text-xl sm:text-2xl font-display font-bold text-[#1C2421] tracking-tight">{title}</h1>
        {subtitle && <p className="text-sm text-[#5C6661] mt-0.5">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  maxWidth = "max-w-xl",
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  maxWidth?: string;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-[1px] p-4" onClick={onClose}>
      <div
        className={`w-full ${maxWidth} max-h-[90vh] overflow-y-auto rounded-2xl bg-white border border-stone-border shadow-xl`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sticky top-0 z-10 flex items-center justify-between px-5 py-3.5 bg-white border-b border-stone-border">
          <h3 className="text-base font-display font-semibold text-[#1C2421]">{title}</h3>
          <button onClick={onClose} className="p-1.5 rounded-lg text-[#5C6661] hover:bg-[#F3F1EA]" aria-label="Close modal">
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function Toast({ message, type, onClose }: { message: string; type: "success" | "error"; onClose: () => void }) {
  return (
    <div className="fixed bottom-5 right-5 z-[60] flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium shadow-lg border"
      style={{
        backgroundColor: type === "success" ? "#1F4E3D" : "#991B1B",
        borderColor: type === "success" ? "#183C2F" : "#7F1D1D",
        color: "#FFFFFF",
      }}>
      <span>{message}</span>
      <button onClick={onClose} className="opacity-80 hover:opacity-100"><X className="w-4 h-4" /></button>
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="py-10 text-center">
      <p className="text-sm font-medium text-[#3C4742]">{title}</p>
      <p className="text-xs text-[#6E7A74] mt-1 max-w-md mx-auto">{description}</p>
    </div>
  );
}

export function LoadingSpinner({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2.5 py-12 text-sm text-[#5C6661]">
      <div className="w-4 h-4 rounded-full border-2 border-forest-200 border-t-forest-700 animate-spin" />
      <span>{label}</span>
    </div>
  );
}


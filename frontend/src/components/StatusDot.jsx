const COLORS = {
  up: "bg-emerald-500",
  done: "bg-emerald-500",
  degraded: "bg-amber-500",
  running: "bg-sky-500 animate-pulse",
  down: "bg-rose-500",
  failed: "bg-rose-500",
  disabled: "bg-slate-400",
  skipped: "bg-slate-300",
  pending: "bg-slate-300",
};

export default function StatusDot({ state }) {
  return <span className={`inline-block h-2.5 w-2.5 shrink-0 rounded-full ${COLORS[state] || COLORS.pending}`} />;
}

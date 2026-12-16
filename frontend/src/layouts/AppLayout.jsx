import { NavLink, Outlet } from "react-router-dom";
import { endpoints } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import { NAV_SECTIONS } from "./navigation.js";
import StatusDot from "../components/StatusDot.jsx";

export default function AppLayout() {
  const { data: health, error } = usePolling(endpoints.health, 15000);
  const apiState = error ? "down" : health?.status === "ok" ? "up" : health ? "degraded" : "pending";

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col bg-ink text-slate-200">
        <div className="px-5 py-5">
          <div className="text-lg font-semibold text-white">MarocConnect</div>
          <div className="text-xs text-slate-400">Parc Internet · ANRT</div>
        </div>
        <nav className="flex-1 space-y-5 overflow-y-auto px-3 pb-4">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title}>
              <div className="px-2 pb-1 text-[11px] font-medium uppercase tracking-wider text-slate-500">
                {section.title}
              </div>
              {section.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    `flex items-center justify-between rounded-md px-2 py-1.5 text-sm transition ${
                      isActive ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"
                    }`
                  }
                >
                  <span>{item.label}</span>
                  <span className="text-[10px] text-slate-500">{item.owner}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="border-t border-white/10 px-5 py-3 text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <StatusDot state={apiState} />
            API {apiState === "up" ? "opérationnelle" : apiState === "degraded" ? "en mode dégradé" : apiState === "down" ? "injoignable" : "…"}
          </div>
          {health?.version && <div className="mt-1 text-slate-500">v{health.version}</div>}
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-8 py-6">
        <Outlet />
      </main>
    </div>
  );
}

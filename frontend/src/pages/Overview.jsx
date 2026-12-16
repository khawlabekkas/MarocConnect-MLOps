import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { endpoints } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import { Card, ErrorBox, Loader, Notice, PageHeader, StatCard, fmtInt, fmtMillions, fmtPct } from "../components/ui.jsx";

// Page M1 — Vue d'ensemble du marché (KPI du dernier trimestre + historique du parc).
const AXIS = { fontSize: 11, fill: "#64748b" };
const OPERATOR_COLORS = { "Maroc Telecom": "#ea580c", Orange: "#f59e0b", inwi: "#7c3aed" };
const TECH_COLORS = { Mobile: "#2b5ea7", FTTH: "#059669", ADSL: "#94a3b8", "Autres offres": "#cbd5e1", "Liaisons louées": "#64748b" };

const signed = (v) => (v == null ? "—" : `${v > 0 ? "+" : ""}${fmtPct(v)}`);

function ShareBars({ data, colors }) {
  const rows = Object.entries(data || {})
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value);
  return (
    <ResponsiveContainer width="100%" height={40 + rows.length * 38}>
      <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 50, left: 10, bottom: 0 }}>
        <XAxis type="number" hide domain={[0, 100]} />
        <YAxis type="category" dataKey="name" tick={AXIS} width={110} />
        <Tooltip formatter={(v) => fmtPct(v)} />
        <Bar dataKey="value" radius={[0, 4, 4, 0]} label={{ position: "right", formatter: (v) => fmtPct(v, 1).replace(" ", "\u00a0"), fontSize: 11, fill: "#334155" }}>
          {rows.map((r) => (
            <Cell key={r.name} fill={colors[r.name] || "#94a3b8"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export default function Overview() {
  const kpis = usePolling(endpoints.kpis, 30000);
  const history = usePolling(endpoints.history, 30000);
  const k = kpis.data?.kpis;
  const points = history.data?.points || [];

  return (
    <>
      <PageHeader
        title="Vue d'ensemble"
        subtitle="Parc Internet au Maroc : situation du dernier trimestre publié par l'ANRT"
        updatedAt={kpis.updatedAt}
      />
      <ErrorBox message={kpis.error || history.error} />
      {kpis.loading ? (
        <Loader />
      ) : (
        k && (
          <div className="space-y-6">
            {history.data && !history.data.complete && (
              <Notice tone="warn">
                Historique partiel (rapports M2) : lancez <code>dvc pull</code> pour charger le dataset complet depuis 2006.
              </Notice>
            )}

            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <StatCard label="Parc Internet total" value={fmtMillions(k.total_internet)} hint={`${fmtInt(k.total_internet)} abonnements · ${k.last_period}`} />
              <StatCard label="Croissance sur un an" value={signed(k.yoy_growth_pct)} hint="vs même trimestre de l'année précédente" tone={k.yoy_growth_pct >= 0 ? "good" : "bad"} />
              <StatCard label="Taux de pénétration" value={fmtPct(k.penetration_rate_pct, 1)} hint="abonnements / population" />
              <StatCard label="Opérateur leader" value={k.leader_operator} hint={`${fmtPct(k.operator_shares_pct?.[k.leader_operator], 1)} du parc`} />
              <StatCard label="Croissance trimestrielle" value={signed(k.qoq_growth_pct)} hint="vs trimestre précédent" tone={k.qoq_growth_pct >= 0 ? "good" : "bad"} />
              <StatCard label="TCAC sur 5 ans" value={fmtPct(k.cagr_5y_pct)} hint={`${fmtPct(k.cagr_total_pct)} par an depuis ${k.first_period}`} />
              <StatCard label="Abonnés fibre (FTTH)" value={fmtMillions(k.ftth_subscribers)} hint={`${signed(k.ftth_yoy_growth_pct)} sur un an`} tone="good" />
              <StatCard label="Concentration (HHI)" value={fmtInt(k.hhi_operators)} hint="> 2 500 : marché concentré" />
            </div>

            <Card
              title="Évolution du parc Internet total"
              right={<span className="text-xs text-slate-400">{points.length} trimestres · source : {history.data?.source}</span>}
            >
              <ResponsiveContainer width="100%" height={300}>
                <AreaChart data={points} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
                  <defs>
                    <linearGradient id="fillTotal" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#2b5ea7" stopOpacity={0.25} />
                      <stop offset="100%" stopColor="#2b5ea7" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="period" tick={AXIS} interval="preserveStartEnd" minTickGap={30} />
                  <YAxis tick={AXIS} tickFormatter={(v) => `${(v / 1e6).toFixed(0)} M`} width={50} />
                  <Tooltip formatter={(v) => [fmtInt(v), "Abonnements"]} />
                  <Area type="monotone" dataKey="total_internet" stroke="#2b5ea7" strokeWidth={2} fill="url(#fillTotal)" />
                </AreaChart>
              </ResponsiveContainer>
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title={`Parts de marché par opérateur · ${k.last_period}`}>
                <ShareBars data={k.operator_shares_pct} colors={OPERATOR_COLORS} />
              </Card>
              <Card title={`Répartition par technologie · ${k.last_period}`}>
                <ShareBars data={k.technology_shares_pct} colors={TECH_COLORS} />
              </Card>
            </div>
          </div>
        )
      )}
    </>
  );
}

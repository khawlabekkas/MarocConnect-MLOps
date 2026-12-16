import { useMemo, useState } from "react";
import {
  Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { endpoints } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import { Button, Card, ErrorBox, Loader, PageHeader, Table, fmtInt, fmtMillions, fmtPct } from "../components/ui.jsx";

// Page M1 — Analyse du marché (src/data/kpi.py exposé par GET /api/data/market).
const AXIS = { fontSize: 11, fill: "#64748b" };
const RANGES = [
  { key: "all", label: "Depuis 2006", from: "2006Q1" },
  { key: "10y", label: "10 ans", from: "2016Q4" },
  { key: "5y", label: "5 ans", from: "2021Q4" },
];
const QUARTERS = ["T1", "T2", "T3", "T4"];

const millions = (v) => `${(v / 1e6).toFixed(v >= 1e7 ? 0 : 1)} M`;
const pctTooltip = (v, name) => [v == null ? "—" : fmtPct(v), name];

export default function Market() {
  const market = usePolling(endpoints.market, 60000);
  const [range, setRange] = useState("10y");
  const from = RANGES.find((r) => r.key === range).from;
  const rows = useMemo(() => (market.data?.rows || []).filter((r) => r.period >= from), [market.data, from]);
  const last = market.data?.rows?.at(-1);

  return (
    <>
      <PageHeader
        title="Analyse du marché"
        subtitle="Croissance, parts de marché, mix technologique et saisonnalité (données ANRT nettoyées par M1)"
        updatedAt={market.updatedAt}
        actions={
          <div className="flex gap-2">
            {RANGES.map((r) => (
              <Button key={r.key} variant={range === r.key ? "primary" : "secondary"} onClick={() => setRange(r.key)}>
                {r.label}
              </Button>
            ))}
          </div>
        }
      />
      <ErrorBox message={market.error} />
      {market.loading ? (
        <Loader />
      ) : (
        market.data && (
          <div className="space-y-6">
            <Card title="Croissance du parc total" right={<span className="text-xs text-slate-400">barres : sur un an · ligne : sur un trimestre</span>}>
              <ResponsiveContainer width="100%" height={280}>
                <ComposedChart data={rows} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="period" tick={AXIS} minTickGap={30} />
                  <YAxis tick={AXIS} unit=" %" width={50} />
                  <Tooltip formatter={pctTooltip} />
                  <Legend />
                  <ReferenceLine y={0} stroke="#94a3b8" />
                  <Bar dataKey="yoy_growth_pct" name="Croissance annuelle (YoY)" fill="#2b5ea7" opacity={0.8} radius={[3, 3, 0, 0]} />
                  <Line dataKey="qoq_growth_pct" name="Croissance trimestrielle (QoQ)" stroke="#ea580c" strokeWidth={1.5} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Parts de marché par opérateur">
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={rows} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="period" tick={AXIS} minTickGap={30} />
                    <YAxis tick={AXIS} unit=" %" width={45} domain={[0, "auto"]} />
                    <Tooltip formatter={pctTooltip} />
                    <Legend />
                    <Line dataKey="share_op_maroc_telecom_pct" name="Maroc Telecom" stroke="#ea580c" strokeWidth={2} dot={false} />
                    <Line dataKey="share_op_orange_pct" name="Orange" stroke="#f59e0b" strokeWidth={2} dot={false} />
                    <Line dataKey="share_op_inwi_pct" name="inwi" stroke="#7c3aed" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>

              <Card title="Concentration du marché (indice HHI)" right={<span className="text-xs text-slate-400">au-dessus de 2 500 : marché concentré</span>}>
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={rows} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="period" tick={AXIS} minTickGap={30} />
                    <YAxis tick={AXIS} width={50} domain={[0, 10000]} />
                    <Tooltip formatter={(v) => [fmtInt(v), "HHI"]} />
                    <ReferenceLine y={2500} stroke="#d97706" strokeDasharray="4 4" />
                    <Line dataKey="hhi_operators" name="HHI" stroke="#11233f" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>

              <Card title="Internet fixe : ADSL et fibre (FTTH)">
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={rows} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="period" tick={AXIS} minTickGap={30} />
                    <YAxis tick={AXIS} tickFormatter={millions} width={50} />
                    <Tooltip formatter={(v, n) => [fmtInt(v), n]} />
                    <Legend />
                    <Line dataKey="adsl_total" name="ADSL" stroke="#94a3b8" strokeWidth={2} dot={false} />
                    <Line dataKey="ftth_total" name="Fibre (FTTH)" stroke="#059669" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>

              <Card title="Saisonnalité : croissance trimestrielle moyenne depuis 2016">
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart
                    data={(market.data.seasonality || []).map((s) => ({ ...s, label: QUARTERS[s.quarter - 1] }))}
                    margin={{ top: 15, right: 10, left: 0, bottom: 5 }}
                  >
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={AXIS} />
                    <YAxis tick={AXIS} unit=" %" width={45} />
                    <Tooltip formatter={pctTooltip} />
                    <ReferenceLine y={0} stroke="#94a3b8" />
                    <Bar dataKey="mean_qoq_pct" name="Moyenne" fill="#2b5ea7" radius={[4, 4, 0, 0]}
                      label={{ position: "top", formatter: (v) => fmtPct(v, 1), fontSize: 11, fill: "#334155" }} />
                  </BarChart>
                </ResponsiveContainer>
                <p className="mt-2 text-xs text-slate-500">Le T3 (été) concentre la hausse, le T4 recule : saisonnalité utilisée par les modèles de M2.</p>
              </Card>
            </div>

            <Card title="Derniers trimestres" right={last && <span className="text-xs text-slate-400">parc total {last.period} : {fmtMillions(last.total_internet)}</span>}>
              <Table
                rows={[...(market.data.rows || [])].slice(-8).reverse()}
                columns={[
                  { key: "period", label: "Trimestre" },
                  { key: "total_internet", label: "Parc total", align: "right", render: (r) => fmtInt(r.total_internet) },
                  { key: "qoq_growth_pct", label: "QoQ", align: "right", render: (r) => fmtPct(r.qoq_growth_pct) },
                  { key: "yoy_growth_pct", label: "YoY", align: "right", render: (r) => fmtPct(r.yoy_growth_pct) },
                  { key: "share_op_inwi_pct", label: "inwi", align: "right", render: (r) => fmtPct(r.share_op_inwi_pct, 1) },
                  { key: "share_op_maroc_telecom_pct", label: "Maroc Telecom", align: "right", render: (r) => fmtPct(r.share_op_maroc_telecom_pct, 1) },
                  { key: "share_op_orange_pct", label: "Orange", align: "right", render: (r) => fmtPct(r.share_op_orange_pct, 1) },
                  { key: "ftth_total", label: "FTTH", align: "right", render: (r) => fmtInt(r.ftth_total) },
                  { key: "penetration_rate_pct", label: "Pénétration", align: "right", render: (r) => fmtPct(r.penetration_rate_pct, 1) },
                ]}
              />
            </Card>
          </div>
        )
      )}
    </>
  );
}

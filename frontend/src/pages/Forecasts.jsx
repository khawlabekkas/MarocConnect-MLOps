import { useMemo, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { endpoints } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import { Badge, Button, Card, ErrorBox, Loader, Notice, PageHeader, StatCard, Table, fmtInt, fmtMillions, fmtPct } from "../components/ui.jsx";

// Page M2 — Prévisions : modèle servi par l'API, comparaison des 6 modèles, backtest sur le test final.
const AXIS = { fontSize: 11, fill: "#64748b" };
const MODEL_COLORS = {
  Ridge: "#2b5ea7", Holt_Winters: "#059669", XGBoost: "#7c3aed",
  Random_Forest: "#ea580c", Naive: "#94a3b8", Seasonal_Naive: "#cbd5e1",
};
const LABELS = { Holt_Winters: "Holt-Winters", Random_Forest: "Random Forest", Seasonal_Naive: "Seasonal Naive" };
const label = (m) => LABELS[m] || m;
const family = (m) => m.replace("_Optimized", "");
const millions = (v) => `${(v / 1e6).toFixed(0)} M`;

export default function Forecasts() {
  const [horizon, setHorizon] = useState(4);
  const [backtestH, setBacktestH] = useState(1);
  const [shown, setShown] = useState(["Holt_Winters"]);
  const forecast = usePolling(() => endpoints.forecast(horizon), 30000);
  const history = usePolling(endpoints.history, 60000);
  const details = usePolling(endpoints.modelDetails, 0);
  const active = usePolling(endpoints.activeModel, 30000);

  const f = forecast.data;
  const points = history.data?.points || [];
  const lastActual = points.at(-1);
  const champion = f ? family(f.model) : "Ridge";
  const others = Object.keys(MODEL_COLORS).filter((m) => m !== champion);

  // Série combinée : 12 derniers trimestres réels + prévisions (modèle servi + modèles cochés).
  const chartData = useMemo(() => {
    const rows = points.slice(-12).map((p) => ({ period: p.period, Réel: p.total_internet }));
    if (lastActual && f) rows.at(-1)[label(champion)] = lastActual.total_internet;
    const byPeriod = {};
    (f?.predictions || []).forEach((p) => {
      byPeriod[p.period] = { period: p.period, [label(champion)]: p.prediction };
    });
    (details.data?.future_predictions || [])
      .filter((p) => shown.includes(p.model) && p.horizon <= horizon)
      .forEach((p) => {
        byPeriod[p.period] = { ...(byPeriod[p.period] || { period: p.period }), [label(p.model)]: p.prediction };
        if (lastActual && rows.length) rows.at(-1)[label(p.model)] = lastActual.total_internet;
      });
    return [...rows, ...Object.values(byPeriod)];
  }, [points, f, details.data, shown, horizon, lastActual, champion]);

  const backtest = useMemo(() => {
    const rows = {};
    (details.data?.test_predictions || [])
      .filter((r) => r.horizon === backtestH)
      .forEach((r) => {
        rows[r.period] = { ...(rows[r.period] || { period: r.period, Réel: r.actual }), [label(family(r.model))]: r.prediction };
      });
    return Object.values(rows).sort((a, b) => a.period.localeCompare(b.period));
  }, [details.data, backtestH]);

  const next = f?.predictions?.[0];
  const lastPred = f?.predictions?.at(-1);
  const toggle = (m) => setShown((s) => (s.includes(m) ? s.filter((x) => x !== m) : [...s, m]));

  return (
    <>
      <PageHeader
        title="Prévisions"
        subtitle="Prévision du parc Internet total sur 1 à 4 trimestres par le modèle servi par l'API"
        updatedAt={forecast.updatedAt}
        actions={
          <div className="flex gap-2">
            {[1, 2, 3, 4].map((h) => (
              <Button key={h} variant={horizon === h ? "primary" : "secondary"} onClick={() => setHorizon(h)}>
                {h} trim.
              </Button>
            ))}
          </div>
        }
      />
      <ErrorBox message={forecast.error || details.error} />
      {forecast.loading ? (
        <Loader />
      ) : (
        f && (
          <div className="space-y-6">
            {f.serving_source !== "mlflow" && (
              <Notice tone="info">
                Source utilisée : <strong>{f.serving_source}</strong>
                {f.serving_source === "report" ? " (prévisions pré-calculées par M2)" : " (modèle exporté par M2)"}.
                {f.fallback_reasons?.length > 0 && <> Raisons : {f.fallback_reasons.join(" · ")}</>}
              </Notice>
            )}

            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <StatCard label="Modèle servi" value={`${label(champion)} v${f.version}`} hint={`MAPE validation ${fmtPct(active.data?.validation_mape)}`} />
              <StatCard label={`Prochain trimestre · ${next?.period}`} value={fmtMillions(next?.prediction)} hint={`${fmtInt(next?.prediction)} abonnements`} />
              <StatCard
                label={`À ${horizon} trimestre${horizon > 1 ? "s" : ""} · ${lastPred?.period}`}
                value={fmtMillions(lastPred?.prediction)}
                hint={lastActual ? `${lastPred.prediction >= lastActual.total_internet ? "+" : ""}${fmtPct(((lastPred.prediction / lastActual.total_internet) - 1) * 100)} vs ${lastActual.period}` : null}
                tone={lastActual && lastPred.prediction >= lastActual.total_internet ? "good" : "bad"}
              />
              <StatCard label="Dernière observation" value={fmtMillions(lastActual?.total_internet)} hint={`${f.origin} · fin d'entraînement`} />
            </div>

            <Card
              title="Historique récent et prévisions"
              right={
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="text-slate-400">Comparer avec :</span>
                  {others.map((m) => (
                    <label key={m} className="flex items-center gap-1 text-slate-600">
                      <input type="checkbox" checked={shown.includes(m)} onChange={() => toggle(m)} />
                      {label(m)}
                    </label>
                  ))}
                </div>
              }
            >
              <ResponsiveContainer width="100%" height={320}>
                <LineChart data={chartData} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="period" tick={AXIS} />
                  <YAxis tick={AXIS} tickFormatter={millions} domain={["auto", "auto"]} width={50} />
                  <Tooltip formatter={(v, n) => [fmtInt(v), n]} />
                  <Legend />
                  {lastActual && <ReferenceLine x={lastActual.period} stroke="#94a3b8" strokeDasharray="3 3" label={{ value: "prévisions →", position: "insideTopRight", fontSize: 11, fill: "#64748b" }} />}
                  <Line dataKey="Réel" stroke="#11233f" strokeWidth={2} dot={{ r: 3 }} connectNulls />
                  <Line dataKey={label(champion)} stroke={MODEL_COLORS[champion]} strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 4 }} connectNulls />
                  {shown.filter((m) => m !== champion).map((m) => (
                    <Line key={m} dataKey={label(m)} stroke={MODEL_COLORS[m]} strokeWidth={1.5} strokeDasharray="3 3" dot={{ r: 2 }} connectNulls />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title={`Prévisions du modèle servi (${label(champion)})`}>
                <Table
                  rows={f.predictions}
                  columns={[
                    { key: "period", label: "Trimestre" },
                    { key: "horizon", label: "Horizon", render: (r) => <Badge kind="info">H{r.horizon}</Badge> },
                    { key: "prediction", label: "Abonnements prévus", align: "right", render: (r) => fmtInt(r.prediction) },
                    {
                      key: "var", label: `vs ${lastActual?.period ?? "dernier réel"}`, align: "right",
                      render: (r) => (lastActual ? fmtPct(((r.prediction / lastActual.total_internet) - 1) * 100) : "—"),
                    },
                  ]}
                />
                <p className="mt-3 text-xs text-slate-500">
                  Prévisions récursives : chaque trimestre prévu sert d'entrée au suivant, l'incertitude augmente avec l'horizon. Pas d'intervalle de confiance.
                </p>
              </Card>

              <Card
                title="Backtest : prévu contre réel sur le test final"
                right={
                  <div className="flex gap-1">
                    {[1, 2, 3, 4].map((h) => (
                      <Button key={h} variant={backtestH === h ? "primary" : "secondary"} onClick={() => setBacktestH(h)}>H{h}</Button>
                    ))}
                  </div>
                }
              >
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={backtest} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="period" tick={AXIS} />
                    <YAxis tick={AXIS} tickFormatter={millions} domain={["auto", "auto"]} width={50} />
                    <Tooltip formatter={(v, n) => [fmtInt(v), n]} />
                    <Legend />
                    <Line dataKey="Réel" stroke="#11233f" strokeWidth={2} dot={{ r: 3 }} />
                    <Line dataKey={label(champion)} stroke={MODEL_COLORS[champion]} strokeWidth={2} dot={{ r: 3 }} />
                    <Line dataKey="Holt-Winters" stroke={MODEL_COLORS.Holt_Winters} strokeWidth={1.5} strokeDasharray="4 3" dot={{ r: 2 }} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>
            </div>
          </div>
        )
      )}
    </>
  );
}

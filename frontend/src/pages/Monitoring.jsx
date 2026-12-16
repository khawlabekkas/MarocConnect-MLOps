import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { endpoints, errorMessage } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import StatusDot from "../components/StatusDot.jsx";
import {
  Badge,
  Button,
  Card,
  ErrorBox,
  Loader,
  Notice,
  PageHeader,
  StatCard,
  Table,
  fmtDate,
  fmtInt,
  fmtMillions,
  fmtPct,
} from "../components/ui.jsx";

const SERVICE_LABELS = {
  api: "API FastAPI",
  database: "Base PostgreSQL",
  mlflow: "Registre MLflow",
  prefect: "Serveur Prefect",
  artifacts: "Artefacts M1/M2",
};

const AXIS = { fontSize: 12, fill: "#64748b" };

export default function Monitoring() {
  const [includeSim, setIncludeSim] = useState(true);
  const [horizon, setHorizon] = useState(1);
  const health = usePolling(endpoints.health, 10000);
  const summary = usePolling(() => endpoints.monitoringSummary(includeSim), 10000);
  const alerts = usePolling(endpoints.alerts, 10000);
  const [busy, setBusy] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [form, setForm] = useState({ period: "", value: "" });

  const refreshAll = () => {
    summary.refresh();
    alerts.refresh();
  };

  const act = async (key, fn, success) => {
    setBusy(key);
    setFeedback(null);
    try {
      const res = await fn();
      setFeedback({ tone: "success", text: success(res.data) });
      refreshAll();
    } catch (err) {
      setFeedback({ tone: "warn", text: errorMessage(err) });
    } finally {
      setBusy(null);
    }
  };

  const submitActual = (e) => {
    e.preventDefault();
    const value = Number(String(form.value).replace(/\s/g, "").replace(",", "."));
    act(
      "actual",
      () => endpoints.postActual(form.period.trim().toUpperCase(), value),
      (r) => `${r.period} enregistré : ${r.evaluated_predictions} prévision(s) évaluée(s).`
    );
  };

  const m = summary.data?.metrics;
  const thresholds = summary.data?.thresholds;
  const errors = summary.data?.errors ?? [];

  const chartData = useMemo(
    () =>
      errors
        .filter((e) => e.horizon === horizon)
        .sort((a, b) => a.period.localeCompare(b.period))
        .map((e) => ({ period: e.period, Réel: e.actual, Prévu: e.predicted, ape: e.ape })),
    [errors, horizon]
  );

  const mapeTone = (v) =>
    v == null || !thresholds ? "default" : v >= thresholds.critical_ape ? "bad" : v >= thresholds.warning_ape ? "warn" : "good";

  return (
    <>
      <PageHeader
        title="Monitoring"
        subtitle="Santé des services et erreurs des prévisions lorsque les valeurs réelles ANRT arrivent."
        updatedAt={summary.updatedAt}
        actions={
          <>
            <Button
              variant="secondary"
              loading={busy === "sync"}
              onClick={() => act("sync", endpoints.syncActuals, (r) => `${r.updated_periods} période(s) importée(s) depuis le dataset (${r.source}).`)}
            >
              Importer les valeurs réelles
            </Button>
            <Button
              loading={busy === "sim"}
              onClick={() => act("sim", endpoints.simulate, (r) => `Simulation : ${r.replayed_predictions} prévisions du test final rejouées (${r.model}).`)}
            >
              Rejouer le test (simulation)
            </Button>
          </>
        }
      />

      {feedback && (
        <div className="mb-4">
          <Notice tone={feedback.tone}>{feedback.text}</Notice>
        </div>
      )}

      <Card title="Santé des services" className="mb-6">
        <ErrorBox message={health.error} />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {health.data &&
            Object.entries(health.data.services).map(([key, svc]) => (
              <div key={key} className="rounded-lg border border-slate-200 p-3">
                <div className="flex items-center gap-2 text-sm font-medium text-ink">
                  <StatusDot state={svc.status} />
                  {SERVICE_LABELS[key] || key}
                </div>
                <div className="mt-1 text-xs text-slate-500" title={svc.detail}>
                  {svc.status}
                  {svc.latency_ms != null && ` · ${svc.latency_ms} ms`}
                </div>
                <div className="mt-0.5 truncate text-xs text-slate-400" title={svc.detail}>
                  {svc.detail}
                </div>
              </div>
            ))}
        </div>
      </Card>

      <ErrorBox message={summary.error} />
      {summary.loading ? (
        <Loader />
      ) : (
        <div className="space-y-6">
          <div className="flex items-center justify-end gap-2 text-sm text-slate-600">
            <label className="flex cursor-pointer items-center gap-2">
              <input type="checkbox" checked={includeSim} onChange={(e) => setIncludeSim(e.target.checked)} />
              Inclure la simulation
            </label>
          </div>

          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard
              label="MAPE observée"
              value={fmtPct(m?.MAPE)}
              tone={mapeTone(m?.MAPE)}
              hint={thresholds && `Alerte ≥ ${thresholds.warning_ape} %, critique ≥ ${thresholds.critical_ape} %`}
            />
            <StatCard label="MAE" value={fmtMillions(m?.MAE)} hint="abonnements" />
            <StatCard label="Prévisions évaluées" value={fmtInt(m?.n)} hint={`${fmtInt(summary.data?.n_predictions)} prévisions stockées`} />
            <StatCard
              label="Alertes ouvertes"
              value={fmtInt(summary.data?.open_alerts)}
              tone={summary.data?.open_alerts ? "warn" : "good"}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card
              title="Réel vs prévu"
              className="lg:col-span-2"
              right={
                <div className="flex gap-1">
                  {[1, 2, 3, 4].map((h) => (
                    <button
                      key={h}
                      onClick={() => setHorizon(h)}
                      className={`rounded-md px-2 py-1 text-xs ${h === horizon ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}
                    >
                      H{h}
                    </button>
                  ))}
                </div>
              }
            >
              {chartData.length ? (
                <ResponsiveContainer width="100%" height={280}>
                  <LineChart data={chartData} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="period" tick={AXIS} />
                    <YAxis tick={AXIS} tickFormatter={(v) => `${(v / 1e6).toFixed(0)} M`} domain={["auto", "auto"]} width={50} />
                    <Tooltip formatter={(v, name) => [fmtInt(v), name]} />
                    <Legend />
                    <Line type="monotone" dataKey="Réel" stroke="#11233f" strokeWidth={2} dot={{ r: 3 }} />
                    <Line type="monotone" dataKey="Prévu" stroke="#2b5ea7" strokeWidth={2} strokeDasharray="5 4" dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="py-16 text-center text-sm text-slate-400">
                  Aucune erreur calculée pour H{horizon}. Déclarez une valeur réelle ou lancez la simulation.
                </div>
              )}
            </Card>

            <Card title="MAPE par horizon">
              {m?.by_horizon?.length ? (
                <ResponsiveContainer width="100%" height={280}>
                  <BarChart data={m.by_horizon.map((h) => ({ ...h, label: `H${h.horizon}` }))} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={AXIS} />
                    <YAxis tick={AXIS} unit=" %" width={45} />
                    <Tooltip formatter={(v) => fmtPct(v)} />
                    {thresholds && <ReferenceLine y={thresholds.warning_ape} stroke="#d97706" strokeDasharray="4 4" />}
                    <Bar dataKey="MAPE" fill="#2b5ea7" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="py-16 text-center text-sm text-slate-400">Pas encore de données.</div>
              )}
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="Déclarer une valeur réelle (Q)">
              <form onSubmit={submitActual} className="space-y-3">
                <label className="block text-sm">
                  <span className="text-slate-600">Trimestre</span>
                  <input
                    required
                    pattern="\d{4}[Qq][1-4]"
                    placeholder="2026Q4"
                    value={form.period}
                    onChange={(e) => setForm({ ...form, period: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </label>
                <label className="block text-sm">
                  <span className="text-slate-600">Parc total (abonnements)</span>
                  <input
                    required
                    inputMode="numeric"
                    placeholder="44 900 000"
                    value={form.value}
                    onChange={(e) => setForm({ ...form, value: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </label>
                <Button type="submit" loading={busy === "actual"}>
                  Enregistrer et évaluer
                </Button>
                <p className="text-xs text-slate-400">
                  Les prévisions stockées pour ce trimestre sont comparées au réel ; une alerte est créée au-delà du seuil.
                </p>
              </form>
            </Card>

            <Card title="Alertes" className="lg:col-span-2">
              <ErrorBox message={alerts.error} />
              <div className="max-h-80 space-y-2 overflow-y-auto">
                {alerts.data?.length ? (
                  alerts.data.map((a) => (
                    <div
                      key={a.id}
                      className={`flex items-start justify-between gap-3 rounded-lg border p-3 text-sm ${a.resolved ? "border-slate-100 opacity-60" : "border-slate-200"}`}
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <Badge kind={a.level}>{a.level}</Badge>
                          <span className="text-xs text-slate-400">
                            {a.kind} · {fmtDate(a.created_at)}
                          </span>
                        </div>
                        <div className="mt-1 text-slate-700">{a.message}</div>
                      </div>
                      {!a.resolved && (
                        <Button
                          variant="secondary"
                          loading={busy === `res-${a.id}`}
                          onClick={() => act(`res-${a.id}`, () => endpoints.resolveAlert(a.id), () => "Alerte marquée comme traitée.")}
                        >
                          Traiter
                        </Button>
                      )}
                    </div>
                  ))
                ) : (
                  <div className="py-6 text-center text-sm text-slate-400">Aucune alerte.</div>
                )}
              </div>
            </Card>
          </div>

          <Card title="Détail des erreurs">
            <Table
              rows={[...errors].reverse().slice(0, 40)}
              empty="Aucune erreur calculée."
              columns={[
                { key: "period", label: "Trimestre" },
                { key: "horizon", label: "H", render: (r) => `H${r.horizon}` },
                { key: "model", label: "Modèle", render: (r) => `${r.model} v${r.version}` },
                { key: "source", label: "Source", render: (r) => r.source },
                { key: "predicted", label: "Prévu", align: "right", render: (r) => fmtInt(r.predicted) },
                { key: "actual", label: "Réel", align: "right", render: (r) => fmtInt(r.actual) },
                {
                  key: "ape",
                  label: "APE",
                  align: "right",
                  render: (r) => (
                    <span className={thresholds && r.ape >= thresholds.warning_ape ? "font-medium text-amber-700" : ""}>
                      {fmtPct(r.ape)}
                    </span>
                  ),
                },
              ]}
            />
          </Card>
        </div>
      )}
    </>
  );
}

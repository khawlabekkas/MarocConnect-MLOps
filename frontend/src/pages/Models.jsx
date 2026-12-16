import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { endpoints } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import { Badge, Card, ErrorBox, Loader, PageHeader, StatCard, Table, fmtInt, fmtPct } from "../components/ui.jsx";

// Page M2 — Comparaison des modèles, gouvernance Champion-Challenger et explicabilité (SHAP / LIME).
const AXIS = { fontSize: 11, fill: "#64748b" };
const COLORS = {
  Ridge: "#2b5ea7", Holt_Winters: "#059669", XGBoost: "#7c3aed",
  Random_Forest: "#ea580c", Naive: "#94a3b8", Seasonal_Naive: "#cbd5e1",
};
const LABELS = { Holt_Winters: "Holt-Winters", Random_Forest: "Random Forest", Seasonal_Naive: "Seasonal Naive" };
const family = (m) => m.replace("_Optimized", "");
const label = (m) => LABELS[family(m)] || family(m);
const fmtM = (v) => (v == null ? "—" : `${(v / 1e6).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} M`);
const num = (v, d = 3) => (v == null ? "—" : Number(v).toLocaleString("fr-FR", { maximumFractionDigits: d }));

export default function Models() {
  const comparison = usePolling(endpoints.comparison, 30000);
  const details = usePolling(endpoints.modelDetails, 0);
  const xai = usePolling(endpoints.modelXai, 0);
  const active = usePolling(endpoints.activeModel, 30000);

  const c = comparison.data;
  const card = xai.data?.model_card;
  const decision = c?.latest_decision;
  const policy = c?.policy;
  const championFamily = active.data?.family;

  const roleBadge = (m) => {
    const fam = family(m);
    if (fam === championFamily) return <Badge kind="COMPLETED">Champion</Badge>;
    if (fam === card?.governance?.main_challenger) return <Badge kind="info">Challenger</Badge>;
    if (fam === "Naive" || fam === "Seasonal_Naive") return <Badge>Référence</Badge>;
    return null;
  };

  const metricColumns = [
    { key: "rank", label: "#" },
    { key: "model", label: "Modèle", render: (r) => <span className="flex items-center gap-2">{label(r.model)} {roleBadge(r.model)}</span> },
    { key: "MAPE", label: "MAPE", align: "right", render: (r) => fmtPct(r.MAPE) },
    { key: "MAE", label: "MAE", align: "right", render: (r) => fmtM(r.MAE) },
    { key: "RMSE", label: "RMSE", align: "right", render: (r) => fmtM(r.RMSE) },
    { key: "R2", label: "R²", align: "right", render: (r) => num(r.R2) },
  ];

  const mapeBars = useMemo(() => {
    const test = Object.fromEntries((c?.test || []).map((r) => [r.model, r.MAPE]));
    return (c?.validation || []).map((r) => ({ name: label(r.model), Validation: r.MAPE, Test: test[r.model] }));
  }, [c]);

  const byHorizon = useMemo(() => {
    const rows = {};
    (details.data?.validation_by_horizon || []).forEach((r) => {
      rows[r.horizon] = { ...(rows[r.horizon] || { horizon: `H${r.horizon}` }), [label(r.model)]: r.MAPE };
    });
    return Object.values(rows);
  }, [details.data]);

  const shapGlobal = (xai.data?.shap_global || []).slice(0, 8).map((r) => ({ ...r, importance: r.importance_pct }));
  const shapLocal = (xai.data?.shap_local || [])
    .filter((r) => Math.abs(r.shap_value) > 1)
    .slice(0, 8)
    .map((r) => ({ ...r, value: r.shap_value }));
  const expl = card?.explainability;

  return (
    <>
      <PageHeader
        title="Comparaison des modèles"
        subtitle="Six modèles évalués par validation temporelle glissante, sélection du champion et explicabilité (M2)"
        updatedAt={comparison.updatedAt}
      />
      <ErrorBox message={comparison.error || details.error || xai.error} />
      {comparison.loading ? (
        <Loader />
      ) : (
        c && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <StatCard label="Champion" value={`${label(championFamily || "Ridge")} v${active.data?.version ?? "1"}`} hint={`MAPE validation ${fmtPct(active.data?.validation_mape)}`} tone="good" />
              <StatCard label="Challenger" value={label(card?.governance?.main_challenger || "Holt_Winters")} hint={`MAPE validation ${fmtPct(decision?.challenger_mape)}`} />
              <StatCard
                label="Dernière décision"
                value={decision?.decision === "KEEP_CHAMPION" ? "Champion conservé" : decision?.decision ?? "—"}
                hint={decision?.failed_checks?.length ? `Contrôles non satisfaits : ${decision.failed_checks.join(", ")}` : null}
              />
              <StatCard label="Règle de promotion" value={`≥ ${fmtPct(policy?.min_relative_improvement_pct, 1)}`} hint={`d'amélioration de la ${policy?.selection_metric ?? "MAPE"} en validation`} />
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Validation glissante (sert à choisir le champion)">
                <Table rows={c.validation} columns={metricColumns} />
              </Card>
              <Card title="Test final 2024Q4 → 2026Q3 (contrôle, jamais utilisé pour choisir)">
                <Table rows={c.test} columns={metricColumns} />
              </Card>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="MAPE par modèle : validation et test">
                <ResponsiveContainer width="100%" height={280}>
                  <BarChart data={mapeBars} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="name" tick={AXIS} interval={0} />
                    <YAxis tick={AXIS} unit=" %" width={45} />
                    <Tooltip formatter={(v) => fmtPct(v)} />
                    <Legend />
                    <Bar dataKey="Validation" fill="#2b5ea7" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Test" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
              <Card title="MAPE de validation par horizon">
                <ResponsiveContainer width="100%" height={280}>
                  <LineChart data={byHorizon} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                    <CartesianGrid stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="horizon" tick={AXIS} />
                    <YAxis tick={AXIS} unit=" %" width={45} />
                    <Tooltip formatter={(v) => fmtPct(v)} />
                    <Legend />
                    {Object.keys(COLORS).map((m) => (
                      <Line key={m} dataKey={label(m)} stroke={COLORS[m]} strokeWidth={family(m) === championFamily ? 3 : 1.5} dot={{ r: 3 }} />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
                <p className="mt-2 text-xs text-slate-500">L'erreur augmente avec l'horizon : prévoir 4 trimestres à l'avance est plus difficile que 1.</p>
              </Card>
            </div>

            <Card title="Optimisation des hyperparamètres (FLAML)">
              <Table
                rows={details.data?.optimization || []}
                columns={[
                  { key: "model", label: "Modèle", render: (r) => label(r.model) },
                  { key: "MAPE_initiale", label: "MAPE initiale", align: "right", render: (r) => fmtPct(r.MAPE_initiale) },
                  { key: "MAPE_finale", label: "MAPE optimisée", align: "right", render: (r) => fmtPct(r.MAPE_finale) },
                  { key: "Amelioration_pct", label: "Amélioration", align: "right", render: (r) => (r.Amelioration_pct ? fmtPct(r.Amelioration_pct, 1) : "—") },
                ]}
              />
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Explicabilité globale (SHAP) : variables les plus utilisées">
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={shapGlobal} layout="vertical" margin={{ top: 0, right: 50, left: 10, bottom: 0 }}>
                    <XAxis type="number" hide />
                    <YAxis type="category" dataKey="feature" tick={AXIS} width={110} />
                    <Tooltip formatter={(v) => fmtPct(v)} />
                    <Bar dataKey="importance" fill="#2b5ea7" radius={[0, 4, 4, 0]}
                      label={{ position: "right", formatter: (v) => fmtPct(v, 1).replace(" ", " "), fontSize: 11, fill: "#334155" }} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
              <Card title={`Explication locale (SHAP) de la prévision ${expl?.period ?? ""}`}>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={shapLocal} layout="vertical" margin={{ top: 0, right: 20, left: 10, bottom: 0 }}>
                    <XAxis type="number" tick={AXIS} tickFormatter={(v) => `${(v / 1e6).toFixed(1)} M`} />
                    <YAxis type="category" dataKey="feature" tick={AXIS} width={110} />
                    <Tooltip formatter={(v) => [fmtInt(v), "Contribution"]} />
                    <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                      {shapLocal.map((r) => <Cell key={r.feature} fill={r.value >= 0 ? "#059669" : "#e11d48"} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
                <p className="mt-2 text-xs text-slate-500">
                  Vert : pousse la prévision vers le haut, rouge : vers le bas. Base {fmtM(expl?.shap_base_value)} → prévision {fmtM(expl?.prediction)}.
                  Accord SHAP / LIME : corrélation {num(expl?.spearman_correlation, 2)}, top 5 commun à {fmtPct(expl?.top5_agreement_pct, 0)}.
                </p>
              </Card>
            </div>

            {card && (
              <Card title="Model Card du champion">
                <div className="grid gap-6 text-sm lg:grid-cols-3">
                  <div>
                    <h3 className="mb-2 font-semibold text-ink">Modèle</h3>
                    <dl className="space-y-1 text-slate-600">
                      <div>Algorithme : {card.model_details?.algorithm}</div>
                      <div>Prétraitement : {card.model_details?.preprocessing}</div>
                      <div>Alpha : {num(card.model_details?.alpha, 2)}</div>
                      <div>Données : {card.data?.training_start} → {card.data?.training_end} ({card.data?.observations} trimestres)</div>
                      <div>Variables : {card.data?.features?.length}</div>
                    </dl>
                  </div>
                  <div>
                    <h3 className="mb-2 font-semibold text-ink">Usages prévus</h3>
                    <ul className="list-inside list-disc space-y-1 text-slate-600">
                      {(card.intended_use || []).map((u) => <li key={u}>{u}</li>)}
                    </ul>
                  </div>
                  <div>
                    <h3 className="mb-2 font-semibold text-ink">Limites</h3>
                    <ul className="list-inside list-disc space-y-1 text-slate-600">
                      {(card.limitations || []).map((u) => <li key={u}>{u}</li>)}
                    </ul>
                  </div>
                </div>
              </Card>
            )}
          </div>
        )
      )}
    </>
  );
}

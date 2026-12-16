import { useState } from "react";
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
  fmtDuration,
  fmtMillions,
  fmtPct,
} from "../components/ui.jsx";

const DECISIONS = {
  KEEP_CHAMPION: "Champion conservé",
  PROMOTE_CHALLENGER: "Challenger promu",
  SKIP_RETRAINING: "Aucun changement : réentraînement ignoré",
};

export default function Pipeline() {
  const status = usePolling(endpoints.pipelineStatus, 5000);
  const runs = usePolling(endpoints.pipelineRuns, 5000);
  const prefect = usePolling(endpoints.prefectRuns, 10000);
  const models = usePolling(endpoints.models, 10000);
  const [busy, setBusy] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const act = async (key, fn, success) => {
    setBusy(key);
    setFeedback(null);
    try {
      const res = await fn();
      setFeedback({ tone: "success", text: success(res.data) });
      status.refresh();
      runs.refresh();
      models.refresh();
    } catch (err) {
      setFeedback({ tone: "warn", text: errorMessage(err) });
    } finally {
      setBusy(null);
    }
  };

  const s = status.data;
  const champion = s?.champion;
  const active = models.data?.find((m) => m.is_active);
  const running = s?.status === "RUNNING" || runs.data?.some((r) => r.status === "RUNNING");

  return (
    <>
      <PageHeader
        title="Pipeline MLOps"
        subtitle="Orchestration Prefect : validation des données (M1), entraînement et promotion (M2), serving (M3)."
        updatedAt={status.updatedAt}
        actions={
          <>
            <Button
              variant="secondary"
              loading={busy === "run"}
              disabled={running}
              onClick={() =>
                act("run", () => endpoints.runPipeline(false), (r) => `Pipeline lancé (exécution #${r.id}).`)
              }
            >
              Lancer le pipeline
            </Button>
            <Button
              loading={busy === "force"}
              disabled={running}
              onClick={() =>
                act("force", () => endpoints.runPipeline(true), (r) => `Réentraînement forcé lancé (exécution #${r.id}).`)
              }
            >
              Forcer le réentraînement
            </Button>
          </>
        }
      />

      {feedback && (
        <div className="mb-4">
          <Notice tone={feedback.tone}>{feedback.text}</Notice>
        </div>
      )}
      <ErrorBox message={status.error} />

      {status.loading ? (
        <Loader />
      ) : (
        s && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <StatCard
                label="État du pipeline"
                value={<Badge>{s.status}</Badge>}
                hint={s.updated_at ? `Mis à jour le ${fmtDate(s.updated_at)}` : "Jamais exécuté"}
              />
              <StatCard
                label="Dernière décision"
                value={<span className="text-base">{DECISIONS[s.decision] || s.decision || "—"}</span>}
                hint={s.dataset_changed != null ? `Données modifiées : ${s.dataset_changed ? "oui" : "non"}` : null}
              />
              <StatCard
                label="Champion M2"
                value={champion ? `${champion.family} v${champion.version}` : "—"}
                hint={champion ? `MAPE validation ${fmtPct(champion.validation_metrics?.MAPE)}` : null}
              />
              <StatCard
                label="Modèle servi par l'API"
                value={active ? `${active.family} v${active.version}` : "—"}
                tone={active && champion && active.family !== champion.family ? "warn" : "default"}
                hint={
                  active && champion && active.family !== champion.family
                    ? "Différent du champion (retour arrière actif)"
                    : "Identique au champion"
                }
              />
            </div>

            <div className="grid gap-6 lg:grid-cols-3">
              <Card title="Étapes du flow" className="lg:col-span-1">
                <ol className="space-y-3">
                  {s.steps.map((step) => (
                    <li key={step.key} className="flex items-center gap-3 text-sm">
                      <StatusDot state={step.state} />
                      <span className={step.state === "pending" || step.state === "skipped" ? "text-slate-400" : ""}>
                        {step.label}
                      </span>
                      {step.state === "skipped" && <span className="text-xs text-slate-400">(ignorée)</span>}
                    </li>
                  ))}
                </ol>
                {s.pipeline_run_id && (
                  <div className="mt-4 break-all text-xs text-slate-400">Flow run : {s.pipeline_run_id}</div>
                )}
              </Card>

              <Card title="Dernières prévisions du pipeline" className="lg:col-span-2">
                <Table
                  rows={s.forecasts}
                  empty="Pas encore de prévision produite par le pipeline."
                  columns={[
                    { key: "period", label: "Trimestre" },
                    { key: "horizon", label: "Horizon", render: (r) => `H${r.horizon}` },
                    { key: "prediction", label: "Abonnements prévus", align: "right", render: (r) => fmtMillions(r.prediction) },
                  ]}
                />
                {s.promotion_decision?.failed_checks?.length > 0 && (
                  <p className="mt-3 text-xs text-slate-500">
                    Contrôles de promotion non satisfaits : {s.promotion_decision.failed_checks.join(", ")}
                  </p>
                )}
              </Card>
            </div>

            <Card
              title="Versions servables et retour arrière"
              right={
                <Button
                  variant="danger"
                  loading={busy === "rollback"}
                  onClick={() =>
                    act("rollback", endpoints.rollback, (m) => `Retour arrière : ${m.family} v${m.version} est maintenant servi.`)
                  }
                >
                  Retour arrière
                </Button>
              }
            >
              <ErrorBox message={models.error} />
              <Table
                rows={models.data}
                columns={[
                  {
                    key: "family",
                    label: "Modèle",
                    render: (m) => (
                      <span className="flex items-center gap-2">
                        {m.family} <span className="text-slate-400">v{m.version}</span>
                        {m.is_active && <Badge kind="ACTIVE">servi</Badge>}
                      </span>
                    ),
                  },
                  { key: "role", label: "Rôle M2", render: (m) => m.role || "—" },
                  { key: "validation_mape", label: "MAPE validation", align: "right", render: (m) => fmtPct(m.validation_mape) },
                  { key: "activated_at", label: "Dernière activation", render: (m) => fmtDate(m.activated_at) },
                  {
                    key: "action",
                    label: "",
                    align: "right",
                    render: (m) =>
                      !m.is_active && (
                        <Button
                          variant="secondary"
                          loading={busy === `act-${m.id}`}
                          onClick={() =>
                            act(`act-${m.id}`, () => endpoints.activateModel(m.id), (r) => `${r.family} v${r.version} est maintenant servi.`)
                          }
                        >
                          Servir
                        </Button>
                      ),
                  },
                ]}
              />
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Exécutions lancées depuis l'application">
                <ErrorBox message={runs.error} />
                <Table
                  rows={runs.data}
                  empty="Aucune exécution lancée depuis l'API."
                  columns={[
                    { key: "id", label: "#" },
                    { key: "status", label: "État", render: (r) => <Badge>{r.status}</Badge> },
                    { key: "force_retrain", label: "Mode", render: (r) => (r.force_retrain ? "forcé" : "standard") },
                    { key: "decision", label: "Décision", render: (r) => DECISIONS[r.decision] || r.decision || r.error?.slice(0, 60) || "—" },
                    { key: "started_at", label: "Début", render: (r) => fmtDate(r.started_at) },
                  ]}
                />
              </Card>

              <Card title="Flow runs Prefect">
                {prefect.data && !prefect.data.available ? (
                  <Notice tone="warn">Serveur Prefect non joignable : {prefect.data.detail}</Notice>
                ) : (
                  <Table
                    rows={prefect.data?.runs}
                    empty="Aucun flow run."
                    columns={[
                      { key: "name", label: "Nom" },
                      { key: "state", label: "État", render: (r) => <Badge>{r.state}</Badge> },
                      { key: "start_time", label: "Début", render: (r) => fmtDate(r.start_time) },
                      { key: "duration_s", label: "Durée", align: "right", render: (r) => fmtDuration(r.duration_s) },
                    ]}
                  />
                )}
              </Card>
            </div>
          </div>
        )
      )}
    </>
  );
}

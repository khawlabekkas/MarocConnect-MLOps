import { useState } from "react";
import { endpoints, errorMessage } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import { Badge, Button, Card, ErrorBox, Loader, Notice, PageHeader, StatCard, Table } from "../components/ui.jsx";

// Page M1 — Gestion des données : contrôles de validation, import ANRT, pipeline DVC.
const CHECK_COLUMNS = [
  { key: "name", label: "Contrôle" },
  { key: "detail", label: "Détail" },
  { key: "passed", label: "Statut", render: (r) => <Badge kind={r.passed ? "COMPLETED" : "FAILED"}>{r.passed ? "OK" : "Échec"}</Badge> },
];

const PIPELINE = [
  ["data/raw/parc_internet.xlsx", "Fichier ANRT, versionné par DVC"],
  ["src/data/ingest.py", "Lecture : légende, en-tête, codes A → R"],
  ["src/data/clean.py", "Périodes 2006Q1, unités en abonnements, manquants, rupture FTTH 2019"],
  ["src/data/validate.py", "13 contrôles bloquants"],
  ["data/processed/internet_clean.csv", "Dataset propre livré au Membre 2 (étape DVC « prepare »)"],
  ["src/data/kpi.py", "Croissances, parts, HHI (étape DVC « kpi »)"],
];

export default function DataManagement() {
  const validation = usePolling(endpoints.validation, 30000);
  const history = usePolling(endpoints.history, 30000);
  const [file, setFile] = useState(null);
  const [save, setSave] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState(null);
  const [uploadError, setUploadError] = useState(null);

  const checks = validation.data?.checks || [];
  const nPassed = checks.filter((c) => c.passed).length;
  const points = history.data?.points || [];

  async function submit(e) {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setResult(null);
    setUploadError(null);
    try {
      const res = await endpoints.upload(file, save);
      setResult(res.data);
      validation.refresh();
      history.refresh();
    } catch (err) {
      setUploadError({ message: errorMessage(err), failed: err?.response?.data?.detail?.failed || [] });
    } finally {
      setUploading(false);
    }
  }

  return (
    <>
      <PageHeader title="Gestion des données" subtitle="Qualité du dataset ANRT, import d'un nouveau fichier et pipeline de données (M1)" updatedAt={validation.updatedAt} />
      <ErrorBox message={validation.error} />
      {validation.loading ? (
        <Loader />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Validation du dataset" value={validation.data?.passed ? "Valide" : "Invalide"} tone={validation.data?.passed ? "good" : "bad"} hint="rapport reports/validation_report.json" />
            <StatCard label="Contrôles réussis" value={`${nPassed} / ${checks.length}`} tone={nPassed === checks.length ? "good" : "warn"} />
            <StatCard label="Trimestres disponibles" value={points.length || "—"} hint={points.length ? `${points[0].period} → ${points.at(-1).period}` : null} />
            <StatCard label="Source des données" value={history.data?.source === "dataset" ? "Dataset DVC" : "Rapports"} tone={history.data?.complete ? "good" : "warn"} hint={history.data?.complete ? "internet_clean.csv" : "lancez dvc pull"} />
          </div>

          <Card title="Contrôles de validation">
            <Table rows={checks} columns={CHECK_COLUMNS} />
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Importer un fichier ANRT">
              <form onSubmit={submit} className="space-y-4">
                <p className="text-sm text-slate-600">
                  Le fichier passe par le même nettoyage et les mêmes 13 contrôles que le pipeline. Un fichier incorrect est rejeté.
                </p>
                <input
                  type="file"
                  accept=".xlsx,.xls"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-brand-700 hover:file:bg-brand-100"
                />
                <label className="flex items-center gap-2 text-sm text-slate-600">
                  <input type="checkbox" checked={save} onChange={(e) => setSave(e.target.checked)} />
                  Remplacer <code>data/raw/parc_internet.xlsx</code> si le fichier est valide
                </label>
                <Button type="submit" disabled={!file} loading={uploading}>Valider le fichier</Button>
              </form>

              <div className="mt-4 space-y-3">
                {result && (
                  <Notice tone="success">
                    Fichier valide : {result.n_quarters} trimestres ({result.first_period} → {result.last_period}).{" "}
                    {result.saved ? (
                      <>Enregistré. Lancez ensuite <code>dvc repro</code> puis <code>dvc push</code>.</>
                    ) : (
                      "Non enregistré (vérification seule)."
                    )}
                  </Notice>
                )}
                {uploadError && (
                  <>
                    <ErrorBox message={uploadError.message} />
                    {uploadError.failed.length > 0 && <Table rows={uploadError.failed} columns={CHECK_COLUMNS} />}
                  </>
                )}
              </div>
            </Card>

            <Card title="Pipeline de données (DVC)">
              <ol className="space-y-3">
                {PIPELINE.map(([path, text], i) => (
                  <li key={path} className="flex gap-3">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">{i + 1}</span>
                    <div>
                      <code className="text-xs text-ink">{path}</code>
                      <div className="text-sm text-slate-600">{text}</div>
                    </div>
                  </li>
                ))}
              </ol>
              <div className="mt-4 rounded-lg bg-slate-50 px-4 py-3 text-xs text-slate-600">
                <code>dvc pull</code> récupère les données · <code>dvc repro</code> relance uniquement les étapes modifiées · <code>dvc push</code> partage les nouvelles versions
              </div>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}

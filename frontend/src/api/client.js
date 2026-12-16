import axios from "axios";

// Client HTTP commun à toutes les pages (M1, M2, M3).
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
  timeout: 30000,
});

export function errorMessage(err) {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (detail?.message) return detail.message;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join(" ; ");
  return err?.message || "Erreur inconnue";
}

// Contrats REST exposés par le backend (voir /docs).
export const endpoints = {
  health: () => api.get("/health"),
  kpis: () => api.get("/data/kpis"),
  history: () => api.get("/data/history"),
  validation: () => api.get("/data/validation"),
  market: () => api.get("/data/market"),
  upload: (file, save = false) => {
    const form = new FormData();
    form.append("file", file);
    return api.post(`/data/upload?save=${save}`, form);
  },
  forecast: (horizon = 4) => api.get("/forecasts", { params: { horizon } }),
  forecastHistory: (limit = 100) => api.get("/forecasts/history", { params: { limit } }),
  models: () => api.get("/models"),
  activeModel: () => api.get("/models/active"),
  comparison: () => api.get("/models/comparison"),
  modelDetails: () => api.get("/models/details"),
  modelXai: () => api.get("/models/xai"),
  activateModel: (id) => api.post(`/models/${id}/activate`),
  rollback: () => api.post("/models/rollback"),
  pipelineStatus: () => api.get("/pipeline/status"),
  pipelineRuns: () => api.get("/pipeline/runs"),
  prefectRuns: () => api.get("/pipeline/prefect/runs"),
  runPipeline: (force_retrain) => api.post("/pipeline/run", { force_retrain }),
  monitoringSummary: (include_simulation = true) =>
    api.get("/monitoring/summary", { params: { include_simulation } }),
  alerts: (only_open = false) => api.get("/monitoring/alerts", { params: { only_open } }),
  resolveAlert: (id) => api.post(`/monitoring/alerts/${id}/resolve`),
  postActual: (period, value) => api.post("/monitoring/actuals", { period, value }),
  syncActuals: () => api.post("/monitoring/actuals/sync"),
  simulate: () => api.post("/monitoring/simulate"),
};

// Navigation commune. Chaque membre possède les pages de sa section.
export const NAV_SECTIONS = [
  {
    title: "Marché",
    items: [
      { to: "/overview", label: "Vue d'ensemble", owner: "M1", endpoints: ["/data/kpis", "/data/history"] },
      { to: "/market", label: "Analyse du marché", owner: "M1", endpoints: ["/data/kpis", "/data/history"] },
      { to: "/data", label: "Gestion des données", owner: "M1", endpoints: ["/data/validation", "/data/upload"] },
    ],
  },
  {
    title: "Modèles",
    items: [
      { to: "/forecasts", label: "Prévisions", owner: "M2", endpoints: ["/forecasts", "/forecasts/history"] },
      { to: "/models", label: "Comparaison des modèles", owner: "M2", endpoints: ["/models", "/models/comparison"] },
    ],
  },
  {
    title: "Opérations",
    items: [
      { to: "/pipeline", label: "Pipeline MLOps", owner: "M3" },
      { to: "/monitoring", label: "Monitoring", owner: "M3" },
    ],
  },
];

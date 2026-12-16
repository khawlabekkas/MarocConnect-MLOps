import { Card, PageHeader } from "../components/ui.jsx";

// Emplacement réservé : la page est développée par son propriétaire (M1 ou M2).
export default function Placeholder({ item }) {
  return (
    <>
      <PageHeader title={item.label} subtitle={`Page développée par ${item.owner}`} />
      <Card>
        <p className="text-sm text-slate-600">
          Cette page est réservée à <strong>{item.owner}</strong>. Remplacez ce composant par votre page dans{" "}
          <code className="rounded bg-slate-100 px-1">src/App.jsx</code> en gardant le chemin{" "}
          <code className="rounded bg-slate-100 px-1">{item.to}</code>.
        </p>
        <p className="mt-3 text-sm text-slate-600">Routes API disponibles (client commun <code>src/api/client.js</code>) :</p>
        <ul className="mt-2 list-inside list-disc text-sm text-slate-600">
          {item.endpoints?.map((e) => (
            <li key={e}>
              <code>/api{e}</code>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-sm text-slate-600">
          Composants communs : <code>src/components/ui.jsx</code> (Card, StatCard, Table, Badge, Button…), hook{" "}
          <code>usePolling</code>.
        </p>
      </Card>
    </>
  );
}

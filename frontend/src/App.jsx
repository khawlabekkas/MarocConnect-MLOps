import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./layouts/AppLayout.jsx";
import Pipeline from "./pages/Pipeline.jsx";
import Monitoring from "./pages/Monitoring.jsx";
import Placeholder from "./pages/Placeholder.jsx";
import { NAV_SECTIONS } from "./layouts/navigation.js";

// M1 et M2 remplacent leur <Placeholder> par leur propre page (même chemin).
export default function App() {
  const placeholders = NAV_SECTIONS.flatMap((s) => s.items).filter((i) => i.owner !== "M3");

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Navigate to="/pipeline" replace />} />
        <Route path="/pipeline" element={<Pipeline />} />
        <Route path="/monitoring" element={<Monitoring />} />
        {placeholders.map((item) => (
          <Route key={item.to} path={item.to} element={<Placeholder item={item} />} />
        ))}
        <Route path="*" element={<Navigate to="/pipeline" replace />} />
      </Route>
    </Routes>
  );
}

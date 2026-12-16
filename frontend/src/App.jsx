import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./layouts/AppLayout.jsx";
import Pipeline from "./pages/Pipeline.jsx";
import Monitoring from "./pages/Monitoring.jsx";
import Placeholder from "./pages/Placeholder.jsx";
import Overview from "./pages/Overview.jsx";
import Market from "./pages/Market.jsx";
import DataManagement from "./pages/DataManagement.jsx";
import Forecasts from "./pages/Forecasts.jsx";
import Models from "./pages/Models.jsx";
import { NAV_SECTIONS } from "./layouts/navigation.js";

// Pages des membres 1 et 2 (même chemin que dans navigation.js).
const MEMBER_PAGES = {
  "/overview": Overview,
  "/market": Market,
  "/data": DataManagement,
  "/forecasts": Forecasts,
  "/models": Models,
};

export default function App() {
  const placeholders = NAV_SECTIONS.flatMap((s) => s.items).filter((i) => i.owner !== "M3" && !MEMBER_PAGES[i.to]);

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Navigate to="/pipeline" replace />} />
        <Route path="/pipeline" element={<Pipeline />} />
        <Route path="/monitoring" element={<Monitoring />} />
        {Object.entries(MEMBER_PAGES).map(([path, Page]) => (
          <Route key={path} path={path} element={<Page />} />
        ))}
        {placeholders.map((item) => (
          <Route key={item.to} path={item.to} element={<Placeholder item={item} />} />
        ))}
        <Route path="*" element={<Navigate to="/pipeline" replace />} />
      </Route>
    </Routes>
  );
}

import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage } from "../api/client.js";

/**
 * Charge une ressource puis la rafraîchit toutes les `intervalMs` (sans recharger la page).
 * Le polling se met en pause quand l'onglet est masqué.
 */
export function usePolling(fetcher, intervalMs = 5000) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updatedAt, setUpdatedAt] = useState(null);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const refresh = useCallback(async () => {
    try {
      const res = await fetcherRef.current();
      setData(res.data);
      setError(null);
      setUpdatedAt(new Date());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    if (!intervalMs) return undefined;
    const id = setInterval(() => {
      if (!document.hidden) refresh();
    }, intervalMs);
    return () => clearInterval(id);
  }, [refresh, intervalMs]);

  return { data, error, loading, updatedAt, refresh };
}

import { useEffect, useState } from "react";
import { apiJson } from "../api";

// Loads a GET endpoint. Pass null to skip. `loading` is derived, so nothing is set synchronously in the effect.
export function useApi(path) {
  const [state, setState] = useState({ path: null });

  useEffect(() => {
    if (!path) return undefined;
    let cancelled = false;
    apiJson(path)
      .then((data) => !cancelled && setState({ path, data }))
      .catch((err) => !cancelled && setState({ path, error: err.message }));
    return () => { cancelled = true; };
  }, [path]);

  if (!path) return { data: null, error: null, loading: false };
  const ready = state.path === path;
  return { data: ready ? state.data : null, error: ready ? state.error : null, loading: !ready };
}

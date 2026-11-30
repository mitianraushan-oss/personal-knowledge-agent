"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export function useApi<T>(loader: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const loaderRef = useRef(loader);
  useEffect(() => { loaderRef.current = loader; });
  const load = useCallback(async () => {
    try {
      setData(await loaderRef.current());
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }, []);
  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    await load();
  }, [load]);
  useEffect(() => { void load(); }, [load]);
  return { data, setData, error, loading, refresh };
}

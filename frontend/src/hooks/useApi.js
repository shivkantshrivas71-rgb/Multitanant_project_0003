import { useCallback, useState } from "react";
import { extractErrorMessage } from "../utils/helpers";

export function useApi(apiFn) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState(null);

  const execute = useCallback(
    async (...args) => {
      setLoading(true);
      setError("");
      try {
        const result = await apiFn(...args);
        setData(result);
        return result;
      } catch (err) {
        const message = extractErrorMessage(err);
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [apiFn]
  );

  return { execute, loading, error, data, setError };
}

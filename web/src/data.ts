import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";

export type Loaded<T> = { data?: T; error?: string; reload: () => Promise<void> };

/** Loads a path, and again whenever it or the key changes. Old data stays visible meanwhile. */
export function useData<T>(secret: string | undefined, path: string): Loaded<T> {
  const address = `${secret} ${path}`;
  const [state, setState] = useState<{ address: string; data?: T; error?: string }>({ address });
  const latest = useRef(address);
  latest.current = address;

  const reload = useCallback(async () => {
    if (secret === undefined) return;
    let next: { data?: T; error?: string };
    try {
      next = { data: await call<T>(secret, path) };
    } catch (error) {
      next = { error: message(error) };
    }
    if (latest.current === address) setState({ address, ...next });
  }, [secret, path, address]);

  useEffect(() => void reload(), [reload]);
  return state.address === address ? { ...state, reload } : { reload };
}

/** Runs one action at a time, and keeps its error for the page to show. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  async function run(action: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setError(undefined);
    try {
      await action();
      return true;
    } catch (problem) {
      setError(message(problem));
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

function message(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  console.error(error);
  return "Something went wrong on this page. Reload it.";
}

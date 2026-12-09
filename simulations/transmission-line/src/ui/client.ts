import type { SimRequest, SimResult } from "../sim/types";

type WorkerOut =
  | { type: "progress"; id: number; fraction: number }
  | { type: "done"; id: number; result: SimResult }
  | { type: "error"; id: number; message: string };

export function createSimClient(): {
  run: (req: SimRequest, onProgress: (f: number) => void) => Promise<SimResult>;
  cancel: () => void;
} {
  let worker: Worker | null = null;
  let nextId = 1;
  let pending: {
    id: number;
    resolve: (r: SimResult) => void;
    reject: (e: Error) => void;
    onProgress: (f: number) => void;
  } | null = null;

  function ensureWorker(): Worker {
    if (worker) return worker;
    worker = new Worker(new URL("../sim/worker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (ev: MessageEvent<WorkerOut>) => {
      const msg = ev.data;
      if (!pending || msg.id !== pending.id) return;
      if (msg.type === "progress") {
        pending.onProgress(msg.fraction);
        return;
      }
      const cur = pending;
      pending = null;
      if (msg.type === "error") cur.reject(new Error(msg.message));
      else cur.resolve(msg.result);
    };
    worker.onerror = (ev) => {
      pending?.reject(new Error(ev.message || "worker error"));
      pending = null;
    };
    return worker;
  }

  return {
    run(req, onProgress) {
      const id = nextId++;
      return new Promise<SimResult>((resolve, reject) => {
        pending?.reject(new Error("cancelled"));
        pending = { id, resolve, reject, onProgress };
        try {
          ensureWorker().postMessage({ type: "run", req, id });
        } catch (err) {
          pending = null;
          reject(err instanceof Error ? err : new Error(String(err)));
        }
      });
    },
    cancel() {
      pending?.reject(new Error("cancelled"));
      pending = null;
      worker?.terminate();
      worker = null;
    },
  };
}

import { simulate } from "./run";
import type { SimRequest, SimResult } from "./types";

type InMsg = { type: "run"; req: SimRequest; id: number };
type OutMsg =
  | { type: "progress"; id: number; fraction: number }
  | { type: "done"; id: number; result: SimResult }
  | { type: "error"; id: number; message: string };

type WorkerScope = {
  onmessage: ((ev: MessageEvent<InMsg>) => void) | null;
  postMessage: (message: OutMsg, transfer?: Transferable[]) => void;
};
const worker = self as unknown as WorkerScope;

worker.onmessage = (ev: MessageEvent<InMsg>) => {
  const msg = ev.data;
  if (msg.type !== "run") return;
  try {
    const result = simulate(msg.req, (fraction) => {
      worker.postMessage({ type: "progress", id: msg.id, fraction } satisfies OutMsg);
    });
    const vCtl = result.vCtl.slice();
    const vDev = result.vDev.slice();
    const frames = result.frames.slice();
    const packed = { ...result, vCtl, vDev, frames };
    const out: OutMsg = { type: "done", id: msg.id, result: packed };
    worker.postMessage(out, [vCtl.buffer, vDev.buffer, frames.buffer]);
  } catch (err) {
    const out: OutMsg = {
      type: "error",
      id: msg.id,
      message: err instanceof Error ? err.message : String(err),
    };
    worker.postMessage(out);
  }
};

import type { DetectCase } from "../sim/detect";
import { cellsForScan, type FrontierAxis } from "../sim/sweep";

/**
 * Each pass uses one saved frame, applied once to each frontier cell. The first
 * scan of the first pass covers every cell. Later scans cover the green frontier:
 * table edges and orthogonal red neighbors, or, when `axis` is `column`, only
 * the top and bottom of each column and the green cell directly above or below
 * a red cell in that column. A cell that joins late replays the saved frames it
 * missed, then this pass, and stops if one fails. Cells that already finished
 * this pass are not rolled again. The pass advances when a scan turns no new
 * cell red. When `fillRow` is set, a row that is simulated at all scores every
 * column, including cells that are already red. A red cell stays red.
 */
export async function runFrontier(args: {
  alive: () => boolean;
  rowCount: number;
  columnCount: number;
  frameForPass: (pass: number) => DetectCase;
  runGroup: (
    row: number,
    frame: DetectCase,
    cols: number[],
    report: (col: number, pass: boolean) => void,
  ) => Promise<void>;
  onCell: (row: number, col: number, fails: number, tried: number) => void;
  /** `column` keeps the frontier inside each column, up and down only. */
  axis?: FrontierAxis;
  /** Score every column of a row that this scan simulates, including red cells. */
  fillRow?: boolean;
}): Promise<"done" | "stopped"> {
  const red = Array.from({ length: args.rowCount }, () => Array<boolean>(args.columnCount).fill(false));
  const tried = Array.from({ length: args.rowCount }, () => Array<number>(args.columnCount).fill(0));
  const fails = Array.from({ length: args.rowCount }, () => Array<number>(args.columnCount).fill(0));
  const passesDone = Array.from({ length: args.rowCount }, () => Array<number>(args.columnCount).fill(0));
  const saved: DetectCase[] = [];
  let pass = 0;
  while (args.alive()) {
    const frame = args.frameForPass(pass);
    saved[pass] = frame;
    let scan = 0;
    for (;;) {
      const cells = cellsForScan(red, pass, scan, args.axis ?? "grid");
      if (cells.length === 0) return "done";
      const byRow = new Map<number, number[]>();
      for (const cell of cells) {
        const list = byRow.get(cell.row) ?? [];
        list.push(cell.col);
        byRow.set(cell.row, list);
      }
      let newReds = 0;
      const apply = (row: number, col: number, ok: boolean, passIndex: number): void => {
        if (!args.alive()) return;
        tried[row]![col]! += 1;
        if (!ok) {
          if (fails[row]![col] === 0) newReds += 1;
          fails[row]![col] = 1;
          red[row]![col] = true;
          if (args.fillRow && passesDone[row]![col] === passIndex) passesDone[row]![col] = passIndex + 1;
        } else if (passesDone[row]![col] === passIndex) {
          passesDone[row]![col] = passIndex + 1;
        }
        args.onCell(row, col, fails[row]![col]!, tried[row]![col]!);
      };
      const allCols = Array.from({ length: args.columnCount }, (_, col) => col);
      for (const [row, cols] of byRow) {
        const line = args.fillRow ? allCols : cols;
        const pending = (passIndex: number) =>
          line.filter((col) => passesDone[row]![col] === passIndex && (args.fillRow || !red[row]![col]));
        for (let k = 0; k < pass; k++) {
          const need = pending(k);
          if (need.length === 0) continue;
          if (!args.alive()) return "stopped";
          await args.runGroup(row, saved[k]!, need, (col, ok) => apply(row, col, ok, k));
          if (!args.alive()) return "stopped";
        }
        const ready = pending(pass);
        if (ready.length === 0) continue;
        if (!args.alive()) return "stopped";
        await args.runGroup(row, frame, ready, (col, ok) => apply(row, col, ok, pass));
        if (!args.alive()) return "stopped";
      }
      if (newReds === 0) break;
      scan += 1;
    }
    pass += 1;
  }
  return "stopped";
}

import { clampPos, tapPositions } from "../sim/params";
import type { SimRequest } from "../sim/types";

type DragKind = "controller" | "device" | null;

export function mountSchematic(
  host: HTMLElement,
  getReq: () => SimRequest,
  onMove: (which: "controller" | "device", meters: number) => void,
): { redraw: () => void } {
  let drag: DragKind = null;

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", "0 0 1120 248");
  svg.setAttribute("role", "img");
  host.append(svg);

  const layout = { x0: 78, x1: 1068, y24: 48, yData: 108, yGen: 148, yGnd: 178 };

  function xOf(pos: number, length: number): number {
    const t = clampPos(pos, length) / length;
    return layout.x0 + t * (layout.x1 - layout.x0);
  }

  function posOf(clientX: number): number {
    const req = getReq();
    const pt = svg.createSVGPoint();
    pt.x = clientX;
    pt.y = 0;
    const ctm = svg.getScreenCTM();
    if (!ctm) return req.controllerPos;
    const loc = pt.matrixTransform(ctm.inverse());
    const t = (loc.x - layout.x0) / (layout.x1 - layout.x0);
    return clampPos(t * req.cable.length, req.cable.length);
  }

  function el(name: string, attrs: Record<string, string>, text?: string): SVGElement {
    const node = document.createElementNS(svgNS, name);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function redraw(): void {
    const req = getReq();
    const { x0, x1, y24, yData, yGen, yGnd } = layout;
    const xc = xOf(req.controllerPos, req.cable.length);
    const xd = xOf(req.devicePos, req.cable.length);
    const txCtl = req.transmitter === "controller";

    svg.replaceChildren();

    svg.append(
      el("text", { x: "14", y: String(y24 + 4), fill: "#c45c5c", "font-size": "12" }, "24 V"),
      el("text", { x: "14", y: String(yData + 4), fill: "#b89620", "font-size": "12" }, "DATA"),
      el("text", { x: "14", y: String(yGnd + 4), fill: "#4d7a52", "font-size": "12" }, "0 V"),
      el("line", { x1: String(x0), x2: String(x1), y1: String(y24), y2: String(y24), stroke: "#c45c5c", "stroke-width": "2" }),
      el("line", { x1: String(x0), x2: String(x1), y1: String(yData), y2: String(yData), stroke: "#b89620", "stroke-width": "2" }),
      el("line", { x1: String(x0), x2: String(x1), y1: String(yGnd), y2: String(yGnd), stroke: "#4d7a52", "stroke-width": "2" }),
    );

    if (req.tapCount > 0) {
      const tapY = req.tapDrive ? yGen : yGnd;
      if (req.tapDrive) {
        const drive =
          req.tapHz > 0 ? `${req.tapVhi}/${req.tapVlo} V` : `${req.tapVlo} V`;
        svg.append(
          el("text", { x: "14", y: String(yGen + 4), fill: "#b45309", "font-size": "12" }, "Vgen"),
          el("line", {
            x1: String(x0),
            x2: String(x1),
            y1: String(yGen),
            y2: String(yGen),
            stroke: "#b45309",
            "stroke-width": "1.6",
            "stroke-dasharray": "5 3",
          }),
          el("text", {
            x: String(x0 + 8),
            y: String(yGen - 8),
            fill: "#b45309",
            "font-size": "10",
          }, drive),
        );
      }
      for (const pos of tapPositions(req.cable.length, req.tapCount)) {
        const x = xOf(pos, req.cable.length);
        svg.append(
          el("line", {
            x1: String(x),
            x2: String(x),
            y1: String(yData),
            y2: String(tapY),
            stroke: "#c9b07a",
            "stroke-width": "0.85",
            opacity: "0.55",
          }),
        );
      }
    }

    function currentSource(x: number): void {
      const mid = (y24 + yData) / 2;
      svg.append(
        el("line", { x1: String(x), x2: String(x), y1: String(y24), y2: String(mid - 16), stroke: "#8ea0ae", "stroke-width": "1.4" }),
        el("circle", { cx: String(x), cy: String(mid), r: "16", fill: "none", stroke: "#8ea0ae", "stroke-width": "1.4" }),
        el("line", { x1: String(x), x2: String(x), y1: String(mid - 8), y2: String(mid + 8), stroke: "#1a2330", "stroke-width": "1.4" }),
        el("polygon", { points: `${x},${mid + 10} ${x - 4},${mid + 4} ${x + 4},${mid + 4}`, fill: "#1a2330" }),
        el("line", { x1: String(x), x2: String(x), y1: String(mid + 16), y2: String(yData), stroke: "#8ea0ae", "stroke-width": "1.4" }),
        el("text", { x: String(x + 20), y: String(mid + 4), fill: "#5c6b78", "font-size": "11" }, `${(req.circuit.iLimit * 1000).toFixed(1)} mA`),
        el("text", { x: String(x + 8), y: String(mid + 36), fill: "#5c6b78", "font-size": "11" }, "533 Ω"),
      );
    }

    function transistor(x: number, active: boolean): void {
      const color = active ? "#1a2330" : "#8a96a0";
      const yFet = yData;
      svg.append(
        el("text", {
          x: String(x + 8),
          y: String(yData + 14),
          fill: color,
          "font-size": "10",
        }, `${req.circuit.rPtc.toFixed(0)} Ω`),
      );
      svg.append(
        el("line", { x1: String(x), x2: String(x), y1: String(yFet), y2: String(yGnd - 18), stroke: color, "stroke-width": "1.3" }),
        el("line", { x1: String(x - 8), x2: String(x + 8), y1: String(yGnd - 18), y2: String(yGnd - 18), stroke: color, "stroke-width": "1.6" }),
        el("line", { x1: String(x), x2: String(x), y1: String(yGnd - 18), y2: String(yGnd), stroke: color, "stroke-width": "1.3" }),
        el("text", {
          x: String(x),
          y: String(yGnd + 16),
          fill: color,
          "font-size": "10",
          "text-anchor": "middle",
        }, "OC"),
      );
    }

    function handle(x: number, label: string, color: string, kind: "controller" | "device"): void {
      const g = el("g", { style: "cursor: ew-resize" }) as SVGGElement;
      g.append(
        el("line", { x1: String(x), x2: String(x), y1: String(y24 - 10), y2: String(yGnd + 28), stroke: color, "stroke-width": "1", "stroke-dasharray": "3 3", opacity: "0.7" }),
        el("circle", { cx: String(x), cy: String(yData), r: "9", fill: "#ffffff", stroke: color, "stroke-width": "2" }),
        el("text", {
          x: String(x),
          y: String(y24 - 16),
          fill: color,
          "font-size": "12",
          "text-anchor": "middle",
        }, label),
      );
      g.addEventListener("pointerdown", (ev) => {
        ev.preventDefault();
        drag = kind;
        (ev.target as Element).setPointerCapture?.(ev.pointerId);
      });
      svg.append(g);
    }

    currentSource(xc);
    transistor(xc, txCtl);
    transistor(xd, !txCtl);
    handle(xc, "Controller", "#5eb0e8", "controller");
    handle(xd, "Device", "#e2a35a", "device");

    svg.append(
      el("text", { x: String(x0), y: "234", fill: "#5c6b78", "font-size": "11" }, "0 m"),
      el("text", {
        x: String(x1),
        y: "234",
        fill: "#5c6b78",
        "font-size": "11",
        "text-anchor": "end",
      }, `${req.cable.length.toFixed(0)} m`),
    );
  }

  window.addEventListener("pointermove", (ev) => {
    if (!drag) return;
    onMove(drag, posOf(ev.clientX));
  });
  window.addEventListener("pointerup", () => {
    drag = null;
  });

  redraw();
  return { redraw };
}

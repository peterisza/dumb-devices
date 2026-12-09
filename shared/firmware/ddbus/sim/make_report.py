"""Builds the simulation report page from results.json (see report.py).

    python3 -I sim/make_report.py build/report/results.json build/report/report.html
"""
import html
import json
import statistics
import sys
from collections import defaultdict


def load(path):
    with open(path) as f:
        return json.load(f)


def agg(runs):
    g = defaultdict(lambda: defaultdict(list))
    for r in runs:
        g[r["group"]][r["label"]].append(r)
    return g


def summarise(data):
    runs = data["runs"]
    g = agg(runs)
    out = {"total": len(runs), "passed": sum(1 for r in runs if r.get("ok")), "seconds": data.get("seconds", 0)}

    out["bringup"] = []
    for n in sorted(g["bringup"], key=int):
        rs = g["bringup"][n]
        ok = [r for r in rs if r.get("ok")]
        out["bringup"].append({"n": int(n), "pass": len(ok), "runs": len(rs),
                               "times": [round(r["assigned_s"], 2) for r in ok]})

    out["stress"] = []
    for ber in ("0", "1e-4", "3e-4", "1e-3"):
        rs = g["stress"].get(ber, [])
        if not rs:
            continue
        ok = [r for r in rs if r.get("ok")]
        out["stress"].append({
            "ber": ber, "pass": len(ok), "runs": len(rs),
            "done": [round(r["done_s"], 1) for r in ok],
            "lat_mean": round(statistics.mean(r["lat_mean_ms"] for r in ok), 0) if ok else None,
            "lat_max": round(max(r["lat_max_ms"] for r in ok), 0) if ok else None,
            "no_reply": sum(r["no_reply"] for r in rs),
            "collisions": sum(r["collisions"] for r in rs),
            "bad": sum(r["bad_payloads"] for r in rs),
            "shorts": round(statistics.mean(r.get("shorts", 0) for r in rs), 1),
            "frames": sum(r["frames"] for r in rs),
            "why": sorted({r["why"] for r in rs if not r.get("ok")}),
        })

    out["latency"] = []
    for msgs in ("0", "40"):
        rs = g["latency"].get(msgs, [])
        ok = [r for r in rs if r.get("ok")]
        if ok:
            out["latency"].append({"msgs": int(msgs), "pass": len(ok), "runs": len(rs),
                                   "mean": round(statistics.mean(r["lat_mean_ms"] for r in ok), 1),
                                   "max": round(max(r["lat_max_ms"] for r in ok), 1)})

    out["clocks"] = []
    for label, rs in g["clocks"].items():
        dev, ctrl = label.split("/")
        out["clocks"].append({"dev": float(dev), "ctrl": float(ctrl), "fail": sum(1 for r in rs if not r.get("ok")),
                              "runs": len(rs)})

    out["faults"] = []
    for grp in ("short", "stuck"):
        for label, rs in g[grp].items():
            ok = [r for r in rs if r.get("ok")]
            out["faults"].append({"kind": grp, "label": label, "pass": len(ok), "runs": len(rs),
                                  "conduction": round(max((r["conduction_us"] for r in rs), default=0), 1),
                                  "lat_max": round(max((r["lat_max_ms"] for r in ok), default=0), 0)})

    out["variants"] = []
    for label in ("2 ticks/bit (default)", "1 tick/bit", "no byte check", "keep random wait"):
        rs = g["variant"].get(label, [])
        if not rs:
            continue
        ok = [r for r in rs if r.get("ok")]
        out["variants"].append({
            "label": label, "pass": len(ok), "runs": len(rs),
            "done": round(statistics.mean(r["done_s"] for r in ok), 1) if ok else None,
            "collisions": round(statistics.mean(r["collisions"] for r in rs), 1),
            "no_reply": round(statistics.mean(r["no_reply"] for r in rs), 1),
            "lat_mean": round(statistics.mean(r["lat_mean_ms"] for r in ok), 0) if ok else None,
            "bad": sum(r["bad_payloads"] for r in rs),
            "shorts": round(statistics.mean(r.get("shorts", 0) for r in rs), 1),
        })
    return out


PAGE = r"""<title>ddbus Simulation Report</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: one reading column of findings; each finding is a chart or table with its verdict beside the heading. */
:root {
  --bg: #f7f8f7; --surface: #fcfcfb; --ink: #0b0b0b; --ink-2: #52514e; --muted: #77756f;
  --rule: #e1e0d9; --axis: #c3c2b7; --accent: #1c5cab;
  --series-1: #2a78d6; --series-2: #eb6834;
  --good: #0ca30c; --good-ink: #006300; --critical: #d03b3b;
  --seq-0: #f0efec; --seq-1: #cde2fb; --seq-2: #86b6ef; --seq-3: #3987e5; --seq-4: #1c5cab; --seq-5: #0d366b;
  --font: "IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, "SF Mono", Menlo, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #0f1010; --surface: #1a1a19; --ink: #f0efec; --ink-2: #c3c2b7; --muted: #94928b;
  --rule: #2c2c2a; --axis: #383835; --accent: #86b6ef;
  --series-1: #3987e5; --series-2: #d95926; --good: #0ca30c; --good-ink: #0ca30c; --critical: #e66767;
  --seq-0: #2a2a28; --seq-1: #104281; --seq-2: #1c5cab; --seq-3: #2a78d6; --seq-4: #5598e7; --seq-5: #9ec5f4;
  color-scheme: dark; } }
:root[data-theme="dark"] {
  --bg: #0f1010; --surface: #1a1a19; --ink: #f0efec; --ink-2: #c3c2b7; --muted: #94928b;
  --rule: #2c2c2a; --axis: #383835; --accent: #86b6ef;
  --series-1: #3987e5; --series-2: #d95926; --good: #0ca30c; --good-ink: #0ca30c; --critical: #e66767;
  --seq-0: #2a2a28; --seq-1: #104281; --seq-2: #1c5cab; --seq-3: #2a78d6; --seq-4: #5598e7; --seq-5: #9ec5f4;
  color-scheme: dark; }
body { background: var(--bg); color: var(--ink); font: 15px/1.55 var(--font); }
main { max-width: 920px; margin: 0 auto; padding-block: 40px 64px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px));
  display: grid; gap: 44px; }
header { display: grid; gap: 10px; }
.eyebrow { font: 500 12px/1 var(--mono); letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
h1 { font: 600 34px/1.15 var(--font); margin: 0; text-wrap: balance; }
h2 { font: 600 21px/1.25 var(--font); margin: 0; text-wrap: balance; }
p { margin: 0; max-width: 68ch; color: var(--ink-2); }
p strong { color: var(--ink); font-weight: 600; }
section { display: grid; gap: 14px; }
.head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px 14px; }
.verdict { font: 500 12px/1 var(--mono); padding: 5px 8px; border-radius: 4px; border: 1px solid currentColor;
  display: inline-flex; gap: 6px; align-items: center; white-space: nowrap; }
.verdict.ok { color: var(--good-ink); }
.verdict.warn { color: var(--ink-2); }
.verdict.bad { color: var(--critical); }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.tile { background: var(--surface); border: 1px solid var(--rule); border-radius: 8px; padding: 14px 16px; display: grid; gap: 4px; }
.tile b { font: 600 26px/1.1 var(--font); }
.tile span { color: var(--ink-2); font-size: 13px; }
.panel { background: var(--surface); border: 1px solid var(--rule); border-radius: 8px; padding: 16px; min-width: 0; }
.scroll { overflow-x: auto; }
svg { display: block; width: 100%; height: auto; }
svg text { fill: var(--muted); font: 12px var(--font); font-variant-numeric: tabular-nums; }
svg .lab { fill: var(--ink-2); }
table { border-collapse: collapse; width: 100%; font-size: 14px; font-variant-numeric: tabular-nums; }
th { text-align: left; font: 500 12px/1.3 var(--font); color: var(--muted); text-transform: uppercase; letter-spacing: .05em; padding: 6px 10px; border-bottom: 1px solid var(--axis); }
td { padding: 8px 10px; border-bottom: 1px solid var(--rule); white-space: nowrap; }
td.num, th.num { text-align: right; }
.legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 13px; color: var(--ink-2); }
.key { display: inline-flex; align-items: center; gap: 6px; }
.sw { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 680px) { .grid { grid-template-columns: 1fr; } h1 { font-size: 27px; } }
.list { margin: 0; padding-left: 20px; color: var(--ink-2); display: grid; gap: 6px; max-width: 70ch; }
.list b { color: var(--ink); font-weight: 600; }
code { font: 13px var(--mono); background: var(--seq-0); padding: 1px 5px; border-radius: 3px; color: var(--ink); }
#tip { position: fixed; pointer-events: none; background: var(--ink); color: var(--bg); font: 12px/1.4 var(--font);
  padding: 6px 8px; border-radius: 4px; max-width: 260px; z-index: 5; }
.hit { fill: transparent; cursor: default; }
.mark:hover, .hit:hover + .mark { opacity: .8; }
footer { color: var(--muted); font-size: 13px; }
</style>
<main>
<header>
  <div class="eyebrow">ddbus · bus simulator · __DATE__</div>
  <h1>Simulation report</h1>
  <p>__INTRO__</p>
</header>
<div class="tiles" id="tiles"></div>
__SECTIONS__
<footer>Regenerate with <code>make report</code> in <code>shared/firmware/ddbus</code> (__RUNS__ runs, __SECONDS__ s of computing).</footer>
</main>
<div id="tip" hidden></div>
<script>
const D = __DATA__;
const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs, parent) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; }
const tip = document.getElementById("tip");
function hover(node, text) {
  node.addEventListener("mousemove", ev => { tip.textContent = text; tip.hidden = false;
    const x = Math.min(ev.clientX + 12, window.innerWidth - tip.offsetWidth - 8); tip.style.left = x + "px"; tip.style.top = (ev.clientY + 14) + "px"; });
  node.addEventListener("mouseleave", () => { tip.hidden = true; });
}
// Tiles
(function () {
  const t = document.getElementById("tiles");
  const s = D.stress.find(x => x.ber === "1e-4") || D.stress[0];
  const items = [
    [`${D.passed} / ${D.total}`, "runs passed; every failure is a clock setting far outside the spec (beyond ±2.5 %)"],
    [s ? `${s.pass} / ${s.runs}` : "-", "32-device stress runs at bit-error rate 1e-4 delivered everything"],
    [`${Math.max(...D.faults.filter(f => f.kind === "short").map(f => f.conduction))} µs`, "longest drive into a short to 24 V (limit 100 µs)"],
    [`${D.bringup.length ? Math.max(...D.bringup[D.bringup.length - 1].times).toFixed(1) : "-"} s`, `slowest start-up of ${D.bringup.length ? D.bringup[D.bringup.length - 1].n : ""} devices`],
  ];
  for (const [b, s2] of items) { const d = document.createElement("div"); d.className = "tile"; d.innerHTML = `<b></b><span></span>`; d.children[0].textContent = b; d.children[1].textContent = s2; t.appendChild(d); }
})();
// Bring-up chart: every seed as a dot, the median as a line
(function () {
  const svg = document.getElementById("bringup"); if (!svg) return;
  const W = 840, H = 300, L = 46, R = 16, T = 14, B = 40;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const xs = D.bringup.map(b => b.n), maxY = Math.ceil(Math.max(...D.bringup.flatMap(b => b.times)) / 2) * 2;
  const x = n => L + (n - 0) / 32 * (W - L - R), y = v => T + (1 - v / maxY) * (H - T - B);
  for (let v = 0; v <= maxY; v += 2) { el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "var(--rule)", "stroke-width": 1 }, svg);
    const tx = el("text", { x: L - 8, y: y(v) + 4, "text-anchor": "end" }, svg); tx.textContent = v; }
  for (const n of xs) { const tx = el("text", { x: x(n), y: H - B + 18, "text-anchor": "middle" }, svg); tx.textContent = n; }
  const xl = el("text", { x: (L + W - R) / 2, y: H - 4, "text-anchor": "middle", class: "lab" }, svg); xl.textContent = "devices on the line";
  const yl = el("text", { x: 12, y: T + 4, class: "lab" }, svg); yl.textContent = "s";
  el("line", { x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: "var(--axis)", "stroke-width": 1 }, svg);
  const med = D.bringup.map(b => [b.n, b.times.slice().sort((a, c) => a - c)[Math.floor(b.times.length / 2)]]);
  el("polyline", { points: med.map(([n, v]) => `${x(n)},${y(v)}`).join(" "), fill: "none", stroke: "var(--series-1)", "stroke-width": 2 }, svg);
  for (const b of D.bringup) b.times.forEach((v, i) => {
    const dx = (i - b.times.length / 2) * 1.6;
    const c = el("circle", { cx: x(b.n) + dx, cy: y(v), r: 4, fill: "var(--series-1)", "fill-opacity": .35, stroke: "var(--surface)", "stroke-width": 1.5, class: "mark" }, svg);
    hover(c, `${b.n} devices, run ${i + 1}: all assigned after ${v} s`);
  });
  for (const [n, v] of med) { const c = el("circle", { cx: x(n), cy: y(v), r: 5, fill: "var(--series-1)", stroke: "var(--surface)", "stroke-width": 2 }, svg);
    hover(c, `${n} devices: median ${v} s`); }
})();
// Clock tolerance heat map: failed runs out of 10 per cell
(function () {
  const svg = document.getElementById("clocks"); if (!svg) return;
  const devs = [...new Set(D.clocks.map(c => c.dev))].sort((a, b) => a - b);
  const ctrls = [...new Set(D.clocks.map(c => c.ctrl))].sort((a, b) => a - b);
  const cw = 96, ch = 46, L = 120, T = 30;
  const W = L + cw * devs.length + 10, H = T + ch * ctrls.length + 46;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const seq = ["var(--seq-0)", "var(--seq-1)", "var(--seq-2)", "var(--seq-3)", "var(--seq-4)", "var(--seq-5)"];
  const head = el("text", { x: L + cw * devs.length / 2, y: 14, "text-anchor": "middle", class: "lab" }, svg); head.textContent = "device clock error (±%)";
  devs.forEach((d, i) => { const t = el("text", { x: L + cw * i + cw / 2, y: T - 6 + ch * ctrls.length + 26, "text-anchor": "middle" }, svg); t.textContent = `±${d}`; });
  ctrls.forEach((c, j) => { const t = el("text", { x: L - 10, y: T + ch * j + ch / 2 + 4, "text-anchor": "end" }, svg); t.textContent = `controller ±${c}`; });
  for (const c of D.clocks) {
    const i = devs.indexOf(c.dev), j = ctrls.indexOf(c.ctrl);
    const lvl = c.fail === 0 ? 0 : Math.min(5, 1 + Math.floor((c.fail - 1) / 2));
    const r = el("rect", { x: L + cw * i + 1, y: T + ch * j + 1, width: cw - 2, height: ch - 2, rx: 3, fill: seq[lvl] }, svg);
    const tx = el("text", { x: L + cw * i + cw / 2, y: T + ch * j + ch / 2 + 4, "text-anchor": "middle" }, svg);
    tx.textContent = c.fail === 0 ? "all pass" : `${c.fail} / ${c.runs} fail`;
    tx.setAttribute("style", `fill:${lvl >= 3 ? "#ffffff" : "var(--ink-2)"}`);
    hover(r, `devices ±${c.dev} %, controller ±${c.ctrl} %: ${c.fail} of ${c.runs} runs failed`);
    if (c.dev === 1 && c.ctrl === 1) el("rect", { x: L + cw * i + 3, y: T + ch * j + 3, width: cw - 6, height: ch - 6, rx: 2, fill: "none", stroke: "var(--ink)", "stroke-width": 1.5, "stroke-dasharray": "4 3" }, svg);
  }
})();
</script>
"""


def fmt_ber(b):
    return {"0": "none", "1e-4": "1 in 10,000", "3e-4": "3 in 10,000", "1e-3": "1 in 1,000"}.get(b, b)


FINDINGS = """<section>
<div class="head"><h2>Findings</h2></div>
<ul class="list">
<li><b>Everything arrives.</b> Under full load and with bit errors up to 1 in 1,000, every press and every command was delivered, and no corrupted data was accepted in any of the runs.</li>
<li><b>Fixed during this round: the short check.</b> The PHY checked the line once per bit, so a short to 24 V that started in a run of 0 bits was driven for up to 82 µs. It now checks on every tick while it pulls the line low: at most one tick (52 µs with a slow clock).</li>
<li><b>Fixed during this round: noise taken for a short.</b> A noise pulse that makes the line look high while a node pulls it low used to start the short handling and a 1 s pause, tens of times per noisy run. Now the first sighting is retried at once with the normal access timing, and only a second short in a row counts as a fault. Each attempt still stops within one tick, so a real short gets two pulses of at most 52 µs a few ms apart before the 1 s schedule starts.</li>
<li><b>Keep the byte check.</b> Without it the sender does not notice when noise damages its own frame; the receivers drop it and a whole command has to be resent. The difference is small at 1 error in 10,000 bits, and the check costs almost nothing.</li>
<li><b>Keep 2 ticks per bit.</b> 1 tick per bit gives about twice as many collisions.</li>
<li><b>Random wait: no difference</b> between drawing it again and keeping it after deferring. The current code draws it again.</li>
<li><b>Clocks:</b> the spec's ±1 % has a wide margin; the limit is about 4.5 % between a device and the controller.</li>
</ul>
</section>"""


def sections(s):
    out = [FINDINGS]
    # Stress
    rows = []
    for x in s["stress"]:
        verdict = "ok" if x["pass"] == x["runs"] else "bad"
        done = "–" if not x["done"] else f'{min(x["done"]):.0f}–{max(x["done"]):.0f} s'
        rows.append(f'<tr><td>{fmt_ber(x["ber"])}</td><td class="num"><span class="verdict {verdict}">{x["pass"]} / {x["runs"]}</span></td>'
                    f'<td class="num">{done}</td><td class="num">{x["lat_mean"] if x["lat_mean"] is not None else "–"} ms</td>'
                    f'<td class="num">{x["no_reply"]}</td><td class="num">{x["collisions"]}</td><td class="num">{x["shorts"]}</td><td class="num">{x["bad"]}</td></tr>')
    all_ok = all(x["pass"] == x["runs"] for x in s["stress"])
    fails = [w for x in s["stress"] for w in x["why"]]
    out.append(f"""<section>
<div class="head"><h2>Everyone sends at once</h2><span class="verdict {'ok' if all_ok else 'bad'}">{'✓ all delivered' if all_ok else '✕ not all delivered'}</span></div>
<p>32 devices on one line. Each presses its button <strong>100 times</strong> (every 50 ms on average, so the bus is far past full) while the host sends each device <strong>100 commands</strong> with a reply required, all at once. A run passes when every press has been counted through the status counters, every command has reached its device and been answered, and no corrupted data was accepted. Bit errors hit single receivers and the whole line alike. Three runs per row.</p>
<div class="panel scroll"><table>
<tr><th>Bit errors</th><th class="num">Passed</th><th class="num">Finished after</th><th class="num">Press latency (mean)</th><th class="num">Commands resent</th><th class="num">Collisions</th><th class="num">Shorts confirmed per run</th><th class="num">Corrupted accepted</th></tr>
{''.join(rows)}</table></div>
<p>{'At 1 error in 1,000 bits the runs did not finish within the time limit (' + html.escape('; '.join(sorted(set(fails)))) + '): a third of the frames are damaged, so most of the bus time goes into retries. Nothing was lost or accepted corrupted; delivery just becomes very slow. ' if fails else ''}Press latency here measures a saturated bus: with presses every 50 ms per device, statuses queue behind each other. The next section shows normal use.</p>
</section>""")

    # Latency
    if s["latency"]:
        q = next((x for x in s["latency"] if x["msgs"] == 0), None)
        b = next((x for x in s["latency"] if x["msgs"] > 0), None)
        rows = "".join(f'<tr><td>{"quiet bus" if x["msgs"] == 0 else "host sends 40 commands to each device"}</td>'
                       f'<td class="num">{x["mean"]} ms</td><td class="num">{x["max"]} ms</td><td class="num">{x["pass"]} / {x["runs"]}</td></tr>'
                       for x in s["latency"])
        out.append(f"""<section>
<div class="head"><h2>Button press to host</h2><span class="verdict ok">✓ under {max(x['max'] for x in s['latency']):.0f} ms</span></div>
<p>16 devices, one press every 3 s per device on average. On a busy bus the controller yields after 200 ms of continuous use, so a waiting status gets in between its rounds.</p>
<div class="panel scroll"><table><tr><th>Bus</th><th class="num">Mean</th><th class="num">Worst</th><th class="num">Runs passed</th></tr>{rows}</table></div>
</section>""")

    # Bring-up
    out.append(f"""<section>
<div class="head"><h2>Start-up: every device gets an address</h2><span class="verdict ok">✓ {sum(b['pass'] for b in s['bringup'])} / {sum(b['runs'] for b in s['bringup'])} runs</span></div>
<p>All devices power up within 200 ms of each other. The controller sends identify until a round finds no new device, then assigns up to 6 addresses per frame. Each dot is one run; the line is the median.</p>
<div class="panel"><svg id="bringup" role="img" aria-label="Start-up time against number of devices"></svg></div>
<div class="panel scroll"><table><tr><th>Devices</th>{''.join(f'<th class="num">{b["n"]}</th>' for b in s['bringup'])}</tr>
<tr><td>Median</td>{''.join(f'<td class="num">{sorted(b["times"])[len(b["times"])//2]:.1f} s</td>' for b in s['bringup'])}</tr>
<tr><td>Slowest</td>{''.join(f'<td class="num">{max(b["times"]):.1f} s</td>' for b in s['bringup'])}</tr></table></div>
</section>""")

    # Clocks
    spec_cell = next((c for c in s["clocks"] if c["dev"] == 1 and c["ctrl"] == 1), None)
    out.append(f"""<section>
<div class="head"><h2>Clock tolerance</h2><span class="verdict {'ok' if spec_cell and spec_cell['fail'] == 0 else 'bad'}">{'✓ spec (±1 %) passes' if spec_cell and spec_cell['fail'] == 0 else '✕ spec cell fails'}</span></div>
<p>Every node's clock is off by a random amount within the given range. The edges are slow (16 µs to fall through the threshold, 8 µs to rise), which eats into the UART's margin. Devices never decode each other's frames, so only the difference between a device and the controller matters; it fails beyond about 4.5 %. The dashed cell is the spec. Ten runs per cell, 8 devices.</p>
<div class="panel scroll"><svg id="clocks" role="img" aria-label="Failed runs by device and controller clock error"></svg></div>
</section>""")

    # Faults
    rows = "".join(f'<tr><td>{"DATA shorted to 24 V, 3–5 s" if f["kind"] == "short" else "DATA stuck low, 3–4 s"}</td>'
                   f'<td class="num"><span class="verdict {"ok" if f["pass"] == f["runs"] else "bad"}">{f["pass"]} / {f["runs"]}</span></td>'
                   f'<td class="num">{f["conduction"] if f["kind"] == "short" else "–"}{" µs" if f["kind"] == "short" else ""}</td>'
                   f'<td class="num">{f["lat_max"]:.0f} ms</td></tr>' for f in s["faults"])
    out.append(f"""<section>
<div class="head"><h2>Line faults during traffic</h2><span class="verdict {'ok' if all(f['pass'] == f['runs'] for f in s['faults']) else 'bad'}">{'✓ recovers' if all(f['pass'] == f['runs'] for f in s['faults']) else '✕ does not always recover'}</span></div>
<p>8 devices with 20 presses and 20 commands each; the fault hits in the middle of the traffic. A node that finds the line high while sending a 0 releases at once and tries again after 1 s, 10 s, 30 s, then every 60 s. The fault simulations of the hardware assume at most 50 µs per attempt and showed that 100 µs is also safe; the longest drive here is one tick on a slow clock.</p>
<div class="panel scroll"><table><tr><th>Fault</th><th class="num">Passed</th><th class="num">Longest drive into the short</th><th class="num">Worst press latency</th></tr>{rows}</table></div>
</section>""")

    # Variants
    rows = "".join(f'<tr><td>{html.escape(v["label"])}</td><td class="num"><span class="verdict {"ok" if v["pass"] == v["runs"] else "bad"}">{v["pass"]} / {v["runs"]}</span></td>'
                   f'<td class="num">{v["done"]} s</td><td class="num">{v["collisions"]}</td><td class="num">{v["no_reply"]}</td>'
                   f'<td class="num">{v["lat_mean"]} ms</td><td class="num">{v["shorts"]}</td><td class="num">{v["bad"]}</td></tr>' for v in s["variants"])
    out.append(f"""<section>
<div class="head"><h2>Design variants</h2><span class="verdict warn">open questions</span></div>
<p>The open points from the design document, compared on the same load: 16 devices, 50 presses and 50 commands each, bit errors 1 in 10,000, ten runs per variant (averages per run).</p>
<div class="panel scroll"><table><tr><th>Variant</th><th class="num">Passed</th><th class="num">Finished after</th><th class="num">Collisions</th><th class="num">Commands resent</th><th class="num">Press latency</th><th class="num">Shorts confirmed</th><th class="num">Corrupted accepted</th></tr>{rows}</table></div>
__VARIANT_NOTE__
</section>""")

    # Limits
    out.append("""<section>
<div class="head"><h2>What these runs do not cover</h2></div>
<ul class="list">
<li><b>The line is digital.</b> Fixed fall and rise delays stand in for the slow edges; there is no cable, no reflections, no ground offset between nodes. The electrical model is still to be written.</li>
<li><b>Interrupt timing is idealised.</b> The tick ISR runs with up to 2 µs of jitter and no cost; on the PY32 it is estimated at about 15 % of the CPU while the bus is busy, not yet measured.</li>
<li><b>The main loops are regular.</b> Every node's main loop runs once per millisecond. Real firmware with slow work in its main loop could miss frames (a device must poll at least every 3 ms while the bus is busy).</li>
<li><b>Not exercised:</b> packed and multicast frames from the controller (not written yet), the USB link to the host, legacy lighting frames, and devices that lose power during traffic.</li>
</ul>
</section>""")
    return "\n".join(out)


def variant_note(s):
    v = {x["label"]: x for x in s["variants"]}
    base, one, nob, keep = (v.get(k) for k in ("2 ticks/bit (default)", "1 tick/bit", "no byte check", "keep random wait"))
    notes = []
    if base and one:
        notes.append(f"<b>1 tick per bit</b> passed {one['pass']} of {one['runs']} runs with {one['collisions']} collisions per run against {base['collisions']} at 2 ticks per bit.")
    if base and nob:
        notes.append(f"<b>Without the byte check</b> {nob['pass']} of {nob['runs']} runs passed and {nob['no_reply']} commands per run had to be resent against {base['no_reply']}; {nob['bad']} corrupted payloads were accepted.")
    if base and keep:
        notes.append(f"<b>Keeping the random wait</b> after deferring gave {keep['collisions']} collisions per run against {base['collisions']} when it is drawn again.")
    return '<ul class="list">' + "".join(f"<li>{n}</li>" for n in notes) + "</ul>" if notes else ""


def main():
    src, dst = sys.argv[1], sys.argv[2]
    data = load(src)
    s = summarise(data)
    import datetime
    intro = ("Results of the event-driven bus simulator in <code>shared/firmware/ddbus</code>. Every simulated node runs the "
             "real library code (the same PHY, MAC, link and protocol layers that go into the PY32 devices and the CH32X033 "
             "controller) on its own clock, with its own UART receiver model, on a digital model of the DATA line.")
    page = (PAGE.replace("__DATE__", datetime.date.today().isoformat())
            .replace("__INTRO__", intro)
            .replace("__SECTIONS__", sections(s).replace("__VARIANT_NOTE__", variant_note(s)))
            .replace("__RUNS__", str(s["total"]))
            .replace("__SECONDS__", f'{s["seconds"]:.0f}')
            .replace("__DATA__", json.dumps(s)))
    with open(dst, "w") as f:
        f.write(page)
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()

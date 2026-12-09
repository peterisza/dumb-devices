# Open-collector transmission line

Browser simulator for a 1000 m **3×1.5 mm² PVC** cable used as a 24 V open-collector bus: **0 V** and **DATA** for signalling, **24 V** for supply. The controller sources a **20 mA** current-limited pull-up on DATA. Either node can transmit a bit sequence at 10 kbaud.

```bash
npm install
npm run dev
```

Two models:

- **Simple** — distributed RC (no inductance), so no reflections
- **Reflections** — lossy RLC (telegrapher FDTD) on a worker thread

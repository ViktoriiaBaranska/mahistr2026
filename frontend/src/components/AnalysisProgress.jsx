import { useEffect, useState } from "react";
import { Check, Layers, Scale, ScanSearch, Tag, Upload, Box } from "lucide-react";

// Typical durations on RTX 3050 (docs/07-ml-pipeline.md). The API is synchronous, so the timeline is estimated;
// the last step waits until the response arrives.
const STEPS = [
  { label: "Завантажуємо фото", icon: Upload, s: 0.8 },
  { label: "Шукаємо страви й тарілку", icon: ScanSearch, s: 2.5 },
  { label: "Визначаємо вид страв", icon: Tag, s: 1.0 },
  { label: "Будуємо карту глибини", icon: Layers, s: 10 },
  { label: "Відновлюємо 3D і рахуємо об'єм", icon: Box, s: 2.0 },
  { label: "Рахуємо калорії та БЖВ", icon: Scale, s: 0.6 },
];
const TOTAL = STEPS.reduce((a, s) => a + s.s, 0);

export default function AnalysisProgress({ done = false }) {
  const [t, setT] = useState(0);
  useEffect(() => {
    const t0 = performance.now();
    const id = setInterval(() => setT((performance.now() - t0) / 1000), 100);
    return () => clearInterval(id);
  }, []);
  let acc = 0;
  const idx = done ? STEPS.length : STEPS.findIndex((s) => (acc += s.s) > t);
  const current = idx === -1 ? STEPS.length - 1 : idx;
  const pct = done ? 100 : Math.min(97, (t / TOTAL) * 100);

  return (
    <div className="space-y-3">
      <div className="flex items-baseline justify-between">
        <span className="font-semibold text-gray-900">Аналізуємо фото…</span>
        <span className="text-xs text-gray-400 tabular-nums">{t.toFixed(1)} с</span>
      </div>
      <div className="h-2 rounded-full bg-gray-100 overflow-hidden">
        <div className="h-full rounded-full bg-gradient-to-r from-main-color to-pink-500 transition-all duration-300 shimmer" style={{ width: `${pct}%` }} />
      </div>
      <ul className="space-y-1.5">
        {STEPS.map(({ label, icon: Icon }, i) => {
          const state = i < current ? "done" : i === current ? "active" : "todo";
          return (
            <li key={label} className={`flex items-center gap-2.5 text-sm transition-colors ${state === "todo" ? "text-gray-400" : "text-gray-800"}`}>
              <span className={`w-6 h-6 rounded-full grid place-items-center shrink-0 transition ${
                state === "done" ? "bg-emerald-500 text-white" : state === "active" ? "bg-main-color text-white animate-pulse" : "bg-gray-100"}`}>
                {state === "done" ? <Check className="w-3.5 h-3.5" /> : <Icon className="w-3.5 h-3.5" />}
              </span>
              <span className={state === "active" ? "font-medium" : ""}>{label}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

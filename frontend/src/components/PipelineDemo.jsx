import { useEffect, useState } from "react";
import { Box, Layers, ScanSearch, Sparkles, Tag } from "lucide-react";
import { useCountUp } from "../hooks/useAnim";

// Real pipeline output for one Nutrition5k dish (generated from cached results; see frontend/public/demo/demo.json)
const STAGES = [
  { key: "photo", label: "Фото", icon: Sparkles, ms: 1400 },
  { key: "segment", label: "Пошук страв", icon: ScanSearch, ms: 2200 },
  { key: "classify", label: "Вид страви", icon: Tag, ms: 1800 },
  { key: "depth", label: "Глибина / 3D", icon: Layers, ms: 2200 },
  { key: "result", label: "Маса і ккал", icon: Box, ms: 3600 },
];

export default function PipelineDemo({ dark = false }) {
  const [demo, setDemo] = useState(null);
  const [stage, setStage] = useState(0);

  useEffect(() => { fetch("/demo/demo.json").then((r) => r.json()).then(setDemo).catch(() => {}); }, []);
  useEffect(() => {
    const t = setTimeout(() => setStage((s) => (s + 1) % STAGES.length), STAGES[stage].ms);
    return () => clearTimeout(t);
  }, [stage]);

  const k = STAGES[stage].key;
  const at = (name) => STAGES.findIndex((s) => s.key === name) <= stage;
  const kcal = useCountUp(demo?.totals.kcal || 0, k === "result", 1100);
  const mass = useCountUp(demo?.totals.mass_g || 0, k === "result", 1100);

  return (
    <div className="relative">
      <div className="absolute -inset-6 bg-gradient-to-br from-rose-500/30 via-amber-400/20 to-teal-400/20 blur-3xl" />
      <div className={`relative p-3 rounded-2xl shadow-2xl ${dark ? "bg-white/10 ring-1 ring-white/15" : "card"}`}>
        <div className="relative aspect-[4/3] rounded-xl overflow-hidden bg-gray-100">
          <img src="/demo/photo.jpg" alt="Страва" className="absolute inset-0 w-full h-full object-cover" />
          <img src="/demo/depth.png" alt="" className={`absolute inset-0 w-full h-full object-cover transition-opacity duration-700 ${k === "depth" ? "opacity-90" : "opacity-0"}`} />
          <img src="/demo/masks.png" alt="" className={`absolute inset-0 w-full h-full object-cover transition-opacity duration-700 ${at("segment") && k !== "depth" ? "opacity-100" : "opacity-0"}`} />
          {k === "segment" && <div key={stage} className="absolute inset-x-0 h-16 animate-scan bg-gradient-to-b from-transparent via-white/60 to-transparent" />}
          {demo && (k === "classify" || k === "result") && demo.items.map((it, i) => (
            <div key={it.label + stage} className="absolute animate-pop" style={{ left: `${it.x * 100}%`, top: `${it.y * 100}%`, animationDelay: `${i * 150}ms` }}>
              <div className="whitespace-nowrap rounded-lg bg-white/95 shadow-md px-2.5 py-1 text-xs font-semibold text-gray-900 flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full" style={{ background: it.color }} />
                <span className="first-letter:uppercase">{it.name}</span>
                {k === "result" && <span className="text-main-color">{it.mass} г</span>}
              </div>
            </div>
          ))}
          {k === "result" && demo && (
            <div className="absolute right-3 top-3 animate-fade-up rounded-xl bg-white/95 shadow-lg px-4 py-3 text-right">
              <div className="text-2xl font-bold text-gray-900">{Math.round(kcal)} <span className="text-sm font-medium text-gray-500">ккал</span></div>
              <div className="text-sm text-gray-600">{Math.round(mass)} г · на вагах {demo.gt.mass} г</div>
            </div>
          )}
        </div>
        <div className="grid grid-cols-5 gap-1.5 mt-3">
          {STAGES.map((s, i) => {
            const Icon = s.icon;
            const done = i < stage, active = i === stage;
            return (
              <div key={s.key} className="text-center">
                <div className={`h-1 rounded-full overflow-hidden ${dark ? "bg-white/15" : "bg-gray-100"}`}>
                  <div className={`h-full bg-gradient-to-r from-amber-300 to-rose-400 ${active ? "transition-all ease-linear" : ""}`}
                       style={{ width: done ? "100%" : active ? "100%" : "0%", transitionDuration: active ? `${s.ms}ms` : "0ms" }} />
                </div>
                <div className={`mt-1.5 flex items-center justify-center gap-1 text-[11px] ${active ? (dark ? "text-amber-200 font-semibold" : "text-main-color font-semibold") : done ? (dark ? "text-white/75" : "text-gray-600") : (dark ? "text-white/40" : "text-gray-400")}`}>
                  <Icon className="w-3.5 h-3.5 hidden sm:block" />{s.label}
                </div>
              </div>
            );
          })}
        </div>
      </div>
      {demo && <p className={`relative text-[11px] mt-2 text-center ${dark ? "text-white/45" : "text-gray-400"}`}>Реальний результат конвеєра · фото: {demo.source}</p>}
    </div>
  );
}

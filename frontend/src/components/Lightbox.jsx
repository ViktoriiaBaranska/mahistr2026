import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Minus, Plus, RotateCcw, X } from "lucide-react";

/**
 * Centered "half-fullscreen" viewer over a dimmed backdrop.
 * Wheel / +- buttons zoom (1x..5x), drag pans, double click toggles 2.5x, Esc or backdrop click closes.
 * `tabs` ([[key, label]]) + `tab` + `onTab` let the caller switch layers (overlay / photo) inside the viewer;
 * `children` (e.g. a 3D viewer) is shown instead of the image when given.
 */
export default function Lightbox({ src, onClose, tabs, tab, onTab, children }) {
  const [z, setZ] = useState(1);
  const [p, setP] = useState({ x: 0, y: 0 });
  const drag = useRef(null);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = prev; };
  }, [onClose]);

  useEffect(() => { setZ(1); setP({ x: 0, y: 0 }); }, [src, tab]);

  const zoom = (k) => setZ((v) => {
    const n = Math.min(5, Math.max(1, v * k));
    if (n === 1) setP({ x: 0, y: 0 });
    return n;
  });

  const down = (e) => { if (z > 1) { drag.current = { x: e.clientX - p.x, y: e.clientY - p.y }; e.currentTarget.setPointerCapture(e.pointerId); } };
  const move = (e) => drag.current && setP({ x: e.clientX - drag.current.x, y: e.clientY - drag.current.y });
  const up = () => { drag.current = null; };

  const btn = "w-9 h-9 grid place-items-center rounded-xl bg-white/10 hover:bg-white/20 text-white ring-1 ring-white/15";

  return createPortal(
    <div className="fixed inset-0 z-50 bg-plum-950/95 animate-fade-up flex flex-col" onClick={onClose}>
      <div className="flex items-center justify-between gap-2 px-4 py-3" onClick={(e) => e.stopPropagation()}>
        <div className="flex gap-1 text-sm">
          {tabs?.map(([k, l]) => (
            <button key={k} onClick={() => onTab(k)}
                    className={`px-3 py-1.5 rounded-lg ${tab === k ? "bg-white text-gray-900 font-medium" : "text-white/70 hover:text-white hover:bg-white/10"}`}>{l}</button>
          ))}
        </div>
        <div className="flex items-center gap-1.5">
          {!children && (
            <>
              <button className={btn} onClick={() => zoom(1 / 1.4)} title="Зменшити"><Minus className="w-4 h-4" /></button>
              <span className="w-12 text-center text-xs text-white/70 tabular-nums">{Math.round(z * 100)}%</span>
              <button className={btn} onClick={() => zoom(1.4)} title="Збільшити"><Plus className="w-4 h-4" /></button>
              <button className={btn} onClick={() => { setZ(1); setP({ x: 0, y: 0 }); }} title="Скинути"><RotateCcw className="w-4 h-4" /></button>
            </>
          )}
          <button className={`${btn} ml-2`} onClick={onClose} title="Закрити (Esc)"><X className="w-5 h-5" /></button>
        </div>
      </div>

      <div className="flex-1 min-h-0 grid place-items-center px-4 pb-6 overflow-hidden">
        {children ? (
          <div className="w-full max-w-6xl rounded-2xl bg-white p-2 shadow-2xl" onClick={(e) => e.stopPropagation()}>{children}</div>
        ) : (
          <img src={src} alt="" draggable={false} onClick={(e) => e.stopPropagation()}
               onWheel={(e) => zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15)}
               onDoubleClick={() => (z > 1 ? (setZ(1), setP({ x: 0, y: 0 })) : setZ(2.5))}
               onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
               style={{ transform: `translate(${p.x}px, ${p.y}px) scale(${z})`, transition: drag.current ? "none" : "transform .15s ease-out" }}
               className={`max-w-[92vw] max-h-[calc(100vh-110px)] rounded-xl shadow-2xl select-none ${z > 1 ? "cursor-grab active:cursor-grabbing" : "cursor-zoom-in"}`} />
        )}
      </div>
      {!children && <p className="pb-3 text-center text-xs text-white/40">Колесо миші — масштаб · перетягування — зсув · подвійний клік — 250% · Esc — закрити</p>}
    </div>,
    document.body,
  );
}

import { useEffect, useRef, useState } from "react";
import { Search } from "lucide-react";
import { foodClasses } from "../api";

/** Searchable food class selector (UA / EN). `value` = {id, name_uk, ...} or null. */
export default function FoodClassPicker({ value, onChange, placeholder = "Пошук страви…" }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState([]);
  const box = useRef(null);

  useEffect(() => {
    if (!open) return;
    const t = setTimeout(() => foodClasses.search(q).then(setOptions).catch(() => setOptions([])), 200);
    return () => clearTimeout(t);
  }, [q, open]);

  useEffect(() => {
    const close = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  return (
    <div ref={box} className="relative">
      <button type="button" onClick={() => setOpen((o) => !o)}
              className="w-full text-left rounded-lg border border-gray-300 bg-white px-2.5 py-1.5 text-sm hover:border-main-color truncate first-letter:uppercase">
        {value ? value.name_uk : <span className="text-gray-400">{placeholder}</span>}
      </button>
      {open && (
        <div className="absolute z-30 mt-1 w-72 max-w-[80vw] card p-2">
          <div className="flex items-center gap-2 px-2 pb-2 border-b border-gray-100">
            <Search className="w-4 h-4 text-gray-400" />
            <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder}
                   className="w-full text-sm py-1 focus:outline-none" />
          </div>
          <ul className="max-h-64 overflow-auto py-1">
            {options.map((o) => (
              <li key={o.id}>
                <button type="button" className="w-full text-left px-2 py-1.5 rounded-lg hover:bg-light-pink text-sm"
                        onClick={() => { onChange(o); setOpen(false); setQ(""); }}>
                  {o.name_uk} <span className="text-xs text-gray-400">· {Math.round(o.kcal_100g)} ккал/100 г</span>
                </button>
              </li>
            ))}
            {!options.length && <li className="px-2 py-2 text-sm text-gray-400">Нічого не знайдено</li>}
          </ul>
        </div>
      )}
    </div>
  );
}

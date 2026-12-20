import { Suspense, lazy, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Camera, ImagePlus, Info, Plus, RotateCcw, Trash2 } from "lucide-react";
import { analysis as analysisApi, meals, profile as profileApi } from "../api";
import { errorMessage } from "../api/client";
import { useAuth } from "../lib/auth";
import { MEAL_TYPES, fmt, localDateTime, nutrientsFor } from "../lib/format";
import useAuthImage from "../hooks/useAuthImage";
import FoodClassPicker from "../components/FoodClassPicker";
import AnalysisProgress from "../components/AnalysisProgress";
import PhotoTips from "../components/PhotoTips";
import DarkPage from "../components/DarkPage";
import { Alert, Button, Card, Input, Macros, Select } from "../components/ui";

const CloudViewer = lazy(() => import("../components/CloudViewer"));

const defaultMealType = () => {
  const h = new Date().getHours();
  return h < 11 ? "breakfast" : h < 16 ? "lunch" : h < 21 ? "dinner" : "snack";
};

const WARN_UA = [
  [/diameter not given, assumed ([\d.]+) cm/, (m) => `Діаметр тарілки не вказано, тому прийнято типовий (${m[1]} см). Вкажіть його для точнішого результату.`],
  [/no plate\/bowl found/, () => "Тарілку не знайдено, тож масштаб оцінено приблизно. Точність низька."],
  [/no food detected/, () => "Їжу на фото не знайдено. Спробуйте інший ракурс або додайте страву вручну."],
];
const translate = (w) => {
  for (const [re, f] of WARN_UA) { const m = w.match(re); if (m) return f(m); }
  return null;
};

/** Per-100 g values of a predicted item (pipeline nutrients / mass) so mass edits rescale them. */
const per100FromItem = (it) => {
  const k = it.mass_g > 0 ? 100 / it.mass_g : 0;
  return { kcal_100g: it.kcal * k, protein_g: it.protein_g * k, fat_g: it.fat_g * k, carbs_g: it.carbs_g * k };
};

export default function AddMealPage() {
  const { user, refresh } = useAuth();
  const navigate = useNavigate();
  const fileRef = useRef(null);
  const camRef = useRef(null);

  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [plate, setPlate] = useState(user?.profile?.default_plate_cm ?? "");
  const [rememberPlate, setRememberPlate] = useState(false);
  const [mealType, setMealType] = useState(defaultMealType());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [result, setResult] = useState(null);
  const [rows, setRows] = useState([]);
  const [view, setView] = useState("overlay");
  const [saving, setSaving] = useState(false);

  const pick = (f) => {
    if (!f || busy) return;
    setFile(f);
    setPreview(URL.createObjectURL(f));
    setResult(null);
    setErr("");
  };

  const analyze = async () => {
    setBusy(true); setErr("");
    try {
      if (rememberPlate && plate) await profileApi.update({ default_plate_cm: Number(plate) }).then(refresh);
      const r = await analysisApi.create(file, plate ? Number(plate) : null);
      if (r.status !== "done") throw new Error(r.error || "analysis failed");
      setResult(r);
      setRows(r.items.map((it, i) => ({
        key: i, cls: it.food_class_id ? { id: it.food_class_id, name_uk: it.name_uk, ...per100FromItem(it) } : null,
        name: it.name_uk || it.label, mass: Math.round(it.mass_g), predicted: it,
      })));
    } catch (e) {
      setErr(e.response ? errorMessage(e, "Не вдалося проаналізувати фото") : "Не вдалося проаналізувати фото");
    } finally {
      setBusy(false);
    }
  };

  const update = (key, patch) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, ...patch } : r)));
  const remove = (key) => setRows((rs) => rs.filter((r) => r.key !== key));
  const addRow = () => setRows((rs) => [...rs, { key: Date.now(), cls: null, name: "", mass: 100, predicted: null }]);

  const rowNutr = (r) => (r.cls ? nutrientsFor(r.cls, r.mass) : { kcal: 0, protein_g: 0, fat_g: 0, carbs_g: 0 });
  const totals = useMemo(() => rows.reduce((t, r) => {
    const n = rowNutr(r);
    for (const k in n) t[k] = (t[k] || 0) + n[k];
    t.mass_g = (t.mass_g || 0) + Number(r.mass || 0);
    return t;
  }, {}), [rows]);

  const save = async () => {
    const items = rows.filter((r) => r.cls && r.mass > 0).map((r) => ({
      food_class_id: r.cls.id, mass_g: Number(r.mass),
      predicted_label: r.predicted?.label ?? null, predicted_mass_g: r.predicted?.mass_g ?? null,
    }));
    if (!items.length) return setErr("Додайте хоча б одну страву з вибраним видом і масою");
    setSaving(true); setErr("");
    try {
      const m = await meals.create({ meal_type: mealType, eaten_at: localDateTime(), analysis_id: result?.id ?? null, items });
      navigate(`/meals/${m.id}`);
    } catch (e) {
      setErr(errorMessage(e, "Не вдалося зберегти"));
      setSaving(false);
    }
  };

  const reset = () => { setFile(null); setPreview(null); setResult(null); setRows([]); setErr(""); };
  const overlay = useAuthImage(result?.overlay_url);
  const depth = useAuthImage(result?.depth_url);
  const shown = view === "overlay" ? overlay : view === "depth" ? depth : preview;
  const warnings = (result?.warnings || []).map(translate).filter(Boolean);

  return (
    <DarkPage>
    <div className="max-w-6xl mx-auto px-4 py-5">
      <div className="flex items-center justify-between gap-4 mb-4">
        <h1 className="text-white !text-2xl">Додати прийом їжі</h1>
        {(file || rows.length > 0) && !busy && <Button variant="glass" onClick={reset}><RotateCcw className="w-4 h-4" />Почати знову</Button>}
      </div>

      {!file && !rows.length && (
        <Card className="p-3 mb-4 text-gray-800">
          <div className="flex items-center justify-between mb-2">
            <h2 className="!text-base">Як фотографувати</h2>
            <span className="text-xs text-gray-400 hidden sm:block">4 правила точного результату</span>
          </div>
          <PhotoTips compact row />
        </Card>
      )}

      <div className="grid lg:grid-cols-5 gap-4 text-gray-800">
        {/* left: photo */}
        <Card className="lg:col-span-3 p-4">
          {!preview ? (
            <div onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files?.[0]); }}
                 className="min-h-[260px] lg:min-h-[330px] rounded-xl border-2 border-dashed border-main-color/25 bg-gradient-to-br from-light-pink/60 to-white grid place-items-center text-center p-6 hover:border-main-color/50 transition">
              <div>
                <div className="w-14 h-14 mx-auto rounded-2xl bg-white shadow-sm grid place-items-center animate-float">
                  <ImagePlus className="w-7 h-7 text-main-color" />
                </div>
                <p className="mt-4 font-semibold text-gray-800">Перетягніть фото сюди</p>
                <p className="text-sm text-gray-500">або виберіть файл · JPG / PNG · до 15 МБ</p>
                <div className="mt-5 flex flex-wrap gap-2 justify-center">
                  <Button onClick={() => fileRef.current.click()}><ImagePlus className="w-4 h-4" />Вибрати файл</Button>
                  <Button variant="secondary" className="md:hidden" onClick={() => camRef.current.click()}>
                    <Camera className="w-4 h-4" />Камера
                  </Button>
                </div>
              </div>
            </div>
          ) : (
            <div>
              {result && (
                <div className="flex gap-1 mb-3 p-1 bg-gray-100 rounded-xl w-fit text-sm">
                  {[["overlay", "Розпізнане"], ["depth", "Глибина"], ...(result.cloud_url ? [["3d", "3D"]] : []), ["photo", "Фото"]].map(([k, l]) => (
                    <button key={k} onClick={() => setView(k)}
                            className={`px-3 py-1.5 rounded-lg ${view === k ? "bg-white shadow-sm font-medium" : "text-gray-600"}`}>{l}</button>
                  ))}
                </div>
              )}
              {view === "3d" && result?.cloud_url ? (
                <Suspense fallback={<div className="h-[420px] grid place-items-center"><span className="spinner" /></div>}>
                  <CloudViewer url={result.cloud_url} items={rows.map((r) => r.cls?.name_uk || r.predicted?.label || "?")} />
                </Suspense>
              ) : (
                <div className="relative">
                  <img src={shown || preview} alt="" className={`w-full rounded-xl object-contain max-h-[520px] bg-gray-50 transition ${busy ? "brightness-90" : ""}`} />
                  {busy && <div className="absolute inset-0 overflow-hidden rounded-xl pointer-events-none">
                    <div className="absolute inset-x-0 h-20 bg-gradient-to-b from-transparent via-white/50 to-transparent animate-scan [animation-iteration-count:infinite]" />
                  </div>}
                  {result && view === "overlay" && <div key={result.id} className="absolute inset-0 rounded-xl ring-4 ring-main-color/40 animate-fade-up pointer-events-none" />}
                </div>
              )}
            </div>
          )}
          <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => pick(e.target.files?.[0])} />
          <input ref={camRef} type="file" accept="image/*" capture="environment" hidden onChange={(e) => pick(e.target.files?.[0])} />
        </Card>

        {/* right: parameters or result */}
        <div className="lg:col-span-2 space-y-4">
          <Alert>{err}</Alert>
          {!result ? (
            <>
            <Card className="p-4 space-y-3">
              {busy ? (
                <>
                  <div className="flex flex-wrap gap-2 text-sm">
                    <span className="rounded-lg bg-gray-100 px-2.5 py-1 text-gray-700">Тарілка: <b>{plate ? `${plate} см` : "типова (25 см)"}</b></span>
                    <span className="rounded-lg bg-gray-100 px-2.5 py-1 text-gray-700">{MEAL_TYPES[mealType]}</span>
                  </div>
                  <AnalysisProgress />
                </>
              ) : (
                <>
                  <h2>Параметри</h2>
                  <Input label="Діаметр тарілки, см" type="number" step="0.5" min="8" max="45" value={plate}
                         onChange={(e) => setPlate(e.target.value)}
                         hint="Найбільше впливає на точність. Без нього беремо типовий розмір (25 см)." />
                  <label className="flex items-center gap-2 text-sm text-gray-600">
                    <input type="checkbox" checked={rememberPlate} onChange={(e) => setRememberPlate(e.target.checked)}
                           className="accent-main-color" />
                    Запам'ятати як мою типову тарілку
                  </label>
                  <Select label="Прийом їжі" value={mealType} onChange={(e) => setMealType(e.target.value)}>
                    {Object.entries(MEAL_TYPES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </Select>
                  <Button className="w-full" disabled={!file} onClick={analyze}>Аналізувати фото</Button>
                  <button className="link text-sm w-full" onClick={addRow}>або додати страви вручну</button>
                </>
              )}
              {rows.length > 0 && !result && <Items rows={rows} update={update} remove={remove} rowNutr={rowNutr} />}
              {rows.length > 0 && !result && <SaveBox totals={totals} addRow={addRow} save={save} saving={saving}
                                                     mealType={mealType} setMealType={setMealType} />}
            </Card>
            </>
          ) : (
            <>
              {warnings.map((w) => <Alert key={w} kind="info">{w}</Alert>)}
              <Card className="p-5 space-y-4 animate-fade-up">
                <div className="flex items-baseline justify-between">
                  <h2>Знайдено страв: {rows.length}</h2>
                  <span className="text-xs text-gray-400">{fmt(result.duration_ms / 1000, 1)} с</span>
                </div>
                <Items rows={rows} update={update} remove={remove} rowNutr={rowNutr} />
                <SaveBox totals={totals} addRow={addRow} save={save} saving={saving}
                         mealType={mealType} setMealType={setMealType} />
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
    </DarkPage>
  );
}

function Items({ rows, update, remove, rowNutr }) {
  return (
    <ul className="divide-y divide-gray-100">
      {rows.map((r, i) => (
        <li key={r.key} className="py-3 space-y-2 animate-fade-up" style={{ animationDelay: `${i * 90}ms` }}>
          <div className="flex items-center gap-2">
            <div className="flex-1 min-w-0">
              <FoodClassPicker value={r.cls} onChange={(cls) => update(r.key, { cls })} />
            </div>
            <div className="w-24 relative">
              <input type="number" min="1" value={r.mass} onChange={(e) => update(r.key, { mass: e.target.value })}
                     className="w-full rounded-lg border border-gray-300 px-2.5 py-1.5 pr-6 text-sm text-right" />
              <span className="absolute right-2 top-1.5 text-sm text-gray-400">г</span>
            </div>
            <button onClick={() => remove(r.key)} className="p-1.5 text-gray-400 hover:text-red-600" title="Видалити">
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
          {r.predicted?.volume_source === "prior" && (
            <p className="flex items-start gap-1.5 text-[11px] leading-snug text-amber-700 bg-amber-50 rounded-lg px-2 py-1"
               title="Рельєф страви на фото майже не видно (фото здалеку або тонкий шар), тому об'єм оцінено за площею та типовою товщиною цієї страви.">
              <Info className="w-3.5 h-3.5 shrink-0 mt-px" />
              Маса приблизна: висоту страви на фото не видно, взято типову товщину. Перевірте вагу.
            </p>
          )}
          <div className="flex items-center justify-between gap-2">
            <Macros v={rowNutr(r)} />
            {r.predicted && (
              <span className="text-xs text-gray-400 whitespace-nowrap" title={`об'єм ${fmt(r.predicted.volume_ml)} мл`}>
                {Math.round(r.predicted.label_conf * 100)}% · {fmt(r.predicted.volume_ml)} мл
              </span>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

function SaveBox({ totals, addRow, save, saving }) {
  return (
    <div className="space-y-3 pt-1">
      <button onClick={addRow} className="flex items-center gap-1.5 text-sm link"><Plus className="w-4 h-4" />Додати страву</button>
      <div className="rounded-xl bg-light-pink/60 p-3 flex items-center justify-between">
        <span className="text-sm text-gray-600">Разом · {fmt(totals.mass_g)} г</span>
        <Macros v={totals} />
      </div>
      <Button className="w-full" loading={saving} onClick={save}>Зберегти у щоденник</Button>
    </div>
  );
}

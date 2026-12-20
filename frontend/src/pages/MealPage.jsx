import { Suspense, lazy, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Check, Maximize2, Pencil, Trash2 } from "lucide-react";
import { meals as mealsApi } from "../api";
import { errorMessage } from "../api/client";
import { MEAL_TYPES, dayLabel, fmt, timeOf } from "../lib/format";
import useAuthImage from "../hooks/useAuthImage";
import FoodClassPicker from "../components/FoodClassPicker";
import Lightbox from "../components/Lightbox";
import { Alert, Button, Card, Macros } from "../components/ui";
import DarkPage from "../components/DarkPage";

const CloudViewer = lazy(() => import("../components/CloudViewer"));
const VIEWS = [["overlay", "Розпізнане"], ["3d", "3D"], ["photo", "Фото"]];

export default function MealPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [m, setM] = useState(null);
  const [err, setErr] = useState("");
  const [view, setView] = useState("overlay");
  const [full, setFull] = useState(false);
  const overlay = useAuthImage(m?.analysis_id ? `/api/v1/analysis/${m.analysis_id}/files/overlay` : null);
  const photo = useAuthImage(m?.image_url);

  useEffect(() => {
    mealsApi.get(id).then(setM).catch((e) => setErr(errorMessage(e, "Запис не знайдено")));
  }, [id]);

  const del = async () => {
    if (!confirm("Видалити цей прийом їжі?")) return;
    await mealsApi.remove(id);
    navigate("/meals");
  };

  if (err) return <DarkPage><div className="max-w-3xl mx-auto px-4 py-10"><Alert>{err}</Alert></div></DarkPage>;
  if (!m) return <DarkPage><div className="py-16 grid place-items-center"><span className="spinner border-white border-t-transparent" /></div></DarkPage>;
  const img = view === "overlay" ? overlay || photo : photo;
  const cloud = (h) => (
    <Suspense fallback={<div style={{ height: h }} className="grid place-items-center"><span className="spinner" /></div>}>
      <CloudViewer url={`/api/v1/analysis/${m.analysis_id}/files/cloud`} items={m.items.map((i) => i.name)} height={h} />
    </Suspense>
  );

  return (
    <DarkPage>
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-4">
      <div className="flex items-center justify-between gap-3">
        <Link to="/meals" className="flex items-center gap-1.5 text-sm text-white/70 hover:text-white">
          <ArrowLeft className="w-4 h-4" />Щоденник
        </Link>
        <Button variant="danger" onClick={del} className="py-1.5 text-sm"><Trash2 className="w-4 h-4" />Видалити</Button>
      </div>

      <div className="grid md:grid-cols-8 gap-4 text-gray-800">
        {m.analysis_id && (
          <Card className="md:col-span-5 p-3 self-start">
            <div className="relative group">
              {view === "3d" ? cloud(460) : img ? (
                <button onClick={() => setFull(true)} className="block w-full cursor-zoom-in" title="Відкрити більше">
                  <img src={img} alt="" className="w-full max-h-[70vh] object-contain rounded-xl bg-gray-50" />
                </button>
              ) : <div className="aspect-[4/3] grid place-items-center"><span className="spinner" /></div>}
              {(img || view === "3d") && (
                <button onClick={() => setFull(true)} title="Відкрити більше"
                        className="absolute top-2 right-2 w-9 h-9 grid place-items-center rounded-xl bg-black/45 text-white
                                   opacity-80 group-hover:opacity-100 hover:bg-black/65 transition">
                  <Maximize2 className="w-4 h-4" />
                </button>
              )}
            </div>
            {overlay && (
              <div className="flex gap-1 mt-2 text-xs">
                {VIEWS.map(([k, l]) => (
                  <button key={k} onClick={() => setView(k)}
                          className={`px-2.5 py-1 rounded-lg ${view === k ? "bg-light-pink text-main-color font-medium" : "text-gray-500"}`}>{l}</button>
                ))}
              </div>
            )}
          </Card>
        )}
        <Card className={`p-4 space-y-3 self-start ${m.analysis_id ? "md:col-span-3" : "md:col-span-8"}`}>
          <div>
            <h1 className="text-xl font-bold">{MEAL_TYPES[m.meal_type]}</h1>
            <p className="text-xs text-gray-500">{dayLabel(m.eaten_at)}, {timeOf(m.eaten_at)}</p>
          </div>
          <div className="rounded-xl bg-light-pink/60 p-3 space-y-2">
            <div><span className="text-2xl font-bold">{fmt(m.totals.kcal)}</span> <span className="text-sm text-gray-500">ккал · {fmt(m.totals.mass_g)} г</span></div>
            <Macros v={m.totals} only={["protein_g", "fat_g", "carbs_g"]} />
          </div>
          <ul className="divide-y divide-gray-100">
            {m.items.map((it) => <ItemRow key={it.id} mealId={m.id} it={it} onUpdated={setM} />)}
          </ul>
        </Card>
      </div>
    </div>

    {full && (
      <Lightbox src={img} onClose={() => setFull(false)} tabs={overlay ? VIEWS : null} tab={view} onTab={setView}>
        {view === "3d" ? cloud(Math.round(window.innerHeight * 0.72)) : null}
      </Lightbox>
    )}
    </DarkPage>
  );
}

function ItemRow({ mealId, it, onUpdated }) {
  const [edit, setEdit] = useState(false);
  const [cls, setCls] = useState(it.food_class_id ? { id: it.food_class_id, name_uk: it.name } : null);
  const [mass, setMass] = useState(Math.round(it.mass_g));
  const [busy, setBusy] = useState(false);

  const save = async () => {
    setBusy(true);
    try {
      const body = { mass_g: Number(mass) };
      if (cls && cls.id !== it.food_class_id) body.food_class_id = cls.id;
      onUpdated(await mealsApi.updateItem(mealId, it.id, body));
      setEdit(false);
    } finally {
      setBusy(false);
    }
  };

  return (
    <li className="py-2">
      {!edit ? (
        <div className="flex items-start justify-between gap-2">
          <div className="space-y-1 min-w-0">
            <p className="text-sm font-medium text-gray-900 first-letter:uppercase">
              {it.name} <span className="text-gray-500 font-normal">· {fmt(it.mass_g)} г</span>
              {it.is_corrected && <span className="ml-1.5 text-[10px] text-amber-700 bg-amber-50 px-1 py-0.5 rounded">виправлено</span>}
            </p>
            <Macros v={it} />
          </div>
          <button onClick={() => setEdit(true)} className="p-1 text-gray-400 hover:text-main-color shrink-0" title="Виправити">
            <Pencil className="w-3.5 h-3.5" />
          </button>
        </div>
      ) : (
        <div className="space-y-2">
          <FoodClassPicker value={cls} onChange={setCls} />
          <div className="flex items-center gap-2">
            <input type="number" min="1" value={mass} onChange={(e) => setMass(e.target.value)}
                   className="flex-1 rounded-lg border border-gray-300 px-2.5 py-1.5 text-sm text-right" />
            <span className="text-sm text-gray-500">г</span>
            <Button loading={busy} onClick={save} className="px-3 py-1.5"><Check className="w-4 h-4" /></Button>
          </div>
        </div>
      )}
    </li>
  );
}

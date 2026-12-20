import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Chart from "react-apexcharts";
import { ChevronLeft, ChevronRight, Plus, UtensilsCrossed } from "lucide-react";
import { meals as mealsApi } from "../api";
import { useAuth } from "../lib/auth";
import { MEAL_TYPES, addDays, dayLabel, fmt, isoDate, timeOf } from "../lib/format";
import useAuthImage from "../hooks/useAuthImage";
import { Button, Card, Empty, Macros, Progress, Spinner } from "../components/ui";
import DarkPage from "../components/DarkPage";

const RANGES = [["day", "День"], ["week", "7 днів"], ["month", "30 днів"]];

export default function MealsPage() {
  const { user } = useAuth();
  const goal = user?.profile?.daily_kcal_goal;
  const [range, setRange] = useState("day");
  const [day, setDay] = useState(new Date());
  const [list, setList] = useState(null);
  const [stats, setStats] = useState([]);

  const [from, to] = useMemo(() => {
    if (range === "day") return [isoDate(day), isoDate(day)];
    const n = range === "week" ? 6 : 29;
    return [isoDate(addDays(new Date(), -n)), isoDate(new Date())];
  }, [range, day]);

  useEffect(() => {
    setList(null);
    mealsApi.list(from, to).then(setList).catch(() => setList([]));
    const sFrom = range === "day" ? isoDate(addDays(day, -6)) : from;
    mealsApi.daily(sFrom, to).then(setStats).catch(() => setStats([]));
  }, [from, to, range, day]);

  const total = useMemo(() => (list || []).reduce((t, m) => {
    for (const k of ["kcal", "protein_g", "fat_g", "carbs_g"]) t[k] = (t[k] || 0) + (m.totals[k] || 0);
    return t;
  }, {}), [list]);
  const days = range === "day" ? 1 : stats.length || 1;
  const avgKcal = range === "day" ? total.kcal || 0 : (total.kcal || 0) / days;
  const isToday = isoDate(day) === isoDate(new Date());

  const groups = useMemo(() => {
    const g = {};
    (list || []).forEach((m) => (g[m.eaten_at.slice(0, 10)] ||= []).push(m));
    return Object.entries(g);
  }, [list]);

  return (
    <DarkPage>
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-white !text-2xl">Щоденник</h1>
        <div className="flex items-center gap-2">
          <div className="flex gap-1 p-1 bg-white/10 ring-1 ring-white/15 rounded-xl text-sm">
            {RANGES.map(([k, l]) => (
              <button key={k} onClick={() => setRange(k)}
                      className={`px-3 py-1.5 rounded-lg ${range === k ? "bg-white text-gray-900 shadow-sm font-medium" : "text-white/70 hover:text-white"}`}>{l}</button>
            ))}
          </div>
          <Link to="/add" className="hidden md:block"><Button><Plus className="w-4 h-4" />Додати</Button></Link>
        </div>
      </div>

      <div className="grid lg:grid-cols-3 gap-4 text-gray-800">
        <Card className="p-4 space-y-3">
          {range === "day" ? (
            <div className="flex items-center justify-between">
              <button onClick={() => setDay(addDays(day, -1))} className="p-1.5 rounded-lg hover:bg-gray-100"><ChevronLeft className="w-5 h-5" /></button>
              <span className="font-medium">{isToday ? "Сьогодні" : dayLabel(day)}</span>
              <button disabled={isToday} onClick={() => setDay(addDays(day, 1))}
                      className="p-1.5 rounded-lg hover:bg-gray-100 disabled:opacity-30"><ChevronRight className="w-5 h-5" /></button>
            </div>
          ) : <p className="font-medium">В середньому за день</p>}
          <div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-bold text-gray-900">{fmt(avgKcal)}</span>
              <span className="text-gray-500">{goal ? `/ ${fmt(goal)} ккал` : "ккал"}</span>
            </div>
            {goal ? <Progress value={avgKcal} max={goal} className="mt-3" />
                  : <p className="text-xs text-gray-500 mt-2">Задайте денну ціль у <Link to="/profile" className="link">профілі</Link></p>}
            {goal > 0 && (
              <p className={`text-sm mt-2 ${avgKcal > goal ? "text-amber-700" : "text-gray-600"}`}>
                {avgKcal > goal ? `Перевищено на ${fmt(avgKcal - goal)} ккал` : `Залишилось ${fmt(goal - avgKcal)} ккал`}
              </p>
            )}
          </div>
          <Macros v={range === "day" ? total : Object.fromEntries(Object.entries(total).map(([k, v]) => [k, v / days]))} size="lg"
                  only={["protein_g", "fat_g", "carbs_g"]} />
          <p className="text-xs text-gray-500 pt-3 border-t border-gray-100">
            {range === "day" ? `Прийомів їжі: ${list?.length ?? 0}` : `Днів у періоді: ${days}, прийомів: ${list?.length ?? 0}`}
          </p>
        </Card>

        <Card className="p-4 lg:col-span-2">
          <p className="font-medium mb-2">Калорії по днях</p>
          <KcalChart stats={stats} goal={goal} />
        </Card>
      </div>

      {list === null ? <Spinner /> : !list.length ? (
        <Card><Empty icon={UtensilsCrossed} title="Записів поки немає">
          <Link to="/add" className="link">Додайте перший прийом їжі</Link>
        </Empty></Card>
      ) : groups.map(([d, ms]) => (
        <section key={d} className="space-y-2">
          {range !== "day" && <h2 className="text-sm uppercase tracking-wide text-white/60">{dayLabel(d)}</h2>}
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 items-start text-gray-800">
            {ms.map((m) => <MealCard key={m.id} m={m} />)}
          </div>
        </section>
      ))}

      <Link to="/add" className="md:hidden fixed right-4 bottom-20 z-10 w-14 h-14 rounded-full bg-main-color text-white grid place-items-center shadow-lg">
        <Plus className="w-6 h-6" />
      </Link>
    </div>
    </DarkPage>
  );
}

function MealCard({ m }) {
  const img = useAuthImage(m.image_url);
  const header = (
    <div className="flex items-center justify-between text-sm">
      <span className="font-semibold text-gray-900">{MEAL_TYPES[m.meal_type]}</span>
      <span className="text-gray-500">{timeOf(m.eaten_at)}</span>
    </div>
  );
  if (!m.image_url) {
    return (
      <Link to={`/meals/${m.id}`} className="card p-3 flex gap-3 hover:shadow-md transition">
        <div className="w-12 h-12 shrink-0 rounded-xl bg-light-pink text-main-color grid place-items-center">
          <UtensilsCrossed className="w-5 h-5" />
        </div>
        <div className="min-w-0 flex-1 space-y-1.5">
          {header}
          <p className="text-sm text-gray-600 truncate first-letter:uppercase">{m.items.map((i) => i.name).join(", ")}</p>
          <Macros v={m.totals} />
        </div>
      </Link>
    );
  }
  return (
    <Link to={`/meals/${m.id}`} className="card overflow-hidden hover:shadow-md transition group">
      <div className="aspect-[2/1] bg-gray-100 grid place-items-center overflow-hidden">
        {img ? <img src={img} alt="" className="w-full h-full object-cover group-hover:scale-[1.02] transition animate-fade-up" />
             : <div className="w-full h-full bg-gray-100 shimmer" />}
      </div>
      <div className="p-3 space-y-1.5">
        {header}
        <p className="text-sm text-gray-600 line-clamp-2 first-letter:uppercase">{m.items.map((i) => i.name).join(", ")}</p>
        <Macros v={m.totals} />
      </div>
    </Link>
  );
}

function KcalChart({ stats, goal }) {
  if (!stats.length) return <div className="h-56 grid place-items-center text-sm text-gray-400">Немає даних</div>;
  const options = {
    chart: { toolbar: { show: false }, fontFamily: "inherit", animations: { enabled: false } },
    colors: ["#8E3E63"],
    fill: { type: "gradient", gradient: { type: "vertical", gradientToColors: ["#F43F5E"], stops: [0, 100], opacityFrom: 1, opacityTo: .85 } },
    plotOptions: { bar: { borderRadius: 6, columnWidth: stats.length > 10 ? "70%" : "45%" } },
    dataLabels: { enabled: false },
    grid: { borderColor: "#f1f1f1", strokeDashArray: 4 },
    xaxis: { categories: stats.map((s) => dayLabel(s.date)), labels: { rotate: -45, style: { fontSize: "11px" } } },
    yaxis: { labels: { formatter: (v) => Math.round(v) } },
    tooltip: { y: { formatter: (v) => `${Math.round(v)} ккал` } },
    annotations: goal ? { yaxis: [{ y: goal, borderColor: "#FFB000", strokeDashArray: 5,
      label: { text: `ціль ${goal}`, style: { background: "#FFB000", color: "#fff" } } }] } : {},
  };
  return <Chart type="bar" height={190} options={options} series={[{ name: "ккал", data: stats.map((s) => Math.round(s.kcal)) }]} />;
}

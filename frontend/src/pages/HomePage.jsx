import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Box, Camera, Layers, Ruler, ScanSearch, Scale, Sparkles, Tag } from "lucide-react";
import { useAuth } from "../lib/auth";
import { Button } from "../components/ui";
import PipelineDemo from "../components/PipelineDemo";
import PhotoTips from "../components/PhotoTips";
import { useCountUp, useReveal } from "../hooks/useAnim";

const CloudViewer = lazy(() => import("../components/CloudViewer"));

const STEP_COLORS = ["from-main-color to-rose-500", "from-amber-400 to-orange-500", "from-teal-400 to-cyan-600", "from-fuchsia-500 to-main-color"];

const STEPS = [
  { icon: ScanSearch, title: "Знаходимо страви", text: "Grounding DINO і SAM 2 виділяють кожну страву й тарілку окремою маскою." },
  { icon: Tag, title: "Визначаємо вид", text: "SigLIP 2 і наш навчений класифікатор розпізнають 172 види страв, зокрема борщ, вареники й гречку." },
  { icon: Layers, title: "Будуємо 3D-рельєф", text: "Depth Pro оцінює глибину кожного пікселя. З неї будується хмара точок і висота їжі над тарілкою." },
  { icon: Scale, title: "Рахуємо калорії", text: "Об'єм × густина = маса. Далі ккал, білки, жири й вуглеводи за таблицею харчової цінності." },
];

function Reveal({ children, delay = 0, className = "" }) {
  const ref = useReveal();
  return <div ref={ref} className={`reveal ${className}`} style={{ transitionDelay: `${delay}ms` }}>{children}</div>;
}

function Stat({ value, suffix, label, decimals = 0, prefix = "" }) {
  const ref = useRef(null);
  const [on, setOn] = useState(false);
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => e.isIntersecting && (setOn(true), io.disconnect()), { threshold: 0.4 });
    ref.current && io.observe(ref.current);
    return () => io.disconnect();
  }, []);
  const v = useCountUp(value, on, 1400);
  return (
    <div ref={ref} className="text-center">
      <div className="text-4xl md:text-5xl font-extrabold text-gradient tabular-nums">{prefix}{v.toFixed(decimals)}{suffix}</div>
      <div className="mt-2 text-sm text-white/65">{label}</div>
    </div>
  );
}

function Lazy3D() {
  const ref = useRef(null);
  const [show, setShow] = useState(false);
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => e.isIntersecting && (setShow(true), io.disconnect()), { rootMargin: "200px" });
    ref.current && io.observe(ref.current);
    return () => io.disconnect();
  }, []);
  return (
    <div ref={ref} className="card p-2 shadow-lg">
      {show ? (
        <Suspense fallback={<div className="h-[380px] grid place-items-center"><span className="spinner" /></div>}>
          <CloudViewer url="/demo/cloud.bin" items={["брауні", "піца"]} height={380} />
        </Suspense>
      ) : <div className="h-[380px]" />}
    </div>
  );
}

export default function HomePage() {
  const { user } = useAuth();
  const cta = user ? "/add" : "/register";
  return (
    <div className="overflow-x-hidden">
      {/* HERO */}
      <section className="relative hero-dark text-white">
        <div className="absolute inset-0 dots-light" />
        <div className="relative max-w-6xl mx-auto px-4 pt-12 pb-20 md:pt-20 md:pb-28 grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <span className="animate-fade-up inline-flex items-center gap-1.5 rounded-full bg-white/10 ring-1 ring-white/20 backdrop-blur px-3 py-1 text-xs font-semibold text-amber-200">
              <Sparkles className="w-3.5 h-3.5" /> Нейромережі + 3D з одного фото
            </span>
            <h1 className="animate-fade-up mt-5 text-4xl md:text-6xl font-extrabold leading-[1.05] tracking-tight text-white" style={{ animationDelay: "80ms" }}>
              Скільки калорій <br />
              <span className="text-gradient">на тарілці?</span>
            </h1>
            <p className="animate-fade-up mt-5 text-lg text-white/75 max-w-lg" style={{ animationDelay: "160ms" }}>
              Сфотографуйте страву. EatSmart знайде кожен продукт, відновить його об'єм у 3D і порахує калорії, білки, жири та вуглеводи. Без ваг і ручного вводу.
            </p>
            <div className="animate-fade-up mt-8 flex flex-wrap gap-3" style={{ animationDelay: "240ms" }}>
              <Link to={cta}><Button className="px-6 py-3 text-base">Спробувати <ArrowRight className="w-4 h-4" /></Button></Link>
              <a href="#how"><Button variant="glass" className="px-6 py-3 text-base">Як це працює</Button></a>
            </div>
            <div className="animate-fade-up mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sm text-white/60" style={{ animationDelay: "320ms" }}>
              <span className="flex items-center gap-1.5"><Camera className="w-4 h-4 text-amber-300" /> одне фото</span>
              <span className="flex items-center gap-1.5"><Box className="w-4 h-4 text-amber-300" /> об'єм у 3D</span>
              <span className="flex items-center gap-1.5"><Ruler className="w-4 h-4 text-amber-300" /> масштаб за тарілкою</span>
            </div>
          </div>
          <div className="animate-fade-up" style={{ animationDelay: "200ms" }}><PipelineDemo dark /></div>
        </div>
        <svg className="absolute -bottom-px left-0 w-full h-4 text-[#FBF8F5]" viewBox="0 0 1440 16" preserveAspectRatio="none">
          <path fill="currentColor" d="M0 16 C 480 4 960 4 1440 16 Z" />
        </svg>
      </section>

      {/* HOW IT WORKS */}
      <section id="how" className="max-w-6xl mx-auto px-4 py-16 md:py-24 scroll-mt-20">
        <Reveal className="text-center max-w-2xl mx-auto">
          <p className="text-sm font-semibold text-main-color">Як це працює</p>
          <h2 className="mt-2 text-3xl md:text-4xl font-bold">Від фото до калорій за ~15 секунд</h2>
          <p className="mt-3 text-gray-600">Чотири нейромережі та трохи геометрії. Кожен крок перевірено на відкритих датасетах зі зваженою їжею.</p>
        </Reveal>
        <div className="mt-12 grid sm:grid-cols-2 lg:grid-cols-4 gap-5 relative">
          <div className="hidden lg:block absolute top-9 left-[12%] right-[12%] h-px bg-gradient-to-r from-main-color/0 via-main-color/30 to-main-color/0" />
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <Reveal key={title} delay={i * 120}>
              <div className="card p-6 h-full hover:-translate-y-1 hover:shadow-lg transition duration-300 relative bg-white">
                <div className={`w-12 h-12 rounded-2xl bg-gradient-to-br ${STEP_COLORS[i]} text-white grid place-items-center shadow-md`}>
                  <Icon className="w-6 h-6" />
                </div>
                <p className="mt-4 text-xs font-semibold text-main-color">Крок {i + 1}</p>
                <h3 className="mt-1 text-lg font-semibold text-gray-900">{title}</h3>
                <p className="mt-1.5 text-sm text-gray-600">{text}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* 3D */}
      <section className="relative bg-white/70 border-y border-black/5">
        <div className="absolute inset-0 dots opacity-60" />
        <div className="relative max-w-6xl mx-auto px-4 py-16 md:py-24 grid lg:grid-cols-2 gap-12 items-center">
          <Reveal>
            <p className="text-sm font-semibold text-main-color">Не лише площа на фото</p>
            <h2 className="mt-2 text-3xl md:text-4xl font-bold">Об'єм рахується в 3D</h2>
            <p className="mt-4 text-gray-600">
              Звичайні застосунки оцінюють порцію за площею на фото. Тому висока гірка рису і тонкий шар виглядають однаково.
              Ми відновлюємо рельєф страви: знаходимо площину тарілки, будуємо карту висот і інтегруємо об'єм. Для мисок модель
              враховує вигнуте дно.
            </p>
            <ul className="mt-6 space-y-2 text-sm text-gray-700">
              <li className="flex gap-2"><span className="text-main-color">●</span> покрутіть модель мишею, це реальні дані з фото</li>
              <li className="flex gap-2"><span className="text-main-color">●</span> режим «Висота» показує рельєф: синій — низько, червоний — високо</li>
              <li className="flex gap-2"><span className="text-main-color">●</span> 3D-вигляд є для кожного вашого аналізу</li>
            </ul>
          </Reveal>
          <Reveal delay={150}><Lazy3D /></Reveal>
        </div>
      </section>

      {/* NUMBERS */}
      <section className="hero-dark text-white">
        <div className="max-w-6xl mx-auto px-4 py-16 md:py-20">
        <Reveal className="grid grid-cols-2 md:grid-cols-4 gap-8">
          <Stat value={172} label="види страв, зокрема українські" />
          <Stat value={15} prefix="~" suffix=" с" label="на аналіз одного фото" />
          <Stat value={20} prefix="≈" suffix="%" label="похибка об'єму з відомою тарілкою*" />
          <Stat value={4} label="нейромережі в конвеєрі" />
        </Reveal>
        <p className="mt-6 text-center text-xs text-white/40">* медіанна похибка на відкритому датасеті ECUSTFD (74 фото, об'єм виміряно витісненням води)</p>
        </div>
      </section>

      {/* TIPS */}
      <section className="max-w-6xl mx-auto px-4 py-16 md:py-20">
        <Reveal><PhotoTips /></Reveal>
      </section>

      {/* CTA */}
      <section className="max-w-6xl mx-auto px-4 pb-20">
        <Reveal>
          <div className="relative overflow-hidden rounded-3xl hero-dark px-8 py-12 md:px-14 text-white shadow-xl">
            <div className="absolute -right-10 -top-10 w-64 h-64 bg-white/10 animate-blob" />
            <div className="absolute right-24 -bottom-16 w-48 h-48 bg-orange/20 animate-blob" style={{ animationDelay: "-4s" }} />
            <div className="relative max-w-xl">
              <h2 className="text-3xl font-bold text-white">Спробуйте на своїй тарілці</h2>
              <p className="mt-3 text-white/80">Зареєструйтесь, сфотографуйте обід і подивіться, що порахує EatSmart.</p>
              <Link to={cta}><Button variant="secondary" className="mt-6 px-6 py-3 text-base">Почати безкоштовно <ArrowRight className="w-4 h-4" /></Button></Link>
            </div>
          </div>
        </Reveal>
      </section>
    </div>
  );
}

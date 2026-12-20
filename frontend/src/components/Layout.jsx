import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { BookOpen, Camera, LogOut, User } from "lucide-react";
import { useAuth } from "../lib/auth";
import { Button } from "./ui";

const NAV = [
  { to: "/meals", label: "Щоденник", icon: BookOpen },
  { to: "/add", label: "Додати", icon: Camera },
  { to: "/profile", label: "Профіль", icon: User },
];

const Logo = () => (
  <Link to="/" className="text-2xl font-extrabold tracking-tight">
    <span className="text-gradient">Eat</span><span className="text-white">Smart</span>
  </Link>
);

const CREDITS = [
  ["Nutrition5k", "https://github.com/google-research-datasets/Nutrition5k"],
  ["Food-101", "https://data.vision.ee.ethz.ch/cvl/datasets_extra/food-101/"],
  ["FoodSeg103", "https://xiongweiwu.github.io/foodseg103.html"],
  ["ECUSTFD", "https://github.com/Liang-yc/ECUSTFD-resized-"],
  ["Food Portion Benchmark", "https://huggingface.co/datasets/issai/Food_Portion_Benchmark"],
];
const MODELS = ["Depth Pro (Apple)", "SAM 2 (Meta)", "Grounding DINO", "SigLIP 2 (Google)"];

function Footer({ user }) {
  return (
    <footer className="hero-dark text-white/70 text-sm">
      <div className="max-w-6xl mx-auto px-4 py-10 grid gap-8 md:grid-cols-4">
        <div className="md:col-span-2 space-y-3">
          <Logo />
          <p className="max-w-sm text-white/60">
            Оцінка калорійності страв за одним фото: сегментація, метрична глибина й 3D-об'єм. Навчальний проєкт.
          </p>
        </div>
        <div>
          <p className="font-semibold text-white mb-3">Навігація</p>
          <ul className="space-y-1.5">
            <li><Link to="/" className="hover:text-white">Головна</Link></li>
            {(user ? NAV : [{ to: "/login", label: "Увійти" }, { to: "/register", label: "Реєстрація" }]).map((n) => (
              <li key={n.to}><Link to={n.to} className="hover:text-white">{n.label}</Link></li>
            ))}
          </ul>
        </div>
        <div>
          <p className="font-semibold text-white mb-3">Дані та моделі</p>
          <ul className="space-y-1.5">
            {CREDITS.map(([name, url]) => (
              <li key={name}><a href={url} target="_blank" rel="noreferrer" className="hover:text-white">{name}</a></li>
            ))}
            <li className="text-white/45 text-xs pt-1">{MODELS.join(" · ")}</li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10">
        <div className="max-w-6xl mx-auto px-4 py-4 text-xs text-white/40 flex flex-wrap justify-between gap-2">
          <span>© {new Date().getFullYear()} EatSmart</span>
          <span>Оцінки орієнтовні й не замінюють консультацію дієтолога</span>
        </div>
      </div>
    </footer>
  );
}

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [menu, setMenu] = useState(false);

  const doLogout = () => {
    logout();
    setMenu(false);
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-20 bg-plum-950/85 backdrop-blur-md border-b border-white/10">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <Logo />
          {user ? (
            <div className="flex items-center gap-1">
              <nav className="hidden md:flex items-center gap-1 mr-2">
                {NAV.map(({ to, label, icon: Icon }) => (
                  <NavLink key={to} to={to}
                    className={({ isActive }) => `relative flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-medium transition ${
                      isActive ? "bg-white/10 text-white" : "text-white/65 hover:text-white hover:bg-white/5"}`}>
                    {({ isActive }) => (
                      <>
                        <Icon className={`w-4 h-4 ${isActive ? "text-amber-300" : ""}`} />{label}
                        {isActive && <span className="absolute left-3 right-3 -bottom-[13px] h-0.5 rounded-full bg-gradient-to-r from-amber-300 to-rose-400" />}
                      </>
                    )}
                  </NavLink>
                ))}
              </nav>
              <div className="relative">
                <button onClick={() => setMenu((m) => !m)}
                        className="w-9 h-9 rounded-full bg-gradient-to-br from-amber-300 to-rose-500 text-plum-950 text-sm font-bold ring-2 ring-white/20">
                  {user.first_name?.[0]?.toUpperCase() || "U"}
                </button>
                {menu && (
                  <div className="absolute right-0 mt-2 w-52 card p-1.5 text-sm text-gray-800">
                    <div className="px-3 py-2 text-gray-500 truncate">{user.email}</div>
                    <button onClick={doLogout}
                            className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-red-600 hover:bg-red-50">
                      <LogOut className="w-4 h-4" /> Вийти
                    </button>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="flex gap-2">
              <Link to="/login"><Button variant="glass">Увійти</Button></Link>
              <Link to="/register"><Button>Реєстрація</Button></Link>
            </div>
          )}
        </div>
      </header>

      <main key={location.pathname} className="flex-1 pb-20 md:pb-0 animate-fade-up">
        <Outlet />
      </main>

      <Footer user={user} />

      {user && (
        <nav className="md:hidden fixed bottom-0 inset-x-0 z-20 bg-plum-950/95 backdrop-blur border-t border-white/10 grid grid-cols-3">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to}
              className={({ isActive }) => `flex flex-col items-center gap-0.5 py-2.5 text-xs ${
                isActive ? "text-amber-300" : "text-white/60"}`}>
              <Icon className="w-5 h-5" />{label}
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  );
}

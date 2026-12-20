import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { auth } from "../api";
import { errorMessage } from "../api/client";
import { useAuth } from "../lib/auth";
import { Alert, Button, Input, Select } from "../components/ui";

const AuthShell = ({ title, subtitle, children }) => (
  <div className="relative min-h-[calc(100vh-4rem)] grid place-items-center px-4 py-10 hero-dark">
    <div className="absolute inset-0 dots-light pointer-events-none" />
    <div className="relative card w-full max-w-md p-8 shadow-2xl">
      <h1 className="text-2xl">{title}</h1>
      {subtitle && <p className="text-sm text-gray-500 mt-1">{subtitle}</p>}
      <div className="mt-6">{children}</div>
    </div>
  </div>
);

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [f, setF] = useState({ email: "", password: "" });
  const [err, setErr] = useState("");
  const [needsVerify, setNeedsVerify] = useState(false);
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setInfo(""); setBusy(true);
    try {
      await login(f.email, f.password);
      navigate(location.state?.from || "/meals", { replace: true });
    } catch (e2) {
      setNeedsVerify(e2.response?.status === 403);
      setErr(errorMessage(e2, "Не вдалося увійти"));
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    await auth.resend(f).catch(() => {});
    setInfo("Лист надіслано повторно. Перевірте пошту.");
  };

  return (
    <AuthShell title="Вхід" subtitle="Раді бачити вас знову">
      <form onSubmit={submit} className="space-y-4">
        <Alert>{err}</Alert>
        <Alert kind="success">{info}</Alert>
        <Input label="Електронна пошта" type="email" required value={f.email}
               onChange={(e) => setF({ ...f, email: e.target.value })} />
        <Input label="Пароль" type="password" required value={f.password}
               onChange={(e) => setF({ ...f, password: e.target.value })} />
        <Button type="submit" loading={busy} className="w-full">Увійти</Button>
        {needsVerify && (
          <button type="button" onClick={resend} className="link text-sm w-full">Надіслати лист повторно</button>
        )}
        <p className="text-sm text-gray-600 text-center">
          Немає облікового запису? <Link to="/register" className="link">Зареєструватися</Link>
        </p>
      </form>
    </AuthShell>
  );
}

export function RegisterPage() {
  const [f, setF] = useState({ email: "", password: "", first_name: "", last_name: "", gender: "",
                               height_cm: "", weight_kg: "", target_weight_kg: "" });
  const [err, setErr] = useState("");
  const [done, setDone] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setBusy(true);
    const body = { ...f };
    for (const k of ["height_cm", "weight_kg", "target_weight_kg"]) body[k] = body[k] ? Number(body[k]) : null;
    if (!body.gender) body.gender = null;
    try {
      const r = await auth.register(body);
      setDone(r.message);
    } catch (e2) {
      setErr(errorMessage(e2, "Не вдалося зареєструватися"));
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <AuthShell title="Майже готово">
        <Alert kind="success">{done}</Alert>
        <p className="text-sm text-gray-600 mt-4">Перейдіть за посиланням із листа, потім <Link to="/login" className="link">увійдіть</Link>.</p>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Реєстрація" subtitle="Параметри тіла потрібні для ІМТ і цілі калорій. Їх можна заповнити пізніше.">
      <form onSubmit={submit} className="space-y-4">
        <Alert>{err}</Alert>
        <div className="grid grid-cols-2 gap-3">
          <Input label="Ім'я" required value={f.first_name} onChange={set("first_name")} />
          <Input label="Прізвище" value={f.last_name} onChange={set("last_name")} />
        </div>
        <Input label="Електронна пошта" type="email" required value={f.email} onChange={set("email")} />
        <Input label="Пароль" type="password" required minLength={8} hint="Щонайменше 8 символів"
               value={f.password} onChange={set("password")} />
        <div className="grid grid-cols-2 gap-3">
          <Select label="Стать" value={f.gender} onChange={set("gender")}>
            <option value="">—</option><option value="female">Жіноча</option><option value="male">Чоловіча</option>
          </Select>
          <Input label="Зріст, см" type="number" min="80" max="250" value={f.height_cm} onChange={set("height_cm")} />
          <Input label="Вага, кг" type="number" step="0.1" min="25" max="300" value={f.weight_kg} onChange={set("weight_kg")} />
          <Input label="Бажана вага, кг" type="number" step="0.1" min="25" max="300" value={f.target_weight_kg}
                 onChange={set("target_weight_kg")} />
        </div>
        <Button type="submit" loading={busy} className="w-full">Створити обліковий запис</Button>
        <p className="text-sm text-gray-600 text-center">
          Вже є обліковий запис? <Link to="/login" className="link">Увійти</Link>
        </p>
      </form>
    </AuthShell>
  );
}

export function VerifyPage() {
  const { token } = useParams();
  const [state, setState] = useState({ loading: true });
  const sent = useRef(false);
  useEffect(() => {
    if (sent.current) return;          // React StrictMode runs effects twice in dev: verify only once
    sent.current = true;
    auth.verify(token)
      .then((r) => setState({ ok: r.message }))
      .catch((e) => setState({ err: errorMessage(e, "Не вдалося підтвердити пошту") }));
  }, [token]);
  return (
    <AuthShell title="Підтвердження пошти">
      {state.loading && <div className="flex justify-center py-6"><span className="spinner" /></div>}
      <Alert kind="success">{state.ok}</Alert>
      <Alert>{state.err}</Alert>
      {!state.loading && <Link to="/login"><Button className="w-full mt-4">До входу</Button></Link>}
    </AuthShell>
  );
}

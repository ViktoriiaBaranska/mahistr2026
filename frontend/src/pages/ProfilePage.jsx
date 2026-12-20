import { useEffect, useRef, useState } from "react";
import { Camera } from "lucide-react";
import { profile as profileApi } from "../api";
import { errorMessage } from "../api/client";
import { useAuth } from "../lib/auth";
import { bmi, bmiStatus, fmt } from "../lib/format";
import useAuthImage from "../hooks/useAuthImage";
import { Alert, Button, Card, Input, Select } from "../components/ui";
import DarkPage from "../components/DarkPage";

const NUM = ["height_cm", "weight_kg", "target_weight_kg", "daily_kcal_goal", "default_plate_cm"];

export default function ProfilePage() {
  const { user, setUser } = useAuth();
  const p = user.profile || {};
  const [f, setF] = useState({});
  const [msg, setMsg] = useState({});
  const [busy, setBusy] = useState(false);
  const [avatarVer, setAvatarVer] = useState(0);
  const fileRef = useRef(null);
  const avatar = useAuthImage(p.has_avatar ? `/api/v1/profile/avatar?v=${avatarVer}` : null);

  useEffect(() => {
    setF({ first_name: user.first_name, last_name: user.last_name, gender: p.gender || "", birth_date: p.birth_date || "",
           ...Object.fromEntries(NUM.map((k) => [k, p[k] ?? ""])) });
  }, [user]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const save = async (e) => {
    e.preventDefault();
    setBusy(true); setMsg({});
    const body = { ...f, gender: f.gender || null, birth_date: f.birth_date || null };
    NUM.forEach((k) => (body[k] = f[k] === "" ? null : Number(f[k])));
    try {
      setUser(await profileApi.update(body));
      setMsg({ ok: "Збережено" });
    } catch (e2) {
      setMsg({ err: errorMessage(e2) });
    } finally {
      setBusy(false);
    }
  };

  const uploadAvatar = async (file) => {
    if (!file) return;
    try {
      await profileApi.uploadAvatar(file);
      setUser({ ...user, profile: { ...p, has_avatar: true } });
      setAvatarVer((v) => v + 1);
    } catch (e2) {
      setMsg({ err: errorMessage(e2) });
    }
  };

  const b = bmi(Number(f.weight_kg), Number(f.height_cm));
  // Mifflin-St Jeor suggestion for the daily goal (sedentary x1.4)
  const age = f.birth_date ? Math.floor((Date.now() - new Date(f.birth_date)) / 3.15576e10) : null;
  const bmr = f.weight_kg && f.height_cm && age && f.gender
    ? 10 * f.weight_kg + 6.25 * f.height_cm - 5 * age + (f.gender === "male" ? 5 : -161) : null;

  return (
    <DarkPage>
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <h1 className="text-white">Профіль</h1>
      <div className="grid md:grid-cols-3 gap-6 text-gray-800">
        <Card className="p-6 flex flex-col items-center text-center gap-3 self-start">
          <button onClick={() => fileRef.current.click()} className="relative group">
            <img src={avatar || "/images/default-avatar.jpg"} alt=""
                 className="w-28 h-28 rounded-full object-cover ring-4 ring-light-pink" />
            <span className="absolute inset-0 rounded-full bg-black/40 opacity-0 group-hover:opacity-100 grid place-items-center text-white transition">
              <Camera className="w-6 h-6" />
            </span>
          </button>
          <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => uploadAvatar(e.target.files?.[0])} />
          <div>
            <p className="font-semibold text-gray-900">{user.first_name} {user.last_name}</p>
            <p className="text-sm text-gray-500">{user.email}</p>
          </div>
          {b && (
            <div className="w-full rounded-xl bg-light-pink/60 p-3">
              <p className="text-xs text-gray-500">Індекс маси тіла</p>
              <p className="text-2xl font-bold text-main-color">{fmt(b, 1)}</p>
              <p className="text-sm text-gray-600">{bmiStatus(b)}</p>
            </div>
          )}
        </Card>

        <Card className="md:col-span-2 p-6">
          <form onSubmit={save} className="space-y-5">
            <Alert>{msg.err}</Alert>
            <Alert kind="success">{msg.ok}</Alert>
            <div className="grid sm:grid-cols-2 gap-4">
              <Input label="Ім'я" required value={f.first_name || ""} onChange={set("first_name")} />
              <Input label="Прізвище" value={f.last_name || ""} onChange={set("last_name")} />
              <Select label="Стать" value={f.gender || ""} onChange={set("gender")}>
                <option value="">—</option><option value="female">Жіноча</option><option value="male">Чоловіча</option>
              </Select>
              <Input label="Дата народження" type="date" value={f.birth_date || ""} onChange={set("birth_date")} />
              <Input label="Зріст, см" type="number" value={f.height_cm} onChange={set("height_cm")} />
              <Input label="Вага, кг" type="number" step="0.1" value={f.weight_kg} onChange={set("weight_kg")} />
              <Input label="Бажана вага, кг" type="number" step="0.1" value={f.target_weight_kg} onChange={set("target_weight_kg")} />
              <Input label="Ціль, ккал на день" type="number" value={f.daily_kcal_goal} onChange={set("daily_kcal_goal")}
                     hint={bmr ? `Орієнтовно: ~${Math.round(bmr * 1.4)} ккал (формула Міффліна–Сан Жеора)` : undefined} />
            </div>
            <div className="border-t border-gray-100 pt-5">
              <Input label="Діаметр моєї тарілки, см" type="number" step="0.5" value={f.default_plate_cm}
                     onChange={set("default_plate_cm")} className="sm:w-1/2"
                     hint="Використовується для фото, де діаметр не вказано. Найбільше впливає на точність ваги." />
            </div>
            <Button type="submit" loading={busy}>Зберегти</Button>
          </form>
        </Card>
      </div>
    </div>
    </DarkPage>
  );
}

import { useEffect, useState } from "react";
import { ScrollView, Text, View } from "react-native";
import { LogOut } from "lucide-react-native";
import { errorMessage, profileApi } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { bmi, bmiStatus, fmt } from "../../lib/format";
import { LinearGradient } from "expo-linear-gradient";
import { Alert, Button, C, Card, Field, Muted, Screen, Segmented } from "../../components/ui";

const NUM = ["height_cm", "weight_kg", "target_weight_kg", "daily_kcal_goal", "default_plate_cm"];

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const [f, setF] = useState({});
  const [msg, setMsg] = useState({});
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const p = user?.profile || {};
    setF({ first_name: user?.first_name || "", last_name: user?.last_name || "", gender: p.gender || "",
           ...Object.fromEntries(NUM.map((k) => [k, p[k] != null ? String(p[k]) : ""])) });
  }, [user]);
  const set = (k) => (v) => setF({ ...f, [k]: v });

  const save = async () => {
    setBusy(true); setMsg({});
    const body = { first_name: f.first_name, last_name: f.last_name, gender: f.gender || null };
    NUM.forEach((k) => (body[k] = f[k] === "" ? null : Number(String(f[k]).replace(",", "."))));
    try {
      setUser(await profileApi.update(body));
      setMsg({ ok: "Збережено" });
    } catch (e) {
      setMsg({ err: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };

  const b = bmi(Number(f.weight_kg), Number(f.height_cm));
  return (
    <Screen>
    <ScrollView contentContainerStyle={{ padding: 16, gap: 12, paddingBottom: 40 }} keyboardShouldPersistTaps="handled">
      <Card style={{ alignItems: "center", gap: 6 }}>
        <LinearGradient colors={["#FCD34D", C.rose]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
                        style={{ width: 72, height: 72, borderRadius: 36, alignItems: "center", justifyContent: "center" }}>
          <Text style={{ color: C.night, fontSize: 28, fontWeight: "800" }}>{user?.first_name?.[0]?.toUpperCase()}</Text>
        </LinearGradient>
        <Text style={{ fontWeight: "700", fontSize: 17 }}>{user?.first_name} {user?.last_name}</Text>
        <Muted>{user?.email}</Muted>
        {b ? (
          <View style={{ backgroundColor: C.pink, borderRadius: 12, padding: 10, alignSelf: "stretch", alignItems: "center", marginTop: 6 }}>
            <Muted style={{ fontSize: 11 }}>Індекс маси тіла</Muted>
            <Text style={{ fontSize: 24, fontWeight: "800", color: C.main }}>{fmt(b, 1)}</Text>
            <Text style={{ color: "#4B5563" }}>{bmiStatus(b)}</Text>
          </View>
        ) : null}
      </Card>
      <Card>
        <Alert>{msg.err}</Alert>
        <Alert kind="success">{msg.ok}</Alert>
        <View style={{ flexDirection: "row", gap: 10 }}>
          <Field style={{ flex: 1 }} label="Ім'я" value={f.first_name} onChangeText={set("first_name")} />
          <Field style={{ flex: 1 }} label="Прізвище" value={f.last_name} onChangeText={set("last_name")} />
        </View>
        <Text style={{ fontSize: 13, fontWeight: "600", color: "#374151", marginBottom: 6 }}>Стать</Text>
        <View style={{ marginBottom: 14 }}>
          <Segmented options={[["female", "Жіноча"], ["male", "Чоловіча"], ["", "—"]]} value={f.gender} onChange={set("gender")} />
        </View>
        <View style={{ flexDirection: "row", gap: 10 }}>
          <Field style={{ flex: 1 }} label="Зріст, см" keyboardType="numeric" value={f.height_cm} onChangeText={set("height_cm")} />
          <Field style={{ flex: 1 }} label="Вага, кг" keyboardType="decimal-pad" value={f.weight_kg} onChangeText={set("weight_kg")} />
        </View>
        <View style={{ flexDirection: "row", gap: 10 }}>
          <Field style={{ flex: 1 }} label="Бажана вага" keyboardType="decimal-pad" value={f.target_weight_kg} onChangeText={set("target_weight_kg")} />
          <Field style={{ flex: 1 }} label="Ціль, ккал/день" keyboardType="numeric" value={f.daily_kcal_goal} onChangeText={set("daily_kcal_goal")} />
        </View>
        <Field label="Діаметр моєї тарілки, см" keyboardType="decimal-pad" value={f.default_plate_cm} onChangeText={set("default_plate_cm")}
               hint="Використовується для фото, де діаметр не вказано." />
        <Button title="Зберегти" onPress={save} loading={busy} />
      </Card>
      <Button title="Вийти" variant="glass" icon={<LogOut color="#fff" size={18} />} onPress={logout} />
    </ScrollView>
    </Screen>
  );
}

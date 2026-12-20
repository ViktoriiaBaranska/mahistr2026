import { useState } from "react";
import { ScrollView, Text, View } from "react-native";
import { router } from "expo-router";
import { auth, errorMessage } from "../lib/api";
import { Alert, Button, C, Card, Field, Screen, Segmented } from "../components/ui";

export default function Register() {
  const [f, setF] = useState({ first_name: "", last_name: "", email: "", password: "", gender: "",
                               height_cm: "", weight_kg: "", target_weight_kg: "" });
  const [err, setErr] = useState("");
  const [done, setDone] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (v) => setF({ ...f, [k]: v });

  const submit = async () => {
    setErr(""); setBusy(true);
    const b = { ...f, email: f.email.trim(), gender: f.gender || null };
    for (const k of ["height_cm", "weight_kg", "target_weight_kg"]) b[k] = b[k] ? Number(b[k].replace(",", ".")) : null;
    try {
      setDone((await auth.register(b)).message);
    } catch (e) {
      setErr(errorMessage(e, "Не вдалося зареєструватися"));
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <Screen><View style={{ padding: 20 }}>
        <Card>
          <Alert kind="success">{done}</Alert>
          <Text style={{ color: C.muted, marginBottom: 16 }}>Перейдіть за посиланням із листа, потім увійдіть.</Text>
          <Button title="До входу" onPress={() => router.back()} />
        </Card>
      </View></Screen>
    );
  }

  return (
    <Screen>
    <ScrollView contentContainerStyle={{ padding: 16, paddingBottom: 40 }} keyboardShouldPersistTaps="handled">
      <Card>
        <Alert>{err}</Alert>
        <View style={{ flexDirection: "row", gap: 10 }}>
          <Field style={{ flex: 1 }} label="Ім'я" value={f.first_name} onChangeText={set("first_name")} />
          <Field style={{ flex: 1 }} label="Прізвище" value={f.last_name} onChangeText={set("last_name")} />
        </View>
        <Field label="Електронна пошта" value={f.email} onChangeText={set("email")} keyboardType="email-address" autoCapitalize="none" />
        <Field label="Пароль" hint="Щонайменше 8 символів" value={f.password} onChangeText={set("password")} secureTextEntry />
        <Text style={{ fontSize: 13, fontWeight: "600", color: "#374151", marginBottom: 6 }}>Стать</Text>
        <View style={{ marginBottom: 14 }}>
          <Segmented options={[["female", "Жіноча"], ["male", "Чоловіча"], ["", "—"]]} value={f.gender} onChange={set("gender")} />
        </View>
        <View style={{ flexDirection: "row", gap: 10 }}>
          <Field style={{ flex: 1 }} label="Зріст, см" keyboardType="numeric" value={f.height_cm} onChangeText={set("height_cm")} />
          <Field style={{ flex: 1 }} label="Вага, кг" keyboardType="decimal-pad" value={f.weight_kg} onChangeText={set("weight_kg")} />
        </View>
        <Field label="Бажана вага, кг" keyboardType="decimal-pad" value={f.target_weight_kg} onChangeText={set("target_weight_kg")} />
        <Button title="Створити обліковий запис" onPress={submit} loading={busy}
                disabled={!f.first_name || !f.email || f.password.length < 8} />
      </Card>
    </ScrollView>
    </Screen>
  );
}

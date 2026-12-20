import { useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, Text, View } from "react-native";
import { Link } from "expo-router";
import { auth, errorMessage, API_URL } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Alert, Button, C, Card, Field, Logo, Muted, Screen } from "../components/ui";

export default function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [info, setInfo] = useState("");
  const [needVerify, setNeedVerify] = useState(false);
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    setErr(""); setInfo(""); setBusy(true);
    try {
      await login(email.trim(), password);          // guard in the root layout redirects to the tabs
    } catch (e) {
      setNeedVerify(e.response?.status === 403);
      setErr(errorMessage(e, "Не вдалося увійти"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={{ flexGrow: 1, justifyContent: "center", padding: 20 }} keyboardShouldPersistTaps="handled">
        <View style={{ alignItems: "center" }}><Logo size={38} /></View>
        <Muted style={{ textAlign: "center", marginBottom: 24, marginTop: 6, color: C.onDarkMuted, fontSize: 15 }}>Скільки калорій на тарілці? Одне фото, і все.</Muted>
        <Card>
          <Alert>{err}</Alert>
          <Alert kind="success">{info}</Alert>
          <Field label="Електронна пошта" value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" autoComplete="email" />
          <Field label="Пароль" value={password} onChangeText={setPassword} secureTextEntry />
          <Button title="Увійти" onPress={submit} loading={busy} disabled={!email || !password} />
          {needVerify && (
            <Button title="Надіслати лист повторно" variant="secondary" style={{ marginTop: 10 }}
                    onPress={async () => { await auth.resend({ email, password }).catch(() => {}); setInfo("Лист надіслано повторно"); }} />
          )}
          <View style={{ alignItems: "center", marginTop: 16 }}>
            <Link href="/register"><Text style={{ color: C.main, fontWeight: "600" }}>Створити обліковий запис</Text></Link>
          </View>
        </Card>
        <Muted style={{ textAlign: "center", marginTop: 16, fontSize: 11, color: "rgba(255,255,255,0.4)" }}>Сервер: {API_URL}</Muted>
      </ScrollView>
    </KeyboardAvoidingView>
    </Screen>
  );
}

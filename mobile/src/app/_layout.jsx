import { ActivityIndicator } from "react-native";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { AuthProvider, useAuth } from "../lib/auth";
import { C, Screen } from "../components/ui";

const darkHeader = {
  headerStyle: { backgroundColor: C.night },
  headerTintColor: C.white,
  headerTitleStyle: { color: C.white, fontWeight: "700" },
  headerShadowVisible: false,
};

function RootNav() {
  const { user, ready } = useAuth();
  if (!ready) {
    return <Screen style={{ justifyContent: "center" }}><ActivityIndicator color={C.gold} size="large" /></Screen>;
  }
  return (
    <Stack screenOptions={{ ...darkHeader, contentStyle: { backgroundColor: C.night } }}>
      <Stack.Protected guard={!!user} redirectTo="/login">
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="meal/[id]" options={{ title: "Прийом їжі" }} />
      </Stack.Protected>
      <Stack.Protected guard={!user}>
        <Stack.Screen name="login" options={{ headerShown: false }} />
        <Stack.Screen name="register" options={{ title: "Реєстрація" }} />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <AuthProvider>
      <StatusBar style="light" />
      <RootNav />
    </AuthProvider>
  );
}

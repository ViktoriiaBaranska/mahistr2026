import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { LinearGradient } from "expo-linear-gradient";

export const C = {
  main: "#8E3E63", rose: "#F43F5E", pink: "#F7EAEA", bg: "#1a0712", text: "#1F2937", muted: "#6B7280", border: "#E5E7EB",
  white: "#FFFFFF", red: "#DC2626", amber: "#B45309", gold: "#FCD34D",
  night: "#16060f", onDark: "rgba(255,255,255,0.92)", onDarkMuted: "rgba(255,255,255,0.6)", glass: "rgba(255,255,255,0.1)",
};

/** Dark plum background with soft amber / rose glows (same look as the website). */
export function Screen({ children, style }) {
  return (
    <View style={[{ flex: 1, backgroundColor: C.bg }, style]}>
      <LinearGradient colors={["#3a1029", "#1a0712", "#16060f"]} locations={[0, 0.45, 1]} style={StyleSheet.absoluteFill} />
      <View pointerEvents="none" style={[s.glow, { top: -120, right: -140, backgroundColor: "#F59E0B", opacity: 0.16 }]} />
      <View pointerEvents="none" style={[s.glow, { bottom: -160, left: -160, backgroundColor: "#EC4899", opacity: 0.14 }]} />
      {children}
    </View>
  );
}

export function Button({ title, onPress, variant = "primary", loading, disabled, icon, style }) {
  const v = { primary: [C.main, C.white], secondary: [C.white, C.text], danger: [C.white, C.red], glass: [C.glass, C.white] }[variant];
  const content = loading ? <ActivityIndicator color={v[1]} /> : (
    <View style={s.row}>{icon}<Text style={[s.btnText, { color: v[1] }]}>{title}</Text></View>
  );
  return (
    <Pressable onPress={onPress} disabled={disabled || loading}
      style={({ pressed }) => [{ opacity: disabled ? 0.5 : pressed ? 0.85 : 1, borderRadius: 14 }, style]}>
      {variant === "primary" ? (
        <LinearGradient colors={[C.main, C.rose]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={[s.btn, s.btnShadow]}>{content}</LinearGradient>
      ) : (
        <View style={[s.btn, { backgroundColor: v[0] }, variant === "glass" ? s.btnGlass : s.btnOutline,
          variant === "danger" && { borderColor: "#FECACA" }]}>{content}</View>
      )}
    </Pressable>
  );
}

export function Field({ label, hint, style, ...props }) {
  return (
    <View style={[{ marginBottom: 14 }, style]}>
      {label ? <Text style={s.label}>{label}</Text> : null}
      <TextInput placeholderTextColor="#9CA3AF" style={[s.input, props.editable === false && { opacity: 0.55 }]} {...props} />
      {hint ? <Text style={s.hint}>{hint}</Text> : null}
    </View>
  );
}

export const Card = ({ style, children }) => <View style={[s.card, style]}>{children}</View>;

export function Alert({ kind = "error", children }) {
  if (!children) return null;
  const c = { error: ["#FEF2F2", C.red], success: ["#ECFDF5", "#047857"], info: ["#F0F9FF", "#075985"] }[kind];
  return <View style={[s.alert, { backgroundColor: c[0] }]}><Text style={{ color: c[1], fontSize: 13 }}>{children}</Text></View>;
}

const MAC = {
  kcal: ["ккал", "#F3E8EE", C.main], protein_g: ["Б", "#E0F2FE", "#075985"],
  fat_g: ["Ж", "#FEF3C7", "#92400E"], carbs_g: ["В", "#D1FAE5", "#065F46"],
};
export function Macros({ v, only, big }) {
  const keys = only || ["kcal", "protein_g", "fat_g", "carbs_g"];
  return (
    <View style={[s.row, { flexWrap: "wrap", gap: 6 }]}>
      {keys.map((k) => (
        <View key={k} style={[s.badge, { backgroundColor: MAC[k][1] }, big && { paddingHorizontal: 10, paddingVertical: 5 }]}>
          <Text style={{ color: MAC[k][2], fontSize: big ? 14 : 12, fontWeight: "600" }}>
            {Math.round(v?.[k] ?? 0)}{k === "kcal" ? " " : " г "}<Text style={{ opacity: 0.7 }}>{MAC[k][0]}</Text>
          </Text>
        </View>
      ))}
    </View>
  );
}

export function Progress({ value, max }) {
  const pct = max ? Math.min(100, (value / max) * 100) : 0;
  return (
    <View style={s.track}>
      <LinearGradient colors={value > max ? ["#FBBF24", "#F97316"] : [C.main, C.rose]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }}
                      style={[s.bar, { width: `${pct}%` }]} />
    </View>
  );
}

export function Segmented({ options, value, onChange, dark = false, disabled = false }) {
  return (
    <View style={[s.seg, dark && s.segDark, disabled && { opacity: 0.5 }]}>
      {options.map(([k, l]) => (
        <Pressable key={k} disabled={disabled} onPress={() => onChange(k)} style={[s.segItem, value === k && s.segActive]}>
          <Text style={{ fontSize: 13, fontWeight: value === k ? "600" : "400",
                         color: value === k ? C.text : dark ? C.onDarkMuted : C.muted }}>{l}</Text>
        </Pressable>
      ))}
    </View>
  );
}

export const H1 = ({ children, style }) => <Text style={[s.h1, style]}>{children}</Text>;
export const Title = ({ children, style }) => <Text style={[s.h1, { color: C.white, marginBottom: 4 }, style]}>{children}</Text>;
export const Logo = ({ size = 22 }) => (
  <Text style={{ fontSize: size, fontWeight: "800", letterSpacing: -0.5 }}>
    <Text style={{ color: C.gold }}>Eat</Text><Text style={{ color: C.white }}>Smart</Text>
  </Text>
);
export const Muted = ({ children, style }) => <Text style={[{ color: C.muted, fontSize: 13 }, style]}>{children}</Text>;

export const s = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: 8 },
  btn: { borderRadius: 14, paddingVertical: 13, paddingHorizontal: 16, alignItems: "center", justifyContent: "center" },
  btnOutline: { borderWidth: 1, borderColor: C.border },
  btnGlass: { borderWidth: 1, borderColor: "rgba(255,255,255,0.25)" },
  btnShadow: { shadowColor: C.main, shadowOpacity: 0.35, shadowRadius: 10, shadowOffset: { width: 0, height: 4 }, elevation: 4 },
  glow: { position: "absolute", width: 360, height: 360, borderRadius: 180 },
  btnText: { fontSize: 15, fontWeight: "600" },
  label: { fontSize: 13, fontWeight: "600", color: "#374151", marginBottom: 6 },
  input: { borderWidth: 1, borderColor: "#D1D5DB", borderRadius: 12, paddingHorizontal: 14, paddingVertical: 11,
           fontSize: 15, backgroundColor: C.white, color: C.text },
  hint: { fontSize: 12, color: C.muted, marginTop: 4 },
  card: { backgroundColor: C.white, borderRadius: 18, padding: 16,
          shadowColor: "#000", shadowOpacity: 0.25, shadowRadius: 12, shadowOffset: { width: 0, height: 6 }, elevation: 4 },
  alert: { borderRadius: 12, padding: 12, marginBottom: 12 },
  badge: { borderRadius: 8, paddingHorizontal: 8, paddingVertical: 3 },
  track: { height: 10, borderRadius: 5, backgroundColor: "#F3F4F6", overflow: "hidden" },
  bar: { height: "100%", borderRadius: 5 },
  seg: { flexDirection: "row", backgroundColor: "#F3F4F6", borderRadius: 12, padding: 3 },
  segDark: { backgroundColor: C.glass, borderWidth: 1, borderColor: "rgba(255,255,255,0.15)" },
  segItem: { flex: 1, alignItems: "center", paddingVertical: 7, borderRadius: 10 },
  segActive: { backgroundColor: C.white, elevation: 1, shadowColor: "#000", shadowOpacity: 0.06, shadowRadius: 3 },
  h1: { fontSize: 26, fontWeight: "700", color: "#111827" },
  screen: { flex: 1, backgroundColor: "transparent" },
});

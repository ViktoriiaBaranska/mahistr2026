import { useEffect, useRef, useState } from "react";
import { Animated, Text, View } from "react-native";
import { LinearGradient } from "expo-linear-gradient";
import { Box, Check, Layers, Scale, ScanSearch, Tag, Upload } from "lucide-react-native";
import { C, s } from "./ui";

// Same estimated timeline as the website (docs/07-ml-pipeline.md). The API is synchronous,
// so the last step simply waits for the response.
const STEPS = [
  { label: "Завантажуємо фото", icon: Upload, s: 0.8 },
  { label: "Шукаємо страви й тарілку", icon: ScanSearch, s: 2.5 },
  { label: "Визначаємо вид страв", icon: Tag, s: 1.0 },
  { label: "Будуємо карту глибини", icon: Layers, s: 10 },
  { label: "Відновлюємо 3D і рахуємо об'єм", icon: Box, s: 2.0 },
  { label: "Рахуємо калорії та БЖВ", icon: Scale, s: 0.6 },
];
const TOTAL = STEPS.reduce((a, x) => a + x.s, 0);

function Pulse({ children }) {
  const v = useRef(new Animated.Value(1)).current;
  useEffect(() => {
    const a = Animated.loop(Animated.sequence([
      Animated.timing(v, { toValue: 0.45, duration: 600, useNativeDriver: true }),
      Animated.timing(v, { toValue: 1, duration: 600, useNativeDriver: true }),
    ]));
    a.start();
    return () => a.stop();
  }, [v]);
  return <Animated.View style={{ opacity: v }}>{children}</Animated.View>;
}

export default function AnalysisProgress() {
  const [t, setT] = useState(0);
  useEffect(() => {
    const t0 = Date.now();
    const id = setInterval(() => setT((Date.now() - t0) / 1000), 100);
    return () => clearInterval(id);
  }, []);
  let acc = 0;
  const idx = STEPS.findIndex((x) => (acc += x.s) > t);
  const current = idx === -1 ? STEPS.length - 1 : idx;
  const pct = Math.min(97, (t / TOTAL) * 100);

  return (
    <View style={{ gap: 10 }}>
      <View style={[s.row, { justifyContent: "space-between" }]}>
        <Text style={{ fontWeight: "700", fontSize: 15, color: "#111827" }}>Аналізуємо фото…</Text>
        <Text style={{ fontSize: 12, color: "#9CA3AF", fontVariant: ["tabular-nums"] }}>{t.toFixed(1)} с</Text>
      </View>
      <View style={s.track}>
        <LinearGradient colors={[C.main, C.rose]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={[s.bar, { width: `${pct}%` }]} />
      </View>
      {STEPS.map(({ label, icon: Icon }, i) => {
        const state = i < current ? "done" : i === current ? "active" : "todo";
        const dot = (
          <View style={{ width: 24, height: 24, borderRadius: 12, alignItems: "center", justifyContent: "center",
                         backgroundColor: state === "done" ? "#10B981" : state === "active" ? C.main : "#F3F4F6" }}>
            {state === "done" ? <Check color="#fff" size={14} /> : <Icon color={state === "active" ? "#fff" : "#9CA3AF"} size={14} />}
          </View>
        );
        return (
          <View key={label} style={[s.row, { gap: 10 }]}>
            {state === "active" ? <Pulse>{dot}</Pulse> : dot}
            <Text style={{ fontSize: 14, color: state === "todo" ? "#9CA3AF" : "#1F2937", fontWeight: state === "active" ? "600" : "400" }}>
              {label}
            </Text>
          </View>
        );
      })}
    </View>
  );
}

import { useEffect, useState } from "react";
import { Alert as RNAlert, Image, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { router, useLocalSearchParams } from "expo-router";
import { Check, Pencil, Trash2 } from "lucide-react-native";
import { errorMessage, imageSource, meals } from "../../lib/api";
import { MEAL_TYPES, dayLabel, fmt, timeOf } from "../../lib/format";
import FoodClassPicker from "../../components/FoodClassPicker";
import { Alert, Button, C, Card, Macros, Muted, Screen, Segmented, s } from "../../components/ui";

const cap = (t) => (t ? t[0].toUpperCase() + t.slice(1) : t);

export default function MealScreen() {
  const { id } = useLocalSearchParams();
  const [m, setM] = useState(null);
  const [err, setErr] = useState("");
  const [view, setView] = useState("overlay");

  useEffect(() => { meals.get(id).then(setM).catch((e) => setErr(errorMessage(e, "Запис не знайдено"))); }, [id]);

  const del = () => RNAlert.alert("Видалити?", "Видалити цей прийом їжі?", [
    { text: "Скасувати", style: "cancel" },
    { text: "Видалити", style: "destructive", onPress: async () => { await meals.remove(id); router.back(); } },
  ]);

  if (err) return <Screen><View style={{ padding: 16 }}><Alert>{err}</Alert></View></Screen>;
  if (!m) return <Screen />;
  const img = m.analysis_id ? imageSource(`/api/v1/analysis/${m.analysis_id}/files/${view === "overlay" ? "overlay" : "image"}`) : null;

  return (
    <Screen>
    <ScrollView contentContainerStyle={{ padding: 16, gap: 12, paddingBottom: 40 }} keyboardShouldPersistTaps="handled">
      {img && (
        <Card style={{ padding: 10, gap: 8 }}>
          <Image source={img} style={{ width: "100%", aspectRatio: 4 / 3, borderRadius: 12, backgroundColor: "#F3F4F6" }} resizeMode="contain" />
          <Segmented options={[["overlay", "Розпізнане"], ["photo", "Фото"]]} value={view} onChange={setView} />
        </Card>
      )}
      <Card style={{ gap: 10 }}>
        <View>
          <Text style={{ fontSize: 22, fontWeight: "800" }}>{MEAL_TYPES[m.meal_type]}</Text>
          <Muted>{dayLabel(m.eaten_at)}, {timeOf(m.eaten_at)}</Muted>
        </View>
        <View style={{ backgroundColor: C.pink, borderRadius: 12, padding: 12, gap: 8 }}>
          <Text><Text style={{ fontSize: 28, fontWeight: "800" }}>{fmt(m.totals.kcal)}</Text><Text style={{ color: C.muted }}> ккал · {fmt(m.totals.mass_g)} г</Text></Text>
          <Macros v={m.totals} only={["protein_g", "fat_g", "carbs_g"]} big />
        </View>
        {m.items.map((it) => <Item key={it.id} mealId={m.id} it={it} onUpdated={setM} />)}
      </Card>
      <Button title="Видалити" variant="glass" icon={<Trash2 color="#FCA5A5" size={18} />} onPress={del} />
    </ScrollView>
    </Screen>
  );
}

function Item({ mealId, it, onUpdated }) {
  const [edit, setEdit] = useState(false);
  const [cls, setCls] = useState(it.food_class_id ? { id: it.food_class_id, name_uk: it.name } : null);
  const [mass, setMass] = useState(String(Math.round(it.mass_g)));
  const save = async () => {
    const body = { mass_g: Number(mass) };
    if (cls && cls.id !== it.food_class_id) body.food_class_id = cls.id;
    onUpdated(await meals.updateItem(mealId, it.id, body));
    setEdit(false);
  };
  return (
    <View style={{ paddingVertical: 10, borderTopWidth: 1, borderColor: "#F3F4F6", gap: 6 }}>
      {!edit ? (
        <View style={[s.row, { justifyContent: "space-between", alignItems: "flex-start" }]}>
          <View style={{ flex: 1, gap: 6 }}>
            <Text style={{ fontWeight: "600", fontSize: 15 }}>
              {cap(it.name)} <Text style={{ color: C.muted, fontWeight: "400" }}>· {fmt(it.mass_g)} г</Text>
              {it.is_corrected ? <Text style={{ color: C.amber, fontSize: 12 }}>  виправлено</Text> : null}
            </Text>
            <Macros v={it} />
          </View>
          <Pressable hitSlop={10} onPress={() => setEdit(true)}><Pencil color="#9CA3AF" size={18} /></Pressable>
        </View>
      ) : (
        <View style={s.row}>
          <View style={{ flex: 1 }}><FoodClassPicker value={cls} onChange={setCls} /></View>
          <TextInput value={mass} onChangeText={setMass} keyboardType="numeric" style={[s.input, { width: 72, paddingVertical: 8, textAlign: "right" }]} />
          <Pressable onPress={save} style={{ backgroundColor: C.main, borderRadius: 10, padding: 9 }}><Check color="#fff" size={18} /></Pressable>
        </View>
      )}
    </View>
  );
}

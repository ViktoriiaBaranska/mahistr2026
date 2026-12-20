import { useState } from "react";
import { Image, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { router } from "expo-router";
import * as ImagePicker from "expo-image-picker";
import { Camera, ImagePlus, Info, Plus, RotateCcw, Trash2 } from "lucide-react-native";
import { analyzePhoto, errorMessage, imageSource, meals } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { MEAL_TYPES, fmt, localDateTime, nutrientsFor } from "../../lib/format";
import FoodClassPicker from "../../components/FoodClassPicker";
import AnalysisProgress from "../../components/AnalysisProgress";
import PhotoTips from "../../components/PhotoTips";
import { Alert, Button, C, Card, Field, Macros, Muted, Screen, Segmented, s } from "../../components/ui";

const defaultMealType = () => {
  const h = new Date().getHours();
  return h < 11 ? "breakfast" : h < 16 ? "lunch" : h < 21 ? "dinner" : "snack";
};
const per100 = (it) => {
  const k = it.mass_g > 0 ? 100 / it.mass_g : 0;
  return { kcal_100g: it.kcal * k, protein_g: it.protein_g * k, fat_g: it.fat_g * k, carbs_g: it.carbs_g * k };
};
const ASSUMED = /diameter not given, assumed ([\d.]+) cm/;

export default function Add() {
  const { user } = useAuth();
  const [asset, setAsset] = useState(null);
  const [plate, setPlate] = useState(user?.profile?.default_plate_cm ? String(user.profile.default_plate_cm) : "");
  const [mealType, setMealType] = useState(defaultMealType());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [res, setRes] = useState(null);
  const [rows, setRows] = useState([]);
  const [view, setView] = useState("overlay");
  const [saving, setSaving] = useState(false);

  const pick = async (camera) => {
    setErr("");
    if (camera) {
      const p = await ImagePicker.requestCameraPermissionsAsync();
      if (!p.granted) return setErr("Немає доступу до камери");
    }
    const opts = { mediaTypes: ["images"], quality: 0.9, exif: true };
    const r = camera ? await ImagePicker.launchCameraAsync(opts) : await ImagePicker.launchImageLibraryAsync(opts);
    if (!r.canceled) { setAsset(r.assets[0]); setRes(null); setRows([]); }
  };

  const analyze = async () => {
    setBusy(true); setErr("");
    try {
      const r = await analyzePhoto(asset, plate ? Number(plate.replace(",", ".")) : null);
      if (r.status !== "done") throw new Error(r.error);
      setRes(r);
      setRows(r.items.map((it, i) => ({ key: i, cls: it.food_class_id ? { id: it.food_class_id, name_uk: it.name_uk, ...per100(it) } : null,
                                        mass: String(Math.round(it.mass_g)), predicted: it })));
    } catch (e) {
      console.warn("analyze failed", e?.message, e?.response?.status, JSON.stringify(e?.response?.data ?? {}));
      setErr(errorMessage(e, "Не вдалося проаналізувати фото"));
    } finally {
      setBusy(false);
    }
  };

  const upd = (key, p) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, ...p } : r)));
  const nutr = (r) => (r.cls ? nutrientsFor(r.cls, Number(r.mass)) : {});
  const totals = rows.reduce((t, r) => { const n = nutr(r); for (const k in n) t[k] = (t[k] || 0) + n[k]; t.mass_g = (t.mass_g || 0) + (Number(r.mass) || 0); return t; }, {});

  const save = async () => {
    const items = rows.filter((r) => r.cls && Number(r.mass) > 0).map((r) => ({
      food_class_id: r.cls.id, mass_g: Number(r.mass), predicted_label: r.predicted?.label ?? null, predicted_mass_g: r.predicted?.mass_g ?? null }));
    if (!items.length) return setErr("Додайте хоча б одну страву з видом і масою");
    setSaving(true);
    try {
      const m = await meals.create({ meal_type: mealType, eaten_at: localDateTime(), analysis_id: res?.id ?? null, items });
      reset();
      router.push(`/meal/${m.id}`);
    } catch (e) {
      setErr(errorMessage(e, "Не вдалося зберегти"));
    } finally {
      setSaving(false);
    }
  };
  const reset = () => { setAsset(null); setRes(null); setRows([]); setErr(""); };

  const assumed = res?.warnings?.map((w) => w.match(ASSUMED)).find(Boolean);
  const shown = res && view === "overlay" && res.overlay_url ? imageSource(res.overlay_url)
              : res && view === "depth" && res.depth_url ? imageSource(res.depth_url) : asset ? { uri: asset.uri } : null;

  return (
    <Screen>
    <ScrollView style={s.screen} contentContainerStyle={{ padding: 16, gap: 12, paddingBottom: 40 }} keyboardShouldPersistTaps="handled">
      {!res && <PhotoTips />}
      <Alert>{err}</Alert>
      {!asset ? (
        <Card style={{ alignItems: "center", paddingVertical: 32, gap: 8 }}>
          <View style={{ width: 76, height: 76, borderRadius: 38, backgroundColor: C.pink, alignItems: "center", justifyContent: "center" }}>
            <ImagePlus color={C.main} size={36} />
          </View>
          <Text style={{ fontWeight: "600", fontSize: 16 }}>Сфотографуйте страву</Text>
          <Muted style={{ textAlign: "center" }}>Тарілку має бути видно цілком. Найкраще знімати зверху або під кутом ~45°</Muted>
          <View style={{ flexDirection: "row", gap: 10, marginTop: 12 }}>
            <Button title="Камера" icon={<Camera color="#fff" size={18} />} onPress={() => pick(true)} />
            <Button title="Галерея" variant="secondary" icon={<ImagePlus color={C.text} size={18} />} onPress={() => pick(false)} />
          </View>
        </Card>
      ) : (
        <Card style={{ padding: 10, gap: 8 }}>
          {res && <Segmented options={[["overlay", "Розпізнане"], ["depth", "Глибина"], ["photo", "Фото"]]} value={view} onChange={setView} />}
          <Image source={shown} style={{ width: "100%", aspectRatio: (asset.width || 4) / (asset.height || 3), borderRadius: 12, backgroundColor: "#F3F4F6" }} resizeMode="contain" />
          <Button title="Інше фото" variant="secondary" disabled={busy} icon={<RotateCcw color={C.text} size={16} />} onPress={reset} />
        </Card>
      )}

      {asset && !res && (
        <Card>
          <Field label="Діаметр тарілки, см" keyboardType="decimal-pad" value={plate} onChangeText={setPlate} editable={!busy}
                 hint="Найбільше впливає на точність. Без нього беремо типовий розмір (25 см)." />
          <Text style={{ fontSize: 13, fontWeight: "600", color: "#374151", marginBottom: 6 }}>Прийом їжі</Text>
          <View style={{ marginBottom: 14 }}>
            <Segmented options={Object.entries(MEAL_TYPES)} value={mealType} onChange={setMealType} disabled={busy} />
          </View>
          {busy ? <AnalysisProgress /> : <Button title="Аналізувати фото" onPress={analyze} />}
        </Card>
      )}

      {res && (
        <Card style={{ gap: 12 }}>
          {assumed && <Alert kind="info">Діаметр тарілки не вказано, тому прийнято {assumed[1]} см. Вкажіть його для точнішого результату.</Alert>}
          <View style={[s.row, { justifyContent: "space-between" }]}>
            <Text style={{ fontWeight: "700", fontSize: 16 }}>Знайдено страв: {rows.length}</Text>
            <Muted>{fmt(res.duration_ms / 1000, 1)} с</Muted>
          </View>
          {rows.map((r) => (
            <View key={r.key} style={{ gap: 6, paddingBottom: 10, borderBottomWidth: 1, borderColor: "#F3F4F6" }}>
              <View style={s.row}>
                <View style={{ flex: 1 }}><FoodClassPicker value={r.cls} onChange={(cls) => upd(r.key, { cls })} /></View>
                <TextInput value={r.mass} onChangeText={(v) => upd(r.key, { mass: v })} keyboardType="numeric"
                           style={[s.input, { width: 78, paddingVertical: 8, textAlign: "right" }]} />
                <Text style={{ color: C.muted }}>г</Text>
                <Pressable hitSlop={10} onPress={() => setRows((rs) => rs.filter((x) => x.key !== r.key))}><Trash2 color="#9CA3AF" size={20} /></Pressable>
              </View>
              <View style={[s.row, { justifyContent: "space-between" }]}>
                <Macros v={nutr(r)} />
                {r.predicted && <Muted style={{ fontSize: 11 }}>{Math.round(r.predicted.label_conf * 100)}% · {fmt(r.predicted.volume_ml)} мл</Muted>}
              </View>
              {r.predicted?.volume_source === "prior" && (
                <View style={{ flexDirection: "row", gap: 6, backgroundColor: "#FFFBEB", borderRadius: 8, paddingHorizontal: 8, paddingVertical: 5 }}>
                  <Info color="#B45309" size={14} />
                  <Text style={{ flex: 1, fontSize: 11, color: "#B45309" }}>
                    Маса приблизна: висоту страви на фото не видно, взято типову товщину. Перевірте вагу.
                  </Text>
                </View>
              )}
            </View>
          ))}
          <Pressable style={s.row} onPress={() => setRows((rs) => [...rs, { key: Date.now(), cls: null, mass: "100", predicted: null }])}>
            <Plus color={C.main} size={18} /><Text style={{ color: C.main, fontWeight: "600" }}>Додати страву</Text>
          </Pressable>
          <View style={{ backgroundColor: C.pink, borderRadius: 12, padding: 12, gap: 6 }}>
            <Muted>Разом · {fmt(totals.mass_g)} г</Muted>
            <Macros v={totals} />
          </View>
          <Segmented options={Object.entries(MEAL_TYPES)} value={mealType} onChange={setMealType} />
          <Button title="Зберегти у щоденник" onPress={save} loading={saving} />
        </Card>
      )}
    </ScrollView>
    </Screen>
  );
}

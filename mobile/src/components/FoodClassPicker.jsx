import { useEffect, useState } from "react";
import { FlatList, Modal, Pressable, Text, TextInput, View } from "react-native";
import { Search, X } from "lucide-react-native";
import { foodClasses } from "../lib/api";
import { C, s } from "./ui";

const cap = (t) => (t ? t[0].toUpperCase() + t.slice(1) : t);

/** Tap -> full-screen search over food classes (UA / EN). */
export default function FoodClassPicker({ value, onChange }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [items, setItems] = useState([]);

  useEffect(() => {
    if (!open) return;
    const t = setTimeout(() => foodClasses.search(q).then(setItems).catch(() => setItems([])), 200);
    return () => clearTimeout(t);
  }, [q, open]);

  return (
    <>
      <Pressable onPress={() => setOpen(true)} style={[s.input, { paddingVertical: 9 }]}>
        <Text numberOfLines={1} style={{ color: value ? C.text : "#9CA3AF", fontSize: 14 }}>
          {value ? cap(value.name_uk) : "Вибрати страву…"}
        </Text>
      </Pressable>
      <Modal visible={open} animationType="slide" onRequestClose={() => setOpen(false)}>
        <View style={{ flex: 1, backgroundColor: C.night, paddingTop: 48 }}>
          <View style={[s.row, { paddingHorizontal: 16, marginBottom: 8 }]}>
            <View style={[s.input, s.row, { flex: 1, paddingVertical: 6 }]}>
              <Search size={18} color={C.muted} />
              <TextInput autoFocus value={q} onChangeText={setQ} placeholder="Пошук: рис, борщ, apple…"
                         placeholderTextColor="#9CA3AF" style={{ flex: 1, fontSize: 15, paddingVertical: 4, color: C.text }} />
            </View>
            <Pressable onPress={() => setOpen(false)} hitSlop={12}><X size={24} color={C.white} /></Pressable>
          </View>
          <FlatList data={items} keyExtractor={(i) => String(i.id)} keyboardShouldPersistTaps="handled"
            renderItem={({ item }) => (
              <Pressable onPress={() => { onChange(item); setOpen(false); setQ(""); }}
                         style={({ pressed }) => ({ paddingHorizontal: 20, paddingVertical: 14, backgroundColor: pressed ? C.glass : "transparent",
                                                    borderBottomWidth: 1, borderColor: "rgba(255,255,255,0.06)" })}>
                <Text style={{ fontSize: 15, color: C.white }}>{cap(item.name_uk)}</Text>
                <Text style={{ fontSize: 12, color: C.onDarkMuted }}>{Math.round(item.kcal_100g)} ккал / 100 г</Text>
              </Pressable>
            )}
            ListEmptyComponent={<Text style={{ textAlign: "center", color: C.onDarkMuted, marginTop: 24 }}>Нічого не знайдено</Text>} />
        </View>
      </Modal>
    </>
  );
}

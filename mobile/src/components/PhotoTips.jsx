import { ScrollView, Text, View } from "react-native";
import { Maximize, Ruler, ScanEye, SunMedium } from "lucide-react-native";
import { C } from "./ui";

const TIPS = [
  { icon: Maximize, title: "Крупний план", text: "Тарілка займає більшу частину кадру" },
  { icon: ScanEye, title: "Тарілку видно цілком", text: "Зверху або під кутом до ~45°" },
  { icon: Ruler, title: "Вкажіть діаметр", text: "Втричі менша похибка" },
  { icon: SunMedium, title: "Рівне світло", text: "Без різких тіней і відблисків" },
];

/** Horizontal strip of photo tips on the dark background (same rules as the website). */
export default function PhotoTips() {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingRight: 8 }}>
      {TIPS.map(({ icon: Icon, title, text }) => (
        <View key={title} style={{ width: 150, borderRadius: 14, padding: 10, backgroundColor: C.glass,
                                   borderWidth: 1, borderColor: "rgba(255,255,255,0.14)" }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
            <Icon color={C.gold} size={15} />
            <Text numberOfLines={1} style={{ color: C.white, fontWeight: "600", fontSize: 12, flex: 1 }}>{title}</Text>
          </View>
          <Text style={{ color: C.onDarkMuted, fontSize: 11, marginTop: 3, lineHeight: 15 }}>{text}</Text>
        </View>
      ))}
    </ScrollView>
  );
}

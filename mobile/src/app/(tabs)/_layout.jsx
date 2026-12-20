import { Tabs } from "expo-router";
import { BookOpen, Camera, User } from "lucide-react-native";
import { C, Logo } from "../../components/ui";

export default function TabsLayout() {
  return (
    <Tabs screenOptions={{
      headerStyle: { backgroundColor: C.night, borderBottomWidth: 0, elevation: 0, shadowOpacity: 0 },
      headerTitleStyle: { fontWeight: "700", color: C.white },
      headerRight: () => <Logo size={18} />, headerRightContainerStyle: { paddingRight: 16 },
      tabBarStyle: { backgroundColor: C.night, borderTopColor: "rgba(255,255,255,0.1)" },
      tabBarActiveTintColor: C.gold, tabBarInactiveTintColor: "rgba(255,255,255,0.55)",
      sceneStyle: { backgroundColor: C.night },
    }}>
      <Tabs.Screen name="index" options={{ title: "Щоденник", tabBarIcon: ({ color, size }) => <BookOpen color={color} size={size} /> }} />
      <Tabs.Screen name="add" options={{ title: "Додати", tabBarIcon: ({ color, size }) => <Camera color={color} size={size} /> }} />
      <Tabs.Screen name="profile" options={{ title: "Профіль", tabBarIcon: ({ color, size }) => <User color={color} size={size} /> }} />
    </Tabs>
  );
}

import { useCallback, useMemo, useState } from "react";
import { FlatList, Image, Pressable, RefreshControl, Text, View } from "react-native";
import { router, useFocusEffect } from "expo-router";
import { ChevronLeft, ChevronRight, Plus, UtensilsCrossed } from "lucide-react-native";
import { imageSource, meals as mealsApi } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { MEAL_TYPES, addDays, dayLabel, fmt, isoDate, timeOf } from "../../lib/format";
import { LinearGradient } from "expo-linear-gradient";
import { C, Card, Macros, Muted, Progress, Screen, Segmented, s } from "../../components/ui";

const cap = (t) => (t ? t[0].toUpperCase() + t.slice(1) : t);

export default function Diary() {
  const { user } = useAuth();
  const goal = user?.profile?.daily_kcal_goal;
  const [range, setRange] = useState("day");
  const [day, setDay] = useState(new Date());
  const [list, setList] = useState([]);
  const [stats, setStats] = useState([]);
  const [loading, setLoading] = useState(false);

  const [from, to] = useMemo(() => {
    if (range === "day") return [isoDate(day), isoDate(day)];
    return [isoDate(addDays(new Date(), range === "week" ? -6 : -29)), isoDate(new Date())];
  }, [range, day]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [l, st] = await Promise.all([mealsApi.list(from, to),
        mealsApi.daily(range === "day" ? isoDate(addDays(day, -6)) : from, to)]);
      setList(l); setStats(st);
    } catch { /* offline: keep previous data */ }
    setLoading(false);
  }, [from, to, range, day]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const total = list.reduce((t, m) => { for (const k of ["kcal", "protein_g", "fat_g", "carbs_g"]) t[k] = (t[k] || 0) + m.totals[k]; return t; }, {});
  const days = range === "day" ? 1 : Math.max(1, stats.length);
  const avg = (total.kcal || 0) / days;
  const isToday = isoDate(day) === isoDate(new Date());

  const header = (
    <View style={{ gap: 12, marginBottom: 12 }}>
      <Segmented options={[["day", "День"], ["week", "7 днів"], ["month", "30 днів"]]} value={range} onChange={setRange} dark />
      <Card style={{ gap: 10 }}>
        {range === "day" ? (
          <View style={[s.row, { justifyContent: "space-between" }]}>
            <Pressable hitSlop={10} onPress={() => setDay(addDays(day, -1))}><ChevronLeft color={C.text} /></Pressable>
            <Text style={{ fontWeight: "600", fontSize: 15 }}>{isToday ? "Сьогодні" : dayLabel(day)}</Text>
            <Pressable hitSlop={10} disabled={isToday} onPress={() => setDay(addDays(day, 1))} style={{ opacity: isToday ? 0.3 : 1 }}>
              <ChevronRight color={C.text} />
            </Pressable>
          </View>
        ) : <Text style={{ fontWeight: "600" }}>В середньому за день</Text>}
        <View style={[s.row, { alignItems: "baseline" }]}>
          <Text style={{ fontSize: 36, fontWeight: "800", color: "#111827" }}>{fmt(avg)}</Text>
          <Muted>{goal ? `/ ${fmt(goal)} ккал` : "ккал"}</Muted>
        </View>
        {goal ? (
          <>
            <Progress value={avg} max={goal} />
            <Muted style={avg > goal && { color: C.amber }}>
              {avg > goal ? `Перевищено на ${fmt(avg - goal)} ккал` : `Залишилось ${fmt(goal - avg)} ккал`}
            </Muted>
          </>
        ) : null}
        <Macros v={Object.fromEntries(Object.entries(total).map(([k, v]) => [k, v / days]))} only={["protein_g", "fat_g", "carbs_g"]} big />
      </Card>
      <Card><Text style={{ fontWeight: "600", marginBottom: 10 }}>Калорії по днях</Text><Bars stats={stats} goal={goal} /></Card>
    </View>
  );

  return (
    <Screen>
      <FlatList
        data={list} keyExtractor={(m) => String(m.id)} contentContainerStyle={{ padding: 16, paddingBottom: 96 }}
        ListHeaderComponent={header}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} colors={[C.main]} tintColor={C.gold} />}
        ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
        ListEmptyComponent={!loading && (
          <Card style={{ alignItems: "center", paddingVertical: 28 }}>
            <UtensilsCrossed color="#D1D5DB" size={36} />
            <Text style={{ fontWeight: "600", marginTop: 8 }}>Записів поки немає</Text>
            <Muted>Натисніть «+», щоб додати прийом їжі</Muted>
          </Card>
        )}
        renderItem={({ item: m }) => (
          <Pressable onPress={() => router.push(`/meal/${m.id}`)}>
            <Card style={[s.row, { alignItems: "flex-start", gap: 12 }]}>
              {m.image_url
                ? <Image source={imageSource(m.image_url)} style={{ width: 64, height: 64, borderRadius: 12, backgroundColor: "#F3F4F6" }} />
                : <View style={{ width: 64, height: 64, borderRadius: 12, backgroundColor: C.pink, alignItems: "center", justifyContent: "center" }}>
                    <UtensilsCrossed color={C.main} size={22} /></View>}
              <View style={{ flex: 1, gap: 4 }}>
                <View style={[s.row, { justifyContent: "space-between" }]}>
                  <Text style={{ fontWeight: "700", color: "#111827" }}>{MEAL_TYPES[m.meal_type]}</Text>
                  <Muted>{range === "day" ? timeOf(m.eaten_at) : `${dayLabel(m.eaten_at)}, ${timeOf(m.eaten_at)}`}</Muted>
                </View>
                <Text numberOfLines={1} style={{ color: "#4B5563" }}>{cap(m.items.map((i) => i.name).join(", "))}</Text>
                <Macros v={m.totals} />
              </View>
            </Card>
          </Pressable>
        )}
      />
      <Pressable onPress={() => router.push("/add")}
        style={{ position: "absolute", right: 20, bottom: 24, borderRadius: 29, elevation: 8,
                 shadowColor: C.rose, shadowOpacity: 0.5, shadowRadius: 10, shadowOffset: { width: 0, height: 4 } }}>
        <LinearGradient colors={[C.main, C.rose]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
                        style={{ width: 58, height: 58, borderRadius: 29, alignItems: "center", justifyContent: "center" }}>
          <Plus color="#fff" size={28} />
        </LinearGradient>
      </Pressable>
    </Screen>
  );
}

function Bars({ stats, goal }) {
  if (!stats.length) return <Muted>Немає даних</Muted>;
  const max = Math.max(goal || 0, ...stats.map((d) => d.kcal), 1);
  const H = 120;
  return (
    <View>
      <View style={{ flexDirection: "row", alignItems: "flex-end", height: H, gap: stats.length > 10 ? 2 : 8 }}>
        {goal ? <View style={{ position: "absolute", left: 0, right: 0, bottom: (goal / max) * H, borderTopWidth: 1, borderStyle: "dashed", borderColor: "#F59E0B" }} /> : null}
        {stats.map((d) => (
          d.kcal ? (
            <LinearGradient key={d.date} colors={goal && d.kcal > goal ? ["#FBBF24", "#F97316"] : [C.rose, C.main]}
                            style={{ flex: 1, height: Math.max(2, (d.kcal / max) * H), borderRadius: 4 }} />
          ) : <View key={d.date} style={{ flex: 1, height: 2, borderRadius: 4, backgroundColor: "#E5E7EB" }} />
        ))}
      </View>
      {stats.length <= 10 && (
        <View style={{ flexDirection: "row", gap: 8, marginTop: 6 }}>
          {stats.map((d) => <Text key={d.date} style={{ flex: 1, textAlign: "center", fontSize: 10, color: C.muted }}>{new Date(d.date).getDate()}</Text>)}
        </View>
      )}
    </View>
  );
}

// Shared with frontend/src/lib/format.js (copy; keep in sync)
export const MEAL_TYPES = {
  breakfast: "Сніданок",
  lunch: "Обід",
  dinner: "Вечеря",
  snack: "Перекус",
};

export const fmt = (v, digits = 0) =>
  v == null || Number.isNaN(Number(v)) ? "—" : Number(v).toLocaleString("uk-UA", { maximumFractionDigits: digits });

/** Local date as YYYY-MM-DD (the API uses local dates). */
export const isoDate = (d = new Date()) => {
  const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return z.toISOString().slice(0, 10);
};

/** Local wall-clock datetime "YYYY-MM-DDTHH:mm:ss" without timezone (API convention for eaten_at). */
export const localDateTime = (d = new Date()) => {
  const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return z.toISOString().slice(0, 19);
};

export const addDays = (d, n) => {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
};

export const timeOf = (iso) => new Date(iso).toLocaleTimeString("uk-UA", { hour: "2-digit", minute: "2-digit" });
export const dayLabel = (iso) =>
  new Date(iso).toLocaleDateString("uk-UA", { weekday: "short", day: "numeric", month: "short" });

/** Nutrients of `mass_g` grams of a food class (per-100 g values). */
export const nutrientsFor = (fc, mass) => {
  const k = (Number(mass) || 0) / 100;
  return {
    kcal: fc.kcal_100g * k,
    protein_g: fc.protein_g * k,
    fat_g: fc.fat_g * k,
    carbs_g: fc.carbs_g * k,
  };
};

export const bmi = (weight, height) => (weight && height ? weight / (height / 100) ** 2 : null);
export const bmiStatus = (b) =>
  b == null ? "" : b < 18.5 ? "Недостатня вага" : b < 25 ? "Норма" : b < 30 ? "Надлишкова вага" : "Ожиріння";

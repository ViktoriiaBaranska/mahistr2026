import axios from "axios";
import * as SecureStore from "expo-secure-store";
import Constants from "expo-constants";

/** Backend address, in order:
 *  1. EXPO_PUBLIC_API_URL from mobile/.env.local (explicit override, e.g. a deployed server);
 *  2. the computer that serves the JS bundle (Metro): Expo Go / dev build know it as hostUri ("192.168.0.105:8081")
 *     -> same host, port 8000. Works on any Wi-Fi without editing anything (backend started with --host 0.0.0.0);
 *  3. Android emulator default 10.0.2.2. */
function resolveApiUrl() {
  if (process.env.EXPO_PUBLIC_API_URL) return process.env.EXPO_PUBLIC_API_URL;
  const hostUri = Constants.expoConfig?.hostUri || Constants.expoGoConfig?.debuggerHost || "";
  const host = hostUri.split(":")[0];
  if (host) return `http://${host}:8000/api/v1`;
  return "http://10.0.2.2:8000/api/v1";
}
export const API_URL = resolveApiUrl();
const TOKEN_KEY = "token";

let token = null;
export const getToken = () => token;
export async function loadToken() {
  token = await SecureStore.getItemAsync(TOKEN_KEY);
  return token;
}
export async function setToken(t) {
  token = t;
  if (t) await SecureStore.setItemAsync(TOKEN_KEY, t);
  else await SecureStore.deleteItemAsync(TOKEN_KEY);
}

const API = axios.create({ baseURL: API_URL, timeout: 30000 });
API.interceptors.request.use((c) => {
  if (token) c.headers.Authorization = `Bearer ${token}`;
  return c;
});

let onUnauthorized = () => {};
export const setOnUnauthorized = (fn) => (onUnauthorized = fn);
API.interceptors.response.use((r) => r, (e) => {
  if (e.response?.status === 401 && token) onUnauthorized();
  return Promise.reject(e);
});

export function errorMessage(err, fallback = "Сталася помилка. Спробуйте ще раз.") {
  const d = err?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d.length) return d.map((x) => x.msg).join("; ");
  if (err?.message === "Network Error" || err?.message === "Network request failed") return `Сервер недоступний (${API_URL})`;
  if (__DEV__ && err?.message) return `${fallback}: ${err.message}`;
  return fallback;
}

/** Absolute URL + auth header for <Image source={...}> of protected API files. */
export const imageSource = (apiPath) =>
  apiPath ? { uri: API_URL.replace(/\/api\/v1$/, "") + apiPath, headers: { Authorization: `Bearer ${token}` } } : null;

const data = (p) => p.then((r) => r.data);

export const auth = {
  register: (b) => data(API.post("/auth/register", b)),
  login: (b) => data(API.post("/auth/login", b)),
  resend: (b) => data(API.post("/auth/resend-verification", b)),
  me: () => data(API.get("/auth/me")),
};
export const profileApi = { update: (b) => data(API.put("/profile", b)) };
export const foodClasses = { search: (q) => data(API.get("/food-classes", { params: { q, limit: 40 } })) };
export const meals = {
  create: (b) => data(API.post("/meals", b)),
  list: (date_from, date_to) => data(API.get("/meals", { params: { date_from, date_to } })),
  get: (id) => data(API.get(`/meals/${id}`)),
  updateItem: (m, i, b) => data(API.patch(`/meals/${m}/items/${i}`, b)),
  remove: (id) => API.delete(`/meals/${id}`),
  daily: (date_from, date_to) => data(API.get("/stats/daily", { params: { date_from, date_to } })),
};

/** Multipart upload with fetch (more reliable than axios for RN FormData). Keeps the JPEG (with EXIF) as is. */
export async function analyzePhoto(asset, plateCm) {
  const fd = new FormData();
  fd.append("image", { uri: asset.uri, name: asset.fileName || "photo.jpg", type: asset.mimeType || "image/jpeg" });
  if (plateCm) fd.append("plate_diameter_cm", String(plateCm));
  // axios (XMLHttpRequest), not fetch: since SDK 52 the global fetch is expo/fetch, which rejects RN-style
  // {uri, name, type} parts with "Unsupported FormDataPart implementation". Analysis can take up to ~1 min on GPU.
  return data(API.post("/analysis", fd, { headers: { "Content-Type": "multipart/form-data" }, timeout: 180000 }));
}

import axios from "axios";

// Same-origin in dev (Vite proxies /api -> FastAPI). Override with VITE_API_URL for other setups.
const API = axios.create({ baseURL: import.meta.env.VITE_API_URL || "/api/v1" });

export const TOKEN_KEY = "token";

API.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

API.interceptors.response.use(
  (r) => r,
  (error) => {
    if (error.response?.status === 401 && localStorage.getItem(TOKEN_KEY)) {
      localStorage.removeItem(TOKEN_KEY);
      if (!window.location.pathname.startsWith("/login")) window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

/** Human-readable message from a FastAPI error (string detail or validation list). */
export function errorMessage(err, fallback = "Сталася помилка. Спробуйте ще раз.") {
  const d = err?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d.length) return d.map((e) => e.msg).join("; ");
  if (err?.code === "ERR_NETWORK") return "Сервер недоступний";
  return fallback;
}

export default API;

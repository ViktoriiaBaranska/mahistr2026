import API from "./client";

const data = (p) => p.then((r) => r.data);

export const auth = {
  register: (body) => data(API.post("/auth/register", body)),
  login: (body) => data(API.post("/auth/login", body)),
  verify: (token) => data(API.get(`/auth/verify/${token}`)),
  resend: (body) => data(API.post("/auth/resend-verification", body)),
  me: () => data(API.get("/auth/me")),
};

export const profile = {
  update: (body) => data(API.put("/profile", body)),
  uploadAvatar: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return data(API.post("/profile/avatar", fd));
  },
};

export const foodClasses = {
  search: (q, limit = 30) => data(API.get("/food-classes", { params: { q, limit } })),
};

export const analysis = {
  create: (file, plateDiameterCm) => {
    const fd = new FormData();
    fd.append("image", file);
    if (plateDiameterCm) fd.append("plate_diameter_cm", plateDiameterCm);
    return data(API.post("/analysis", fd, { timeout: 180000 }));
  },
  get: (id) => data(API.get(`/analysis/${id}`)),
};

export const meals = {
  create: (body) => data(API.post("/meals", body)),
  list: (date_from, date_to) => data(API.get("/meals", { params: { date_from, date_to } })),
  get: (id) => data(API.get(`/meals/${id}`)),
  updateItem: (mealId, itemId, body) => data(API.patch(`/meals/${mealId}/items/${itemId}`, body)),
  remove: (id) => API.delete(`/meals/${id}`),
  daily: (date_from, date_to) => data(API.get("/stats/daily", { params: { date_from, date_to } })),
};

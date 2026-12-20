import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import "./index.css";
import { AuthProvider, RequireAuth } from "./lib/auth";
import Layout from "./components/Layout";
import HomePage from "./pages/HomePage";
import { LoginPage, RegisterPage, VerifyPage } from "./pages/AuthPages";
import AddMealPage from "./pages/AddMealPage";
import MealsPage from "./pages/MealsPage";
import MealPage from "./pages/MealPage";
import ProfilePage from "./pages/ProfilePage";
import { Empty } from "./components/ui";

const NotFound = () => (
  <Empty title="Сторінку не знайдено"><Link to="/" className="link">На головну</Link></Empty>
);

const guard = (el) => <RequireAuth>{el}</RequireAuth>;

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<HomePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/verify/:token" element={<VerifyPage />} />
            <Route path="/meals" element={guard(<MealsPage />)} />
            <Route path="/meals/:id" element={guard(<MealPage />)} />
            <Route path="/add" element={guard(<AddMealPage />)} />
            <Route path="/profile" element={guard(<ProfilePage />)} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>
);

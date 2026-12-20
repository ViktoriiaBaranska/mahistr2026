import { forwardRef } from "react";
import { AlertCircle, CheckCircle2, Info } from "lucide-react";

const cx = (...c) => c.filter(Boolean).join(" ");

const BTN = {
  primary: "bg-gradient-to-r from-main-color to-rose-500 text-white shadow-md shadow-main-color/25 hover:shadow-lg hover:shadow-main-color/30 hover:brightness-110",
  glass: "bg-white/10 text-white ring-1 ring-white/25 backdrop-blur hover:bg-white/20",
  secondary: "bg-white text-gray-800 ring-1 ring-gray-200 hover:bg-gray-50",
  ghost: "text-gray-700 hover:bg-gray-100",
  danger: "bg-white text-red-600 ring-1 ring-red-200 hover:bg-red-50",
};

export const Button = forwardRef(function Button(
  { variant = "primary", loading = false, className = "", children, disabled, ...props }, ref) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition",
        "focus:outline-none focus-visible:ring-2 focus-visible:ring-main-color focus-visible:ring-offset-2",
        "disabled:opacity-50 disabled:cursor-not-allowed", BTN[variant], className)}
      {...props}
    >
      {loading && <span className="spinner spinner-sm" />}
      {children}
    </button>
  );
});

const FIELD = "w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm shadow-sm " +
  "placeholder:text-gray-400 focus:border-main-color focus:outline-none focus:ring-2 focus:ring-main-color/30 transition";

export const Field = ({ label, hint, error, className = "", children }) => (
  <label className={cx("block", className)}>
    {label && <span className="block text-sm font-medium text-gray-700 mb-1.5">{label}</span>}
    {children}
    {hint && !error && <span className="block text-xs text-gray-500 mt-1">{hint}</span>}
    {error && <span className="block text-xs text-red-600 mt-1">{error}</span>}
  </label>
);

export const Input = forwardRef(function Input({ label, hint, error, className = "", ...props }, ref) {
  return (
    <Field label={label} hint={hint} error={error} className={className}>
      <input ref={ref} className={FIELD} {...props} />
    </Field>
  );
});

export const Select = forwardRef(function Select({ label, hint, className = "", children, ...props }, ref) {
  return (
    <Field label={label} hint={hint} className={className}>
      <select ref={ref} className={FIELD} {...props}>{children}</select>
    </Field>
  );
});

export const Card = ({ className = "", children, ...p }) => <div className={cx("card", className)} {...p}>{children}</div>;

export function Alert({ kind = "error", children, className = "" }) {
  if (!children) return null;
  const s = {
    error: ["bg-red-50 text-red-700 ring-red-200", AlertCircle],
    success: ["bg-emerald-50 text-emerald-700 ring-emerald-200", CheckCircle2],
    info: ["bg-sky-50 text-sky-800 ring-sky-200", Info],
    warn: ["bg-amber-50 text-amber-800 ring-amber-200", AlertCircle],
  }[kind];
  const Icon = s[1];
  return (
    <div className={cx("flex gap-2 items-start rounded-xl px-3.5 py-2.5 text-sm ring-1", s[0], className)}>
      <Icon className="w-4 h-4 mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

export const Spinner = ({ label }) => (
  <div className="flex flex-col items-center gap-3 py-12 text-gray-500">
    <span className="spinner w-8 h-8" />
    {label && <span className="text-sm">{label}</span>}
  </div>
);

const MACRO = {
  kcal: ["ккал", "bg-main-color/10 text-main-color"],
  protein_g: ["Б", "bg-sky-100 text-sky-800"],
  fat_g: ["Ж", "bg-amber-100 text-amber-800"],
  carbs_g: ["В", "bg-emerald-100 text-emerald-800"],
};

export function Macros({ v, size = "sm", only }) {
  const keys = only || ["kcal", "protein_g", "fat_g", "carbs_g"];
  return (
    <div className="flex flex-wrap gap-1.5">
      {keys.map((k) => (
        <span key={k} className={cx("rounded-lg font-medium", MACRO[k][1],
          size === "lg" ? "px-3 py-1.5 text-sm" : "px-2 py-0.5 text-xs")}>
          {Math.round(v?.[k] ?? 0)}{k === "kcal" ? " " : " г "}
          <span className="opacity-70">{MACRO[k][0]}</span>
        </span>
      ))}
    </div>
  );
}

export function Progress({ value, max, className = "" }) {
  const pct = max ? Math.min(100, (value / max) * 100) : 0;
  const over = max && value > max;
  return (
    <div className={cx("h-2.5 rounded-full bg-gray-100 overflow-hidden", className)}>
      <div className={cx("h-full rounded-full transition-all", over ? "bg-gradient-to-r from-amber-400 to-orange-500" : "bg-gradient-to-r from-main-color to-rose-500")}
           style={{ width: `${pct}%` }} />
    </div>
  );
}

export const Empty = ({ icon: Icon, title, children }) => (
  <div className="text-center py-14 px-6">
    {Icon && <Icon className="w-10 h-10 mx-auto text-gray-300 mb-3" />}
    <p className="font-medium text-gray-700">{title}</p>
    {children && <div className="text-sm text-gray-500 mt-1">{children}</div>}
  </div>
);

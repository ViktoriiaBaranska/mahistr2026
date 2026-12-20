import { useEffect, useRef, useState } from "react";

/** Adds `is-visible` to the element once it enters the viewport (scroll-reveal). */
export function useReveal(threshold = 0.15) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { el.classList.add("is-visible"); io.disconnect(); }
    }, { threshold });
    io.observe(el);
    return () => io.disconnect();
  }, [threshold]);
  return ref;
}

/** Animated number from 0 to `value` when `active` becomes true. */
export function useCountUp(value, active = true, ms = 1200) {
  const [v, setV] = useState(0);
  useEffect(() => {
    if (!active) return setV(0);
    let raf, t0;
    const step = (t) => {
      t0 ??= t;
      const k = Math.min(1, (t - t0) / ms);
      setV(value * (1 - Math.pow(1 - k, 3)));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value, active, ms]);
  return v;
}

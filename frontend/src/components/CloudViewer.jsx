import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import API from "../api/client";

/** Parses the "FCLD" binary point cloud produced by ml/src/foodest/export.py. */
function parseCloud(buf) {
  const dv = new DataView(buf);
  const magic = String.fromCharCode(...new Uint8Array(buf, 0, 4));
  if (magic !== "FCLD") throw new Error("bad cloud file");
  const n = dv.getUint32(8, true);
  const xyz = new Int16Array(buf.slice(12, 12 + n * 6));
  const rgb = new Uint8Array(buf, 12 + n * 6, n * 3);
  const lab = new Int8Array(buf, 12 + n * 9, n);
  return { n, xyz, rgb, lab };
}

const ITEM_COLORS = ["#8E3E63", "#0EA5E9", "#F59E0B", "#10B981", "#6366F1", "#EF4444", "#14B8A6", "#A855F7"];

function heightColor(h, hmax) {
  const t = Math.max(0, Math.min(1, h / hmax));
  return new THREE.Color().setHSL(0.66 - 0.66 * t, 0.85, 0.5);   // blue (low) -> red (high)
}

/**
 * Interactive 3D view of the analysed scene. Axes: x, y in the plate plane (cm), up = height above the plate floor.
 * Modes: photo colours / food items / height map. Drag to rotate, wheel to zoom.
 */
export default function CloudViewer({ url, items = [], height = 420 }) {
  const mount = useRef(null);
  const state = useRef({});
  const [mode, setMode] = useState("photo");
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [auto, setAuto] = useState(true);

  useEffect(() => {
    let alive = true;
    const load = url.startsWith("/api/")
      ? API.get(url.replace(/^\/api\/v1/, ""), { responseType: "arraybuffer" }).then((r) => r.data)
      : fetch(url).then((r) => r.arrayBuffer());             // public demo file (landing page)
    load
      .then((buf) => alive && setData(parseCloud(buf)))
      .catch(() => alive && setErr("3D-дані недоступні"));
    return () => { alive = false; };
  }, [url]);

  // scene setup (once per data)
  useEffect(() => {
    if (!data || !mount.current) return;
    const el = mount.current;
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(el.clientWidth, height);
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, el.clientWidth / height, 0.1, 500);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.autoRotate = true;
    controls.autoRotateSpeed = 1.2;
    controls.target.set(0, 2, 0);

    const { n, xyz } = data;
    const pos = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {          // mm -> cm; three.js is Y-up: (x, height, -y)
      pos[i * 3] = xyz[i * 3] / 10;
      pos[i * 3 + 1] = xyz[i * 3 + 2] / 10;
      pos[i * 3 + 2] = -xyz[i * 3 + 1] / 10;
    }
    // frame the camera on the food (labels >= 0), fallback: whole cloud
    let r = 0, cnt = 0;
    for (let i = 0; i < n; i++) if (data.lab[i] >= 0) { r = Math.max(r, Math.hypot(pos[i * 3], pos[i * 3 + 2])); cnt++; }
    if (!cnt) for (let i = 0; i < n; i++) r = Math.max(r, Math.hypot(pos[i * 3], pos[i * 3 + 2]));
    const dist = Math.max(8, r * 2.4);
    camera.position.set(0, dist * 0.75, dist);
    const geom = new THREE.BufferGeometry();
    geom.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geom.setAttribute("color", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    const points = new THREE.Points(geom, new THREE.PointsMaterial({ size: 0.22, vertexColors: true }));
    scene.add(points);
    const grid = new THREE.GridHelper(40, 20, 0xd4d4d8, 0xe5e7eb);
    grid.position.y = -0.05;
    scene.add(grid);

    let raf;
    const loop = () => { controls.update(); renderer.render(scene, camera); raf = requestAnimationFrame(loop); };
    loop();
    const onResize = () => {
      camera.aspect = el.clientWidth / height;
      camera.updateProjectionMatrix();
      renderer.setSize(el.clientWidth, height);
    };
    window.addEventListener("resize", onResize);
    state.current = { geom, controls };
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      controls.dispose(); geom.dispose(); renderer.dispose();
      el.removeChild(renderer.domElement);
    };
  }, [data, height]);

  // colouring
  useEffect(() => {
    const { geom } = state.current;
    if (!data || !geom) return;
    const { n, xyz, rgb, lab } = data;
    const col = geom.getAttribute("color");
    let hmax = 1;
    for (let i = 0; i < n; i++) if (lab[i] >= 0) hmax = Math.max(hmax, xyz[i * 3 + 2]);
    const c = new THREE.Color();
    for (let i = 0; i < n; i++) {
      if (mode === "photo") c.setRGB(rgb[i * 3] / 255, rgb[i * 3 + 1] / 255, rgb[i * 3 + 2] / 255, THREE.SRGBColorSpace);
      else if (mode === "items") c.set(lab[i] >= 0 ? ITEM_COLORS[lab[i] % ITEM_COLORS.length] : lab[i] === -2 ? "#d4d4d8" : "#f1f1f1");
      else c.copy(lab[i] >= 0 ? heightColor(xyz[i * 3 + 2], hmax) : new THREE.Color(lab[i] === -2 ? "#d4d4d8" : "#f1f1f1"));
      col.setXYZ(i, c.r, c.g, c.b);
    }
    col.needsUpdate = true;
  }, [mode, data]);

  useEffect(() => { if (state.current.controls) state.current.controls.autoRotate = auto; }, [auto, data]);

  if (err) return <div className="h-40 grid place-items-center text-sm text-gray-400">{err}</div>;
  return (
    <div className="relative rounded-xl overflow-hidden bg-gradient-to-b from-stone-50 to-stone-100">
      <div ref={mount} style={{ height }} className="cursor-grab active:cursor-grabbing" />
      {!data && <div className="absolute inset-0 grid place-items-center"><span className="spinner" /></div>}
      <div className="absolute top-2 left-2 flex gap-1 p-1 bg-white/90 backdrop-blur rounded-xl text-xs shadow-sm">
        {[["photo", "Фото"], ["items", "Страви"], ["height", "Висота"]].map(([k, l]) => (
          <button key={k} onClick={() => setMode(k)}
                  className={`px-2.5 py-1 rounded-lg ${mode === k ? "bg-main-color text-white" : "text-gray-600"}`}>{l}</button>
        ))}
      </div>
      <button onClick={() => setAuto((a) => !a)}
              className="absolute top-2 right-2 px-2.5 py-1 rounded-lg bg-white/90 text-xs text-gray-600 shadow-sm">
        {auto ? "⏸ обертання" : "▶ обертання"}
      </button>
      {mode !== "photo" && (
        <div className="absolute bottom-2 left-2 flex flex-wrap gap-1.5 text-xs">
          {mode === "items" ? items.map((it, i) => (
            <span key={i} className="flex items-center gap-1 bg-white/90 rounded-lg px-2 py-0.5 shadow-sm">
              <span className="w-2.5 h-2.5 rounded-full" style={{ background: ITEM_COLORS[i % ITEM_COLORS.length] }} />
              {it}
            </span>
          )) : (
            <span className="bg-white/90 rounded-lg px-2 py-0.5 shadow-sm flex items-center gap-2">
              низько <span className="w-24 h-2 rounded" style={{ background: "linear-gradient(90deg,#1e40af,#16a34a,#eab308,#dc2626)" }} /> високо
            </span>
          )}
        </div>
      )}
      <div className="absolute top-11 right-2 text-[11px] text-gray-400">тягніть — обертати, колесо — масштаб</div>
    </div>
  );
}

import { useEffect, useState } from "react";
import API from "../api/client";

/** API images require the Bearer token, so <img src> can't load them directly: fetch as blob -> object URL. */
export default function useAuthImage(url) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    if (!url) return setSrc(null);
    let objectUrl;
    let alive = true;
    const path = url.replace(/^\/api\/v1/, "");
    API.get(path, { responseType: "blob" })
      .then((r) => {
        if (!alive) return;
        objectUrl = URL.createObjectURL(r.data);
        setSrc(objectUrl);
      })
      .catch(() => alive && setSrc(null));
    return () => {
      alive = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url]);
  return src;
}

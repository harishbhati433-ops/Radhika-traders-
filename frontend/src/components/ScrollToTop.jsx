import { useEffect } from "react";
import { useLocation } from "react-router-dom";

// Route change → top of page; a #hash → scroll to that element (below the sticky header). Back/forward keeps the browser's own position.
export function ScrollToTop() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) {
      let tries = 0;
      const go = () => {
        const el = document.getElementById(hash.slice(1));
        if (el) { const y = el.getBoundingClientRect().top + window.scrollY - 84; window.scrollTo({ top: y, behavior: "smooth" }); }
        else if (tries++ < 20) setTimeout(go, 100);
      };
      go();
    } else {
      window.scrollTo(0, 0);
    }
  }, [pathname, hash]);
  return null;
}

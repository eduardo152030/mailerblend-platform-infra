import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";

const revision = import.meta.env.VITE_CRM_UI_REVISION;

export default function UiUpdateNotice() {
  const [available, setAvailable] = useState(false);

  useEffect(() => {
    if (!/^[a-f0-9]{40}$/.test(revision ?? "")) return;
    let active = true;
    const controller = new AbortController();
    async function check() {
      if (document.visibilityState !== "visible") return;
      try {
        const response = await fetch("/version.json", { cache: "no-store", signal: controller.signal });
        if (!response.ok) return;
        const latest = (await response.json()).revision;
        if (active && typeof latest === "string" && /^[a-f0-9]{40}$/.test(latest)) {
          setAvailable(latest !== revision);
        }
      } catch {
        // The current interface remains usable when the version probe is offline.
      }
    }
    void check();
    const interval = window.setInterval(check, 60_000);
    document.addEventListener("visibilitychange", check);
    return () => {
      active = false;
      controller.abort();
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", check);
    };
  }, []);

  if (!available) return null;
  return (
    <aside className="fixed inset-x-3 bottom-3 z-50 mx-auto flex max-w-lg flex-wrap items-center justify-between gap-2 rounded-lg border bg-background p-3 shadow-lg">
      <p role="status" className="text-sm">Hay una versión nueva de Sistenovo CRM. Guarda tus cambios antes de recargar.</p>
      <Button size="sm" onClick={() => window.location.reload()}>Recargar CRM</Button>
    </aside>
  );
}

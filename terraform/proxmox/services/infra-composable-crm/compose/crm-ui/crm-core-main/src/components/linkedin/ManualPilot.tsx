import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { manualPilot } from "@/lib/api";
import { useLSSLeadSnapshot } from "@/hooks/use-api";
import LSSLeadDetail from "./LSSLeadDetail";

const packs = ["GUARDIAN", "MOTOR", "FORTALEZA"];
const queryKey = ["manual-pilot"];

export default function ManualPilot() {
  const cache = useQueryClient();
  const [selected, select] = useState<string | null>(null);
  const [checked, confirm] = useState(false);
  const detail = useLSSLeadSnapshot(selected);
  const criteria = useQuery({ queryKey: ["pilot-criteria"], queryFn: manualPilot.criteria });
  const [pack, choose] = useState("");
  const [localOwner, setLocalOwner] = useState(false);
  const list = useQuery({ queryKey, queryFn: manualPilot.list, retry: false });
  const add = useMutation({
    mutationFn: manualPilot.add,
    onSuccess: ({ id }) => {
      confirm(false);
      setLocalOwner(false);
      for (const key of ["manual-pilot", "lss-leads", "lss-leads-stats", "lss-dashboard"])
        cache.invalidateQueries({ queryKey: [key] });
      select(id);
    },
  });
  if (list.isError || criteria.isError) return <p role="alert">No se pudo acceder al piloto. Comprueba los permisos de edición.</p>;
  if (!list.data || !criteria.data) return <p>Cargando profesionales…</p>;
  const available = packs.filter(pack => !list.data.some(row => row.pack_candidate === pack));
  const current = available.includes(pack) ? pack : available[0];
  const guide = criteria.data.find(row => row.pack === current);
  return <section className="max-w-3xl space-y-4 py-4">
    <h2 className="text-xl font-semibold">Profesionales · {list.data.length} de 3 perfiles</h2>
    <p>Ejecuta <a className="underline" target="_blank" rel="noopener noreferrer"
      href="https://qa-n8n.mailerblend.com/n8n/workflow/Lss3Packs416v1">3 PACKS en n8n QA</a> para buscar y preparar una invitación por pack.</p>
    <Button variant="outline" disabled={list.isFetching} onClick={() => list.refetch()}>Actualizar resultados</Button>
    <p>Antes de aprobar, comprueba el cargo, el perfil y el encaje de la empresa. Las referencias públicas pueden estar desactualizadas.</p>
    <p>Abre <a className="underline" href="https://www.linkedin.com/feed/" target="_blank" rel="noopener noreferrer">tu LinkedIn</a> y comprueba la cuenta activa. Respetamos las políticas de LinkedIn: el máximo interno es de <strong>10 solicitudes al día en total</strong> entre GUARDIAN, MOTOR y FORTALEZA (no es un límite oficial de LinkedIn).</p>
    {available.length > 0 && <details><summary className="cursor-pointer">Alta manual opcional</summary><form key={current} className="space-y-3 rounded-lg border p-4"
      onSubmit={event => {
        event.preventDefault();
        if (checked && !add.isPending)
          add.mutate({ ...Object.fromEntries(new FormData(event.currentTarget)), profile_confirmed: true, entrepreneur_barcelona: localOwner });
      }}>
      <label className="block">Pack
        <select className="ml-3 rounded border bg-background p-2" name="pack_candidate" value={current}
          onChange={event => { choose(event.target.value); setLocalOwner(false); confirm(false); add.reset(); }}>
          {available.map(pack => <option key={pack}>{pack}</option>)}
        </select>
      </label>
      {guide && <div className="space-y-2 rounded bg-muted p-3 text-sm">
        <strong>{guide.title}</strong>
        <p>{guide.profile}</p>
        <p>{guide.query}</p>
        <a className="underline" target="_blank" rel="noopener noreferrer"
          href={"https://www.linkedin.com/search/results/people/?keywords=" + encodeURIComponent(guide.query)}>
          Buscar profesionales en LinkedIn
        </a>
      </div>}
      <label className="block">Nombre del profesional<Input required maxLength={100} name="full_name" /></label>
      <label className="block">Cargo comprobado<Input required maxLength={100} name="title" /></label>
      <label className="block">Empresa<Input required maxLength={100} name="company" /></label>
      <label className="block">Perfil público de LinkedIn<Input required type="url" maxLength={500}
        placeholder="https://www.linkedin.com/in/…" name="linkedin_url" /></label>
      <label className="block"><input type="checkbox" checked={localOwner} onChange={e => setLocalOwner(e.target.checked)} /> He comprobado que es empresario/a de Barcelona.</label>
      <p className="text-sm">Invitación {localOwner ? "C · Más personal" : "B · Más cercana"} · Solo presentación</p>
      <label className="block"><input type="checkbox" checked={checked} required onChange={e => confirm(e.target.checked)} /> He comprobado mi sesión, el perfil y su encaje con el pack.</label>
      <Button disabled={!checked || add.isPending}>Guardar y revisar borrador</Button>
      {add.isError && <p role="alert">No se pudo guardar. Revisa el enlace /in/, el pack, los límites y si el perfil ya existe.</p>}
    </form></details>}
    <p>En Approvals, aprueba y copia el texto. Con la integración asistida Chromium/Playwright: pulsa <strong>Abrir perfil</strong> en la ficha, pulsa <strong>Copiar</strong> y pégalo en LinkedIn → <strong>Conectar → Añadir nota → Enviar</strong>. Registra el envío y confirma en Overview solo cuando veas la aceptación.</p>
    <p className="text-sm text-muted-foreground">Son declaraciones humanas sin verificación automática de LinkedIn. Los mensajes posteriores y la investigación comercial completa comienzan solo tras una aceptación válida.</p>
    {list.data.map(row => <div key={row.id} className="flex items-center justify-between rounded border p-3">
      <div>{row.pack_candidate} · {row.full_name} · {row.company}
        <p>{row.title} · {row.origin || "Manual"} · {row.employees ? row.employees + " empleados" : "Tamaño por confirmar"}</p>
        <div className="flex flex-wrap gap-3 text-sm underline">
          {row.linkedin_url && /^https:\/\/www\.linkedin\.com\/in\/[a-z0-9._~-]+$/.test(row.linkedin_url) &&
            <a target="_blank" rel="noopener noreferrer" href={row.linkedin_url}>Perfil</a>}
          {[row.person_ref, row.org_ref].map((id, i) => id && /^Q[0-9]+$/.test(id) &&
            <a key={id} target="_blank" rel="noopener noreferrer" href={"https://www.wikidata.org/wiki/" + id}>
              {i ? "Fuente de empresa" : "Fuente del perfil"}
            </a>)}
        </div>
        <p className="text-sm">{row.manual_action_status} · {row.relationship_status}</p>
      </div>
      <Button variant="outline" onClick={() => select(row.id)}>Revisar ficha</Button>
    </div>)}
    {selected && detail.isError && <p role="alert">No se pudo cargar la ficha.</p>}
    {selected && detail.data?.lead && <LSSLeadDetail pilot lead={detail.data.lead} onClose={() => {
      select(null);
      cache.invalidateQueries({ queryKey });
    }} />}
  </section>;
}

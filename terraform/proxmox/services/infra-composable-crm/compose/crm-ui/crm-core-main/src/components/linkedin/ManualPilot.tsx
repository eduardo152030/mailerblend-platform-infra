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
  const list = useQuery({ queryKey, queryFn: manualPilot.list, retry: false });
  const add = useMutation({
    mutationFn: manualPilot.add,
    onSuccess: ({ id }) => {
      confirm(false);
      for (const key of ["manual-pilot", "lss-leads", "lss-leads-stats", "lss-dashboard"])
        cache.invalidateQueries({ queryKey: [key] });
      select(id);
    },
  });
  if (list.isError) return <p role="alert">No se pudo acceder al piloto. Comprueba los permisos de edición.</p>;
  if (!list.data) return <p>Cargando profesionales…</p>;
  const available = packs.filter(pack => !list.data.some(row => row.pack_candidate === pack));
  return <section className="max-w-3xl space-y-4 py-4">
    <h2 className="text-xl font-semibold">Invitaciones manuales · {list.data.length} de 3 perfiles</h2>
    <p>Abre <a className="underline" href="https://www.linkedin.com/feed/" target="_blank" rel="noopener noreferrer">tu LinkedIn</a> y comprueba la cuenta activa. El CRM no accede a tu sesión.</p>
    {available.length > 0 && <form key={available.join()} className="space-y-3 rounded-lg border p-4"
      onSubmit={event => {
        event.preventDefault();
        if (checked && !add.isPending)
          add.mutate({ ...Object.fromEntries(new FormData(event.currentTarget)), profile_confirmed: true });
      }}>
      <label className="block">Pack
        <select className="ml-3 rounded border bg-background p-2" name="pack_candidate">
          {available.map(pack => <option key={pack}>{pack}</option>)}
        </select>
      </label>
      <label className="block">Nombre del profesional<Input required maxLength={100} name="full_name" /></label>
      <label className="block">Empresa<Input required maxLength={100} name="company" /></label>
      <label className="block">Perfil público de LinkedIn<Input required type="url" maxLength={500}
        placeholder="https://www.linkedin.com/in/…" name="linkedin_url" /></label>
      <label className="block"><input type="checkbox" checked={checked} required onChange={e => confirm(e.target.checked)} /> He comprobado mi sesión, la identidad y la empresa del destinatario.</label>
      <Button disabled={!checked || add.isPending}>Guardar y revisar borrador</Button>
      {add.isError && <p role="alert">No se pudo guardar. Revisa el enlace /in/, el pack disponible y si el perfil ya existe.</p>}
    </form>}
    <p>En Approvals, aprueba y copia el texto. Envía la invitación personalmente en LinkedIn y registra el envío. Solo cuando veas la aceptación, confírmala en Overview.</p>
    <p className="text-sm text-muted-foreground">Son declaraciones humanas sin verificación automática de LinkedIn. La investigación externa está pendiente.</p>
    {list.data.map(row => <div key={row.id} className="flex items-center justify-between rounded border p-3">
      <div>{row.pack_candidate} · {row.full_name} · {row.company}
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

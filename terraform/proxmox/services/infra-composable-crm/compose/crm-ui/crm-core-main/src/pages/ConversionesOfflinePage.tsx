import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { crmFetch } from "@/lib/crm-session";

type Provider = "google" | "microsoft";
interface Conversion {
  id: string;
  event_name: string;
  conversion_time: string;
  provider: Provider | null;
  conversion_value: string | null;
  currency: string | null;
  status: string;
  reason: string | null;
}
interface Batch {
  id: string;
  provider: Provider;
  created_at: string;
  expires_at: string;
  row_count: number;
  blocked_at: string | null;
  delivery_state: string;
}

const endpoint = "/_svc/v1/conversiones-offline/manual";

async function request(path: string, init?: RequestInit) {
  const response = await crmFetch(endpoint + path, init);
  if (!response.ok) throw new Error("No se pudo completar la operación.");
  return response;
}

function ManualExport() {
  const [provider, setProvider] = useState<Provider>("google");
  const [status, setStatus] = useState("");
  const [action, setAction] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const preview = useQuery({
    queryKey: ["offline-manual-preview", provider],
    queryFn: async (): Promise<{ items: Conversion[] }> =>
      (await request("/preview?provider=" + provider)).json(),
    retry: false,
  });
  const history = useQuery({
    queryKey: ["offline-manual-batches"],
    queryFn: async (): Promise<{ items: Batch[] }> => (await request("/batches")).json(),
    retry: false,
  });
  const rows = (preview.data?.items ?? []).filter(row =>
    (!status || row.status === status) && (!action || row.event_name === action));

  async function download(id: string) {
    const response = await request("/batches/" + id + "/download");
    const file = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = file;
    link.download = "sistenovo-" + id + ".csv";
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(file), 1000);
  }

  async function run(operation: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    try {
      await operation();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "La operación falló.");
    } finally {
      setBusy(false);
    }
  }

  async function recover(id: string) {
    await request("/batches/" + id + "/recover", { method: "POST" });
    await Promise.all([preview.refetch(), history.refetch()]);
    setMessage("Conversiones liberadas. Selecciona de nuevo las filas elegibles para emitir otro lote.");
  }

  async function claim() {
    const response = await request("/batches", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, ids: selected }),
    });
    const batch: { id: string } = await response.json();
    setSelected([]);
    await Promise.all([preview.refetch(), history.refetch()]);
    await download(batch.id);
    setMessage("CSV generado. El lote queda disponible en el historial durante su vigencia.");
  }

  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Exportación manual QA</h2>
      <div className="flex flex-wrap gap-3">
        <label>Proveedor{" "}
          <select value={provider} onChange={event => {
            setProvider(event.target.value === "microsoft" ? "microsoft" : "google");
            setSelected([]);
          }}>
            <option value="google">Google</option><option value="microsoft">Microsoft</option>
          </select>
        </label>
        <label>Estado{" "}
          <select value={status} onChange={event => { setStatus(event.target.value); setSelected([]); }}>
            <option value="">Todos</option><option value="pending">Pendiente</option>
            <option value="excluded">Excluida</option><option value="exported">Exportada</option>
          </select>
        </label>
        <label>Acción{" "}
          <select value={action} onChange={event => { setAction(event.target.value); setSelected([]); }}>
            <option value="">Todas</option><option value="Lead_Qualified">Qualified</option>
            <option value="Lead_Won">Won</option>
          </select>
        </label>
        <Button variant="outline" onClick={() => void preview.refetch()}>Actualizar vista previa</Button>
        <Button disabled={busy || selected.length === 0} onClick={() => void run(claim)}>Generar CSV sintético</Button>
      </div>
      {(preview.isError || history.isError) && <p role="alert">La exportación manual requiere acceso autorizado en QA.</p>}
      {message && <p role="status">{message}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead><tr>{["Seleccionar", "Evento", "Fecha", "Proveedor", "Valor", "Estado", "Motivo"].map(
            column => <th className="p-2" key={column}>{column}</th>)}</tr></thead>
          <tbody>{rows.map(row => <tr key={row.id} className="border-t">
            <td className="p-2"><input type="checkbox" aria-label={"Seleccionar " + row.event_name}
              disabled={row.status !== "pending" || busy || (selected.length >= 100 && !selected.includes(row.id))}
              checked={selected.includes(row.id)} onChange={event => setSelected(current =>
                event.target.checked ? [...current, row.id] : current.filter(id => id !== row.id))} /></td>
            <td>{row.event_name}</td><td>{new Date(row.conversion_time).toLocaleString()}</td>
            <td>{row.provider ?? "—"}</td><td>{row.conversion_value ?? "—"} {row.currency}</td>
            <td>{row.status}</td><td>{row.reason ?? "—"}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <h3 className="font-semibold">Historial de exportaciones</h3>
      <ul className="space-y-2">{history.data?.items.map(batch => <li key={batch.id} className="flex items-center gap-3">
        <span>{new Date(batch.created_at).toLocaleString()} · {batch.provider} · {batch.row_count} · {batch.delivery_state}</span>
        {batch.delivery_state === "expired_undelivered" && <Button variant="outline" disabled={busy}
          onClick={() => void run(() => recover(batch.id))}>Liberar conversiones</Button>}
        <Button variant="outline" disabled={busy || Boolean(batch.blocked_at) || Date.parse(batch.expires_at) <= Date.now()}
          onClick={() => void run(() => download(batch.id))}>Descargar lote</Button>
      </li>)}</ul>
    </section>
  );
}

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { BarChart3, Clock, List } from "lucide-react";
import ConversionesDashboard from "@/components/conversiones/ConversionesDashboard";
import ConversionesCola from "@/components/conversiones/ConversionesCola";
import ConversionesHistorial from "@/components/conversiones/ConversionesHistorial";

export default function ConversionesOfflinePage() {
  return (
    <Tabs defaultValue="dashboard" className="space-y-4">
      <TabsList>
        <TabsTrigger value="manual">Exportación manual</TabsTrigger>
        <TabsTrigger value="dashboard" className="gap-1.5">
          <BarChart3 size={14} /> Dashboard
        </TabsTrigger>
        <TabsTrigger value="cola" className="gap-1.5">
          <Clock size={14} /> Cola de Sincronización
        </TabsTrigger>
        <TabsTrigger value="historial" className="gap-1.5">
          <List size={14} /> Historial
        </TabsTrigger>
      </TabsList>

      <TabsContent value="manual"><ManualExport /></TabsContent>

      <TabsContent value="dashboard">
        <ConversionesDashboard />
      </TabsContent>

      <TabsContent value="cola">
        <ConversionesCola />
      </TabsContent>

      <TabsContent value="historial">
        <ConversionesHistorial />
      </TabsContent>
    </Tabs>
  );
}

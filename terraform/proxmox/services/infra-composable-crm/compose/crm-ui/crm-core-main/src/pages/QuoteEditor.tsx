import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useCreatePresupuesto, usePatchPresupuesto } from "@/hooks/use-api";
import { oportunidades } from "@/lib/api";

const quoteStates = ["Draft", "Sent", "Accepted", "Rejected", "Expired"];

export function QuoteEditor({ quote, onClose }: { quote: Record<string, unknown> | null; onClose: () => void }) {
  const [title, setTitle] = useState(String(quote?.title ?? ""));
  const [amount, setAmount] = useState(String(quote?.quote_value ?? ""));
  const [currency, setCurrency] = useState(String(quote?.currency ?? "EUR"));
  const [status, setStatus] = useState(String(quote?.status ?? "Draft"));
  const [validUntil, setValidUntil] = useState(String(quote?.valid_until ?? "").slice(0, 10));
  const [search, setSearch] = useState("");
  const [opportunity, setOpportunity] = useState("");
  const [error, setError] = useState("");
  const create = useCreatePresupuesto();
  const patch = usePatchPresupuesto();
  const deals = useQuery({
    queryKey: ["quote-editor-opportunities", search],
    queryFn: () => oportunidades.list({ q: search || undefined, limit: 50 }),
    enabled: !quote,
  });
  const selected = deals.data?.items.find(deal => deal.id === opportunity);
  const saving = create.isPending || patch.isPending;

  async function save(event: FormEvent) {
    event.preventDefault();
    setError("");
    const value = Number(amount);
    if (!title.trim() || !amount.length || !Number.isFinite(value) || value < 0 || value > 9999999999.99) {
      setError("Indica un título y un importe válido.");
      return;
    }
    const data = { title: title.trim(), quote_value: value, currency, status, valid_until: validUntil || null };
    try {
      if (quote) {
        await patch.mutateAsync({ id: String(quote.id), data });
      } else {
        if (!selected?.contacto_id) {
          setError("Selecciona una oportunidad vinculada a un contacto.");
          return;
        }
        await create.mutateAsync({ ...data, contacto_id: selected.contacto_id, oportunidad_id: selected.id });
      }
      onClose();
    } catch (reason) {
      setError(reason instanceof Error && reason.message.startsWith("API 403:")
        ? "Tu cuenta no tiene permiso para guardar presupuestos."
        : "No se pudo guardar el presupuesto. Revisa los datos e inténtalo de nuevo.");
    }
  }

  return (
    <Dialog open onOpenChange={open => { if (!open && !saving) onClose(); }}>
      <DialogContent className="max-h-[85dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{quote ? "Editar presupuesto" : "Nuevo presupuesto"}</DialogTitle>
          <DialogDescription>Indica los datos comerciales del presupuesto.</DialogDescription>
        </DialogHeader>
        <form className="space-y-3" onSubmit={save}>
          <fieldset disabled={saving} className="space-y-3">
            {!quote && <>
              <label className="block">Buscar oportunidad
                <input className="block w-full rounded border p-2" value={search} onChange={event => {
                  setSearch(event.target.value);
                  setOpportunity("");
                }} />
              </label>
              <label className="block">Oportunidad
                <select required className="block w-full rounded border p-2" value={opportunity} onChange={event => setOpportunity(event.target.value)}>
                  <option value="">Selecciona una oportunidad con contacto</option>
                  {deals.data?.items.filter(deal => deal.contacto_id).map(deal => (
                    <option key={String(deal.id)} value={String(deal.id)}>{String(deal.deal_name ?? deal.id)}</option>
                  ))}
                </select>
              </label>
              {deals.isPending && <p role="status">Cargando oportunidades…</p>}
              {deals.isError && <p role="alert">No se pudieron cargar las oportunidades.</p>}
            </>}
            <label className="block">Título
              <input required maxLength={255} className="block w-full rounded border p-2" value={title} onChange={event => setTitle(event.target.value)} />
            </label>
            <label className="block">Importe
              <input required type="number" min="0" max="9999999999.99" step="0.01" className="block w-full rounded border p-2" value={amount} onChange={event => setAmount(event.target.value)} />
            </label>
            <label className="block">Moneda
              <select className="block w-full rounded border p-2" value={currency} onChange={event => setCurrency(event.target.value)}>
                <option>EUR</option><option>USD</option>
              </select>
            </label>
            <label className="block">Estado
              <select className="block w-full rounded border p-2" value={status} onChange={event => setStatus(event.target.value)}>
                {quoteStates.map(state => <option key={state}>{state}</option>)}
              </select>
            </label>
            <label className="block">Válido hasta
              <input type="date" className="block rounded border p-2" value={validUntil} onChange={event => setValidUntil(event.target.value)} />
            </label>
            {error && <p role="alert" className="text-destructive">{error}</p>}
            <Button type="submit">{saving ? "Guardando…" : "Guardar presupuesto"}</Button>
          </fieldset>
        </form>
      </DialogContent>
    </Dialog>
  );
}

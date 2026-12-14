import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { manualPilot } from "@/lib/api";
import type { SourcingActionEvent, SourcingApproval, SourcingLead } from "@/lib/linkedin-contracts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { useLSSApproveApproval, useLSSRejectApproval, useLSSReportManualAction } from "@/hooks/use-api";
import { linkedinProfileUrl } from "@/lib/linkedin-presentation";
import { Bot, Check, Copy, ExternalLink, X } from "lucide-react";

interface Props {
  lead: SourcingLead;
  approvals: SourcingApproval[];
}

function label(approval: SourcingApproval) {
  if (approval.approved === null) return "Pendiente";
  return approval.approved ? "Aprobado: acción manual pendiente" : "Rechazado";
}

export default function LeadDetailApprovals({ lead, approvals }: Props) {
  const [selectedId, setSelectedId] = useState(
    (approvals.find((item) => item.approved === null) ?? approvals[0])?.id ?? "",
  );
  const [versions, setVersions] = useState<Record<string, SourcingApproval>>({});
  const [text, setText] = useState("");
  const [reported, setReported] = useState<SourcingActionEvent | null>(null);
  const [copied, setCopied] = useState(false);
  const operationLock = useRef(false);
  const reportAttempt = useRef(globalThis.crypto.randomUUID());
  const [operationPending, setOperationPending] = useState(false);
  const approve = useLSSApproveApproval();
  const reject = useLSSRejectApproval();
  const report = useLSSReportManualAction();
  const base = approvals.find((item) => item.id === selectedId);
  const selected = versions[selectedId] ?? base;
  const pending = selected?.approved === null;
  const busy = operationPending || approve.isPending || reject.isPending || report.isPending;
  const profile = linkedinProfileUrl(lead.linkedin_url);
  const selectedText = selected ? (selected.final_message ?? selected.draft_message) : "";
  const guarded = import.meta.env.VITE_LSS_MANUAL_PILOT === "1" && !!selected?.approved;
  const readiness = useQuery({
    queryKey: ["lss-assisted", selectedId], queryFn: () => manualPilot.ready(selectedId),
    enabled: guarded, retry: false, refetchInterval: 30000,
  });
  const budget = readiness.data?.budget;
  const registered = reported !== null || (guarded && readiness.data?.reported);
  const ready = !registered && (!guarded || (!readiness.isError && readiness.data?.eligible &&
    readiness.data.digest === selected?.final_digest));
  const selectedDigest = selected?.draft_digest;

  useEffect(() => {
    reportAttempt.current = globalThis.crypto.randomUUID();
    setText(selectedText);
    setReported(null);
    setCopied(false);
  }, [selectedId, selectedText, selectedDigest]); // Reset only for another identity/content version.

  if (!selected) {
    return <p className="text-center text-sm text-muted-foreground py-10">No hay propuestas para revisar.</p>;
  }

  function beginOperation() {
    if (operationLock.current || busy) return false;
    operationLock.current = true;
    setOperationPending(true);
    return true;
  }

  function endOperation() {
    operationLock.current = false;
    setOperationPending(false);
  }

  function saveDecision(next: SourcingApproval) {
    setVersions((current) => ({ ...current, [next.id]: next }));
    setText(next.final_message ?? next.draft_message);
  }

  function decide(action: "approve" | "reject") {
    if (!pending || !text.trim() || !beginOperation()) return;
    const data = {
      expected_draft_digest: selected.draft_digest,
      final_message: action === "approve" ? text : null,
      human_note: "Decisión humana desde el workspace LSS",
    };
    const mutation = action === "approve" ? approve : reject;
    mutation.mutate({ id: selected.id, data }, {
      onSuccess: (value) => saveDecision(value as unknown as SourcingApproval),
      onSettled: endOperation,
    });
  }

  function reportManualAction() {
    if (!selected.approved || registered) return;
    if (guarded && !window.confirm("¿Confirmas que ya enviaste personalmente esta invitación en LinkedIn?")) return;
    if (!beginOperation()) return;
    report.mutate({
      linkedin_lead_id: lead.id,
      approval_id: selected.id,
      occurred_at: new Date().toISOString(),
      idempotency_key: `approval:${selected.id}:user-reported:${reportAttempt.current}`,
      correlation_id: globalThis.crypto.randomUUID(),
      notes: "Acción manual declarada por el usuario; sin verificación externa",
    }, { onSuccess: setReported, onSettled: endOperation });
  }

  async function copyApproved() {
    if (!selected.approved || !ready || !beginOperation()) return;
    try {
      if (guarded) {
        const check = await readiness.refetch();
        if (check.isError || !check.data?.eligible || check.data.digest !== selected.final_digest) return;
      }
      await navigator.clipboard.writeText(selected.final_message ?? text);
      setCopied(true);
    } catch {
      setCopied(false);
    } finally { endOperation(); }
  }

  const error = approve.error ?? reject.error ?? report.error;

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <label htmlFor="approval-version" className="text-xs font-medium">Propuesta para revisar</label>
        <select
          id="approval-version"
          className="w-full rounded-md border bg-background p-2 text-sm"
          value={selectedId}
          onChange={(event) => setSelectedId(event.target.value)}
          disabled={busy}
        >
          {approvals.map((item) => (
            <option key={item.id} value={item.id}>
              {new Date(item.created_at).toLocaleString("es-ES")} — {label(versions[item.id] ?? item)}
            </option>
          ))}
        </select>
      </div>

      <Card>
        <CardContent className="p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h4 className="text-xs font-semibold uppercase tracking-wider">Evidencia de la propuesta</h4>
            <Badge variant={pending ? "default" : selected.approved ? "secondary" : "destructive"}>
              {label(selected)}
            </Badge>
          </div>
          <p className="text-sm">{[lead.title, lead.company, lead.location].filter(Boolean).join(" · ")}</p>
          <p className="text-xs text-muted-foreground">Pack: {lead.pack_candidate ?? "Sin clasificar"}</p>
          {selected.ai_rationale && (
            <div className="flex items-start gap-2 text-xs text-muted-foreground">
              <Bot size={14} className="shrink-0 mt-0.5" />
              <p>{selected.ai_rationale}</p>
            </div>
          )}
          <p className="text-[11px] text-muted-foreground">
            Versión de contenido: {selected.draft_digest.slice(0, 12)}…
          </p>
        </CardContent>
      </Card>

      <div className="space-y-2">
        <label htmlFor="final-message" className="text-xs font-medium">Texto final para revisión humana</label>
        <Textarea
          id="final-message"
          value={text}
          onChange={(event) => { setText(event.target.value); setCopied(false); }}
          readOnly={!pending}
          maxLength={4000}
          rows={7}
        />
        <p className="text-xs text-muted-foreground">
          Aprobar no envía nada: deja la propuesta en AWAITING_MANUAL_ACTION.
        </p>
      </div>

      {pending && (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" disabled={busy || !text.trim()} onClick={() => decide("approve")}>
            <Check size={14} className="mr-1" /> Aprobar contenido exacto
          </Button>
          <Button size="sm" variant="destructive" disabled={busy} onClick={() => decide("reject")}>
            <X size={14} className="mr-1" /> Rechazar
          </Button>
        </div>
      )}

      {selected.approved && (
        <div className="space-y-3 rounded-md border p-3">
          {guarded && budget && <p className="text-sm">
            Hoy {budget.sent_today}/{budget.cap} · Semana {budget.sent_week}/{budget.weekly_cap} · Lunes a viernes, hora de Madrid
          </p>}
          {registered ? <p>Envío ya registrado. No repitas la invitación.</p> :
            guarded && !ready ? <p role="status">{readiness.isLoading ? "Comprobando disponibilidad…" :
              !budget?.weekday && budget ? "Envío bloqueado durante el fin de semana." :
              "Envío bloqueado. Comprueba el cupo, la autorización y el estado del contacto."}</p> :
              <p>Comprueba tu cuenta y que no exista una invitación pendiente. Copia el texto y abre el perfil para enviarlo personalmente.</p>}
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" disabled={busy || !ready} onClick={copyApproved}>
              <Copy size={14} className="mr-1" /> {copied ? "Texto copiado" : "Copiar texto aprobado"}
            </Button>
            {profile && ready && (
              <Button size="sm" variant="outline" asChild>
                <a href={profile} target="_blank" rel="noopener noreferrer">
                  <ExternalLink size={14} className="mr-1" /> Abrir perfil
                </a>
              </Button>
            )}
          </div>
          <Button size="sm" disabled={busy || !!registered || (guarded && !readiness.data?.digest)} onClick={reportManualAction}>
            {guarded ? "Ya envié la invitación" : "Registrar acción realizada"}
          </Button>
          <p className="text-xs text-muted-foreground">
            El registro declara una acción del usuario; nunca acredita entrega externa.
          </p>
        </div>
      )}

      {reported && (
        <p role="status" className="text-xs text-emerald-700 dark:text-emerald-300">
          Acción registrada como {reported.source}/{reported.verification_status}.
        </p>
      )}
      {error && <p role="alert" className="text-sm text-destructive">{error.message}</p>}
    </div>
  );
}

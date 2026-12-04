const labels = {
  NONE: "Sin atribución V1",
  VERIFIED: "Consentimiento verificado",
  AMBIGUOUS: "Proveedor ambiguo · excluido",
  EXPIRED: "Atribución vencida",
  REDACTED: "Atribución retirada",
  NOT_VERIFIABLE: "Consentimiento no verificable",
};

const touches = {
  first_touch: "Primer toque",
  last_touch: "Último no directo",
  last_paid_touch: "Último pagado",
};

export default function SubmissionAttribution({ value }: { value: unknown }) {
  if (!value || typeof value !== "object") return null;
  const snapshot = value as Record<string, unknown>;
  const status = labels[snapshot.status as keyof typeof labels];
  if (!status) return null;
  return (
    <section className="space-y-2 rounded-md border p-3 text-sm" aria-label="Atribución publicitaria V1">
      <h3 className="font-semibold">Atribución publicitaria V1</h3>
      <p>{status}{snapshot.partially_redacted && snapshot.status !== "REDACTED" ? " · Datos redactados" : ""}</p>
      <p className="break-all text-xs text-muted-foreground">Formulario {String(snapshot.formulario_id)}</p>
      <dl className="grid gap-2 sm:grid-cols-3">
        {Object.entries(touches).map(([field, label]) => {
          const touch = snapshot[field] as Record<string, unknown> | undefined;
          if (!touch) return null;
          return (
            <div key={field}>
              <dt className="font-medium">{label}</dt>
              <dd>{String(touch.provider ?? touch.acquisition)}</dd>
              {touch.utm_campaign ? <dd>Campaña {String(touch.utm_campaign)}</dd> : null}
              {touch.utm_source || touch.utm_medium
                ? <dd>{String(touch.utm_source ?? "—")} / {String(touch.utm_medium ?? "—")}</dd>
                : null}
              <dd className="text-xs">Captura {String(touch.captured_at)}</dd>
              <dd className="text-xs">Caduca {String(touch.expires_at)}</dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}

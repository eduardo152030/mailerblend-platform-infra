import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { lssLifecycle } from "@/lib/api";

export default function LeadQualification({ id }: { id: string }) {
  const cache = useQueryClient();
  const queryKey = ["lss-lifecycle", id];
  const { data, isError } = useQuery({ queryKey, queryFn: () => lssLifecycle.get(id), retry: false });
  const decision = useMutation({
    mutationFn: (change: { dimension: "relationship" | "qualification"; state: string; version: number }) =>
      lssLifecycle.decide(id, change.version, change.dimension, change.state),
    onSettled: () => cache.invalidateQueries({ queryKey }),
  });
  if (isError) return <p>Estado comercial no disponible para este lead.</p>;
  if (!data) return null;
  const replied = data.relationship_status === "REPLIED";
  const sent = ["USER_REPORTED_SENT", "EXTERNALLY_VERIFIED_SENT"].includes(data.manual_action_status);
  function option(label: string, dimension: "relationship" | "qualification", state: string) {
    return <Button size="sm" variant="outline" disabled={decision.isPending} onClick={() => {
      if (data && window.confirm(`¿Confirmas este resultado real? ${label}`))
        decision.mutate({ dimension, state, version: data.version });
    }}>{label}</Button>;
  }
  return <section className="mb-5 space-y-2 rounded-md border p-3 text-sm">
    <h4 className="font-semibold">Cualificación comercial</h4>
    <p>{data.relationship_status} · {data.qualification_status}</p>
    {!replied && <p>La IA propone una hipótesis. Para cualificar hace falta una respuesta real.</p>}
    <div className="flex flex-wrap gap-2">
      {sent && data.relationship_status === "NONE" && option("Aceptó la invitación", "relationship", "ACCEPTED")}
      {data.relationship_status === "ACCEPTED" && option("Respondió", "relationship", "REPLIED")}
      {replied && data.qualification_status === "UNQUALIFIED" && option("Cualificar", "qualification", "QUALIFIED")}
      {data.qualification_status === "DISQUALIFIED" ? option("Reabrir", "qualification", "UNQUALIFIED")
        : option("Descartar", "qualification", "DISQUALIFIED")}
    </div>
    {decision.isError && <p role="alert">No se pudo registrar la decisión. Comprueba permisos y estado.</p>}
  </section>;
}

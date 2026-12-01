import { useQuery } from "@tanstack/react-query";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { formEntries, type FormQualification } from "@/lib/api";

const reasons: Record<string, string> = {
  gdpr_consent: "Consentimiento declarado",
  company_name: "Indicó la empresa",
  decision_maker: "Cargo con capacidad de decisión",
  service_intent_high: "Servicio con intención alta",
  service_intent_mid: "Servicio con intención media",
  service_intent_low: "Servicio con intención inicial",
  message_detail: "Detalle en el mensaje",
  click_id_present: "Identificador de clic publicitario",
  urgencia: "Plazo indicado",
};

const actions: Record<string, string> = {
  BOOK_MEETING: "Proponer una reunión",
  FOLLOW_UP: "Hacer seguimiento",
  NO_ACTION: "Sin acción inmediata",
};

const answers = {
  servicio_relacionado: "Servicio",
  como_nos_conociste: "Procedencia",
  tipo_solucion: "Tipo de solución",
  situacion_infraestructura: "Situación de infraestructura",
  problema_fiabilidad: "Problema de fiabilidad",
  parte_infraestructura: "Infraestructura que necesita gestionar",
  herramientas_conectar: "Herramientas que desea conectar",
  tipo_soporte: "Tipo de soporte",
  urgencia: "Plazo",
  mensaje: "Mensaje",
};

function Evaluation({ value }: { value: FormQualification }) {
  return (
    <>
      <dl className="grid gap-1">
        <div><dt className="inline font-medium">Puntuación </dt><dd className="inline">{value.score} puntos</dd></div>
        <div><dt className="inline font-medium">Clasificación </dt><dd className="inline">{value.lead_tag}</dd></div>
        <div><dt className="inline font-medium">Prioridad </dt><dd className="inline">{value.prioridad}</dd></div>
        <div><dt className="inline font-medium">Probabilidad estimada </dt><dd className="inline">{value.probabilidad}%</dd></div>
        <div><dt className="inline font-medium">Próxima acción sugerida </dt><dd className="inline">{actions[value.next_action] ?? value.next_action}</dd></div>
      </dl>
      <h4 className="mt-2 font-medium">Motivos y puntos</h4>
      <ul className="list-disc pl-5">
        {Object.entries(value.breakdown).map(([reason, points]) => (
          <li key={reason}>{reasons[reason] ?? reason} · {points} puntos</li>
        ))}
      </ul>
      <p className="text-sm text-muted-foreground">{new Date(value.calculated_at).toLocaleString("es-ES")} · {value.policy_version}</p>
    </>
  );
}

export function FormQualificationDialog({ id, onClose }: { id: string; onClose: () => void }) {
  const { data, isPending, isError } = useQuery({
    queryKey: ["form-entries-detail", id],
    queryFn: () => formEntries.detail(id),
  });

  return (
    <Dialog open onOpenChange={open => { if (!open) onClose(); }}>
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Detalle del formulario</DialogTitle>
          <DialogDescription>Respuestas y evaluaciones registradas para este envío.</DialogDescription>
        </DialogHeader>
        {isPending && <p role="status">Cargando detalle…</p>}
        {isError && <p role="alert">No se pudo cargar el detalle del formulario.</p>}
        {data && (
          <>
            <section>
              <h3 className="font-semibold">Cualificación de este formulario</h3>
              {data.qualification ? <Evaluation value={data.qualification} /> : <p>Este envío no tiene una evaluación registrada.</p>}
            </section>
            <section>
              <h3 className="font-semibold">Última cualificación del contacto</h3>
              {data.latest_contact_qualification ? <Evaluation value={data.latest_contact_qualification} /> : <p>Sin evaluación registrada para el contacto.</p>}
            </section>
            <section>
              <h3 className="font-semibold">Historial de evaluaciones del contacto</h3>
              {data.evaluations.length === 0 && <p>Sin evaluaciones anteriores.</p>}
              {data.evaluations.map(value => (
                <details key={value.formulario_id} className="border-b py-2">
                  <summary className="cursor-pointer">
                    {new Date(value.calculated_at).toLocaleString("es-ES")} · {value.lead_tag} · {value.score} puntos
                    {value.formulario_id === id && " · Este formulario"}
                  </summary>
                  <Evaluation value={value} />
                </details>
              ))}
            </section>
            <section>
              <h3 className="font-semibold">Respuestas del formulario</h3>
              <dl className="grid gap-2">
                {Object.entries(answers).map(([field, label]) => {
                  const value = data.submission[field];
                  return value && <div key={field}><dt className="font-medium">{label}</dt><dd className="whitespace-pre-wrap break-words">{value}</dd></div>;
                })}
              </dl>
            </section>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

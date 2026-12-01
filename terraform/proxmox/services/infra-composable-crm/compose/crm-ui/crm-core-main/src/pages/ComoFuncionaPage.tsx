import { useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import diagram from "@/assets/manual/flujo-formulario.svg";
import architecture from "@/assets/manual/arquitectura.svg";

const sections = [
  ["introduccion", "Introducción"],
  ["arquitectura", "Arquitectura de captación"],
  ["formulario", "Formulario web"],
  ["scoring", "Lead Scoring"],
  ["funnel", "Funnel comercial"],
  ["modulos", "Guía de los once módulos"],
  ["automatizaciones", "Automatizaciones y notificaciones"],
  ["ejemplos", "Ejemplos comerciales"],
  ["preguntas", "Preguntas frecuentes"],
];

function ManualDiagram({ src, title, alt, adaptDark = false }: {
  src: string; title: string; alt: string; adaptDark?: boolean;
}) {
  const [zoom, setZoom] = useState(false);
  const theme = adaptDark ? "dark:invert dark:hue-rotate-180" : "";
  return (
    <figure className="min-w-0 w-full rounded-lg border bg-background p-3 sm:p-4">
      <img src={src} alt={alt} className={`mx-auto block h-auto max-h-80 w-auto max-w-full object-contain ${theme}`} />
      <figcaption className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm font-medium">
        <span>{title}</span>
        <Dialog onOpenChange={open => { if (!open) setZoom(false); }}>
          <DialogTrigger asChild><Button variant="outline" size="sm" aria-label={`Ampliar ${title}`}>Ampliar</Button></DialogTrigger>
          <DialogContent className="w-[calc(100%_-_1rem)] max-w-5xl min-w-0">
            <DialogHeader>
              <DialogTitle>{title}</DialogTitle>
              <DialogDescription>Usa el zoom para leer el detalle del diagrama.</DialogDescription>
            </DialogHeader>
            <Button className="w-fit" variant="outline" size="sm" aria-pressed={zoom} onClick={() => setZoom(value => !value)}>
              {zoom ? "Ajustar al ancho" : "Zoom al 200 %"}
            </Button>
            <div className="min-w-0 max-h-[60dvh] overflow-auto rounded-md border p-2" tabIndex={0} aria-label="Vista del diagrama">
              <img src={src} alt={alt} className={`block h-auto ${zoom ? "w-[200%] max-w-none" : "mx-auto w-full max-w-[52rem]"} ${theme}`} />
            </div>
          </DialogContent>
        </Dialog>
      </figcaption>
    </figure>
  );
}

const scoring = [
  ["Consentimiento", "+5"],
  ["Empresa declarada", "+5"],
  ["Cargo decisor", "+15"],
  ["Cloud, DevOps u observabilidad", "+20"],
  ["Infraestructura, automatización u outsourcing", "+15"],
  ["Desarrollo", "+10"],
  ["Mensaje de 80 a 199 caracteres", "+10"],
  ["Mensaje de 200 caracteres o más", "+20"],
  ["Identificador de clic", "+10"],
  ["Inicio inmediato / este mes / próximos 2–3 meses", "+20 / +15 / +5"],
];

const modules = [
  ["Dashboard", "/dashboard", "Revisa los indicadores y abre la lista correspondiente antes de actuar sobre un caso."],
  ["Contactos", "/contactos", "Busca por nombre, correo o empresa. Abre el detalle y contrasta sus formularios, oportunidades e historial. Con permiso de escritura puedes crear un contacto o editar sus datos básicos."],
  ["Oportunidades", "/oportunidades", "Filtra por estado, clasificación o prioridad. Abre un caso, revisa su próxima acción y actualiza la etapa al confirmar un avance."],
  ["Pendientes", "/pendientes", "Crea una tarea con título, plazo y vínculo al contacto o a la oportunidad. Filtra por estado para ver qué queda por hacer. Marca la tarea como completada después de ejecutarla. El recordatorio guarda una fecha programada. Para el aviso al comercial, el transporte automático sigue pendiente."],
  ["Presupuestos", "/presupuestos", "Busca por título y filtra por estado. Comprueba importe y vigencia. Con permiso de edición, abre Nuevo presupuesto, busca la oportunidad vinculada al contacto y guarda título, importe, moneda y estado. Usa Editar para actualizar un presupuesto existente."],
  ["UTM", "/utm", "Abre Registros UTM y consulta el detalle de una atribución. Busca la fuente, campaña y plataforma. Un formulario puede carecer de atribución."],
  ["Formularios web", "/formulario_web", "Localiza el envío en el listado y abre Ver cualificación. Compara los puntos de ese formulario con la última evaluación del contacto. Un envío anterior a la captura de evaluaciones puede carecer de puntuación registrada."],
  ["Facturas", "/facturas", "Consulta los registros disponibles con su número, importe, estado y vencimiento. Esta pantalla es de consulta. Si falta una factura, comprueba el origen de emisión con el responsable de facturación."],
  ["Historial", "/historial", "Revisa los eventos que quedan registrados al entrar una solicitud o cambiar una oportunidad. Para seguir un caso concreto, abre el historial vinculado desde el contacto."],
  ["Conversiones", "/conversiones", "Abre Cola de Sincronización o Historial, filtra por plataforma y estado y consulta el detalle. Un registro PENDING acredita que está en cola. Solo una confirmación de entrega permite darlo por remitido."],
  ["Configuración de notificaciones", "/configuracion/notificaciones", "Un administrador puede activar los avisos de alta de contacto y guardar un destinatario por línea. La lista comercial de formularios se administra por separado."],
];

export default function ComoFuncionaPage() {
  return (
    <article aria-labelledby="manual-title" className="mx-auto w-full min-w-0 max-w-5xl space-y-6 break-words">
      <header id="introduccion" className="scroll-mt-4">
        <h1 id="manual-title" className="text-2xl font-bold tracking-tight">Cómo funciona</h1>
        <p className="mt-1 text-sm text-muted-foreground">Introducción al recorrido de una solicitud, desde la web hasta el seguimiento comercial.</p>
      </header>
      <nav aria-label="Contenido del manual" className="grid min-w-0 grid-cols-1 gap-1 rounded-lg border bg-card p-2 sm:grid-cols-2 lg:grid-cols-3">
        {sections.map(([id, title]) => (
          <a key={id} href={`#${id}`} className="min-w-0 rounded px-2 py-1.5 text-sm text-primary hover:bg-muted focus-visible:outline focus-visible:outline-2">{title}</a>
        ))}
      </nav>
      <Card id="arquitectura" className="scroll-mt-4">
        <CardHeader><CardTitle>Arquitectura de captación</CardTitle></CardHeader>
        <CardContent className="min-w-0">
          <ManualDiagram src={architecture} title="Arquitectura de captación" alt="La web entrega el formulario al gateway y a Lambda. CRMAPI guarda la solicitud en PostgreSQL. El CRM y el worker de avisos utilizan los registros guardados." />
        </CardContent>
      </Card>
      <Card id="formulario" className="scroll-mt-4">
        <CardHeader><CardTitle>Formulario web</CardTitle></CardHeader>
        <CardContent className="min-w-0 space-y-3 text-sm">
          <p>La web pregunta por el tipo de solución en Desarrollo, la situación de infraestructura en Cloud, el problema de fiabilidad en SRE, la parte que necesita gestionar en Infraestructura, las herramientas en Automatización o el tipo de soporte en Soporte. CRMAPI guarda las respuestas, vincula el contacto, calcula la cualificación y registra los eventos.</p>
          <ManualDiagram src={diagram} title="Flujo del formulario" alt="La solicitud queda vinculada al contacto. Si genera una oportunidad, se revisa su próxima acción." adaptDark />
          <Link to="/formulario_web" className="font-medium text-primary hover:underline">Abrir Formularios web</Link>
        </CardContent>
      </Card>
      <Card id="scoring" className="scroll-mt-4">
        <CardHeader><CardTitle>Lead Scoring</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm">CRMAPI suma las señales al recibir el formulario y determina la prioridad y la próxima acción.</p>
          <table className="w-full text-left text-sm">
            <thead><tr className="border-b"><th scope="col" className="py-2">Señal</th><th scope="col">Puntos</th></tr></thead>
            <tbody>{scoring.map(([label, points]) => (
              <tr key={label} className="border-b"><th scope="row" className="py-2 pr-3 font-normal">{label}</th><td>{points}</td></tr>
            ))}</tbody>
          </table>
          <p className="text-sm">Por debajo de 20, Unqualified y prioridad baja. Desde 20, Cold y prioridad media. Desde 35, Warm y prioridad media. Desde 55, Hot y prioridad alta.</p>
          <p className="text-sm">Warm o Hot pasa a Qualified si hay un identificador de clic o el mensaje tiene al menos 250 caracteres. Qualified es prioridad alta.</p>
          <p className="text-sm">Ejemplo. Consentimiento, empresa, Cloud y DevOps, inicio inmediato y un mensaje de 210 caracteres suman 70 puntos. El caso queda Hot y su próxima acción es concertar una reunión.</p>
        </CardContent>
      </Card>
      <Card id="funnel" className="scroll-mt-4">
        <CardHeader><CardTitle>Funnel comercial</CardTitle></CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p>Tras recibir un formulario, revisa el contacto y la oportunidad vinculados. Una solicitud Unqualified puede quedar sin oportunidad.</p>
          <p>La próxima acción y la probabilidad estimada orientan el seguimiento. En Warm, Hot o Qualified, un inicio inmediato o durante este mes eleva la prioridad y recomienda proponer una reunión, con estimación del 75%.</p>
        </CardContent>
      </Card>
      <Card id="modulos" className="scroll-mt-4">
        <CardHeader><CardTitle>Guía de los once módulos</CardTitle></CardHeader>
        <CardContent>
          <p className="mb-3 text-sm text-muted-foreground">Las operaciones de escritura requieren permiso. Si la sección no aparece en el menú, consulta al administrador del CRM.</p>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            {modules.map(([name, path, description]) => (
              <div key={name}>
                <dt className="font-medium"><Link to={path} className="text-primary hover:underline">{name}</Link></dt>
                <dd>{description}</dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
      <Card id="automatizaciones" className="scroll-mt-4">
        <CardHeader><CardTitle>Automatizaciones y notificaciones</CardTitle></CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p>El worker tramita los avisos del formulario. El aviso de alta de contacto tiene preferencias independientes. La tarea guarda su fecha programada de recordatorio; el transporte automático sigue pendiente.</p>
          <p>Al cambiar una oportunidad a Qualified o Ganado, el CRM puede registrar una conversión pendiente. Consulta su detalle en Conversiones. El estado pendiente indica que está en cola.</p>
        </CardContent>
      </Card>
      <Card id="ejemplos" className="scroll-mt-4">
        <CardHeader><CardTitle>Ejemplos comerciales</CardTitle></CardHeader>
        <CardContent className="text-sm">
          <ol className="list-decimal space-y-2 pl-5">
            <li>Acme QA solicita Cloud y DevOps. Abre Formularios web y revisa respuestas y plazo.</li>
            <li>Busca Acme QA en Contactos, abre la oportunidad vinculada y contrasta el estado con el Historial.</li>
            <li>Si la recomendación es concertar una reunión, registra un pendiente. Tras la conversación, actualiza la oportunidad.</li>
            <li>Cuando corresponda, crea un presupuesto para esa oportunidad y mantén su estado actualizado. Marca Ganado al confirmar la venta.</li>
          </ol>
        </CardContent>
      </Card>
      <Card id="preguntas" className="scroll-mt-4">
        <CardHeader><CardTitle>Preguntas frecuentes</CardTitle></CardHeader>
        <CardContent className="space-y-4 text-sm">
          <div><h3 className="font-medium">¿Por qué la solicitud no tiene oportunidad?</h3><p>Una solicitud Unqualified queda vinculada al contacto. Puedes consultar el formulario aunque no se genere una oportunidad.</p></div>
          <div><h3 className="font-medium">¿Por qué no veo la procedencia?</h3><p>La procedencia es opcional. Si el visitante no la indica, el registro queda sin valor.</p></div>
          <div><h3 className="font-medium">¿Qué ocurre si falta atribución?</h3><p>UTM muestra la información de campaña disponible. Una solicitud puede guardarse sin parámetros de campaña.</p></div>
          <div><h3 className="font-medium">¿Cuándo se envía un aviso?</h3><p>Tras guardar un formulario, el worker envía un aviso por cada persona de la lista comercial. Si el mismo envío se reintenta, conserva las entregas originales. El aviso de alta de contacto usa preferencias independientes.</p></div>
        </CardContent>
      </Card>
    </article>
  );
}

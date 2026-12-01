import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import diagram from "@/assets/manual/flujo-formulario.svg";
import architecture from "@/assets/manual/arquitectura.svg";

const guides = [
  {
    id: "formularios",
    title: "Consultar una solicitud",
    route: "/formulario_web",
    module: "Formularios web",
    steps: [
      "Abre Formularios web y localiza la solicitud por su contenido o por el contacto.",
      "Revisa el mensaje, las respuestas sobre el servicio y la procedencia cuando esté disponible.",
    ],
  },
  {
    id: "contactos",
    title: "Localizar al contacto",
    route: "/contactos",
    module: "Contactos",
    steps: ["Busca por nombre, email o empresa.", "Abre el contacto para consultar su información y registros vinculados."],
  },
  {
    id: "oportunidades",
    title: "Dar seguimiento a una oportunidad",
    route: "/oportunidades",
    module: "Oportunidades",
    steps: [
      "Busca la oportunidad del contacto y revisa su estado y prioridad.",
      "Consulta la próxima acción antes de contactar con el cliente.",
    ],
  },
];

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
  ["Dashboard", "Reúne indicadores y accesos según los permisos."],
  ["Contactos", "Localiza a una persona o empresa y consulta su actividad vinculada."],
  ["Oportunidades", "Organiza el seguimiento comercial y la próxima acción."],
  ["Pendientes", "Registra tareas y revisa cuáles siguen abiertas."],
  ["Presupuestos", "Consulta las propuestas y su estado."],
  ["UTM", "Consulta la atribución de campaña cuando está disponible."],
  ["Formularios web", "Revisa las solicitudes y respuestas que llegaron desde la web."],
  ["Facturas", "Consulta los registros de facturación disponibles en ese espacio."],
  ["Historial", "Revisa la actividad registrada del contacto o de la oportunidad."],
  ["Conversiones", "Consulta el seguimiento de conversiones según el acceso y la configuración."],
  ["Configuración de notificaciones", "Administra las preferencias de avisos de alta de contacto con el permiso correspondiente. La lista comercial del formulario se administra por separado."],
];

export default function ComoFuncionaPage() {
  return (
    <section aria-labelledby="manual-title" className="space-y-6">
      <header>
        <h1 id="manual-title" className="text-2xl font-bold tracking-tight">Cómo funciona</h1>
        <p className="mt-1 text-sm text-muted-foreground">Sigue una solicitud desde el formulario hasta el CRM.</p>
      </header>
      <nav aria-label="Contenido del manual" className="flex flex-wrap gap-x-4 gap-y-2">
        {guides.map((guide) => (
          <a key={guide.id} className="text-sm text-primary hover:underline" href={"#" + guide.id}>{guide.module}</a>
        ))}
        <a className="text-sm text-primary hover:underline" href="#scoring">Cualificación</a>
        <a className="text-sm text-primary hover:underline" href="#modulos">Módulos</a>
        <a className="text-sm text-primary hover:underline" href="#funnel">Funnel y seguimiento</a>
        <a className="text-sm text-primary hover:underline" href="#preguntas">Preguntas frecuentes</a>
      </nav>
      <figure className="max-w-3xl rounded-lg border bg-background p-4">
        <figcaption className="mb-3 text-sm font-medium">Arquitectura de captación</figcaption>
        <img src={architecture} alt="La web entrega el formulario al gateway y a Lambda. CRMAPI guarda la solicitud en PostgreSQL. El CRM y el worker de avisos utilizan los registros guardados." />
      </figure>
      <figure className="max-w-xl rounded-lg border bg-background p-4">
        <img src={diagram} alt="La solicitud se guarda y vincula al contacto. Cuando genera una oportunidad, se revisa su próxima acción." />
      </figure>
      {guides.map((guide) => (
        <Card key={guide.id} id={guide.id} className="scroll-mt-4">
          <CardHeader><CardTitle>{guide.title}</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <ol className="list-decimal space-y-2 pl-5 text-sm">
              {guide.steps.map((step) => <li key={step}>{step}</li>)}
            </ol>
            <Link to={guide.route} className="text-sm font-medium text-primary hover:underline">Abrir {guide.module}</Link>
          </CardContent>
        </Card>
      ))}
      <Card id="scoring" className="scroll-mt-4">
        <CardHeader><CardTitle>Cómo se cualifica una solicitud</CardTitle></CardHeader>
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
      <Card id="modulos" className="scroll-mt-4">
        <CardHeader><CardTitle>Propósito de los módulos</CardTitle></CardHeader>
        <CardContent>
          <p className="mb-3 text-sm text-muted-foreground">La disponibilidad depende del espacio y de tus permisos. La auditoría de las operaciones de cada módulo sigue en curso.</p>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            {modules.map(([name, description]) => <div key={name}><dt className="font-medium">{name}</dt><dd>{description}</dd></div>)}
          </dl>
        </CardContent>
      </Card>
      <Card id="funnel" className="scroll-mt-4">
        <CardHeader><CardTitle>Del formulario al cierre comercial</CardTitle></CardHeader>
        <CardContent className="space-y-4 text-sm">
          <h3 className="font-medium">Acciones automáticas</h3>
          <p>La web pregunta por el tipo de solución en Desarrollo, la situación de infraestructura en Cloud, el problema de fiabilidad en SRE, la parte que necesita gestionar en Infraestructura, las herramientas en Automatización o el tipo de soporte en Soporte. CRMAPI guarda las respuestas, vincula el contacto, calcula la cualificación y registra los eventos. Una solicitud Unqualified puede quedar sin oportunidad.</p>
          <h3 className="font-medium">Recomendación del CRM</h3>
          <p>La próxima acción y la probabilidad estimada orientan el seguimiento. En Warm, Hot o Qualified, un inicio inmediato o durante este mes eleva la prioridad y recomienda proponer una reunión, con estimación del 75%.</p>
          <h3 className="font-medium">Trabajo del comercial · Ejemplo sintético</h3>
          <ol className="list-decimal space-y-2 pl-5">
            <li>Acme QA solicita Cloud y DevOps y explica su necesidad. Abre Formularios web y revisa sus respuestas y el plazo.</li>
            <li>Busca Acme QA en Contactos, abre la oportunidad vinculada y contrasta el estado con el Historial.</li>
            <li>Si la recomendación es concertar una reunión, registra un pendiente de seguimiento. Tras la conversación, actualiza el estado de la oportunidad.</li>
            <li>Consulta el presupuesto y su estado. Marca la oportunidad como Ganado cuando se confirme la venta y consulta Facturas cuando exista el registro correspondiente.</li>
          </ol>
          <h3 className="font-medium">Atribución y conversiones</h3>
          <p>Consulta UTM para identificar campaña, fuente y candidatura de atribución. Al cambiar una oportunidad a Qualified o Ganado, el CRM puede crear una conversión pendiente si tiene plataforma e identificador de clic. El panel de Conversiones permite consultar los registros y su estado. Pendiente indica que el registro está en cola. Comprueba el estado antes de dar por confirmada la entrega.</p>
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
    </section>
  );
}

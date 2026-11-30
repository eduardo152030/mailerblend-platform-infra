import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import diagram from "@/assets/manual/flujo-formulario.svg";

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

export default function ComoFuncionaPage() {
  return (
    <main className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Cómo funciona</h1>
        <p className="mt-1 text-sm text-muted-foreground">Sigue una solicitud desde el formulario hasta el CRM.</p>
      </header>
      <nav aria-label="Contenido del manual" className="flex flex-wrap gap-x-4 gap-y-2">
        {guides.map((guide) => (
          <a key={guide.id} className="text-sm text-primary hover:underline" href={"#" + guide.id}>{guide.module}</a>
        ))}
      </nav>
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
    </main>
  );
}

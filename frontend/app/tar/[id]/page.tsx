import { AlertTriangle, ArrowLeft, Eye, Ruler, Sparkles } from "lucide-react";
import Link from "next/link";
import type { Metadata } from "next";
import { TemplateEditor } from "./TemplateEditor";
import {
  API_BASE_URL,
  eyeDistanceLabelByValue,
  eyeShapeLabelByValue,
  stylingLabelByValue,
  type LashmapTemplate,
} from "@/lib/lashmaps";

export const metadata: Metadata = {
  title: "Fő sablon szerkesztése",
};

type TemplateEditorPageProps = {
  params: Promise<{
    id: string;
  }>;
};

export default async function TemplateEditorPage({
  params,
}: TemplateEditorPageProps) {
  const { id } = await params;
  const result = await fetchLashmapTemplate(id);

  if (result.template === null) {
    return (
      <main className="admin-shell template-shell" aria-labelledby="template-editor-title">
        <header className="admin-header">
          <Link className="admin-back-link" href="/tar" aria-label="Vissza a sablontárba">
            <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
          </Link>
          <div>
            <p className="eyebrow">Fő sablon</p>
            <h1 id="template-editor-title">Sablon szerkesztése</h1>
          </div>
        </header>

        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Nem sikerült betölteni</h2>
          <p>{result.error}</p>
        </section>
      </main>
    );
  }

  const template = result.template;

  return (
    <main className="admin-shell template-shell" aria-labelledby="template-editor-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/tar" aria-label="Vissza a sablontárba">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Fő sablon</p>
          <h1 id="template-editor-title">{template.name}</h1>
        </div>
        <div className="admin-count" aria-label="Főzónák">
          <strong>{template.zones.length}</strong>
          <span>zóna</span>
        </div>
      </header>

      <div className="lashmap-summary-strip template-editor-summary">
        <span>
          <Sparkles aria-hidden="true" size={15} strokeWidth={1.9} />
          {stylingLabelByValue[template.styling_type]}
        </span>
        <span>
          <Eye aria-hidden="true" size={15} strokeWidth={1.9} />
          {eyeShapeLabelByValue[template.eye_shape_type]}
        </span>
        <span>
          <Ruler aria-hidden="true" size={15} strokeWidth={1.9} />
          {eyeDistanceLabelByValue[template.eye_distance_type]}
        </span>
      </div>

      <TemplateEditor initialTemplate={template} />
    </main>
  );
}

async function fetchLashmapTemplate(
  id: string,
): Promise<{ template: LashmapTemplate; error: null } | { template: null; error: string }> {
  try {
    const response = await fetch(new URL(`/templates/lashmaps/${id}`, API_BASE_URL), {
      cache: "no-store",
    });
    if (!response.ok) {
      return {
        template: null,
        error: `API válasz: ${response.status}`,
      };
    }
    const template = (await response.json()) as LashmapTemplate;
    return { template, error: null };
  } catch {
    return {
      template: null,
      error: "A FastAPI backend jelenleg nem válaszol.",
    };
  }
}

import { ArrowLeft, Camera, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { EyePhotoAnalysisForm } from "./EyePhotoAnalysisForm";
import { EyePhotoValidationReport } from "./EyePhotoValidationReport";

export const metadata: Metadata = {
  title: "Elemzés",
};

export default function AnalysisPage() {
  return (
    <main className="admin-shell analysis-shell" aria-labelledby="analysis-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/" aria-label="Vissza a dashboardra">
          <ArrowLeft aria-hidden="true" size={21} strokeWidth={2} />
        </Link>
        <div>
          <p className="eyebrow">Fotóelemzés</p>
          <h1 id="analysis-title">Elemzés</h1>
        </div>
        <div className="admin-count">
          <Camera aria-hidden="true" size={18} strokeWidth={2} />
          <span>4.3a</span>
        </div>
      </header>

      <section className="analysis-intro" aria-label="Szakmai validalas">
        <ShieldCheck aria-hidden="true" size={22} strokeWidth={2} />
        <div>
          <h2>AI javaslat, szakmai jóváhagyással</h2>
          <p>
            A szemforma itt csak feltetelezett címke. Styling döntéshez a
            jóváhagyott vagy javított elemzés lesz használható.
          </p>
        </div>
      </section>

      <Suspense
        fallback={
          <div className="review-editor analysis-form" aria-live="polite">
            Elemzés felulet betöltése...
          </div>
        }
      >
        <EyePhotoAnalysisForm />
      </Suspense>
      <EyePhotoValidationReport />
    </main>
  );
}

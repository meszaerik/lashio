import { ArrowLeft, Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { API_BASE_URL } from "@/lib/eye-shape-guides";
import { EyeShapeGuideCreateForm } from "./EyeShapeGuideCreateForm";

export const metadata: Metadata = {
  title: "Új útmutató",
};

export default function NewEyeShapeGuidePage() {
  return (
    <main className="admin-shell guide-shell" aria-labelledby="new-eye-shape-guide-title">
      <header className="admin-header">
        <Link
          aria-label="Vissza az útmutatókhoz"
          className="admin-back-link"
          href="/admin/eye-shape-guides"
        >
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Szakmai útmutató</p>
          <h1 id="new-eye-shape-guide-title">Új útmutató</h1>
        </div>
        <div className="admin-count" aria-label="Művelet">
          <Plus aria-hidden="true" size={21} strokeWidth={1.9} />
          <span>új</span>
        </div>
      </header>

      <section className="guide-detail-grid guide-detail-grid-single">
        <EyeShapeGuideCreateForm apiBaseUrl={API_BASE_URL} />
      </section>
    </main>
  );
}

import { ArrowLeft, PencilLine, Sparkles } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { stylingLabelByValue, type StylingType } from "@/lib/lashmaps";

export const metadata: Metadata = {
  title: "Alap lashmap",
};

const BASE_STYLINGS: readonly StylingType[] = [
  "doll",
  "cat_eye",
  "squirrel",
  "wet",
  "lami",
  "anime",
  "fox",
  "eyeliner",
];

function isStylingType(value: string): value is StylingType {
  return (BASE_STYLINGS as readonly string[]).includes(value);
}

export default async function BaseLashmapPage({
  params,
}: {
  params: Promise<{ styling: string }>;
}) {
  const { styling } = await params;
  if (!isStylingType(styling)) {
    notFound();
  }
  const label = stylingLabelByValue[styling];

  return (
    <main className="admin-shell lashmap-shell" aria-labelledby="base-lashmap-title">
      <header className="admin-header">
        <Link
          className="admin-back-link"
          href="/lashmaps?tab=base"
          aria-label="Vissza az alap lashmapek listájához"
        >
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Alap lashmap</p>
          <h1 id="base-lashmap-title">{label}</h1>
        </div>
      </header>

      <section className="lashmap-base-detail" aria-label="Alap lashmap részletek">
        <div className="lashmap-base-detail-body">
          <div className="lashmap-base-detail-heading">
            <Sparkles aria-hidden="true" size={22} strokeWidth={1.9} />
            <div>
              <strong>{label} alap lashmap</strong>
              <p>
                Ez a styling saját alap lashmap-je. Innen egy kattintással
                betöltheted a szerkesztőbe, ott finomíthatod a zónákat és
                hozzárendelheted egy vendéghez.
              </p>
            </div>
          </div>

          <div className="lashmap-base-detail-placeholder">
            <p>
              A styling zónái még nincsenek összeállítva. Amint elkészülnek, itt
              fog megjelenni a részletes zóna-lista előnézete.
            </p>
          </div>

          <div className="review-actions">
            <button
              type="button"
              className="review-action-button review-action-primary"
              disabled
              title="Előbb konfiguráld a sablon zónáit"
            >
              <PencilLine aria-hidden="true" size={17} strokeWidth={2} />
              Lashmap sablon használata
            </button>
          </div>
        </div>
      </section>
    </main>
  );
}

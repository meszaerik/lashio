"use client";

import { ArrowRight, BookOpen, Search, UserRound } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import {
  sourceLabelByValue,
  stylingLabel,
  type Lashmap,
} from "@/lib/lashmaps";

type Props = {
  lashmaps: Lashmap[];
  clientsById: Map<number, string>;
};

export function OwnLashmapsList({ lashmaps, clientsById }: Props) {
  const [query, setQuery] = useState("");
  const filtered = useMemo(() => {
    const q = query.trim().toLocaleLowerCase("hu-HU");
    if (!q) return lashmaps;
    return lashmaps.filter((lashmap) => {
      const clientName = clientsById.get(lashmap.client_id) ?? "";
      const stylingLabelText = stylingLabel(lashmap.styling_type);
      const haystack = [
        lashmap.name,
        clientName,
        stylingLabelText,
        lashmap.notes ?? "",
      ]
        .join(" ")
        .toLocaleLowerCase("hu-HU");
      return haystack.includes(q);
    });
  }, [query, lashmaps, clientsById]);

  return (
    <section className="lashmap-list-section" aria-label="Mentett lashmap lista">
      <div className="client-list-heading">
        <div>
          <h2>Legutóbb szerkesztett</h2>
          <span>
            {filtered.length === lashmaps.length
              ? `${lashmaps.length} lashmap, friss sorrendben`
              : `${filtered.length} / ${lashmaps.length} lashmap találat`}
          </span>
        </div>
      </div>

      <div className="lashmap-search">
        <Search aria-hidden="true" size={16} strokeWidth={1.9} />
        <input
          type="search"
          placeholder="Keresés név, vendég, styling vagy jegyzet alapján…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>

      {filtered.length === 0 ? (
        <p className="lashmap-empty-hint">
          Nincs találat erre: „{query.trim()}"
        </p>
      ) : (
        <div className="lashmap-card-list">
          {filtered.map((lashmap) => (
            <Link
              className="client-lashmap-card lashmap-list-card"
              href={`/lashmaps/${lashmap.id}`}
              key={lashmap.id}
            >
              <div>
                <div className="client-card-topline">
                  <span className="template-type">
                    {stylingLabel(lashmap.styling_type)}
                  </span>
                  <span className="template-eye">
                    {sourceLabelByValue[lashmap.source]}
                  </span>
                  {lashmap.is_asymmetric ? (
                    <span className="template-eye">Bal szem külön</span>
                  ) : null}
                </div>
                <h3>{lashmap.name}</h3>
                <div className="lashmap-list-meta">
                  <span>
                    <UserRound aria-hidden="true" size={14} strokeWidth={1.9} />
                    {clientsById.get(lashmap.client_id) ?? `Vendég #${lashmap.client_id}`}
                  </span>
                  <span>
                    <BookOpen aria-hidden="true" size={14} strokeWidth={1.9} />
                    {lashmap.zones.length} főzóna
                  </span>
                </div>
                {lashmap.notes ? <p>{lashmap.notes}</p> : null}
              </div>
              <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

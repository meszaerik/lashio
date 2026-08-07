"use client";

import {
  AlertTriangle,
  ArrowRight,
  Link2,
  Mail,
  NotebookText,
  Phone,
  Plus,
  Search,
  UserRound,
  X,
} from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { ClientCreateForm } from "./ClientCreateForm";

export type ClientIntegrationStatus = "unlinked" | "linked" | "imported" | "conflict";

export type ClientProfile = {
  id: number;
  workspace_id: number;
  name: string;
  email: string | null;
  phone: string | null;
  notes: string | null;
  external_source: string | null;
  external_client_id: string | null;
  external_salon_id: string | null;
  integration_status: ClientIntegrationStatus;
  last_synced_at: string | null;
};

type ClientsWorkspaceProps = {
  clients: ClientProfile[];
  error: string | null;
};

const integrationStatusLabels: Record<ClientIntegrationStatus, string> = {
  unlinked: "Nincs link",
  linked: "Osszekotve",
  imported: "Importalva",
  conflict: "Utkuzes",
};

export function ClientsWorkspace({ clients, error }: ClientsWorkspaceProps) {
  const [query, setQuery] = useState("");
  const [isCreateOpen, setIsCreateOpen] = useState(false);

  const sortedClients = useMemo(() => sortClientsByName(clients), [clients]);
  const filteredClients = useMemo(() => {
    const normalizedQuery = normalizeSearchText(query);
    if (!normalizedQuery) {
      return sortedClients;
    }

    return sortedClients.filter((client) =>
      [
        client.name,
        client.phone,
        client.email,
        client.notes,
        client.external_client_id,
      ].some((value) => normalizeSearchText(value).includes(normalizedQuery)),
    );
  }, [query, sortedClients]);

  return (
    <section className="clients-workspace">
      <div className="client-list-toolbar">
        <label className="client-search-field">
          <Search aria-hidden="true" size={18} strokeWidth={1.9} />
          <span>Keresés</span>
          <input
            autoComplete="off"
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Nev, telefon vagy email"
            type="search"
            value={query}
          />
        </label>
        <button
          aria-expanded={isCreateOpen}
          className="review-action-button review-action-primary client-create-toggle"
          onClick={() => setIsCreateOpen((current) => !current)}
          type="button"
        >
          {isCreateOpen ? (
            <X aria-hidden="true" size={16} strokeWidth={2} />
          ) : (
            <Plus aria-hidden="true" size={16} strokeWidth={2} />
          )}
          {isCreateOpen ? "Bezárás" : "Új vendég"}
        </button>
      </div>

      {isCreateOpen ? (
        <section className="client-create-panel" aria-labelledby="client-create-title">
          <div className="client-section-heading">
            <UserRound aria-hidden="true" size={18} strokeWidth={1.9} />
            <h2 id="client-create-title">Új vendég</h2>
          </div>
          <ClientCreateForm />
        </section>
      ) : null}

      <section className="client-list-section" aria-label="Vendéglista">
        <div className="client-list-heading">
          <div>
            <h2>Vendéglista</h2>
            <span>
              {filteredClients.length} / {clients.length} vendég ABC sorrendben
            </span>
          </div>
        </div>

        {error ? (
          <section className="admin-empty-state" aria-live="polite">
            <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
            <h2>Backend kapcsolat nem elérhető</h2>
            <p>{error}</p>
          </section>
        ) : clients.length === 0 ? (
          <section className="admin-empty-state" aria-live="polite">
            <UserRound aria-hidden="true" size={22} strokeWidth={1.9} />
            <h2>Meg nincs vendég</h2>
            <p>Hozz letre egy vendégprofilt a lashmapek mentésehez.</p>
          </section>
        ) : filteredClients.length === 0 ? (
          <section className="admin-empty-state" aria-live="polite">
            <Search aria-hidden="true" size={22} strokeWidth={1.9} />
            <h2>Nincs találat</h2>
            <p>Probald mas nevvel, telefonnal vagy emaillel.</p>
          </section>
        ) : (
          <div className="client-card-list">
            {filteredClients.map((client) => (
              <Link
                className="client-card"
                href={`/vendegek/${client.id}`}
                key={client.id}
              >
                <div className="client-card-main">
                  <div className="client-card-topline">
                    <span className={`client-link-status status-${client.integration_status}`}>
                      <Link2 aria-hidden="true" size={13} strokeWidth={1.9} />
                      {integrationStatusLabels[client.integration_status]}
                    </span>
                  </div>
                  <h2>{client.name}</h2>
                  <div className="client-contact-row">
                    <span>
                      <Phone aria-hidden="true" size={14} strokeWidth={1.9} />
                      {client.phone ?? "-"}
                    </span>
                    <span>
                      <Mail aria-hidden="true" size={14} strokeWidth={1.9} />
                      {client.email ?? "-"}
                    </span>
                  </div>
                  {client.notes ? (
                    <p>
                      <NotebookText aria-hidden="true" size={14} strokeWidth={1.9} />
                      {client.notes}
                    </p>
                  ) : null}
                </div>
                <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
              </Link>
            ))}
          </div>
        )}
      </section>
    </section>
  );
}

function sortClientsByName(clients: ClientProfile[]): ClientProfile[] {
  return [...clients].sort((left, right) =>
    left.name.localeCompare(right.name, "hu-HU", {
      numeric: true,
      sensitivity: "base",
    }),
  );
}

function normalizeSearchText(value: string | null): string {
  return (value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("hu-HU")
    .trim();
}

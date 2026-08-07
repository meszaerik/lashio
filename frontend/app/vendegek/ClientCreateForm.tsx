"use client";

import { Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { readApiError } from "@/lib/api-errors";

type CreateStatus = "idle" | "saving" | "saved" | "error";

const WORKSPACE_ID = 1;

export function ClientCreateForm() {
  const router = useRouter();
  const [status, setStatus] = useState<CreateStatus>("idle");
  const [message, setMessage] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const payload = {
      workspace_id: WORKSPACE_ID,
      name: textField(form, "name"),
      phone: optionalTextField(form, "phone"),
      email: optionalTextField(form, "email"),
      notes: optionalTextField(form, "notes"),
      external_source: optionalTextField(form, "external_source"),
      external_client_id: optionalTextField(form, "external_client_id"),
      external_salon_id: optionalTextField(form, "external_salon_id"),
      integration_status:
        optionalTextField(form, "external_client_id") ? "linked" : "unlinked",
    };

    if (!payload.name) {
      setStatus("error");
      setMessage("Nev megadasa kotelezo.");
      return;
    }

    setStatus("saving");
    setMessage("");

    let response: Response;
    try {
      response = await fetch("/api/clients", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } catch {
      setStatus("error");
      setMessage("A backend jelenleg nem válaszol.");
      return;
    }

    if (!response.ok) {
      setStatus("error");
      setMessage(await readApiError(response, `API válasz: ${response.status}`));
      return;
    }

    formElement.reset();
    setStatus("saved");
    setMessage("Vendég mentve.");
    router.refresh();
  }

  return (
    <form className="client-create-form" onSubmit={handleSubmit}>
      <div className="client-form-grid">
        <label>
          <span>Nev</span>
          <input name="name" required autoComplete="name" />
        </label>
        <label>
          <span>Telefon</span>
          <input name="phone" type="tel" autoComplete="tel" />
        </label>
        <label>
          <span>Email</span>
          <input name="email" type="email" autoComplete="email" />
        </label>
        <label>
          <span>Külső rendszer</span>
          <input name="external_source" placeholder="vendégkezelo" />
        </label>
        <label>
          <span>Külső vendég ID</span>
          <input name="external_client_id" inputMode="numeric" />
        </label>
        <label>
          <span>Külső szalon ID</span>
          <input name="external_salon_id" inputMode="numeric" />
        </label>
      </div>
      <label>
        <span>Jegyzet</span>
        <textarea name="notes" rows={3} />
      </label>
      <div className="client-create-actions">
        {message ? (
          <span className={`client-form-message client-form-message-${status}`}>
            {message}
          </span>
        ) : null}
        <button className="review-action-button" disabled={status === "saving"} type="submit">
          <Plus aria-hidden="true" size={15} strokeWidth={1.9} />
          {status === "saving" ? "Mentés..." : "Vendég mentése"}
        </button>
      </div>
    </form>
  );
}

function textField(form: FormData, key: string): string {
  return String(form.get(key) ?? "").trim();
}

function optionalTextField(form: FormData, key: string): string | null {
  const value = textField(form, key);
  return value || null;
}

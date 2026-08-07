"use client";

import { Save } from "lucide-react";
import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import {
  EyeShapeGuide,
  EyeShapeGuideCategory,
  guideCategoryOptions,
  guideStatusOptions,
  guideTypeLabelForCategory,
} from "@/lib/eye-shape-guides";

type EyeShapeGuideCreateFormProps = {
  apiBaseUrl: string;
};

export function EyeShapeGuideCreateForm({
  apiBaseUrl,
}: EyeShapeGuideCreateFormProps) {
  const router = useRouter();
  const [category, setCategory] = useState<EyeShapeGuideCategory>("eye_shape");
  const [nameHu, setNameHu] = useState("");
  const [slug, setSlug] = useState("");
  const [eyeShapeType, setEyeShapeType] = useState("");
  const [stylingGoal, setStylingGoal] = useState("");
  const [status, setStatus] = useState("draft");
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState("Mentésre kész.");
  const [isError, setIsError] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalizedName = nameHu.trim();
    const normalizedSlug = normalizeSlug(slug || normalizedName);
    const normalizedType = normalizeSlug(eyeShapeType || normalizedSlug);

    if (!normalizedName || !normalizedSlug || !normalizedType) {
      setIsError(true);
      setMessage("A magyar név és a slug kitöltése kötelező.");
      return;
    }

    setIsSaving(true);
    setIsError(false);
    setMessage("Mentés folyamatban...");

    try {
      const response = await fetch(new URL("/eye-shape-guides", apiBaseUrl), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          eye_shape_type: normalizedType,
          slug: normalizedSlug,
          name_hu: normalizedName,
          styling_goal: stylingGoal.trim() || null,
          status,
        }),
      });

      if (!response.ok) {
        setIsError(true);
        setMessage(`API válasz: ${response.status}`);
        return;
      }

      const created = (await response.json()) as EyeShapeGuide;
      setMessage("Útmutató létrehozva.");
      router.push(`/admin/eye-shape-guides/${created.id}`);
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form className="review-editor guide-editor" onSubmit={handleSubmit}>
      <div className="review-field">
        <label htmlFor="guide-category">Kategória</label>
        <select
          className="analysis-select"
          id="guide-category"
          onChange={(event) =>
            setCategory(event.target.value as EyeShapeGuideCategory)
          }
          value={category}
        >
          {guideCategoryOptions.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      <div className="review-field">
        <label htmlFor="guide-name-hu">Magyar név</label>
        <input
          id="guide-name-hu"
          onChange={(event) => setNameHu(event.target.value)}
          placeholder={categoryNamePlaceholder(category)}
          value={nameHu}
        />
      </div>

      <div className="guide-editor-two-column">
        <div className="review-field">
          <label htmlFor="guide-slug">Slug</label>
          <input
            id="guide-slug"
            onChange={(event) => setSlug(event.target.value)}
            placeholder={categorySlugPlaceholder(category)}
            value={slug}
          />
        </div>
        <div className="review-field">
          <label htmlFor="guide-eye-shape-type">
            {guideTypeLabelForCategory(category)}
          </label>
          <input
            id="guide-eye-shape-type"
            onChange={(event) => setEyeShapeType(event.target.value)}
            placeholder={categorySlugPlaceholder(category)}
            value={eyeShapeType}
          />
        </div>
      </div>

      <div className="review-field">
        <label htmlFor="guide-status">Státusz</label>
        <select
          className="analysis-select"
          id="guide-status"
          onChange={(event) => setStatus(event.target.value)}
          value={status}
        >
          {guideStatusOptions.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      <div className="review-field">
        <label htmlFor="guide-styling-goal">Styling cél</label>
        <textarea
          className="short-textarea"
          id="guide-styling-goal"
          onChange={(event) => setStylingGoal(event.target.value)}
          value={stylingGoal}
        />
      </div>

      <button
        className="review-action-button review-action-primary"
        disabled={isSaving}
        type="submit"
      >
        <Save aria-hidden="true" size={17} strokeWidth={1.9} />
        Létrehozás
      </button>
      <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
        {message}
      </p>
    </form>
  );
}

function normalizeSlug(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

function categoryNamePlaceholder(category: EyeShapeGuideCategory): string {
  if (category === "eye_distance") {
    return "például: normál szemköz";
  }
  if (category === "eyelid") {
    return "például: normál/látszó szemhéj";
  }
  if (category === "eye_depth") {
    return "például: normál mélységű szem";
  }
  return "például: felfelé ívelő szem";
}

function categorySlugPlaceholder(category: EyeShapeGuideCategory): string {
  if (category === "eye_distance") {
    return "például: normal";
  }
  if (category === "eyelid") {
    return "például: normal_eyelid";
  }
  if (category === "eye_depth") {
    return "például: normal_depth";
  }
  return "például: upturned";
}

"use client";

import {
  Link as LinkIcon,
  Save,
  Trash2,
  Unlink,
} from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import {
  ApprovedKnowledgeItem,
  EyeShapeGuide,
  EyeShapeGuideStatus,
  curlOptions,
  guideCategoryForEyeShapeType,
  guideCategoryLabelForEyeShapeType,
  guideStatusLabelByValue,
  guideStatusOptions,
  guideTypeLabelForCategory,
  knowledgeTypeLabelByValue,
  listToMultiline,
  multilineToList,
  normalizeCurlList,
  normalizeStylingList,
  stylingOptions,
} from "@/lib/eye-shape-guides";

type EyeShapeGuideEditorProps = {
  apiBaseUrl: string;
  guide: EyeShapeGuide;
  approvedKnowledgeItems: ApprovedKnowledgeItem[];
  knowledgeQuery: string | undefined;
};

export function EyeShapeGuideEditor({
  apiBaseUrl,
  guide,
  approvedKnowledgeItems,
  knowledgeQuery,
}: EyeShapeGuideEditorProps) {
  const router = useRouter();
  const [currentGuide, setCurrentGuide] = useState(guide);
  const [nameHu, setNameHu] = useState(guide.name_hu);
  const [slug, setSlug] = useState(guide.slug);
  const [eyeShapeType, setEyeShapeType] = useState(guide.eye_shape_type);
  const [status, setStatus] = useState<EyeShapeGuideStatus>(guide.status);
  const [recognitionNotes, setRecognitionNotes] = useState(
    guide.recognition_notes ?? "",
  );
  const [stylingGoal, setStylingGoal] = useState(guide.styling_goal ?? "");
  const [recommendedStylings, setRecommendedStylings] = useState(
    normalizeStylingList(guide.recommended_stylings),
  );
  const [avoidStylings, setAvoidStylings] = useState(
    removeSelectedValues(
      normalizeStylingList(guide.avoid_stylings),
      normalizeStylingList(guide.recommended_stylings),
    ),
  );
  const [recommendedCurls, setRecommendedCurls] = useState(
    normalizeCurlList(guide.recommended_curls),
  );
  const [avoidCurls, setAvoidCurls] = useState(
    removeSelectedValues(
      normalizeCurlList(guide.avoid_curls),
      normalizeCurlList(guide.recommended_curls),
    ),
  );
  const [lengthLogic, setLengthLogic] = useState(guide.length_logic ?? "");
  const [mappingDirection, setMappingDirection] = useState(
    guide.mapping_direction ?? "",
  );
  const [preferredEffect, setPreferredEffect] = useState(
    guide.preferred_effect ?? "",
  );
  const [warnings, setWarnings] = useState(listToMultiline(guide.warnings));
  const [reviewNotes, setReviewNotes] = useState(guide.review_notes ?? "");
  const [selectedKnowledgeItemId, setSelectedKnowledgeItemId] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState("Mentésre kész.");
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    setCurrentGuide(guide);
    setNameHu(guide.name_hu);
    setSlug(guide.slug);
    setEyeShapeType(guide.eye_shape_type);
    setStatus(guide.status);
    setRecognitionNotes(guide.recognition_notes ?? "");
    setStylingGoal(guide.styling_goal ?? "");
    const nextRecommendedStylings = normalizeStylingList(guide.recommended_stylings);
    const nextRecommendedCurls = normalizeCurlList(guide.recommended_curls);
    setRecommendedStylings(nextRecommendedStylings);
    setAvoidStylings(
      removeSelectedValues(
        normalizeStylingList(guide.avoid_stylings),
        nextRecommendedStylings,
      ),
    );
    setRecommendedCurls(nextRecommendedCurls);
    setAvoidCurls(
      removeSelectedValues(normalizeCurlList(guide.avoid_curls), nextRecommendedCurls),
    );
    setLengthLogic(guide.length_logic ?? "");
    setMappingDirection(guide.mapping_direction ?? "");
    setPreferredEffect(guide.preferred_effect ?? "");
    setWarnings(listToMultiline(guide.warnings));
    setReviewNotes(guide.review_notes ?? "");
    setSelectedKnowledgeItemId("");
    setMessage("Mentésre kész.");
    setIsError(false);
  }, [guide]);

  const linkedKnowledgeIds = useMemo(
    () => new Set(currentGuide.linked_knowledge_items.map((item) => item.id)),
    [currentGuide.linked_knowledge_items],
  );
  const availableKnowledgeItems = useMemo(
    () => approvedKnowledgeItems.filter((item) => !linkedKnowledgeIds.has(item.id)),
    [approvedKnowledgeItems, linkedKnowledgeIds],
  );
  const guideCategory = guideCategoryForEyeShapeType(eyeShapeType);
  const guideCategoryLabel = guideCategoryLabelForEyeShapeType(eyeShapeType);
  const guideTypeLabel = guideTypeLabelForCategory(guideCategory);

  useEffect(() => {
    if (
      selectedKnowledgeItemId &&
      availableKnowledgeItems.some(
        (item) => String(item.id) === selectedKnowledgeItemId,
      )
    ) {
      return;
    }
    setSelectedKnowledgeItemId(
      availableKnowledgeItems.length > 0 ? String(availableKnowledgeItems[0].id) : "",
    );
  }, [availableKnowledgeItems, selectedKnowledgeItemId]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextName = nameHu.trim();
    const nextSlug = normalizeSlug(slug);
    const nextType = normalizeSlug(eyeShapeType);

    if (!nextName || !nextSlug || !nextType) {
      setIsError(true);
      setMessage("A név, slug és típus kitöltése kötelező.");
      return;
    }

    const nextAvoidStylings = removeSelectedValues(
      avoidStylings,
      recommendedStylings,
    );
    const nextAvoidCurls = removeSelectedValues(avoidCurls, recommendedCurls);

    setIsSaving(true);
    setIsError(false);
    setMessage("Mentés folyamatban...");

    try {
      const response = await fetch(
        new URL(`/eye-shape-guides/${currentGuide.id}`, apiBaseUrl),
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            eye_shape_type: nextType,
            slug: nextSlug,
            name_hu: nextName,
            recognition_notes: nullableText(recognitionNotes),
            styling_goal: nullableText(stylingGoal),
            recommended_stylings: recommendedStylings,
            avoid_stylings: nextAvoidStylings,
            recommended_curls: recommendedCurls,
            avoid_curls: nextAvoidCurls,
            length_logic: nullableText(lengthLogic),
            mapping_direction: nullableText(mappingDirection),
            preferred_effect: nullableText(preferredEffect),
            warnings: multilineToList(warnings),
            status,
            review_notes: nullableText(reviewNotes),
          }),
        },
      );

      if (!response.ok) {
        setIsError(true);
        setMessage(`API válasz: ${response.status}`);
        return;
      }

      const updated = (await response.json()) as EyeShapeGuide;
      setCurrentGuide(updated);
      setMessage("Módosítások mentve.");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  async function linkKnowledgeItem() {
    const knowledgeItemId = Number.parseInt(selectedKnowledgeItemId, 10);
    if (!Number.isInteger(knowledgeItemId) || knowledgeItemId < 1) {
      setIsError(true);
      setMessage("Válassz jóváhagyott tudáselemet.");
      return;
    }

    setIsSaving(true);
    setIsError(false);
    setMessage("Forrás linkelése folyamatban...");

    try {
      const response = await fetch(
        new URL(`/eye-shape-guides/${currentGuide.id}/knowledge-links`, apiBaseUrl),
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ knowledge_item_id: knowledgeItemId }),
        },
      );

      if (!response.ok) {
        setIsError(true);
        setMessage(`API válasz: ${response.status}`);
        return;
      }

      const updated = (await response.json()) as EyeShapeGuide;
      setCurrentGuide(updated);
      setMessage("Approved tudáselem kapcsolva.");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  async function unlinkKnowledgeItem(knowledgeItemId: number) {
    setIsSaving(true);
    setIsError(false);
    setMessage("Forrás link törlése folyamatban...");

    try {
      const response = await fetch(
        new URL(
          `/eye-shape-guides/${currentGuide.id}/knowledge-links/${knowledgeItemId}`,
          apiBaseUrl,
        ),
        { method: "DELETE" },
      );

      if (!response.ok) {
        setIsError(true);
        setMessage(`API válasz: ${response.status}`);
        return;
      }

      const updated = (await response.json()) as EyeShapeGuide;
      setCurrentGuide(updated);
      setMessage("Forrás link törölve.");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  function updateRecommendedStylings(value: string[]) {
    const nextValue = normalizeStylingList(value);
    setRecommendedStylings(nextValue);
    setAvoidStylings((currentValue) => removeSelectedValues(currentValue, nextValue));
  }

  function updateAvoidStylings(value: string[]) {
    const nextValue = normalizeStylingList(value);
    setAvoidStylings(nextValue);
    setRecommendedStylings((currentValue) =>
      removeSelectedValues(currentValue, nextValue),
    );
  }

  function updateRecommendedCurls(value: string[]) {
    const nextValue = normalizeCurlList(value);
    setRecommendedCurls(nextValue);
    setAvoidCurls((currentValue) => removeSelectedValues(currentValue, nextValue));
  }

  function updateAvoidCurls(value: string[]) {
    const nextValue = normalizeCurlList(value);
    setAvoidCurls(nextValue);
    setRecommendedCurls((currentValue) =>
      removeSelectedValues(currentValue, nextValue),
    );
  }

  async function deleteGuide() {
    if (!window.confirm(`Törölhető ez az útmutató: ${currentGuide.name_hu}?`)) {
      return;
    }

    setIsSaving(true);
    setIsError(false);
    setMessage("Törlés folyamatban...");

    try {
      const response = await fetch(
        new URL(`/eye-shape-guides/${currentGuide.id}`, apiBaseUrl),
        { method: "DELETE" },
      );

      if (!response.ok) {
        setIsError(true);
        setMessage(`API válasz: ${response.status}`);
        return;
      }

      router.push("/admin/eye-shape-guides");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <>
      <form className="review-editor guide-editor" onSubmit={handleSubmit}>
        <div className="review-editor-topline">
          <span className={`knowledge-status status-${status}`}>
            {guideStatusLabelByValue[status]}
          </span>
          <span className="knowledge-category">{guideCategoryLabel}</span>
          <span className="knowledge-type">{currentGuide.slug}</span>
        </div>

        <div className="review-field">
          <label htmlFor="guide-name-hu">Magyar név</label>
          <input
            id="guide-name-hu"
            onChange={(event) => setNameHu(event.target.value)}
            value={nameHu}
          />
        </div>

        <div className="guide-editor-two-column">
          <div className="review-field">
            <label htmlFor="guide-slug">Slug</label>
            <input
              id="guide-slug"
              onChange={(event) => setSlug(event.target.value)}
              value={slug}
            />
          </div>
          <div className="review-field">
            <label htmlFor="guide-eye-shape-type">{guideTypeLabel}</label>
            <input
              id="guide-eye-shape-type"
              onChange={(event) => setEyeShapeType(event.target.value)}
              value={eyeShapeType}
            />
          </div>
        </div>

        <div className="review-field">
          <label htmlFor="guide-status">Státusz</label>
          <select
            className="analysis-select"
            id="guide-status"
            onChange={(event) => setStatus(event.target.value as EyeShapeGuideStatus)}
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
          <label htmlFor="guide-recognition-notes">Hogyan ismerhető fel</label>
          <textarea
            id="guide-recognition-notes"
            onChange={(event) => setRecognitionNotes(event.target.value)}
            value={recognitionNotes}
          />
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

        <div className="guide-editor-two-column">
          <MultiChoicePicker
            legend="Ajánlott stylingok"
            name="guide-recommended-stylings"
            disabledValues={avoidStylings}
            onChange={updateRecommendedStylings}
            options={stylingOptions}
            value={recommendedStylings}
          />
          <MultiChoicePicker
            legend="Kerülendő stylingok"
            name="guide-avoid-stylings"
            disabledValues={recommendedStylings}
            onChange={updateAvoidStylings}
            options={stylingOptions}
            value={avoidStylings}
          />
        </div>

        <div className="guide-editor-two-column">
          <MultiChoicePicker
            legend="Ajánlott ívek"
            name="guide-recommended-curls"
            disabledValues={avoidCurls}
            onChange={updateRecommendedCurls}
            options={curlOptions.map((option) => ({ value: option, label: option }))}
            value={recommendedCurls}
          />
          <MultiChoicePicker
            legend="Kerülendő ívek"
            name="guide-avoid-curls"
            disabledValues={recommendedCurls}
            onChange={updateAvoidCurls}
            options={curlOptions.map((option) => ({ value: option, label: option }))}
            value={avoidCurls}
          />
        </div>

        <div className="review-field">
          <label htmlFor="guide-length-logic">Méretlogika / hossz elosztás</label>
          <textarea
            id="guide-length-logic"
            onChange={(event) => setLengthLogic(event.target.value)}
            value={lengthLogic}
          />
        </div>

        <div className="review-field">
          <label htmlFor="guide-mapping-direction">Építési irány és hangsúly</label>
          <textarea
            id="guide-mapping-direction"
            onChange={(event) => setMappingDirection(event.target.value)}
            value={mappingDirection}
          />
        </div>

        <div className="review-field">
          <label htmlFor="guide-preferred-effect">Előnyben részesített hatás</label>
          <textarea
            className="short-textarea"
            id="guide-preferred-effect"
            onChange={(event) => setPreferredEffect(event.target.value)}
            value={preferredEffect}
          />
        </div>

        <div className="review-field">
          <label htmlFor="guide-warnings">Figyelmeztetések</label>
          <textarea
            className="short-textarea"
            id="guide-warnings"
            onChange={(event) => setWarnings(event.target.value)}
            value={warnings}
          />
        </div>

        <div className="review-field">
          <label htmlFor="guide-review-notes">Review jegyzet</label>
          <textarea
            className="short-textarea"
            id="guide-review-notes"
            onChange={(event) => setReviewNotes(event.target.value)}
            value={reviewNotes}
          />
        </div>

        <div className="review-actions">
          <button
            className="review-action-button review-action-primary"
            disabled={isSaving}
            type="submit"
          >
            <Save aria-hidden="true" size={17} strokeWidth={1.9} />
            Mentés
          </button>
          <button
            className="review-action-button review-action-reject"
            disabled={isSaving}
            onClick={() => void deleteGuide()}
            type="button"
          >
            <Trash2 aria-hidden="true" size={17} strokeWidth={1.9} />
            Törlés
          </button>
        </div>

        <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
          {message}
        </p>
      </form>

      <aside className="source-preview-panel guide-source-panel">
        <div className="source-preview-topline">
          <LinkIcon aria-hidden="true" size={19} strokeWidth={1.9} />
          <div className="source-preview-title">
            <strong>Kapcsolt approved tudáselemek</strong>
            <span>{currentGuide.linked_knowledge_items.length} forráselem</span>
          </div>
        </div>

        <form className="approved-search-form guide-source-search">
          <label className="approved-search-field" htmlFor="guide-knowledge-q">
            <span>Approved keresés</span>
            <input
              defaultValue={knowledgeQuery ?? ""}
              id="guide-knowledge-q"
              name="knowledge_q"
              type="search"
            />
          </label>
          <button className="approved-search-action" type="submit">
            Keresés
          </button>
        </form>

        <div className="guide-link-control">
          <select
            className="analysis-select"
            disabled={availableKnowledgeItems.length === 0 || isSaving}
            onChange={(event) => setSelectedKnowledgeItemId(event.target.value)}
            value={selectedKnowledgeItemId}
          >
            {availableKnowledgeItems.length === 0 ? (
              <option value="">Nincs választható approved elem</option>
            ) : (
              availableKnowledgeItems.map((item) => (
                <option key={item.id} value={item.id}>
                  #{item.id} {item.title}
                </option>
              ))
            )}
          </select>
          <button
            className="review-action-button review-action-primary"
            disabled={isSaving || availableKnowledgeItems.length === 0}
            onClick={() => void linkKnowledgeItem()}
            type="button"
          >
            <LinkIcon aria-hidden="true" size={17} strokeWidth={1.9} />
            Kapcsolás
          </button>
        </div>

        {currentGuide.linked_knowledge_items.length === 0 ? (
          <div className="source-preview-empty guide-source-empty">
            <p>Nincs kapcsolt approved tudáselem.</p>
          </div>
        ) : (
          <div className="guide-linked-list">
            {currentGuide.linked_knowledge_items.map((item) => (
              <article className="guide-linked-item" key={item.id}>
                <div className="guide-card-topline">
                  <span className="knowledge-type">
                    {knowledgeTypeLabelByValue[item.item_type]}
                  </span>
                  <span className="knowledge-status status-approved">#{item.id}</span>
                </div>
                <strong>{item.title}</strong>
                <p>{item.body}</p>
                {item.source_quote ? <small>{item.source_quote}</small> : null}
                <small>
                  {item.source_document_name ?? "Ismeretlen PDF"}, {item.source_page}. oldal
                </small>
                <button
                  className="review-action-button"
                  disabled={isSaving}
                  onClick={() => void unlinkKnowledgeItem(item.id)}
                  type="button"
                >
                  <Unlink aria-hidden="true" size={16} strokeWidth={1.9} />
                  Link törlése
                </button>
              </article>
            ))}
          </div>
        )}
      </aside>
    </>
  );
}

type PickerOption = {
  label: string;
  value: string;
};

type MultiChoicePickerProps = {
  disabledValues?: readonly string[];
  legend: string;
  name: string;
  onChange: (value: string[]) => void;
  options: readonly PickerOption[];
  value: string[];
};

function MultiChoicePicker({
  disabledValues = [],
  legend,
  name,
  onChange,
  options,
  value,
}: MultiChoicePickerProps) {
  const optionValues = new Set(options.map((option) => option.value));
  const disabledValueSet = new Set(disabledValues);
  const extraOptions = value
    .filter((selectedOption) => !optionValues.has(selectedOption))
    .map((selectedOption) => ({
      label: selectedOption,
      value: selectedOption,
    }));
  const allOptions = [...options, ...extraOptions];
  const selectedValues = new Set(value);

  function toggleOption(option: string) {
    const nextSelectedValues = new Set(selectedValues);

    if (nextSelectedValues.has(option)) {
      nextSelectedValues.delete(option);
    } else {
      nextSelectedValues.add(option);
    }

    onChange(
      allOptions
        .filter((availableOption) => nextSelectedValues.has(availableOption.value))
        .map((availableOption) => availableOption.value),
    );
  }

  return (
    <fieldset className="choice-picker">
      <legend>{legend}</legend>
      <div className="choice-picker-options">
        {allOptions.map((option) => {
          const isSelected = selectedValues.has(option.value);
          const isDisabled = disabledValueSet.has(option.value) && !isSelected;
          const isExtraOption = !optionValues.has(option.value);
          const optionId = `${name}-${optionIdSegment(option.value)}`;

          return (
            <label
              className={`choice-option${isSelected ? " is-selected" : ""}${
                isExtraOption ? " is-extra" : ""
              }${isDisabled ? " is-disabled" : ""}`}
              htmlFor={optionId}
              key={option.value}
              title={
                isDisabled
                  ? "Már a másik listában ki van választva."
                  : undefined
              }
            >
              <input
                checked={isSelected}
                disabled={isDisabled}
                id={optionId}
                onChange={() => toggleOption(option.value)}
                type="checkbox"
                value={option.value}
              />
              <span>{option.label}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

function removeSelectedValues(value: string[], selectedValues: readonly string[]): string[] {
  const selectedValueSet = new Set(selectedValues);
  return value.filter((item) => !selectedValueSet.has(item));
}

function optionIdSegment(value: string): string {
  const normalized = value
    .trim()
    .toLowerCase()
    .replace(/\+/g, "plus")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");

  return normalized || "option";
}

function nullableText(value: string): string | null {
  const normalized = value.trim();
  return normalized || null;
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

"use client";

import {
  AlertTriangle,
  ChevronDown,
  CheckCircle2,
  Loader2,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  UserRound,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  FormEvent,
  type ReactNode,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { buildClientApiUrl } from "@/lib/client-api";
import { readApiError } from "@/lib/api-errors";
import {
  emptyCategoryOptionsMap,
  humanCorrectedCategoryFields,
  maxEyePhotoUploadBytes,
  recommendationStatusLabels,
  reviewStatusLabels,
  templateRecommendationStatusLabels,
  type AnalysisResponse,
  type CategoryOptionsMap,
  type ClientOption,
  type CreatedLashmapResponse,
  type HumanCorrectedFeatures,
  type LashmapTemplateRecommendationOption,
  type LashmapTemplateRecommendationResponse,
  type ReviewResponse,
  type ReviewStatus,
  type StylingReadiness,
  type StylingRecommendationResponse,
} from "./analysis-models";
import {
  isAnalysisDeletedEvent,
  isAnalysisSelectedEvent,
  normalizeTemplateZoneForSave,
  recommendationStatusClass,
} from "./analysis-utils";

function prefillCorrectedFeatures(
  analysis: Pick<AnalysisResponse, "features" | "human_corrected_features">,
): HumanCorrectedFeatures {
  const ai = analysis.features as Record<string, unknown>;
  const existing = (analysis.human_corrected_features ?? null) as
    | Record<string, string | null | undefined>
    | null;
  const result: HumanCorrectedFeatures = {};
  for (const { key } of humanCorrectedCategoryFields) {
    const existingValue = existing?.[key];
    const aiValue = ai[key];
    result[key] =
      (typeof existingValue === "string" && existingValue) ||
      (typeof aiValue === "string" && aiValue) ||
      null;
  }
  return result;
}

function nonNullCorrectedFeatures(
  features: HumanCorrectedFeatures,
): HumanCorrectedFeatures | null {
  const filtered: HumanCorrectedFeatures = {};
  let hasAny = false;
  for (const { key } of humanCorrectedCategoryFields) {
    const value = features[key];
    if (value) {
      filtered[key] = value;
      hasAny = true;
    }
  }
  return hasAny ? filtered : null;
}

export function EyePhotoAnalysisForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const selectedClientIdParam = searchParams.get("client_id");
  const selectedAnalysisIdParam = searchParams.get("analysis_id");
  const [workspaceId, setWorkspaceId] = useState("1");
  const [clientId, setClientId] = useState(selectedClientIdParam ?? "1");
  const [clients, setClients] = useState<ClientOption[]>([]);
  const [isLoadingClients, setIsLoadingClients] = useState(false);
  const [clientMessage, setClientMessage] = useState("");
  const [quickClientName, setQuickClientName] = useState("");
  const [quickClientPhone, setQuickClientPhone] = useState("");
  const [quickClientEmail, setQuickClientEmail] = useState("");
  const [isCreatingClient, setIsCreatingClient] = useState(false);
  const fullFacePhotoInputRef = useRef<HTMLInputElement | null>(null);
  const eyeCloseupPhotoInputRef = useRef<HTMLInputElement | null>(null);
  const sideProfilePhotoInputRef = useRef<HTMLInputElement | null>(null);
  const currentAnalysisIdRef = useRef<number | null>(null);
  const [fullFacePhoto, setFullFacePhoto] = useState<File | null>(null);
  const [eyeCloseupPhoto, setEyeCloseupPhoto] = useState<File | null>(null);
  const [sideProfilePhoto, setSideProfilePhoto] = useState<File | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [analysisMode, setAnalysisMode] = useState<"manual" | "ai">("manual");
  const [manualCategories, setManualCategories] = useState<HumanCorrectedFeatures>({});
  const [categoryOptions, setCategoryOptions] =
    useState<CategoryOptionsMap>(emptyCategoryOptionsMap);
  const [readiness, setReadiness] = useState<StylingReadiness | null>(null);
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus>("approved");
  const [correctedEyeShape, setCorrectedEyeShape] = useState("");
  const [correctedFeatures, setCorrectedFeatures] = useState<HumanCorrectedFeatures>({});
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [recommendation, setRecommendation] =
    useState<StylingRecommendationResponse | null>(null);
  const [templateRecommendation, setTemplateRecommendation] =
    useState<LashmapTemplateRecommendationResponse | null>(null);
  const [message, setMessage] = useState("");
  const [analysisUploadError, setAnalysisUploadError] = useState("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [isRecommending, setIsRecommending] = useState(false);
  const [isRecommendingTemplates, setIsRecommendingTemplates] = useState(false);
  const [isSavingTemplate, setIsSavingTemplate] = useState(false);

  useEffect(() => {
    currentAnalysisIdRef.current = analysis?.analysis_id ?? null;
  }, [analysis?.analysis_id]);

  useEffect(() => {
    if (selectedClientIdParam) {
      setClientId(selectedClientIdParam);
    }
  }, [selectedClientIdParam]);

  useEffect(() => {
    if (!selectedAnalysisIdParam) {
      return;
    }

    const analysisId = Number(selectedAnalysisIdParam);
    const targetWorkspaceId = Number(workspaceId.trim() || "1");
    if (!Number.isInteger(analysisId) || analysisId < 1) {
      setMessage("Érvénytelen elemzés azonosító az URL-ben.");
      return;
    }
    if (!Number.isInteger(targetWorkspaceId) || targetWorkspaceId < 1) {
      setMessage("Adj meg érvényes workspace ID-t az elemzés betöltéséhez.");
      return;
    }
    if (currentAnalysisIdRef.current === analysisId) {
      return;
    }

    void loadExistingAnalysis(analysisId, targetWorkspaceId);
  }, [selectedAnalysisIdParam, workspaceId]);

  useEffect(() => {
    const targetWorkspaceId = workspaceId.trim();
    if (!targetWorkspaceId) {
      setClients([]);
      return;
    }

    let isCancelled = false;
    async function loadClients() {
      setIsLoadingClients(true);
      setClientMessage("");
      const url = new URL("/clients", buildClientApiUrl("/"));
      url.searchParams.set("workspace_id", targetWorkspaceId);

      try {
        const response = await fetch(url, { cache: "no-store" });
        if (!response.ok) {
          if (!isCancelled) {
            setClientMessage(`Vendéglista API válasz: ${response.status}`);
          }
          return;
        }
        const result = (await response.json()) as ClientOption[];
        if (isCancelled) {
          return;
        }
        setClients(result);
        setClientId((current) =>
          current.trim() ? current : result[0] ? String(result[0].id) : "",
        );
      } catch {
        if (!isCancelled) {
          setClientMessage("A vendéglista nem érhető el.");
        }
      } finally {
        if (!isCancelled) {
          setIsLoadingClients(false);
        }
      }
    }

    void loadClients();
    return () => {
      isCancelled = true;
    };
  }, [workspaceId]);

  useEffect(() => {
    function handleAnalysisSelected(event: Event) {
      if (!isAnalysisSelectedEvent(event)) {
        return;
      }
      void loadExistingAnalysis(
        event.detail.analysisId,
        event.detail.workspaceId,
      );
    }

    function handleAnalysisDeleted(event: Event) {
      if (!isAnalysisDeletedEvent(event)) {
        return;
      }
      if (analysis?.analysis_id !== event.detail.analysisId) {
        return;
      }
      setAnalysis(null);
      setReadiness(null);
      setRecommendation(null);
      setTemplateRecommendation(null);
      setCorrectedEyeShape("");
      setCorrectedFeatures({});
      setReviewerNotes("");
      setMessage(`#${event.detail.analysisId} elemzés törölve.`);
    }

    window.addEventListener("eye-photo-analysis-selected", handleAnalysisSelected);
    window.addEventListener("eye-photo-analysis-deleted", handleAnalysisDeleted);
    return () => {
      window.removeEventListener(
        "eye-photo-analysis-selected",
        handleAnalysisSelected,
      );
      window.removeEventListener(
        "eye-photo-analysis-deleted",
        handleAnalysisDeleted,
      );
    };
  }, [analysis?.analysis_id]);

  const selectedClient = useMemo(
    () => clients.find((client) => String(client.id) === clientId.trim()) ?? null,
    [clientId, clients],
  );

  const canAttemptAnalysis = useMemo(
    () => Boolean(workspaceId.trim() && clientId.trim()),
    [clientId, workspaceId],
  );
  const hasAllAnalysisPhotos = Boolean(
    fullFacePhoto && eyeCloseupPhoto && sideProfilePhoto,
  );
  const hasAllManualCategories = Boolean(
    manualCategories.eye_shape_category &&
      manualCategories.eye_distance_category &&
      manualCategories.eyelid_category &&
      manualCategories.eye_depth_category,
  );
  const canSubmitManual = canAttemptAnalysis && hasAllManualCategories;

  useEffect(() => {
    let cancelled = false;
    async function loadCategoryOptions() {
      try {
        const response = await fetch(
          buildClientApiUrl("/eye-shape-guides/category-options"),
          { cache: "no-store" },
        );
        if (!response.ok) return;
        const data = (await response.json()) as Partial<CategoryOptionsMap>;
        if (cancelled) return;
        setCategoryOptions({ ...emptyCategoryOptionsMap, ...data });
      } catch {
        /* leave defaults on failure */
      }
    }
    void loadCategoryOptions();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (hasAllAnalysisPhotos) {
      setAnalysisUploadError("");
    }
  }, [hasAllAnalysisPhotos]);

  useEffect(() => {
    if (!fullFacePhoto) {
      clearFileInputValue(fullFacePhotoInputRef.current);
    }
    if (!eyeCloseupPhoto) {
      clearFileInputValue(eyeCloseupPhotoInputRef.current);
    }
    if (!sideProfilePhoto) {
      clearFileInputValue(sideProfilePhotoInputRef.current);
    }
  }, [eyeCloseupPhoto, fullFacePhoto, sideProfilePhoto]);

  function clearSelectedPhotos() {
    setFullFacePhoto(null);
    setEyeCloseupPhoto(null);
    setSideProfilePhoto(null);
    clearFileInputValue(fullFacePhotoInputRef.current);
    clearFileInputValue(eyeCloseupPhotoInputRef.current);
    clearFileInputValue(sideProfilePhotoInputRef.current);
  }

  function replaceElemzesSearchParams(
    updateParams: (params: URLSearchParams) => void,
  ) {
    const params =
      typeof window === "undefined"
        ? new URLSearchParams(searchParams.toString())
        : new URLSearchParams(window.location.search);
    updateParams(params);
    const query = params.toString();
    router.replace(query ? `/elemzes?${query}` : "/elemzes", { scroll: false });
  }

  function syncRouteWithAnalysis(result: AnalysisResponse) {
    currentAnalysisIdRef.current = result.analysis_id;
    replaceElemzesSearchParams((params) => {
      params.set("analysis_id", String(result.analysis_id));
      params.set("client_id", String(result.client_id));
    });
  }

  function handleClientChange(nextClientId: string) {
    setClientId(nextClientId);
    setAnalysisUploadError("");
    setMessage("");
    replaceElemzesSearchParams((params) => {
      params.delete("analysis_id");
      if (nextClientId) {
        params.set("client_id", nextClientId);
      } else {
        params.delete("client_id");
      }
    });
    if (analysis && String(analysis.client_id) !== nextClientId) {
      currentAnalysisIdRef.current = null;
      setAnalysis(null);
      setReadiness(null);
      setRecommendation(null);
      setTemplateRecommendation(null);
      setCorrectedEyeShape("");
      setCorrectedFeatures({});
      setReviewerNotes("");
    }
  }

  async function createQuickClient() {
    const name = quickClientName.trim();
    const targetWorkspaceId = Number(workspaceId.trim());
    if (!Number.isInteger(targetWorkspaceId) || targetWorkspaceId < 1) {
      setClientMessage("Adj meg érvényes workspace ID-t.");
      return;
    }
    if (!name) {
      setClientMessage("A vendég neve kötelező.");
      return;
    }

    setIsCreatingClient(true);
    setClientMessage("Vendég mentése...");
    try {
      const response = await fetch(buildClientApiUrl("/clients"), {
        body: JSON.stringify({
          workspace_id: targetWorkspaceId,
          name,
          phone: quickClientPhone.trim() || null,
          email: quickClientEmail.trim() || null,
          notes: null,
          integration_status: "unlinked",
        }),
        headers: {
          "content-type": "application/json",
        },
        method: "POST",
      });
      if (!response.ok) {
        setClientMessage(await readApiError(response));
        return;
      }

      const created = (await response.json()) as ClientOption;
      setClients((current) => [
        created,
        ...current.filter((client) => client.id !== created.id),
      ]);
      setClientId(String(created.id));
      setQuickClientName("");
      setQuickClientPhone("");
      setQuickClientEmail("");
      setClientMessage(`Kiválasztva: ${created.name}`);
    } finally {
      setIsCreatingClient(false);
    }
  }

  async function submitAnalysis(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (analysisMode === "manual") {
      await submitManualAnalysis();
      return;
    }
    const submittedFullFacePhoto = getSubmittedPhoto(
      event.currentTarget,
      "full_face_photo",
      fullFacePhoto,
    );
    const submittedEyeCloseupPhoto = getSubmittedPhoto(
      event.currentTarget,
      "eye_closeup_photo",
      eyeCloseupPhoto,
    );
    const submittedSideProfilePhoto = getSubmittedPhoto(
      event.currentTarget,
      "side_profile_photo",
      sideProfilePhoto,
    );

    if (
      !submittedFullFacePhoto ||
      !submittedEyeCloseupPhoto ||
      !submittedSideProfilePhoto
    ) {
      const hasStaleFileInput = [
        fullFacePhotoInputRef.current,
        eyeCloseupPhotoInputRef.current,
        sideProfilePhotoInputRef.current,
      ].some((input) => input?.value && !input.files?.length);
      setAnalysisUploadError(
        hasStaleFileInput
          ? "Válaszd ki újra mindhárom képet az elemzéshez."
          : "Töltsd fel mindhárom képet az elemzéshez.",
      );
      setMessage("");
      return;
    }
    setAnalysisUploadError("");
    setFullFacePhoto(submittedFullFacePhoto);
    setEyeCloseupPhoto(submittedEyeCloseupPhoto);
    setSideProfilePhoto(submittedSideProfilePhoto);
    const oversizedPhoto = [
      submittedFullFacePhoto,
      submittedEyeCloseupPhoto,
      submittedSideProfilePhoto,
    ].find((photo) => photo.size > maxEyePhotoUploadBytes);
    if (oversizedPhoto) {
      setMessage(
        `${oversizedPhoto.name} túl nagy. Egy fotó legfeljebb 12 MB lehet a prototípusban.`,
      );
      return;
    }

    setIsAnalyzing(true);
    setMessage("Fotóelemzés és styling ajánlás készül...");
    setAnalysis(null);
    setReadiness(null);
    setRecommendation(null);
    setTemplateRecommendation(null);

    const formData = new FormData();
    formData.set("workspace_id", workspaceId.trim());
    formData.set("client_id", clientId.trim());
    formData.set("image_detail", "high");
    formData.set("full_face_photo", submittedFullFacePhoto);
    formData.set("eye_closeup_photo", submittedEyeCloseupPhoto);
    formData.set("side_profile_photo", submittedSideProfilePhoto);

    try {
      const response = await fetch(buildClientApiUrl("/ai/eye-photos/analyze"), {
        body: formData,
        method: "POST",
      });
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }

      const result = (await response.json()) as AnalysisResponse;
      syncRouteWithAnalysis(result);
      setAnalysis(result);
      setClientId(String(result.client_id));
      setReviewStatus(
        result.needs_new_photo ? "rejected" : result.review_status ?? "approved",
      );
      setCorrectedEyeShape("");
      setCorrectedFeatures(prefillCorrectedFeatures(result));
      setReviewerNotes(result.reviewer_notes ?? "");
      await refreshReadiness(result.analysis_id, result.workspace_id);
      const stylingResult = await runStylingRecommendationForAnalysis(result, {
        progressMessage: "Fotóelemzés elkészült, styling ajánlás készítése...",
      });
      if (stylingResult === null) {
          return;
      }
      setMessage(
        result.needs_new_photo
          ? "Az AI új fotót kér. Styling ajánlás blokkolva."
          : stylingResult?.status === "ready" || stylingResult?.status === "caution"
            ? "Elemzés és styling ajánlás elkészült."
            : "Elemzés elkészült, styling ajánlás előkészítve.",
      );
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function submitManualAnalysis() {
    if (!canSubmitManual) {
      setMessage("Válaszd ki mind a négy alap kategóriát a manuális elemzéshez.");
      return;
    }
    setIsAnalyzing(true);
    setMessage("Manuális elemzés mentése...");
    setAnalysis(null);
    setReadiness(null);
    setRecommendation(null);
    setTemplateRecommendation(null);

    try {
      const response = await fetch(
        buildClientApiUrl("/ai/eye-photos/analyses/manual"),
        {
          body: JSON.stringify({
            workspace_id: Number(workspaceId.trim()),
            client_id: Number(clientId.trim()),
            eye_shape_category: manualCategories.eye_shape_category,
            eye_distance_category: manualCategories.eye_distance_category,
            eyelid_category: manualCategories.eyelid_category,
            eye_depth_category: manualCategories.eye_depth_category,
            symmetry_category: manualCategories.symmetry_category ?? null,
            brow_height_category: manualCategories.brow_height_category ?? null,
          }),
          headers: { "content-type": "application/json" },
          method: "POST",
        },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }
      const result = (await response.json()) as AnalysisResponse;
      syncRouteWithAnalysis(result);
      setAnalysis(result);
      setClientId(String(result.client_id));
      setReviewStatus(result.review_status ?? "approved");
      setCorrectedEyeShape("");
      setCorrectedFeatures(prefillCorrectedFeatures(result));
      setReviewerNotes(result.reviewer_notes ?? "");
      await refreshReadiness(result.analysis_id, result.workspace_id);
      const stylingResult = await runStylingRecommendationForAnalysis(result, {
        progressMessage: "Manuális elemzés mentve, styling ajánlás készítése...",
      });
      setMessage(
        stylingResult?.status === "ready" || stylingResult?.status === "caution"
          ? "Manuális elemzés és styling ajánlás elkészült."
          : "Manuális elemzés mentve, styling ajánlás előkészítve.",
      );
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!analysis) {
      setMessage("Először futtass fotóelemzést.");
      return;
    }
    const trimmedCorrectedShape = correctedEyeShape.trim();
    const cleanedFeatures = nonNullCorrectedFeatures(correctedFeatures);
    if (
      reviewStatus === "corrected" &&
      !trimmedCorrectedShape &&
      !cleanedFeatures
    ) {
      setMessage(
        "Javított státuszhoz adj meg legalább egy javított szemformát vagy kategóriát.",
      );
      return;
    }

    setIsReviewing(true);
    setMessage("Szakmai review mentése...");

    try {
      const response = await fetch(
        buildClientApiUrl(`/ai/eye-photos/analyses/${analysis.analysis_id}/review`),
        {
          body: JSON.stringify({
            workspace_id: analysis.workspace_id,
            review_status: reviewStatus,
            human_corrected_eye_shape:
              reviewStatus === "corrected" ? trimmedCorrectedShape || null : null,
            human_corrected_features:
              reviewStatus === "corrected" ? cleanedFeatures : null,
            reviewer_notes: reviewerNotes.trim() || null,
          }),
          headers: {
            "content-type": "application/json",
          },
          method: "PATCH",
        },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }

      const result = (await response.json()) as ReviewResponse;
      const updatedAnalysis = analysis
        ? {
            ...analysis,
            human_corrected_eye_shape: result.human_corrected_eye_shape,
            human_corrected_features: result.human_corrected_features ?? null,
            review_status: result.review_status,
            reviewer_notes: result.reviewer_notes,
          }
        : null;
      setAnalysis((current) =>
        current && updatedAnalysis ? updatedAnalysis : current,
      );
      if (updatedAnalysis) {
        setCorrectedFeatures(prefillCorrectedFeatures(updatedAnalysis));
      }
      setReadiness(result.styling_readiness);
      setRecommendation(null);
      setTemplateRecommendation(null);
      if (updatedAnalysis) {
        const stylingResult = await runStylingRecommendationForAnalysis(updatedAnalysis, {
          progressMessage: "Review mentve, styling ajánlás frissítése...",
        });
        if (stylingResult === null) {
              return;
        }
      }
      setMessage("Review mentve, styling ajánlás frissítve.");
    } finally {
      setIsReviewing(false);
    }
  }

  async function runStylingRecommendationForAnalysis(
    targetAnalysis: AnalysisResponse,
    options: { progressMessage?: string } = {},
  ): Promise<StylingRecommendationResponse | null> {
    setIsRecommending(true);
    setMessage(options.progressMessage ?? "Styling ajánlás készítése...");
    setTemplateRecommendation(null);

    try {
      const response = await fetch(
        buildClientApiUrl(
          `/ai/eye-photos/analyses/${targetAnalysis.analysis_id}/styling-recommendations`,
        ),
        {
          body: JSON.stringify({
            workspace_id: targetAnalysis.workspace_id,
          }),
          headers: {
            "content-type": "application/json",
          },
          method: "POST",
        },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        return null;
      }

      const result = (await response.json()) as StylingRecommendationResponse;
      setRecommendation(result);
      return result;
    } finally {
      setIsRecommending(false);
    }
  }


  async function loadExistingAnalysis(analysisId: number, targetWorkspaceId: number) {
    setIsAnalyzing(true);
    setMessage(`#${analysisId} elemzés betöltése...`);
    setRecommendation(null);
    setTemplateRecommendation(null);
    try {
      const response = await fetch(
        buildClientApiUrl(
          `/ai/eye-photos/analyses/${analysisId}?workspace_id=${targetWorkspaceId}`,
        ),
        { cache: "no-store" },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }

      const result = (await response.json()) as AnalysisResponse;
      syncRouteWithAnalysis(result);
      setAnalysis(result);
      setRecommendation(result.styling_recommendation ?? null);
      setWorkspaceId(String(result.workspace_id));
      setClientId(String(result.client_id));
      clearSelectedPhotos();
      setReviewStatus(
        result.needs_new_photo ? "rejected" : result.review_status ?? "approved",
      );
      setCorrectedEyeShape(result.human_corrected_eye_shape ?? "");
      setCorrectedFeatures(prefillCorrectedFeatures(result));
      setReviewerNotes(result.reviewer_notes ?? "");
      await refreshReadiness(result.analysis_id, result.workspace_id);
      setMessage(`#${result.analysis_id} régi elemzés betöltve.`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setIsAnalyzing(false);
    }
  }


  async function createTemplateRecommendations(selectedStyling?: string) {
    if (!analysis) {
      setMessage("Először futtass fotóelemzést.");
      return;
    }
    const styling =
      selectedStyling ?? recommendation?.recommendations[0]?.styling ?? null;
    if (!styling) {
      setMessage("Először készíts guide-alapú styling ajánlást.");
      return;
    }

    setIsRecommendingTemplates(true);
    setMessage("Lashmap sablonok ajánlása...");

    try {
      const response = await fetch(
        buildClientApiUrl(
          `/ai/eye-photos/analyses/${analysis.analysis_id}/lashmap-template-recommendations`,
        ),
        {
          body: JSON.stringify({
            workspace_id: analysis.workspace_id,
            selected_styling: styling,
          }),
          headers: {
            "content-type": "application/json",
          },
          method: "POST",
        },
      );
      if (!response.ok) {
        setMessage(await readApiError(response));
        return;
      }

      const result = (await response.json()) as LashmapTemplateRecommendationResponse;
      setTemplateRecommendation(result);
      if (result.status !== "ready" && result.status !== "caution") {
        setMessage(
          result.fallback_reason ?? "Sablonajánlás csak óvatos fallbackként érhető el.",
        );
        return;
      }
      if (result.recommendations.length === 0) {
        setMessage("Nincs menthető sablonajánlat ehhez a stylinghoz.");
        return;
      }

      setMessage("Sablonajánlás elkészült. Válassz egy sablont a mentéshez.");
    } finally {
      setIsRecommendingTemplates(false);
    }
  }

  async function saveTemplateRecommendation(
    option: LashmapTemplateRecommendationOption,
  ) {
    if (!analysis || !templateRecommendation) {
      setMessage("Először kérj sablonajánlást.");
      return;
    }
    if (option.zones.length === 0) {
      setMessage("A választott sablon nem tartalmaz menthető zónákat.");
      return;
    }

    setIsSavingTemplate(true);
    setMessage("Sablon mentése vendéghez...");

    try {
      const createResponse = await fetch("/api/lashmaps", {
        body: JSON.stringify({
          workspace_id: templateRecommendation.workspace_id,
          client_id: templateRecommendation.client_id,
          name: `${option.template_name} - elemzés #${analysis.analysis_id}`,
          styling_type: option.styling_type,
          source: "template",
          notes: [
            option.rationale,
            ...option.warnings,
          ].join(" "),
          zones: option.zones.map(normalizeTemplateZoneForSave),
          is_asymmetric: option.is_asymmetric,
          left_zones: option.left_zones?.map(normalizeTemplateZoneForSave) ?? null,
          source_template_id: option.template_id,
          source_analysis_id: analysis.analysis_id,
        }),
        headers: {
          "content-type": "application/json",
        },
        method: "POST",
      });
      if (!createResponse.ok) {
        setMessage(await readApiError(createResponse));
        return;
      }

      const created = (await createResponse.json()) as CreatedLashmapResponse;
      if (!Number.isInteger(created.id) || created.id < 1) {
        setMessage("A lashmap mentése sikertelen: hiányzó azonosító.");
        return;
      }

      setMessage("Lashmap mentve, szerkesztő megnyitása...");
      router.push(`/lashmaps/${created.id}`);
    } finally {
      setIsSavingTemplate(false);
    }
  }

  async function refreshReadiness(analysisId: number, targetWorkspaceId: number) {
    const response = await fetch(
      buildClientApiUrl(
        `/ai/eye-photos/analyses/${analysisId}/styling-readiness?workspace_id=${targetWorkspaceId}`,
      ),
    );
    if (!response.ok) {
      return;
    }
    setReadiness((await response.json()) as StylingReadiness);
  }

  return (
    <div className="analysis-grid" data-analysis-mode={analysisMode}>
      <section
        className="analysis-mode-switcher"
        role="tablist"
        aria-label="Elemzés módja"
      >
        <span className="analysis-mode-switcher-label">Elemzés módja</span>
        <div className="analysis-mode-switcher-tabs">
          {(["manual", "ai"] as const).map((mode) => (
            <button
              key={mode}
              type="button"
              role="tab"
              aria-selected={analysisMode === mode}
              onClick={() => setAnalysisMode(mode)}
              className={
                "analysis-mode-switcher-tab" +
                (mode === "ai" ? " is-ai-tab" : "")
              }
            >
              {mode === "manual" ? (
                "Manuális"
              ) : (
                <>
                  AI
                  <Sparkles
                    aria-hidden="true"
                    size={14}
                    strokeWidth={2}
                    style={{ marginLeft: 6, verticalAlign: "-2px" }}
                  />
                </>
              )}
            </button>
          ))}
        </div>
        <span className="analysis-mode-switcher-caption">
          {analysisMode === "manual"
            ? "Kézzel válaszd ki a kategóriákat"
            : "AI elemzi a feltöltött fotókat"}
        </span>
      </section>

      <form className="review-editor analysis-form" onSubmit={submitAnalysis}>

        <section className="analysis-client-card" aria-label="Vendég választása">
          <div className="analysis-client-heading">
            <UserRound aria-hidden="true" size={18} strokeWidth={1.9} />
            <div>
              <strong>Vendég</strong>
              <span>
                {selectedClient
                  ? `${selectedClient.name} lesz az elemzés és a lashmap tulajdonosa`
                  : "Válassz vagy hozz létre vendégprofilt"}
              </span>
            </div>
          </div>

          <div className="analysis-inline-fields">
            <label className="review-field">
              <span>Vendég</span>
              <select
                className="analysis-select"
                disabled={isLoadingClients}
                onChange={(event) => handleClientChange(event.target.value)}
                value={clientId}
              >
                <option value="">Válassz vendégprofilt</option>
                {clients.map((client) => (
                  <option key={client.id} value={client.id}>
                    {client.name}
                    {client.phone ? ` - ${client.phone}` : ""}
                    {client.external_client_id
                      ? ` - külső ID: ${client.external_client_id}`
                      : ""}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {selectedClient ? (
            <div className="analysis-client-summary">
              <span>{selectedClient.phone ?? "nincs telefon"}</span>
              <span>{selectedClient.email ?? "nincs email"}</span>
              <span>
                {selectedClient.external_client_id
                  ? `vendégkezelő ID: ${selectedClient.external_client_id}`
                  : "nincs vendégkezelő link"}
              </span>
            </div>
          ) : null}

          <details className="analysis-quick-client">
            <summary>Új vendég gyors felvétele</summary>
            <div className="analysis-quick-client-grid">
              <label className="review-field">
                <span>Név</span>
                <input
                  autoComplete="name"
                  onChange={(event) => setQuickClientName(event.target.value)}
                  type="text"
                  value={quickClientName}
                />
              </label>
              <label className="review-field">
                <span>Telefon</span>
                <input
                  autoComplete="tel"
                  onChange={(event) => setQuickClientPhone(event.target.value)}
                  type="tel"
                  value={quickClientPhone}
                />
              </label>
              <label className="review-field">
                <span>Email</span>
                <input
                  autoComplete="email"
                  onChange={(event) => setQuickClientEmail(event.target.value)}
                  type="email"
                  value={quickClientEmail}
                />
              </label>
              <button
                className="review-action-button"
                disabled={isCreatingClient}
                onClick={() => void createQuickClient()}
                type="button"
              >
                {isCreatingClient ? (
                  <Loader2
                    aria-hidden="true"
                    className="is-spinning"
                    size={15}
                    strokeWidth={2}
                  />
                ) : (
                  <Plus aria-hidden="true" size={15} strokeWidth={2} />
                )}
                Vendég mentése
              </button>
            </div>
          </details>

          {clientMessage ? (
            <p className="analysis-client-message">{clientMessage}</p>
          ) : null}
        </section>

        {analysisMode === "manual" ? (
          <section
            className="analysis-manual-categories"
            aria-label="Manuális kategóriák"
            style={{ display: "flex", flexDirection: "column", gap: 10 }}
          >
            {humanCorrectedCategoryFields.map((field) => {
              const isRequired = [
                "eye_shape_category",
                "eye_distance_category",
                "eyelid_category",
                "eye_depth_category",
              ].includes(field.key);
              return (
                <label key={field.key} className="review-field">
                  <span>
                    {field.label}
                    {isRequired ? " *" : " (opcionális)"}
                  </span>
                  <select
                    className="analysis-select"
                    value={manualCategories[field.key] ?? ""}
                    onChange={(event) =>
                      setManualCategories((current) => ({
                        ...current,
                        [field.key]: event.target.value || null,
                      }))
                    }
                  >
                    <option value="">Válassz…</option>
                    {categoryOptions[field.key].map((option) => (
                      <option key={option.slug} value={option.label}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </label>
              );
            })}
          </section>
        ) : null}

        <label className="review-field">
          <span>
            Teljes arc fotó
            {analysisMode === "manual" ? " (opcionális)" : ""}
          </span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif"
            name="full_face_photo"
            onChange={(event) => setFullFacePhoto(event.target.files?.[0] ?? null)}
            ref={fullFacePhotoInputRef}
            type="file"
          />
        </label>

        <label className="review-field">
          <span>
            Szemközeli fotó
            {analysisMode === "manual" ? " (opcionális)" : ""}
          </span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif"
            name="eye_closeup_photo"
            onChange={(event) => setEyeCloseupPhoto(event.target.files?.[0] ?? null)}
            ref={eyeCloseupPhotoInputRef}
            type="file"
          />
        </label>

        <label className="review-field">
          <span>
            Oldal/profil fotó
            {analysisMode === "manual" ? " (opcionális)" : ""}
          </span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif"
            name="side_profile_photo"
            onChange={(event) => setSideProfilePhoto(event.target.files?.[0] ?? null)}
            ref={sideProfilePhotoInputRef}
            type="file"
          />
        </label>

        <p className="analysis-privacy-note">
          {analysisMode === "manual"
            ? "Manuális módban csak a kategóriák kötelezők; fotókat opcionálisan adhatsz hozzá a vendégkartonhoz."
            : "Az eredeti fotók csak az elemzéshez kellenek, a folyamat lezárásakor törlődnek. A vendégkartonon strukturált elemzés és kis előnézet marad."}
        </p>

        {analysisUploadError ? (
          <p className="analysis-upload-error">
            <AlertTriangle aria-hidden="true" size={15} strokeWidth={2} />
            <span>{analysisUploadError}</span>
          </p>
        ) : null}

        <div className="review-actions">
          <button
            className="review-action-button review-action-primary"
            disabled={
              analysisMode === "manual"
                ? !canSubmitManual || isAnalyzing
                : !canAttemptAnalysis || isAnalyzing
            }
            type="submit"
          >
            {isAnalyzing ? (
              <Loader2
                aria-hidden="true"
                className="is-spinning"
                size={17}
                strokeWidth={2}
              />
            ) : analysisMode === "manual" ? (
              <Save aria-hidden="true" size={17} strokeWidth={2} />
            ) : (
              <RefreshCw aria-hidden="true" size={17} strokeWidth={2} />
            )}
            {analysisMode === "manual"
              ? "Manuális elemzés mentése"
              : "AI elemzés indítása"}
          </button>
        </div>
      </form>

      {isAnalyzing || analysis ? (
        <section className="source-preview-panel analysis-result-panel" aria-label="Elemzés eredmény">
          <div className="source-preview-topline">
            <span className="knowledge-status">
              {analysis ? reviewStatusLabels[analysis.review_status] : "Fotóelemzés"}
            </span>
            {isAnalyzing ? (
              <span className="knowledge-status status-running">Folyamatban</span>
            ) : null}
            {analysis?.needs_new_photo ? (
              <span className="knowledge-status status-rejected">Új fotó kell</span>
            ) : null}
          </div>

          {isAnalyzing ? (
            <div className="analysis-thinking-state" role="status" aria-live="polite">
              <div className="analysis-thinking-mark" aria-hidden="true">
                <span className="analysis-thinking-ring analysis-thinking-ring-outer" />
                <span className="analysis-thinking-ring analysis-thinking-ring-inner" />
                <Sparkles size={28} strokeWidth={2} />
              </div>
              <div className="analysis-thinking-copy">
                <strong>Fotóelemzés folyamatban</strong>
                <span>Képek ellenőrzése és szemforma becslése...</span>
              </div>
              <div className="analysis-thinking-steps" aria-hidden="true">
                <span>Fotók</span>
                <span>Profil</span>
                <span>Szemforma</span>
              </div>
            </div>
          ) : analysis ? (
            analysis.analysis_mode === "manual" ? (
              <AnalysisCategoryChips
                className="analysis-detail-summary-categories"
                items={analysisCategoryDecisions(analysis)}
              />
            ) : (
              <details className="analysis-detail-collapse">
                <summary>
                  <div className="analysis-detail-summary-copy">
                    <strong>AI elemzés</strong>
                    <span>{Math.round(analysis.confidence * 100)}% bizonyosság</span>
                  </div>
                  <AnalysisCategoryChips
                    className="analysis-detail-summary-categories"
                    items={analysisCategoryDecisions(analysis)}
                  />
                  <ChevronDown
                    aria-hidden="true"
                    className="analysis-detail-collapse-chevron"
                    size={18}
                    strokeWidth={2}
                  />
                </summary>
                <div className="analysis-detail-collapse-body">
                  <dl className="analysis-facts">
                    <div>
                      <dt>Szemforma kategória</dt>
                      <dd>{analysisEyeShapeCategory(analysis)}</dd>
                    </div>
                    {analysis.features.almond_variant ? (
                      <div>
                        <dt>Mandula altípus</dt>
                        <dd>{analysis.features.almond_variant}</dd>
                      </div>
                    ) : null}
                    <div>
                      <dt>Szemtávolság kategória</dt>
                      <dd>{analysisEyeDistanceCategory(analysis)}</dd>
                    </div>
                    <div>
                      <dt>Szemhéj kategória</dt>
                      <dd>{analysisEyelidCategory(analysis)}</dd>
                    </div>
                    <div>
                      <dt>Szemmélység kategória</dt>
                      <dd>{analysisEyeDepthCategory(analysis)}</dd>
                    </div>
                    <div>
                      <dt>Fotóminőség</dt>
                      <dd>{analysis.photo_quality}</dd>
                    </div>
                    <div>
                      <dt>Aszimmetria</dt>
                      <dd>{analysis.features.asymmetry_notes ?? "nem látszik jelentős eltérés"}</dd>
                    </div>
                    <div>
                      <dt>Pillaállomány</dt>
                      <dd>{analysis.features.natural_lash_density ?? "nincs adat"}</dd>
                    </div>
                  </dl>

                  <MessageList title="Figyelmeztetések" items={analysis.warnings} />
                  <MessageList title="Újrafotó okai" items={analysis.retake_reasons} />
                </div>
              </details>
            )
          ) : null}
        </section>
      ) : null}

      {analysis && analysis.analysis_mode !== "manual" ? (
        <form className="review-editor analysis-review-panel" onSubmit={submitReview}>
          <div className="review-editor-topline">
            <span className="knowledge-status">Szakmai review</span>
            {readiness?.can_start_styling ? (
              <span className="knowledge-status status-approved">Styling indulhat</span>
            ) : (
              <span className="knowledge-status status-needs_revision">Styling blokkolt</span>
            )}
          </div>

          <label className="review-field">
            <span>Review státusz</span>
            <select
              className="analysis-select"
              onChange={(event) => setReviewStatus(event.target.value as ReviewStatus)}
              value={reviewStatus}
            >
              <option value="approved">Jóváhagyva</option>
              <option value="corrected">Javítva</option>
              <option value="rejected">Elutasítva</option>
              <option value="pending_review">Ellenőrzésre vár</option>
            </select>
          </label>

          {reviewStatus === "corrected" ? (
            <>
              <div className="review-corrected-grid">
                {humanCorrectedCategoryFields.map(({ key, label }) => (
                  <label className="review-field" key={key}>
                    <span>{label}</span>
                    <select
                      className="analysis-select"
                      onChange={(event) =>
                        setCorrectedFeatures((current) => ({
                          ...current,
                          [key]: event.target.value || null,
                        }))
                      }
                      value={correctedFeatures[key] ?? ""}
                    >
                      <option value="">— nincs megadva —</option>
                      {categoryOptions[key].map((option) => (
                        <option key={option.slug} value={option.label}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              <label className="review-field">
                <span>Javított szemforma (opcionális szöveg)</span>
                <input
                  onChange={(event) => setCorrectedEyeShape(event.target.value)}
                  placeholder="pl. rejtett szemhéjú + mandula szem"
                  type="text"
                  value={correctedEyeShape}
                />
              </label>
            </>
          ) : null}

          <label className="review-field">
            <span>Review jegyzet (opcionális)</span>
            <textarea
              className="short-textarea"
              onChange={(event) => setReviewerNotes(event.target.value)}
              value={reviewerNotes}
            />
          </label>

          <div className="analysis-readiness">
            <CheckCircle2 aria-hidden="true" size={18} strokeWidth={2} />
            <div>
              <strong>
                {readiness?.effective_eye_shape
                  ? `Döntési szemforma: ${readiness.effective_eye_shape}`
                  : "Még nincs használható döntési szemforma"}
              </strong>
              <span>
                {readiness?.block_reason ??
                  `Döntési alap: ${readiness?.decision_basis ?? "nincs adat"}`}
              </span>
            </div>
          </div>

          <div className="review-actions">
            <button
              className="review-action-button review-action-primary"
              disabled={isReviewing}
              type="submit"
            >
              {isReviewing ? (
                <Loader2
                  aria-hidden="true"
                  className="is-spinning"
                  size={17}
                  strokeWidth={2}
                />
              ) : (
                <Save aria-hidden="true" size={17} strokeWidth={2} />
              )}
              Review mentése
            </button>
          </div>
        </form>
      ) : null}

      {analysis ? (
        <section className="review-editor analysis-recommendation-panel">
          <div className="review-editor-topline">
            <span className="knowledge-status">Styling ajánló</span>
            {recommendation ? (
              <span
                className={`knowledge-status ${recommendationStatusClass(
                  recommendation.status,
                )}`}
              >
                {recommendationStatusLabels[recommendation.status]}
              </span>
            ) : null}
            {isRecommending ? (
              <span className="knowledge-status status-running">Készül</span>
            ) : null}
          </div>

          {!recommendation ? (
            <>
              <div className="analysis-readiness">
                <Sparkles aria-hidden="true" size={18} strokeWidth={2} />
                <div>
                  <strong>
                    {readiness?.can_start_styling
                      ? "Guide-alapú ajánlás alapja:"
                      : "A styling ajánló még vár a használható döntési szemformára"}
                  </strong>
                  {readiness?.can_start_styling && readiness.effective_eye_shape ? (
                    <EyeShapeLineLabel
                      className="analysis-readiness-eye-shape"
                      value={readiness.effective_eye_shape}
                    />
                  ) : null}
                  <span>
                    {readiness?.block_reason ??
                      `Döntési alap: ${readiness?.decision_basis ?? "nincs adat"}`}
                  </span>
                </div>
              </div>
              {readiness?.can_start_styling ? (
                <div className="review-actions">
                  <button
                    className="review-action-button review-action-primary"
                    disabled={isRecommending}
                    onClick={() =>
                      void runStylingRecommendationForAnalysis(analysis, {
                        progressMessage: "Styling ajánlás készítése...",
                      })
                    }
                    type="button"
                  >
                    {isRecommending ? (
                      <Loader2
                        aria-hidden="true"
                        className="is-spinning"
                        size={17}
                        strokeWidth={2}
                      />
                    ) : (
                      <Sparkles aria-hidden="true" size={17} strokeWidth={2} />
                    )}
                    Styling ajánlás
                  </button>
                </div>
              ) : null}
            </>
          ) : null}

          {recommendation ? (
            <StylingRecommendationPanel
              isRecommendingTemplates={isRecommendingTemplates}
              onRecommendTemplates={createTemplateRecommendations}
              recommendation={recommendation}
            />
          ) : null}
          {templateRecommendation ? (
            <TemplateRecommendationPanel
              isSavingTemplate={isSavingTemplate}
              onSaveTemplate={saveTemplateRecommendation}
              recommendation={templateRecommendation}
            />
          ) : null}
        </section>
      ) : null}

      <p className={message.includes("hiba") ? "review-message error" : "review-message"}>
        {message}
      </p>
    </div>
  );
}

function StylingRecommendationPanel({
  isRecommendingTemplates,
  onRecommendTemplates,
  recommendation,
}: {
  isRecommendingTemplates: boolean;
  onRecommendTemplates: (selectedStyling?: string) => void;
  recommendation: StylingRecommendationResponse;
}) {
  const stylingGoalParts = recommendation.styling_goal
    ? parseStylingGoalParts(recommendation.styling_goal)
    : [];

  return (
    <div className="styling-recommendation-result">
      {recommendation.styling_goal ? (
        <CollapsibleSection title="Styling cél">
          {stylingGoalParts.length > 0 ? (
            <ul className="styling-goal-list">
              {stylingGoalParts.map((part, index) => (
                <li key={`${index}-${part.category}`} className="styling-goal-item">
                  <span className="styling-goal-category">{part.category}</span>
                  <span className="styling-goal-text">{part.text}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="analysis-collapsible-text">{recommendation.styling_goal}</p>
          )}
        </CollapsibleSection>
      ) : null}

      {recommendation.recommendations.length > 0 ? (
        <div className="styling-recommendation-list">
          {recommendation.recommendations.map((item) => (
            <details
              className="styling-recommendation-item"
              key={`${item.rank}-${item.styling}`}
            >
              <summary className="styling-recommendation-item-summary">
                <span className="knowledge-status">#{item.rank}</span>
                <h3>{item.styling}</h3>
                <ChevronDown
                  aria-hidden="true"
                  className="styling-recommendation-item-chevron"
                  size={18}
                  strokeWidth={2}
                />
              </summary>
              <div className="styling-recommendation-item-body">
                <p>{stylingEffectCopy(item.styling)}</p>
                <InlineList
                  label="Ajánlott ívek"
                  values={
                    item.recommended_curls.length > 0
                      ? item.recommended_curls
                      : recommendation.recommended_curls
                  }
                />
                <InlineList
                  label="Feltételesen használható ívek"
                  values={
                    (item.conditional_curls ?? []).length > 0
                      ? item.conditional_curls ?? []
                      : recommendation.conditional_curls ?? []
                  }
                />
                <InlineList
                  label="Kerülendő ívek"
                  values={
                    (item.avoid_curls ?? []).length > 0
                      ? item.avoid_curls ?? []
                      : recommendation.avoid_curls
                  }
                />
                <div className="review-actions">
                  <button
                    className="review-action-button"
                    disabled={isRecommendingTemplates}
                    onClick={() => onRecommendTemplates(item.styling)}
                    type="button"
                  >
                    {isRecommendingTemplates ? (
                      <Loader2
                        aria-hidden="true"
                        className="is-spinning"
                        size={17}
                        strokeWidth={2}
                      />
                    ) : (
                      <Sparkles aria-hidden="true" size={17} strokeWidth={2} />
                    )}
                    Sablonok ajánlása
                  </button>
                </div>
              </div>
            </details>
          ))}
        </div>
      ) : (
        <div className="analysis-message-list">
          <strong>Nincs éles styling lista</strong>
          <ul>
            <li>{recommendation.fallback_reason ?? "Az ajánló óvatos fallback választ adott."}</li>
          </ul>
        </div>
      )}

      <CollapsibleSection title="Ajánlott és kerülendő elemek">
        <div className="styling-recommendation-grid">
          <InlineList label="Ajánlott stylingok" values={recommendation.recommended_stylings} />
          <InlineList
            label="Feltételes stylingok"
            values={recommendation.conditional_stylings ?? []}
          />
          <InlineList label="Kerülendő stylingok" values={recommendation.avoid_stylings} />
          <InlineList label="Ajánlott ívek" values={recommendation.recommended_curls} />
          <InlineList
            label="Feltételes ívek"
            values={recommendation.conditional_curls ?? []}
          />
          <InlineList label="Kerülendő ívek" values={recommendation.avoid_curls} />
        </div>
      </CollapsibleSection>

      {recommendation.length_logic ||
      recommendation.mapping_direction ||
      recommendation.preferred_effect ? (
        <CollapsibleSection title="Szakmai logika">
          <dl className="styling-recommendation-notes">
            {recommendation.length_logic ? (
              <div>
                <dt>Hosszlogika</dt>
                <dd>{recommendation.length_logic}</dd>
              </div>
            ) : null}
            {recommendation.mapping_direction ? (
              <div>
                <dt>Mapping irány</dt>
                <dd>{recommendation.mapping_direction}</dd>
              </div>
            ) : null}
            {recommendation.preferred_effect ? (
              <div>
                <dt>Preferált hatás</dt>
                <dd>{recommendation.preferred_effect}</dd>
              </div>
            ) : null}
          </dl>
        </CollapsibleSection>
      ) : null}

      <MessageList title="Figyelmeztetések" items={recommendation.warnings} />

      {recommendation.linked_knowledge_items.length > 0 ? (
        <CollapsibleSection title="Belső szakmai háttér">
          <div className="styling-source-list">
            <div className="styling-source-row">
              <span>Kapcsolt tudáselemek</span>
              <p>{recommendation.linked_knowledge_items.length} elem</p>
            </div>
            {recommendation.linked_knowledge_items.slice(0, 6).map((item) => (
              <div className="styling-source-row" key={item.id}>
                <span>
                  {item.source_document_name ?? "Forrás"} / {item.source_page}. oldal
                </span>
                <p>{item.title}</p>
              </div>
            ))}
          </div>
        </CollapsibleSection>
      ) : null}
    </div>
  );
}


function parseStylingGoalParts(
  value: string,
): { category: string; text: string }[] {
  return value
    .split(/;\s*/)
    .map((chunk) => chunk.trim())
    .filter(Boolean)
    .map((chunk) => {
      const separatorIndex = chunk.indexOf(":");
      if (separatorIndex === -1) return { category: "", text: chunk };
      return {
        category: chunk.slice(0, separatorIndex).trim(),
        text: chunk.slice(separatorIndex + 1).trim(),
      };
    });
}


function CollapsibleSection({
  children,
  defaultOpen = false,
  title,
}: {
  children: ReactNode;
  defaultOpen?: boolean;
  title: string;
}) {
  return (
    <details className="analysis-collapsible-section" open={defaultOpen}>
      <summary>
        <strong>{title}</strong>
        <ChevronDown aria-hidden="true" size={18} strokeWidth={2} />
      </summary>
      <div className="analysis-collapsible-section-body">{children}</div>
    </details>
  );
}


function TemplateRecommendationPanel({
  isSavingTemplate,
  onSaveTemplate,
  recommendation,
}: {
  isSavingTemplate: boolean;
  onSaveTemplate: (option: LashmapTemplateRecommendationOption) => void;
  recommendation: LashmapTemplateRecommendationResponse;
}) {
  return (
    <div className="lashmap-draft-result">
      <div className="review-editor-topline">
        <span
          className={`knowledge-status ${recommendationStatusClass(
            recommendation.status,
          )}`}
        >
          {templateRecommendationStatusLabels[recommendation.status]}
        </span>
        <span className="knowledge-type">
          {recommendation.selected_styling ?? "nincs styling"}
        </span>
      </div>

      {recommendation.recommendations.length > 0 ? (
        <div className="styling-recommendation-list">
          {recommendation.recommendations.map((option) => (
            <article
              className="styling-recommendation-item"
              key={option.template_id}
            >
              <div className="styling-recommendation-item-header">
                <span className="knowledge-status">#{option.rank}</span>
                <h3>{option.template_name}</h3>
              </div>
              <p>{option.rationale}</p>
              <p>{option.guest_explanation}</p>
              <div className="styling-inline-list">
                <span>Illeszkedés</span>
                <strong>{option.score} pont</strong>
              </div>
              <div className="lashmap-draft-zones">
                {option.zones.map((zone) => (
                  <div className="lashmap-draft-zone" key={zone.zone_index}>
                    <div>
                      <span>#{zone.zone_index}</span>
                      <strong>{zone.name}</strong>
                    </div>
                    <dl>
                      <div>
                        <dt>Tartomány</dt>
                        <dd>
                          {zone.start_percent}-{zone.end_percent}%
                        </dd>
                      </div>
                      <div>
                        <dt>Hossz</dt>
                        <dd>{zone.length_mm} mm</dd>
                      </div>
                      <div>
                        <dt>Ív</dt>
                        <dd>{zone.curl}</dd>
                      </div>
                    </dl>
                    {zone.notes ? <p>{zone.notes}</p> : null}
                  </div>
                ))}
              </div>
              <MessageList title="Sablon figyelmeztetések" items={option.warnings} />
              <div className="review-actions">
                <button
                  className="review-action-button review-action-primary"
                  disabled={isSavingTemplate}
                  onClick={() => onSaveTemplate(option)}
                  type="button"
                >
                  {isSavingTemplate ? (
                    <Loader2
                      aria-hidden="true"
                      className="is-spinning"
                      size={17}
                      strokeWidth={2}
                    />
                  ) : (
                    <Save aria-hidden="true" size={17} strokeWidth={2} />
                  )}
                  Sablon mentése vendéghez
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="analysis-message-list">
          <strong>Nincs ajánlható sablon</strong>
          <ul>
            <li>
              {recommendation.fallback_reason ??
                "A sablonajánlás nem készíthető el biztonságosan."}
            </li>
          </ul>
        </div>
      )}

      <MessageList title="Sablonajánlás figyelmeztetések" items={recommendation.warnings} />
    </div>
  );
}

function clearFileInputValue(input: HTMLInputElement | null) {
  if (input?.value) {
    input.value = "";
  }
}

function getSubmittedPhoto(
  form: HTMLFormElement,
  fieldName: string,
  fallback: File | null,
): File | null {
  const formValue = new FormData(form).get(fieldName);
  if (formValue instanceof File && formValue.size > 0) {
    return formValue;
  }
  return fallback;
}

type AnalysisCategoryDecision = {
  label: string;
  value: string;
};

function AnalysisCategoryChips({
  className,
  items,
}: {
  className?: string;
  items: AnalysisCategoryDecision[];
}) {
  return (
    <span
      className={["analysis-category-line", className].filter(Boolean).join(" ")}
    >
      {items.map((item) => (
        <span className="analysis-category-chip" key={item.label}>
          <small>{item.label}</small>
          <strong>{item.value}</strong>
        </span>
      ))}
    </span>
  );
}

function analysisCategoryDecisions(
  analysis: AnalysisResponse,
): AnalysisCategoryDecision[] {
  return [
    { label: "Szemforma", value: analysisEyeShapeCategory(analysis) },
    { label: "Szemtávolság", value: analysisEyeDistanceCategory(analysis) },
    { label: "Szemhéj", value: analysisEyelidCategory(analysis) },
    { label: "Szemmélység", value: analysisEyeDepthCategory(analysis) },
    { label: "Szimmetria", value: analysisSymmetryCategory(analysis) },
    { label: "Szemöldök magasság", value: analysisBrowHeightCategory(analysis) },
  ];
}

function analysisBrowHeightCategory(analysis: AnalysisResponse): string {
  return (
    normalizedText(analysis.human_corrected_features?.brow_height_category) ??
    normalizedText(analysis.features.brow_height_category) ??
    "kézzel besorolandó"
  );
}

function analysisSymmetryCategory(analysis: AnalysisResponse): string {
  const humanValue = normalizedText(analysis.human_corrected_features?.symmetry_category);
  if (humanValue) {
    return humanValue;
  }
  const aiValue = normalizedText(analysis.features.symmetry_category);
  if (!aiValue) {
    return "kézzel besorolandó";
  }
  const score = analysis.features.asymmetry_score;
  if (score == null) {
    return aiValue;
  }
  // Threshold 0.19: show score + a rough confidence hint (distance from line).
  const distance = Math.abs(score - 0.19);
  const confidence =
    distance < 0.03 ? "határeset" : distance < 0.1 ? "közepes" : "erős";
  return `${aiValue} (${score.toFixed(2)} · ${confidence})`;
}

function analysisEyeShapeCategory(analysis: AnalysisResponse): string {
  return (
    normalizedText(analysis.features.eye_shape_category) ??
    normalizedText(analysis.features.primary_eye_shape) ??
    normalizedText(analysis.ai_suggested_eye_shape) ??
    "nincs adat"
  );
}

function analysisEyeDistanceCategory(analysis: AnalysisResponse): string {
  return (
    normalizedText(analysis.features.eye_distance_category) ??
    normalizedText(analysis.features.eye_spacing) ??
    "nincs adat"
  );
}

function analysisEyelidCategory(analysis: AnalysisResponse): string {
  return (
    normalizedText(analysis.features.eyelid_category) ??
    normalizedText(analysis.features.eyelid_state) ??
    "nincs adat"
  );
}

function analysisEyeDepthCategory(analysis: AnalysisResponse): string {
  return (
    normalizedText(analysis.features.eye_depth_category) ??
    normalizedText(analysis.features.orbital_depth) ??
    "nincs adat"
  );
}

function normalizedText(value: string | null | undefined): string | undefined {
  const trimmedValue = value?.trim();
  if (!trimmedValue) {
    return undefined;
  }
  // Treat the LLM's "gave up" sentinel as a missing value so chip helpers
  // can fall through to a friendlier placeholder instead of showing the
  // literal string to the reviewer.
  if (trimmedValue.toLowerCase() === "nem megállapítható") {
    return undefined;
  }
  return trimmedValue;
}

function EyeShapeLineLabel({
  className,
  value,
}: {
  className?: string;
  value: string;
}) {
  return (
    <span className={["eye-shape-line-label", className].filter(Boolean).join(" ")}>
      {eyeShapeLabelLines(value).map((line, index) => (
        <span key={`${line}-${index}`}>{line}</span>
      ))}
    </span>
  );
}

function eyeShapeLabelLines(value: string): string[] {
  const labels = value
    .split(/\s*\+\s*/)
    .map((label) => label.trim())
    .filter(Boolean);
  return labels.length > 0 ? labels : [value];
}

function stylingEffectCopy(styling: string): string {
  const key = styling
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("hu-HU")
    .replace(/[^a-z0-9]+/g, "_");

  if (key.includes("cat") || key.includes("cica")) {
    return "A külső szemzug felé nyújtja a tekintetet, cicásabb és hosszítottabb hatást ad.";
  }
  if (key.includes("doll") || key.includes("baba")) {
    return "Középen nyitja a tekintetet, frissebb és kerekebb hatást ad.";
  }
  if (key.includes("squirrel") || key.includes("mokus")) {
    return "Finoman emeli a külső harmadot, miközben nem húzza túl hosszúra a szemvéget.";
  }
  if (key.includes("wet")) {
    return "Texturáltabb, látványosabb pillaképet ad, miközben a forma könnyed marad.";
  }
  if (key.includes("lami")) {
    return "Természetesebb, rendezett és emeltebb hatást ad erősen épített érzet nélkül.";
  }
  if (key.includes("anime")) {
    return "Nyitottabb, babásabb hatást ad kiemeltebb tüskékkel és játékos ritmussal.";
  }
  if (key.includes("fox")) {
    return "Erősen kifelé nyújtja a tekintetet, karakteresebb, keskenyítő hatással.";
  }
  if (key.includes("eyeliner")) {
    return "Tusvonal-szerű, sűrűbb felső kontúrt ad, határozottabb szemkerettel.";
  }
  if (key.includes("sugaras") || key.includes("spiky")) {
    return "Sugaras, tüskésebb textúrát ad; karakteresebb, mégis könnyed hatást kelt.";
  }
  return `${styling} formában rendezi a hosszokat, hogy a tekintet arányosabb és frissebb legyen.`;
}

function InlineList({ label, values }: { label: string; values: string[] }) {
  return (
    <div className="styling-inline-list">
      <span>{label}</span>
      <strong>{values.length > 0 ? values.join(", ") : "nincs adat"}</strong>
    </div>
  );
}

function MessageList({
  items,
  title,
}: {
  items: string[];
  title: string;
}) {
  if (items.length === 0) {
    return null;
  }

  return (
    <div className="analysis-message-list">
      <strong>{title}</strong>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

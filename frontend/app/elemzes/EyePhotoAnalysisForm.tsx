"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  UserRound,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { buildClientApiUrl } from "@/lib/client-api";

type ReviewStatus = "pending_review" | "approved" | "corrected" | "rejected";
type StylingRecommendationStatus = "ready" | "caution" | "fallback" | "blocked";
type LashmapTemplateRecommendationStatus = "ready" | "caution" | "fallback" | "blocked";
type StylingType =
  | "doll"
  | "cat_eye"
  | "squirrel"
  | "wet"
  | "lami"
  | "anime"
  | "fox"
  | "eyeliner";

type EyePhotoFeatureSet = {
  ai_suggested_eye_shape: string;
  eye_spacing: string;
  outer_corner_direction: string;
  eyelid_state: string;
  orbital_depth?: string | null;
  profile_depth_notes?: string | null;
  brow_position?: string | null;
  natural_lash_density?: string | null;
  natural_lash_direction?: string | null;
  natural_lash_load_capacity?: string | null;
  asymmetry_notes?: string | null;
  visible_constraints: string[];
};

type StylingReadiness = {
  can_start_styling: boolean;
  decision_basis: string;
  effective_eye_shape?: string | null;
  review_status: ReviewStatus;
  confidence?: number | null;
  needs_new_photo: boolean;
  warnings: string[];
  requires_caution: boolean;
  block_reason?: string | null;
};

type AnalysisResponse = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  photo_quality: string;
  is_photo_suitable: boolean;
  needs_new_photo: boolean;
  retake_reasons: string[];
  confidence: number;
  ai_suggested_eye_shape: string;
  human_corrected_eye_shape?: string | null;
  review_status: ReviewStatus;
  reviewer_notes?: string | null;
  side_profile_photo_id?: number | null;
  features: EyePhotoFeatureSet;
  warnings: string[];
};

type ReviewResponse = {
  analysis_id: number;
  ai_suggested_eye_shape?: string | null;
  human_corrected_eye_shape?: string | null;
  review_status: ReviewStatus;
  reviewer_notes?: string | null;
  styling_readiness: StylingReadiness;
};

type EyeShapeGuideSourcePage = {
  source_document_id: number;
  source_document_name: string;
  source_page: number;
};

type EyeShapeGuideLinkedKnowledgeItem = {
  id: number;
  item_type: string;
  title: string;
  body: string;
  source_quote?: string | null;
  source_document_name?: string | null;
  source_page: number;
};

type StylingRecommendationOption = {
  rank: number;
  styling: string;
  rationale: string;
  guest_explanation: string;
  recommended_curls: string[];
  length_logic?: string | null;
  mapping_direction?: string | null;
  preferred_effect?: string | null;
  warnings: string[];
};

type StylingRecommendationResponse = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  status: StylingRecommendationStatus;
  decision_basis: string;
  eye_shape_input?: string | null;
  effective_eye_shape?: string | null;
  guide_id?: number | null;
  guide_slug?: string | null;
  guide_name_hu?: string | null;
  styling_goal?: string | null;
  recommended_stylings: string[];
  avoid_stylings: string[];
  recommended_curls: string[];
  avoid_curls: string[];
  length_logic?: string | null;
  mapping_direction?: string | null;
  preferred_effect?: string | null;
  warnings: string[];
  source_pages: EyeShapeGuideSourcePage[];
  linked_knowledge_items: EyeShapeGuideLinkedKnowledgeItem[];
  recommendations: StylingRecommendationOption[];
  requires_caution: boolean;
  fallback_reason?: string | null;
};


type LashmapTemplateRecommendationZone = {
  zone_index: number;
  name: string;
  start_percent: number;
  end_percent: number;
  length_mm: number;
  curl: string;
  notes?: string | null;
  subzones?: Array<{
    subzone_index: number;
    length_mm: number;
    curl: string;
  }>;
};

type LashmapTemplateRecommendationOption = {
  rank: number;
  score: number;
  template_id: number;
  template_name: string;
  styling_type: StylingType;
  eye_shape_type: string;
  rationale: string;
  guest_explanation: string;
  warnings: string[];
  zones: LashmapTemplateRecommendationZone[];
  is_asymmetric: boolean;
  left_zones: LashmapTemplateRecommendationZone[] | null;
  recommendation_tags: string[];
  caution_tags: string[];
  avoid_tags: string[];
};

type LashmapTemplateRecommendationResponse = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  status: LashmapTemplateRecommendationStatus;
  decision_basis: string;
  effective_eye_shape?: string | null;
  guide_id?: number | null;
  guide_slug?: string | null;
  guide_name_hu?: string | null;
  selected_styling?: string | null;
  warnings: string[];
  source_pages: EyeShapeGuideSourcePage[];
  linked_knowledge_items: EyeShapeGuideLinkedKnowledgeItem[];
  recommendations: LashmapTemplateRecommendationOption[];
  requires_caution: boolean;
  fallback_reason?: string | null;
};

type CreatedLashmapResponse = {
  id: number;
};

type ClientOption = {
  id: number;
  workspace_id: number;
  name: string;
  email: string | null;
  phone: string | null;
  notes: string | null;
  external_source: string | null;
  external_client_id: string | null;
  external_salon_id: string | null;
  integration_status: "unlinked" | "linked" | "imported" | "conflict";
  last_synced_at: string | null;
};

type AnalysisSelectedEventDetail = {
  analysisId: number;
  workspaceId: number;
};

type AnalysisDeletedEventDetail = {
  analysisId: number;
  workspaceId: number;
};

const reviewStatusLabels: Record<ReviewStatus, string> = {
  pending_review: "Ellenorzesre var",
  approved: "Jovahagyva",
  corrected: "Javitva",
  rejected: "Elutasitva",
};

const recommendationStatusLabels: Record<StylingRecommendationStatus, string> = {
  ready: "Ajanlas kesz",
  caution: "Ovatos ajanlas",
  fallback: "Ovatos fallback",
  blocked: "Blokkolva",
};


const templateRecommendationStatusLabels: Record<LashmapTemplateRecommendationStatus, string> = {
  ready: "Sablonajanlas kesz",
  caution: "Ovatos sablonajanlas",
  fallback: "Ovatos fallback",
  blocked: "Blokkolva",
};

const maxEyePhotoUploadBytes = 12 * 1024 * 1024;

function notifyValidationReportChanged() {
  window.dispatchEvent(new Event("eye-photo-validation-changed"));
}

function isAnalysisSelectedEvent(
  event: Event,
): event is CustomEvent<AnalysisSelectedEventDetail> {
  if (!("detail" in event)) {
    return false;
  }
  const detail = (event as CustomEvent<Partial<AnalysisSelectedEventDetail>>).detail;
  return (
    typeof detail?.analysisId === "number" &&
    typeof detail.workspaceId === "number"
  );
}

function isAnalysisDeletedEvent(
  event: Event,
): event is CustomEvent<AnalysisDeletedEventDetail> {
  if (!("detail" in event)) {
    return false;
  }
  const detail = (event as CustomEvent<Partial<AnalysisDeletedEventDetail>>).detail;
  return (
    typeof detail?.analysisId === "number" &&
    typeof detail.workspaceId === "number"
  );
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
  const [fullFacePhoto, setFullFacePhoto] = useState<File | null>(null);
  const [eyeCloseupPhoto, setEyeCloseupPhoto] = useState<File | null>(null);
  const [sideProfilePhoto, setSideProfilePhoto] = useState<File | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [readiness, setReadiness] = useState<StylingReadiness | null>(null);
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus>("approved");
  const [correctedEyeShape, setCorrectedEyeShape] = useState("");
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [recommendation, setRecommendation] =
    useState<StylingRecommendationResponse | null>(null);
  const [templateRecommendation, setTemplateRecommendation] =
    useState<LashmapTemplateRecommendationResponse | null>(null);
  const [message, setMessage] = useState("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [isRecommending, setIsRecommending] = useState(false);
  const [isRecommendingTemplates, setIsRecommendingTemplates] = useState(false);
  const [isSavingTemplate, setIsSavingTemplate] = useState(false);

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
      setMessage("Ervenytelen elemzes azonosito az URL-ben.");
      return;
    }
    if (!Number.isInteger(targetWorkspaceId) || targetWorkspaceId < 1) {
      setMessage("Adj meg ervenyes workspace ID-t az elemzes betoltesehez.");
      return;
    }
    if (analysis?.analysis_id === analysisId) {
      return;
    }

    void loadExistingAnalysis(analysisId, targetWorkspaceId);
  }, [analysis?.analysis_id, selectedAnalysisIdParam, workspaceId]);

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
            setClientMessage(`Vendeglista API valasz: ${response.status}`);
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
          setClientMessage("A vendeglista nem erheto el.");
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
      setReviewerNotes("");
      setMessage(`#${event.detail.analysisId} elemzes torolve.`);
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

  const canSubmitAnalysis = useMemo(
    () =>
      workspaceId.trim() &&
      clientId.trim() &&
      fullFacePhoto &&
      eyeCloseupPhoto &&
      sideProfilePhoto,
    [clientId, eyeCloseupPhoto, fullFacePhoto, sideProfilePhoto, workspaceId],
  );

  async function createQuickClient() {
    const name = quickClientName.trim();
    const targetWorkspaceId = Number(workspaceId.trim());
    if (!Number.isInteger(targetWorkspaceId) || targetWorkspaceId < 1) {
      setClientMessage("Adj meg ervenyes workspace ID-t.");
      return;
    }
    if (!name) {
      setClientMessage("A vendeg neve kotelezo.");
      return;
    }

    setIsCreatingClient(true);
    setClientMessage("Vendeg mentese...");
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
      setClientMessage(`Kivalasztva: ${created.name}`);
    } finally {
      setIsCreatingClient(false);
    }
  }

  async function submitAnalysis(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!fullFacePhoto || !eyeCloseupPhoto || !sideProfilePhoto) {
      setMessage("Tolts fel teljes arc, szemkozeli es oldal/profil fotot is.");
      return;
    }
    const oversizedPhoto = [fullFacePhoto, eyeCloseupPhoto, sideProfilePhoto].find(
      (photo) => photo.size > maxEyePhotoUploadBytes,
    );
    if (oversizedPhoto) {
      setMessage(
        `${oversizedPhoto.name} tul nagy. Egy foto legfeljebb 12 MB lehet a prototipusban.`,
      );
      return;
    }

    setIsAnalyzing(true);
    setMessage("Fotoelemzes folyamatban...");
    setAnalysis(null);
    setReadiness(null);
    setRecommendation(null);
    setTemplateRecommendation(null);

    const formData = new FormData();
    formData.set("workspace_id", workspaceId.trim());
    formData.set("client_id", clientId.trim());
    formData.set("image_detail", "high");
    formData.set("full_face_photo", fullFacePhoto);
    formData.set("eye_closeup_photo", eyeCloseupPhoto);
    formData.set("side_profile_photo", sideProfilePhoto);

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
      setAnalysis(result);
      setReviewStatus(
        result.needs_new_photo ? "rejected" : result.review_status ?? "approved",
      );
      setCorrectedEyeShape("");
      setReviewerNotes(result.reviewer_notes ?? "");
      setMessage(
        result.needs_new_photo
          ? "Az AI uj fotot ker. A styling kapu blokkolni fog."
          : "Elemzes elkeszult, szakmai review szukseges.",
      );
      await refreshReadiness(result.analysis_id, result.workspace_id);
      notifyValidationReportChanged();
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function submitReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!analysis) {
      setMessage("Eloszor futtass fotoelemzest.");
      return;
    }
    if (reviewStatus === "corrected" && !correctedEyeShape.trim()) {
      setMessage("Javitott statuszhoz add meg a javitott szemformat.");
      return;
    }

    setIsReviewing(true);
    setMessage("Szakmai review mentese...");

    try {
      const response = await fetch(
        buildClientApiUrl(`/ai/eye-photos/analyses/${analysis.analysis_id}/review`),
        {
          body: JSON.stringify({
            workspace_id: analysis.workspace_id,
            review_status: reviewStatus,
            human_corrected_eye_shape:
              reviewStatus === "corrected" ? correctedEyeShape.trim() : null,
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
      setAnalysis((current) =>
        current
          ? {
              ...current,
              human_corrected_eye_shape: result.human_corrected_eye_shape,
              review_status: result.review_status,
              reviewer_notes: result.reviewer_notes,
            }
          : current,
      );
      setReadiness(result.styling_readiness);
      setRecommendation(null);
      setTemplateRecommendation(null);
      setMessage("Review mentve.");
      notifyValidationReportChanged();
    } finally {
      setIsReviewing(false);
    }
  }

  async function createStylingRecommendation() {
    if (!analysis) {
      setMessage("Eloszor futtass fotoelemzest.");
      return;
    }

    setIsRecommending(true);
    setMessage("Styling ajanlas keszitese...");
    setTemplateRecommendation(null);

    try {
      const response = await fetch(
        buildClientApiUrl(
          `/ai/eye-photos/analyses/${analysis.analysis_id}/styling-recommendations`,
        ),
        {
          body: JSON.stringify({
            workspace_id: analysis.workspace_id,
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

      const result = (await response.json()) as StylingRecommendationResponse;
      setRecommendation(result);
      setMessage(
        result.status === "ready" || result.status === "caution"
          ? "Styling ajanlas elkeszult."
          : result.fallback_reason ?? "Ajanlas csak ovatos fallbackkent erheto el.",
      );
    } finally {
      setIsRecommending(false);
    }
  }


  async function loadExistingAnalysis(analysisId: number, targetWorkspaceId: number) {
    setIsAnalyzing(true);
    setMessage(`#${analysisId} elemzes betoltese...`);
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
      setAnalysis(result);
      setWorkspaceId(String(result.workspace_id));
      setClientId(String(result.client_id));
      setFullFacePhoto(null);
      setEyeCloseupPhoto(null);
      setSideProfilePhoto(null);
      setReviewStatus(
        result.needs_new_photo ? "rejected" : result.review_status ?? "approved",
      );
      setCorrectedEyeShape(result.human_corrected_eye_shape ?? "");
      setReviewerNotes(result.reviewer_notes ?? "");
      await refreshReadiness(result.analysis_id, result.workspace_id);
      setMessage(`#${result.analysis_id} regi elemzes betoltve.`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setIsAnalyzing(false);
    }
  }


  async function createTemplateRecommendations(selectedStyling?: string) {
    if (!analysis) {
      setMessage("Eloszor futtass fotoelemzest.");
      return;
    }
    const styling =
      selectedStyling ?? recommendation?.recommendations[0]?.styling ?? null;
    if (!styling) {
      setMessage("Eloszor keszits guide-alapu styling ajanlast.");
      return;
    }

    setIsRecommendingTemplates(true);
    setMessage("Lashmap sablonok ajanlasa...");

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
          result.fallback_reason ?? "Sablonajanlas csak ovatos fallbackkent erheto el.",
        );
        return;
      }
      if (result.recommendations.length === 0) {
        setMessage("Nincs mentheto sablonajanlat ehhez a stylinghoz.");
        return;
      }

      setMessage("Sablonajanlas elkeszult. Valassz egy sablont a menteshez.");
    } finally {
      setIsRecommendingTemplates(false);
    }
  }

  async function saveTemplateRecommendation(
    option: LashmapTemplateRecommendationOption,
  ) {
    if (!analysis || !templateRecommendation) {
      setMessage("Eloszor kerj sablonajanlast.");
      return;
    }
    if (option.zones.length === 0) {
      setMessage("A valasztott sablon nem tartalmaz mentheto zonakat.");
      return;
    }

    setIsSavingTemplate(true);
    setMessage("Sablon mentese vendeghez...");

    try {
      const createResponse = await fetch("/api/lashmaps", {
        body: JSON.stringify({
          workspace_id: templateRecommendation.workspace_id,
          client_id: templateRecommendation.client_id,
          name: `${option.template_name} - elemzes #${analysis.analysis_id}`,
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
        setMessage("A lashmap mentese sikerultelen: hianyzo azonosito.");
        return;
      }

      setMessage("Lashmap mentve, szerkeszto megnyitasa...");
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
    <div className="analysis-grid">
      <form className="review-editor analysis-form" onSubmit={submitAnalysis}>
        <div className="review-editor-topline">
          <span className="knowledge-status">Feltoltes</span>
          <span className="knowledge-type">AI fotoelemzes</span>
        </div>

        <section className="analysis-client-card" aria-label="Vendeg valasztasa">
          <div className="analysis-client-heading">
            <UserRound aria-hidden="true" size={18} strokeWidth={1.9} />
            <div>
              <strong>Vendeg</strong>
              <span>
                {selectedClient
                  ? `${selectedClient.name} lesz az elemzes es a lashmap tulajdonosa`
                  : "Valassz vagy hozz letre vendegprofilt"}
              </span>
            </div>
          </div>

          <div className="analysis-inline-fields">
            <label className="review-field">
              <span>Workspace ID</span>
              <input
                inputMode="numeric"
                min="1"
                onChange={(event) => setWorkspaceId(event.target.value)}
                type="number"
                value={workspaceId}
              />
            </label>
            <label className="review-field">
              <span>Vendeg</span>
              <select
                className="analysis-select"
                disabled={isLoadingClients}
                onChange={(event) => setClientId(event.target.value)}
                value={clientId}
              >
                <option value="">Valassz vendegprofilt</option>
                {clients.map((client) => (
                  <option key={client.id} value={client.id}>
                    {client.name}
                    {client.phone ? ` - ${client.phone}` : ""}
                    {client.external_client_id
                      ? ` - kulso ID: ${client.external_client_id}`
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
                  ? `vendegkezelo ID: ${selectedClient.external_client_id}`
                  : "nincs vendegkezelo link"}
              </span>
            </div>
          ) : null}

          <details className="analysis-quick-client">
            <summary>Uj vendeg gyors felvetele</summary>
            <div className="analysis-quick-client-grid">
              <label className="review-field">
                <span>Nev</span>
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
                  <Loader2 aria-hidden="true" size={15} strokeWidth={2} />
                ) : (
                  <Plus aria-hidden="true" size={15} strokeWidth={2} />
                )}
                Vendeg mentese
              </button>
            </div>
          </details>

          {clientMessage ? (
            <p className="analysis-client-message">{clientMessage}</p>
          ) : null}
        </section>

        <label className="review-field">
          <span>Teljes arc foto</span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            onChange={(event) => setFullFacePhoto(event.target.files?.[0] ?? null)}
            type="file"
          />
        </label>

        <label className="review-field">
          <span>Szemkozeli foto</span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            onChange={(event) => setEyeCloseupPhoto(event.target.files?.[0] ?? null)}
            type="file"
          />
        </label>

        <label className="review-field">
          <span>Oldal/profil foto</span>
          <input
            accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
            onChange={(event) => setSideProfilePhoto(event.target.files?.[0] ?? null)}
            type="file"
          />
        </label>

        <div className="review-actions">
          <button
            className="review-action-button review-action-primary"
            disabled={!canSubmitAnalysis || isAnalyzing}
            type="submit"
          >
            {isAnalyzing ? (
              <Loader2 aria-hidden="true" size={17} strokeWidth={2} />
            ) : (
              <RefreshCw aria-hidden="true" size={17} strokeWidth={2} />
            )}
            Elemzes inditasa
          </button>
        </div>
      </form>

      <section className="source-preview-panel analysis-result-panel" aria-label="Elemzes eredmeny">
        <div className="source-preview-topline">
          <span className="knowledge-status">
            {analysis ? reviewStatusLabels[analysis.review_status] : "Nincs elemzes"}
          </span>
          {analysis?.needs_new_photo ? (
            <span className="knowledge-status status-rejected">Uj foto kell</span>
          ) : null}
        </div>

        {analysis ? (
          <>
            <div className="analysis-result-header">
              <strong>AI javasolt szemforma</strong>
              <span>{analysis.ai_suggested_eye_shape}</span>
            </div>
            <dl className="analysis-facts">
              <div>
                <dt>Bizonyossag</dt>
                <dd>{Math.round(analysis.confidence * 100)}%</dd>
              </div>
              <div>
                <dt>Foto minoseg</dt>
                <dd>{analysis.photo_quality}</dd>
              </div>
              <div>
                <dt>Kulso szemzug</dt>
                <dd>{analysis.features.outer_corner_direction}</dd>
              </div>
              <div>
                <dt>Szemhej</dt>
                <dd>{analysis.features.eyelid_state}</dd>
              </div>
              <div>
                <dt>Melyseg/profil</dt>
                <dd>{analysis.features.orbital_depth ?? "nincs adat"}</dd>
              </div>
              <div>
                <dt>Profil jegyzet</dt>
                <dd>{analysis.features.profile_depth_notes ?? "nincs adat"}</dd>
              </div>
              <div>
                <dt>Szemkoz</dt>
                <dd>{analysis.features.eye_spacing}</dd>
              </div>
              <div>
                <dt>Pillaallomany</dt>
                <dd>{analysis.features.natural_lash_density ?? "nincs adat"}</dd>
              </div>
            </dl>

            <MessageList title="Figyelmeztetesek" items={analysis.warnings} />
            <MessageList title="Ujrafoto okai" items={analysis.retake_reasons} />
          </>
        ) : (
          <div className="source-preview-empty">
            <AlertTriangle aria-hidden="true" size={28} strokeWidth={2} />
            <p>Meg nincs fotoelemzes. Tolts fel harom kepet a bal oldali panelen.</p>
          </div>
        )}
      </section>

      {analysis ? (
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
            <span>Review statusz</span>
            <select
              className="analysis-select"
              onChange={(event) => setReviewStatus(event.target.value as ReviewStatus)}
              value={reviewStatus}
            >
              <option value="approved">Jovahagyva</option>
              <option value="corrected">Javitva</option>
              <option value="rejected">Elutasitva</option>
              <option value="pending_review">Ellenorzesre var</option>
            </select>
          </label>

          {reviewStatus === "corrected" ? (
            <label className="review-field">
              <span>Javitott szemforma</span>
              <input
                onChange={(event) => setCorrectedEyeShape(event.target.value)}
                placeholder="pl. rejtett szemheju"
                type="text"
                value={correctedEyeShape}
              />
            </label>
          ) : null}

          <label className="review-field">
            <span>Review jegyzet (opcionalis)</span>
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
                  ? `Dontesi szemforma: ${readiness.effective_eye_shape}`
                  : "Meg nincs hasznalhato dontesi szemforma"}
              </strong>
              <span>
                {readiness?.block_reason ??
                  `Dontesi alap: ${readiness?.decision_basis ?? "nincs adat"}`}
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
                <Loader2 aria-hidden="true" size={17} strokeWidth={2} />
              ) : (
                <Save aria-hidden="true" size={17} strokeWidth={2} />
              )}
              Review mentese
            </button>
          </div>
        </form>
      ) : null}

      {analysis ? (
        <section className="review-editor analysis-recommendation-panel">
          <div className="review-editor-topline">
            <span className="knowledge-status">Styling ajanlo</span>
            {recommendation ? (
              <span
                className={`knowledge-status ${recommendationStatusClass(
                  recommendation.status,
                )}`}
              >
                {recommendationStatusLabels[recommendation.status]}
              </span>
            ) : null}
          </div>

          <div className="analysis-readiness">
            <Sparkles aria-hidden="true" size={18} strokeWidth={2} />
            <div>
              <strong>
                {readiness?.can_start_styling
                  ? `Guide-alapu ajanlas indithato: ${readiness.effective_eye_shape}`
                  : "A styling ajanlo meg var a hasznalhato dontesi szemformara"}
              </strong>
              <span>
                {readiness?.block_reason ??
                  `Dontesi alap: ${readiness?.decision_basis ?? "nincs adat"}`}
              </span>
            </div>
          </div>

          <div className="review-actions">
            <button
              className="review-action-button review-action-primary"
              disabled={!readiness?.can_start_styling || isRecommending}
              onClick={createStylingRecommendation}
              type="button"
            >
              {isRecommending ? (
                <Loader2 aria-hidden="true" size={17} strokeWidth={2} />
              ) : (
                <Sparkles aria-hidden="true" size={17} strokeWidth={2} />
              )}
              Styling ajanlas keszitese
            </button>
          </div>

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
  const sourcePageText = sourcePageSummary(recommendation.source_pages);

  return (
    <div className="styling-recommendation-result">
      <div className="styling-recommendation-summary">
        <div>
          <span>Dontesi guide</span>
          <strong>{recommendation.guide_name_hu ?? "Nincs approved guide"}</strong>
        </div>
        <div>
          <span>Forras</span>
          <strong>{sourcePageText || "Nincs kapcsolt forras"}</strong>
        </div>
        <div>
          <span>Bizonyitek</span>
          <strong>{recommendation.linked_knowledge_items.length} tudaselem</strong>
        </div>
      </div>

      {recommendation.styling_goal ? (
        <div className="analysis-result-header">
          <strong>Styling cel</strong>
          <span>{recommendation.styling_goal}</span>
        </div>
      ) : null}

      {recommendation.recommendations.length > 0 ? (
        <div className="styling-recommendation-list">
          {recommendation.recommendations.map((item) => (
            <article className="styling-recommendation-item" key={`${item.rank}-${item.styling}`}>
              <div className="styling-recommendation-item-header">
                <span className="knowledge-status">#{item.rank}</span>
                <h3>{item.styling}</h3>
              </div>
              <p>{item.rationale}</p>
              <p>{item.guest_explanation}</p>
              <InlineList label="Ajanlott ivek" values={item.recommended_curls} />
              <div className="review-actions">
                <button
                  className="review-action-button"
                  disabled={isRecommendingTemplates}
                  onClick={() => onRecommendTemplates(item.styling)}
                  type="button"
                >
                  {isRecommendingTemplates ? (
                    <Loader2 aria-hidden="true" size={17} strokeWidth={2} />
                  ) : (
                    <Sparkles aria-hidden="true" size={17} strokeWidth={2} />
                  )}
                  Sablonok ajanlasa
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="analysis-message-list">
          <strong>Nincs eles styling lista</strong>
          <ul>
            <li>{recommendation.fallback_reason ?? "Az ajanlo ovatos fallback valaszt adott."}</li>
          </ul>
        </div>
      )}

      <div className="styling-recommendation-grid">
        <InlineList label="Ajanlott stylingok" values={recommendation.recommended_stylings} />
        <InlineList label="Kerulendo stylingok" values={recommendation.avoid_stylings} />
        <InlineList label="Ajanlott ivek" values={recommendation.recommended_curls} />
        <InlineList label="Kerulendo ivek" values={recommendation.avoid_curls} />
      </div>

      {recommendation.length_logic ||
      recommendation.mapping_direction ||
      recommendation.preferred_effect ? (
        <dl className="styling-recommendation-notes">
          {recommendation.length_logic ? (
            <div>
              <dt>Hosszlogika</dt>
              <dd>{recommendation.length_logic}</dd>
            </div>
          ) : null}
          {recommendation.mapping_direction ? (
            <div>
              <dt>Mapping irany</dt>
              <dd>{recommendation.mapping_direction}</dd>
            </div>
          ) : null}
          {recommendation.preferred_effect ? (
            <div>
              <dt>Preferalt hatas</dt>
              <dd>{recommendation.preferred_effect}</dd>
            </div>
          ) : null}
        </dl>
      ) : null}

      <MessageList title="Figyelmeztetesek" items={recommendation.warnings} />

      {recommendation.linked_knowledge_items.length > 0 ? (
        <div className="styling-source-list">
          <strong>Kapcsolt approved tudaselemek</strong>
          {recommendation.linked_knowledge_items.slice(0, 6).map((item) => (
            <div className="styling-source-row" key={item.id}>
              <span>
                {item.source_document_name ?? "Forras"} / {item.source_page}. oldal
              </span>
              <p>{item.title}</p>
            </div>
          ))}
        </div>
      ) : null}
    </div>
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
                <span>Illeszkedes</span>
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
                        <dt>Tartomany</dt>
                        <dd>
                          {zone.start_percent}-{zone.end_percent}%
                        </dd>
                      </div>
                      <div>
                        <dt>Hossz</dt>
                        <dd>{zone.length_mm} mm</dd>
                      </div>
                      <div>
                        <dt>Iv</dt>
                        <dd>{zone.curl}</dd>
                      </div>
                    </dl>
                    {zone.notes ? <p>{zone.notes}</p> : null}
                  </div>
                ))}
              </div>
              <MessageList title="Sablon figyelmeztetesek" items={option.warnings} />
              <div className="review-actions">
                <button
                  className="review-action-button review-action-primary"
                  disabled={isSavingTemplate}
                  onClick={() => onSaveTemplate(option)}
                  type="button"
                >
                  {isSavingTemplate ? (
                    <Loader2 aria-hidden="true" size={17} strokeWidth={2} />
                  ) : (
                    <Save aria-hidden="true" size={17} strokeWidth={2} />
                  )}
                  Sablon mentese vendeghez
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="analysis-message-list">
          <strong>Nincs ajanlhato sablon</strong>
          <ul>
            <li>
              {recommendation.fallback_reason ??
                "A sablonajanlas nem keszitheto el biztonsagosan."}
            </li>
          </ul>
        </div>
      )}

      <MessageList title="Sablonajanlas figyelmeztetesek" items={recommendation.warnings} />
    </div>
  );
}

function normalizeTemplateZoneForSave(zone: LashmapTemplateRecommendationZone) {
  return {
    zone_index: zone.zone_index,
    name: zone.name,
    start_percent: zone.start_percent,
    end_percent: zone.end_percent,
    length_mm: zone.length_mm,
    curl: zone.curl,
    notes: zone.notes ?? null,
    subzones: zone.subzones ?? [],
  };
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

async function readApiError(response: Response): Promise<string> {
  try {
    const data = (await response.clone().json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (data.detail) {
      return JSON.stringify(data.detail);
    }
  } catch {
    // Fall through to raw text.
  }

  const text = await response.text();
  return text || "A muvelet nem sikerult.";
}

function recommendationStatusClass(status: StylingRecommendationStatus): string {
  if (status === "ready") {
    return "status-approved";
  }
  if (status === "blocked") {
    return "status-rejected";
  }
  return "status-needs_revision";
}

function sourcePageSummary(sourcePages: EyeShapeGuideSourcePage[]): string {
  if (sourcePages.length === 0) {
    return "";
  }
  const firstPages = sourcePages
    .slice(0, 3)
    .map((source) => `${source.source_document_name} ${source.source_page}. oldal`);
  const suffix = sourcePages.length > 3 ? ` +${sourcePages.length - 3}` : "";
  return `${firstPages.join(", ")}${suffix}`;
}

export type StylingType =
  | "doll"
  | "cat_eye"
  | "squirrel"
  | "wet"
  | "lami"
  | "anime"
  | "fox"
  | "eyeliner";

export type LashmapSource = "ai" | "template" | "manual";

export type LashmapSubzone = {
  subzone_index: number;
  length_mm: number;
  curl: string;
};

export type LashmapZone = {
  zone_index: number;
  name: string;
  start_percent: number;
  end_percent: number;
  length_mm: number;
  curl: string;
  notes: string | null;
  subzones: LashmapSubzone[];
};

export type Lashmap = {
  id: number;
  workspace_id: number;
  client_id: number;
  name: string;
  styling_type: StylingType;
  source: LashmapSource;
  version: number;
  notes: string | null;
  zones: LashmapZone[];
  is_asymmetric: boolean;
  left_zones: LashmapZone[] | null;
  source_template_id: number | null;
  source_analysis_id: number | null;
};

export const stylingLabelByValue: Record<StylingType, string> = {
  doll: "Doll",
  cat_eye: "Cat Eye",
  squirrel: "Squirrel",
  wet: "Wet",
  lami: "Lami",
  anime: "Anime",
  fox: "Fox",
  eyeliner: "Eyeliner",
};

export const sourceLabelByValue: Record<LashmapSource, string> = {
  ai: "AI",
  template: "Sablon",
  manual: "Kezi",
};

export { API_BASE_URL, buildApiUrl } from "./api";

export type StylingType = string;

export const KNOWN_STYLING_TYPES: string[] = [
  "doll",
  "cat_eye",
  "squirrel",
  "wet",
  "lami",
  "anime",
  "fox",
  "eyeliner",
];

export type EyeShapeType =
  | "almond"
  | "flat_almond"
  | "normal_almond"
  | "round_almond"
  | "round"
  | "hooded"
  | "deep_set"
  | "downturned"
  | "wide_set"
  | "close_set"
  | "protruding"
  | "sagging_lid"
  | "small_narrow"
  | "asymmetric"
  | "low_brow";

export type EyeDistanceType = "close_set" | "normal" | "wide_set";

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

export type LashmapTemplate = {
  id: number;
  name: string;
  styling_type: StylingType;
  eye_shape_type: EyeShapeType;
  eye_distance_type: EyeDistanceType;
  description: string;
  rationale: string;
  map_notes: string | null;
  is_builtin: boolean;
  metadata: Record<string, unknown>;
  zones: LashmapZone[];
  is_asymmetric: boolean;
  left_zones: LashmapZone[] | null;
  recommendation_tags: string[];
  caution_tags: string[];
  avoid_tags: string[];
};

export const stylingLabelByValue: Record<string, string> = {
  doll: "Doll",
  cat_eye: "Cat Eye",
  squirrel: "Squirrel",
  wet: "Wet",
  lami: "Lami",
  anime: "Anime",
  fox: "Fox",
  eyeliner: "Eyeliner",
};

export function stylingLabel(value: string | null | undefined): string {
  if (!value) return "";
  return stylingLabelByValue[value] ?? value;
}

export const eyeShapeLabelByValue: Record<EyeShapeType, string> = {
  almond: "mandula",
  flat_almond: "laposabb mandula",
  normal_almond: "szabályos/normál mandula",
  round_almond: "kerekebb mandula",
  round: "kerek",
  hooded: "rejtett szemhéjú",
  deep_set: "mélyen ülő",
  downturned: "lefelé ívelő",
  wide_set: "távol ülő",
  close_set: "közel ülő",
  protruding: "kidülledő",
  sagging_lid: "megereszkedett szemhéjú",
  small_narrow: "kicsi/keskeny",
  asymmetric: "aszimmetrikus",
  low_brow: "alacsony szemöldök",
};

export const eyeDistanceLabelByValue: Record<EyeDistanceType, string> = {
  close_set: "közel ülő",
  normal: "normál",
  wide_set: "távol ülő",
};

export const sourceLabelByValue: Record<LashmapSource, string> = {
  ai: "AI",
  template: "Sablon",
  manual: "Kézi",
};

export { API_BASE_URL, buildApiUrl } from "./api";

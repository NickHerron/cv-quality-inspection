export type Sample = {
  id: string;
  family: string;
  title: string;
  role: string;
  split: string;
  filename: string;
  width: number | null;
  height: number | null;
  license: string | null;
  expected_disposition: string | null;
  expected_categories: string[];
  image_url: string;
};

export type UploadRecord = {
  id: string;
  original_name: string;
  content_type: string;
  byte_size: number;
  width: number;
  height: number;
  created_at: string;
  image_url: string;
  experimental_label?: string;
};

export type AppConfig = {
  max_upload_bytes: number;
  max_image_edge: number;
  min_image_edge: number;
  allowed_extensions: string[];
  allowed_content_types: string[];
  experimental_label: string;
  default_params?: { dark_residual_threshold: number };
  defect_percent_formula?: string;
};

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    return JSON.stringify(body.detail ?? body);
  } catch {
    return `Request failed (${response.status})`;
  }
}

export async function fetchConfig(): Promise<AppConfig> {
  const response = await fetch("/api/config");
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function fetchSamples(): Promise<Sample[]> {
  const response = await fetch("/api/samples");
  if (!response.ok) throw new Error(await readError(response));
  const body = await response.json();
  return body.samples;
}

export async function uploadImage(file: File): Promise<UploadRecord> {
  const data = new FormData();
  data.append("file", file);
  const response = await fetch("/api/uploads", { method: "POST", body: data });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export type Region = {
  x: number;
  y: number;
  w: number;
  h: number;
  area_px: number;
  cx: number;
  cy: number;
  aspect: number;
  rect_aspect?: number;
  fill?: number;
  circularity: number;
  category: string;
  contour: number[][];
};

export type Inspection = {
  id: string;
  source_kind: string;
  source_id: string;
  source_name: string;
  width: number;
  height: number;
  inspected_area_px: number;
  defect_area_px: number;
  defect_percent: number;
  disposition: string;
  finding_count: number;
  findings: Region[];
  overlay_url: string;
  source_image_url: string;
  experimental_label: string;
  mode?: string;
  created_at: string;
  categories?: string[];
  defect_percent_formula?: string;
};

export async function runInspection(
  sourceKind: string,
  sourceId: string,
  options?: {
    referenceKind?: string;
    referenceId?: string;
    params?: Record<string, number>;
  },
): Promise<Inspection> {
  const response = await fetch("/api/inspections", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      source_kind: sourceKind,
      source_id: sourceId,
      reference_kind: options?.referenceKind,
      reference_id: options?.referenceId,
      params: options?.params,
    }),
  });
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function fetchHistory(): Promise<Inspection[]> {
  const response = await fetch("/api/history");
  if (!response.ok) throw new Error(await readError(response));
  const body = await response.json();
  return body.inspections;
}

export async function fetchReport(inspectionId: string): Promise<Inspection> {
  const response = await fetch(`/api/inspections/${inspectionId}/report`);
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

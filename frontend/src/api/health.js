import { apiRequest } from "./client";

export function fetchHealth() {
  return apiRequest("/api/health");
}

export function fetchReadiness() {
  return apiRequest("/api/health/ready");
}

export function fetchMetadataConfig() {
  return apiRequest("/api/config/metadata");
}

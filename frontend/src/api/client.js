const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");

export const ADMIN_KEY_STORAGE = "agriai_admin_key";

export class ApiError extends Error {
  constructor(message, status = 0, detail = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function buildUrl(path) {
  if (!path.startsWith("/")) {
    return `${RAW_BASE}/${path}`;
  }
  return `${RAW_BASE}${path}`;
}

export function getAdminKey() {
  try {
    return sessionStorage.getItem(ADMIN_KEY_STORAGE) || "";
  } catch {
    return "";
  }
}

export function setAdminKey(value) {
  try {
    const trimmed = (value || "").trim();
    if (trimmed) {
      sessionStorage.setItem(ADMIN_KEY_STORAGE, trimmed);
    } else {
      sessionStorage.removeItem(ADMIN_KEY_STORAGE);
    }
  } catch {
    // Ignore storage unavailability
  }
}

async function parseErrorBody(response) {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string") {
      return { message: data.detail, detail: data.detail };
    }
    if (data?.detail && typeof data.detail === "object") {
      return {
        message: data.detail.error || data.detail.status || "Request failed.",
        detail: data.detail,
      };
    }
    if (typeof data?.message === "string") {
      return { message: data.message, detail: data };
    }
    return { message: `Request failed (${response.status}).`, detail: data };
  } catch {
    return { message: `Request failed (${response.status}).`, detail: null };
  }
}

export async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const adminKey = getAdminKey();
  if (adminKey && !headers.has("X-Admin-Key")) {
    headers.set("X-Admin-Key", adminKey);
  }
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  let response;
  try {
    response = await fetch(buildUrl(path), {
      ...options,
      headers,
    });
  } catch (err) {
    throw new ApiError(
      "Network error: unable to reach the AgriAI backend server.",
      0,
      err?.message || null
    );
  }

  if (!response.ok) {
    const parsed = await parseErrorBody(response);
    throw new ApiError(parsed.message, response.status, parsed.detail);
  }

  if (response.status === 204) {
    return null;
  }
  return response.json();
}

export function uploadWithProgress(path, formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", buildUrl(path), true);

    const adminKey = getAdminKey();
    if (adminKey) {
      xhr.setRequestHeader("X-Admin-Key", adminKey);
    }

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
      }
    };

    xhr.onload = () => {
      let data = null;
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        data = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
        return;
      }

      const msg =
        (typeof data?.detail === "string" && data.detail) ||
        data?.message ||
        `Upload failed (${xhr.status}).`;
      reject(new ApiError(msg, xhr.status, data?.detail || data));
    };

    xhr.onerror = () => {
      reject(new ApiError("Network error while uploading document.", 0));
    };

    xhr.send(formData);
  });
}

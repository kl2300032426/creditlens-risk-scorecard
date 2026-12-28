// One place for everything that talks to the backend.

export const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:5000";

const USER_KEY = "user";
const TOKEN_KEY = "token";

export function saveSession({ token, user }) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || "null");
  } catch {
    return null;
  }
}

/**
 * Drop-in replacement for fetch() that
 *  - prefixes the API address,
 *  - adds the login token,
 *  - sends the user back to the welcome page when the login has expired,
 *  - turns "server is off" into a readable message.
 */
export async function apiFetch(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw new Error(
      `Cannot reach the server at ${API_URL}. Start the backend (python app.py) and check the address and port.`
    );
  }

  const isLoginCall = path.startsWith("/api/auth/login");
  if (response.status === 401 && token && !isLoginCall) {
    clearSession();
    window.location.hash = "#/";
  }
  return response;
}

/** apiFetch + JSON parsing. Throws an Error whose message is safe to show to people. */
export async function apiJson(path, options = {}) {
  const headers = options.body ? { "Content-Type": "application/json", ...(options.headers || {}) } : options.headers;
  const response = await apiFetch(path, { ...options, headers });
  let data = null;
  try {
    data = await response.json();
  } catch {
    /* not JSON */
  }
  if (data === null) {
    throw new Error(
      `The server at ${API_URL} answered (status ${response.status}) but not like the CreditLens API. ` +
      "Another program may be using that port."
    );
  }
  if (!response.ok || !data?.success) {
    const error = new Error(data?.error || `The request failed (${response.status}).`);
    error.list = data?.errors || [];
    throw error;
  }
  return data;
}

/** Download a file from a protected endpoint (the browser cannot send the token on a plain link). */
export async function downloadFile(path, filename) {
  const response = await apiFetch(path);
  if (!response.ok) throw new Error(`The download failed (${response.status}).`);
  const url = URL.createObjectURL(await response.blob());
  const link = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

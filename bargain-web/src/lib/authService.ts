const API_URL = process.env.NEXT_PUBLIC_API_URL || "https://api.bargainhuntrs.com";

const TOKEN_KEY = "bargain_auth_token";
const REQUEST_TIMEOUT_MS = 25_000;

/**
 * Same-tab auth change signal. The `storage` event does NOT fire in the tab
 * that wrote localStorage — without this, AuthContext keeps a stale
 * user=null after login and /dashboard bounces straight back to /login.
 */
export const AUTH_CHANGED_EVENT = "bargain-auth-changed";

function notifyAuthChanged() {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));
}

/** fetch with a hard timeout — a cold-starting API must not wedge the UI. */
function fetchWithTimeout(
  url: string,
  init: RequestInit = {},
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  return fetch(url, { ...init, signal: controller.signal }).finally(() =>
    clearTimeout(timer),
  );
}
const USER_KEY = "bargain_user_data";
const REFRESH_KEY = "bargain_refresh_token";

export interface AuthUser {
  id: string;
  email: string;
  firstName?: string;
  lastName?: string;
  nickname?: string | null;
  role?: string;
  subscriptionTier?: string;
  subscribedNiches?: string[];
  phoneNumber?: string;
  emailVerified?: boolean;
  phoneVerified?: boolean;
}

export interface AuthResponse {
  success: boolean;
  user?: AuthUser;
  accessToken?: string;
  refreshToken?: string;
  expiresIn?: number;
  error?: string;
  message?: string;
  status?: number;
}

export interface LoginData {
  email: string;
  password: string;
}

export interface RegisterData {
  email: string;
  password: string;
  firstName: string;
  lastName: string;
  phoneNumber: string;
  phoneProof?: string;
  referralCode?: string;
}

function friendlyError(error: unknown): string {
  if (error instanceof DOMException && error.name === "AbortError") {
    return "The server is taking too long — it may be waking up. Try again in a moment.";
  }
  return "Network error — check your connection and try again.";
}

function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

function getStoredRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(REFRESH_KEY);
}

function getStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  const data = localStorage.getItem(USER_KEY);
  if (!data) return null;
  try {
    return JSON.parse(data) as AuthUser;
  } catch {
    return null;
  }
}

function storeAuth(accessToken: string, refreshToken: string, user: AuthUser) {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  notifyAuthChanged();
}

function clearAuth() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
  notifyAuthChanged();
}

function getAuthHeaders(): Record<string, string> {
  const token = getStoredToken();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function handleAuthResponse(response: Response): Promise<AuthResponse> {
  const json = await response.json().catch(() => ({}));

  if (!response.ok) {
    let errorMessage = "Request failed";
    const detail = typeof json?.detail === "string" ? json.detail
      : Array.isArray(json?.detail) ? json.detail[0]?.msg : null;
    if (response.status === 401) {
      errorMessage = detail || json?.message || "Invalid email or password.";
    } else if (response.status === 409) {
      errorMessage = detail || "An account with this email already exists.";
    } else if (response.status === 422) {
      errorMessage = detail || "Please check your input and try again.";
    } else if (response.status >= 400 && response.status < 500) {
      errorMessage = detail || json?.message || json?.error || "Please check your input and try again.";
    } else {
      errorMessage = json?.message || json?.error || "Server error. Please try again later.";
    }
    return { success: false, error: errorMessage, message: errorMessage, status: response.status };
  }

  const accessToken = json?.accessToken || json?.access_token;
  const refreshToken = json?.refreshToken || json?.refresh_token;
  const user = json?.user as AuthUser | undefined;

  if (accessToken && user) {
    storeAuth(accessToken, refreshToken || "", user);
  }

  return {
    success: true,
    accessToken,
    refreshToken,
    expiresIn: json?.expiresIn,
    user,
  };
}

class AuthService {
  async login(data: LoginData): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: data.email, password: data.password }),
      });
      return handleAuthResponse(response);
    } catch (error) {
      return { success: false, error: friendlyError(error), message: (error as Error).message };
    }
  }

  async register(data: RegisterData): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      return handleAuthResponse(response);
    } catch (error) {
      return { success: false, error: friendlyError(error), message: (error as Error).message };
    }
  }

  async getProfile(): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/profile`, {
        method: "GET",
        headers: getAuthHeaders(),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok) {
        return { success: false, error: json?.message || "Failed to load profile" };
      }
      return { success: true, user: json as AuthUser };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  async refreshAccessToken(): Promise<AuthResponse> {
    const refreshToken = getStoredRefreshToken();
    if (!refreshToken) return { success: false, error: "No refresh token" };

    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: refreshToken }),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok) {
        clearAuth();
        return { success: false, error: json?.message || "Session expired" };
      }
      const accessToken = json?.accessToken || json?.access_token;
      if (accessToken && typeof window !== "undefined") {
        localStorage.setItem(TOKEN_KEY, accessToken);
        notifyAuthChanged();
      }
      return { success: true, accessToken };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  async verifyEmail(token: string): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/verify-email`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok) {
        return { success: false, error: json?.detail || "Verification failed" };
      }
      return { success: true };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  async resendVerification(): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/resend-verification`, {
        method: "POST",
        headers: getAuthHeaders(),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok) {
        return { success: false, error: json?.detail || "Could not resend email" };
      }
      return { success: true };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  async sendPhoneCode(phoneNumber: string): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/phone/send`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phoneNumber }),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok) {
        return { success: false, error: json?.detail || "Couldn't send SMS — check the number and try again" };
      }
      return { success: true };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  async confirmPhoneCode(phoneNumber: string, code: string): Promise<{ success: boolean; phoneProof?: string; error?: string }> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/phone/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phoneNumber, code }),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok || !json?.phoneProof) {
        return { success: false, error: json?.detail || "Wrong or expired code — request a new one" };
      }
      return { success: true, phoneProof: json.phoneProof };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  async verifyPhone(phoneProof: string): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/verify-phone`, {
        method: "POST",
        headers: getAuthHeaders(),
        body: JSON.stringify({ phoneProof }),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok) {
        return { success: false, error: json?.detail || "Phone verification failed" };
      }
      return { success: true, user: json };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  async updateProfile(data: { firstName?: string; lastName?: string; nickname?: string }): Promise<AuthResponse> {
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/auth/me`, {
        method: "PUT",
        headers: getAuthHeaders(),
        body: JSON.stringify(data),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok) {
        return { success: false, error: json?.detail || "Update failed" };
      }
      return { success: true, user: json };
    } catch (error) {
      return { success: false, error: (error as Error).message };
    }
  }

  /**
   * Persist a session minted outside the password login/register paths
   * (e.g. passkey login, which receives its own JWT response shape).
   */
  storeSession(accessToken: string, refreshToken: string, user: AuthUser): void {
    storeAuth(accessToken, refreshToken, user);
  }

  logout(): void {
    const refreshToken = getStoredRefreshToken();
    if (refreshToken && typeof window !== "undefined") {
      // Fire-and-forget: local sign-out cannot wait on a cold API, but the
      // request normally revokes this device's server-side refresh session.
      void fetchWithTimeout(`${API_URL}/api/v1/auth/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: refreshToken }),
      }).catch(() => {});
    }
    clearAuth();
  }

  getToken(): string | null {
    return getStoredToken();
  }

  getUser(): AuthUser | null {
    return getStoredUser();
  }

  isAuthenticated(): boolean {
    return !!getStoredToken();
  }
}

export const authService = new AuthService();

/**
 * API client — wraps axios with auth cookie handling and consistent error format.
 */
import axios, { AxiosError } from "axios";

export const apiClient = axios.create({
  baseURL: "/api/v1",
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

// Response interceptor: unwrap errors
apiClient.interceptors.response.use(
  (res) => res,
  async (error: AxiosError<{ detail: string }>) => {
    const detail = error.response?.data?.detail || "An unexpected error occurred";
    // Redirect to login on 401
    if (error.response?.status === 401 && typeof window !== "undefined") {
      const currentPath = window.location.pathname;
      if (!currentPath.startsWith("/login")) {
        window.location.href = `/login?redirect=${encodeURIComponent(currentPath)}`;
      }
    }
    return Promise.reject(new Error(detail));
  }
);

// --- Auth ---
export const authApi = {
  login: (email: string, password: string) =>
    apiClient.post("/auth/login", { email, password }).then((r) => r.data),
  logout: () => apiClient.post("/auth/logout"),
  register: (data: { email: string; full_name: string; password: string; invitation_token: string }) =>
    apiClient.post("/auth/register", data).then((r) => r.data),
  forgotPassword: (email: string) => apiClient.post("/auth/forgot-password", { email }),
  resetPassword: (token: string, new_password: string) =>
    apiClient.post("/auth/reset-password", { token, new_password }),
  me: () => apiClient.get("/users/me").then((r) => r.data),
};

// --- Users & Invitations ---
export const usersApi = {
  createInvitation: (email: string) =>
    apiClient.post("/users/invitations", { email }).then((r) => r.data),
  listInvitations: () => apiClient.get("/users/invitations").then((r) => r.data),
};

// --- Email Integration ---
export const emailApi = {
  status: () => apiClient.get("/integrations/email/status").then((r) => r.data),
  connect: (data: { provider: string; host: string; username: string; password: string }) =>
    apiClient.post("/integrations/email/connect", data).then((r) => r.data),
  sync: () => apiClient.post("/integrations/email/sync").then((r) => r.data),
};

// --- Profile ---
export const profileApi = {
  get: () => apiClient.get("/profile").then((r) => r.data),
  update: (data: object) => apiClient.put("/profile", data).then((r) => r.data),
  listResumes: () => apiClient.get("/profile/resumes").then((r) => r.data),
  uploadResume: (file: File, isMaster?: boolean) => {
    const form = new FormData();
    form.append("file", file);
    return apiClient
      .post(`/profile/resumes?is_master=${isMaster ?? false}`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  deleteResume: (id: string) => apiClient.delete(`/profile/resumes/${id}`),
  parseResume: (id: string) => apiClient.post(`/profile/resumes/${id}/parse`).then((r) => r.data),
};

// --- Jobs ---
export const jobsApi = {
  list: (page = 1, perPage = 20) =>
    apiClient.get("/jobs", { params: { page, per_page: perPage } }).then((r) => r.data),
  search: (params: object) => apiClient.post("/jobs/search", params).then((r) => r.data),
  discover: (params: object = {}) => apiClient.post("/jobs/discover", params).then((r) => r.data),
  discoverFromResume: () => apiClient.post("/jobs/discover-from-resume").then((r) => r.data),
  discoveryRuns: () => apiClient.get("/jobs/discovery-runs").then((r) => r.data),
  get: (id: string) => apiClient.get(`/jobs/${id}`).then((r) => r.data),
  importUrl: (url: string) => apiClient.post("/jobs/import-url", { url }).then((r) => r.data),
  save: (id: string) => apiClient.post(`/jobs/${id}/save`),
  unsave: (id: string) => apiClient.delete(`/jobs/${id}/save`),
  shortlist: (id: string) => apiClient.post(`/jobs/${id}/shortlist`),
  ignore: (id: string) => apiClient.post(`/jobs/${id}/ignore`),
  saved: () => apiClient.get("/jobs/saved").then((r) => r.data),
  verify: (id: string) => apiClient.post(`/jobs/${id}/verify`).then((r) => r.data),
  getVerification: (id: string) => apiClient.get(`/jobs/${id}/verification`).then((r) => r.data),
  match: (id: string) => apiClient.post(`/jobs/${id}/match`).then((r) => r.data),
  sources: (query = "", location = "") =>
    apiClient.get("/jobs/sources", { params: { query, location } }).then((r) => r.data),
  addCustomSource: (payload: object) =>
    apiClient.post("/jobs/sources", payload).then((r) => r.data),
  updateSourceConfig: (name: string, payload: { enabled?: boolean; configuration?: object }) =>
    apiClient.put(`/jobs/sources/${name}/config`, payload).then((r) => r.data),
};

// --- Matches ---
export const matchesApi = {
  list: (min_score = 0, recommendation?: string) =>
    apiClient.get("/matches", { params: { min_score, recommendation } }).then((r) => r.data),
  get: (id: string) => apiClient.get(`/matches/${id}`).then((r) => r.data),
};

// --- Applications ---
export const applicationsApi = {
  list: (page = 1, status?: string) =>
    apiClient.get("/applications", { params: { page, status } }).then((r) => r.data),
  create: (job_id: string) =>
    apiClient.post(`/applications?job_id=${job_id}`).then((r) => r.data),
  get: (id: string) => apiClient.get(`/applications/${id}`).then((r) => r.data),
  apply: (id: string) => apiClient.post(`/applications/${id}/apply`).then((r) => r.data),
  updateStatus: (id: string, status: string, notes?: string) =>
    apiClient.patch(`/applications/${id}/status`, { status, notes }).then((r) => r.data),
  addNotes: (id: string, notes: string) =>
    apiClient.post(`/applications/${id}/notes`, { notes }),
  setFollowUp: (id: string, follow_up_at: string, notes?: string) =>
    apiClient.post(`/applications/${id}/follow-up`, { follow_up_at, notes }),
  documents: (id: string) => apiClient.get(`/applications/${id}/documents`).then((r) => r.data),
};

// --- Automation ---
export const automationApi = {
  getRules: () => apiClient.get("/automation/rules").then((r) => r.data),
  updateRules: (data: object) => apiClient.put("/automation/rules", data).then((r) => r.data),
  enable: () => apiClient.post("/automation/enable").then((r) => r.data),
  disable: () => apiClient.post("/automation/disable").then((r) => r.data),
  getLogs: () => apiClient.get("/automation/logs").then((r) => r.data),
};

// --- Analytics ---
export const analyticsApi = {
  dashboard: () => apiClient.get("/analytics/dashboard").then((r) => r.data),
  applications: () => apiClient.get("/analytics/applications").then((r) => r.data),
};

// --- Notifications ---
export const notificationsApi = {
  list: (unread_only = false) =>
    apiClient.get("/notifications", { params: { unread_only } }).then((r) => r.data),
  markRead: (id: string) => apiClient.patch(`/notifications/${id}/read`),
};

// --- AI Assistant ---
export const assistantApi = {
  chat: (message: string, conversation_id?: string) =>
    apiClient.post("/assistant/chat", { message, conversation_id }).then((r) => r.data),
};

// --- Documents ---
export const documentsApi = {
  generateResume: (job_id: string, application_id?: string) =>
    apiClient
      .post(`/documents/generate-resume`, null, { params: { job_id, application_id } })
      .then((r) => r.data),
  generateCoverLetter: (job_id: string, application_id?: string) =>
    apiClient
      .post(`/documents/generate-cover-letter`, null, { params: { job_id, application_id } })
      .then((r) => r.data),
};

// --- Interviews ---
export const interviewsApi = {
  list: () => apiClient.get("/interviews").then((r) => r.data),
  create: (data: object) => apiClient.post("/interviews", data).then((r) => r.data),
  update: (id: string, data: object) => apiClient.patch(`/interviews/${id}`, data).then((r) => r.data),
};

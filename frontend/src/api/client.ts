const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

export interface LoginChallenge {
  nonce: string;
  message: string;
}

export interface LoginRequest {
  wallet_address: string;
  nonce: string;
  signature: string;
}

export interface LoginResponse {
  access_token: string;
  role: string;
  wallet_address: string;
}

export interface MeResponse {
  wallet_address: string;
  role: string;
}
export interface UserDashboardResponse {
  has_submission: boolean;
  submission_id?: string;
  status: KycStatus | null;
  version: number | null;
}

export interface AdminActionResponse {
  message: string;
  transaction: unknown;
}

export interface VerifierDashboard {
  pending: number;
  approved: number;
  rejected: number;
  uploaded_to_blockchain: number;
}

export type SubmissionListStatus = "pending" | "approved" | "rejected";

export interface KycListItem {
  submission_id: string;
  full_name: string;
  version: number;
  created_at: string;
}

export interface BlockchainRecord {
  id: string;
  ipfs_cid: string;
  data_hash: string;
  transaction_hash: string;
  block_number: number;
  kyc_version: number;
  created_at: string;
}

export interface VerificationResult {
  id: string;
  submission_id: string;
  verifier_wallet: string;
  remarks: string;
  verified_at: string;
  blockchain_record: BlockchainRecord | null;
}

export interface PrepareResult {
  verification_id: string;
  user_wallet: string;
  ipfs_cid: string;
  data_hash: string;
  kyc_version: number;
}

export interface CompleteResult {
  verification_id: string;
  transaction_hash: string;
  block_number: number;
  ipfs_cid: string;
  data_hash: string;
  kyc_version: number;
}

export type KycStatus = "PENDING" | "APPROVED" | "REJECTED";

export interface KycDocument {
  id: string;
  document_type: string;
  document_type_display: string;
  file: string | null;
  uploaded_at: string;
}

export interface KycSubmission {
  id: string;
  full_name: string;
  date_of_birth: string;
  country: string;
  nationality: string;
  document_number: string;
  phone_number: string;
  email: string;
  address: string;
  version: number;
  status: KycStatus;
  status_display: string;
  created_at: string;
  updated_at: string;
  documents: KycDocument[];
  identity_document: KycDocument | null;
  selfie: KycDocument | null;
}

export interface KycSubmissionDetail {
  id: string;
  wallet_address: string;
  full_name: string;
  date_of_birth: string;
  country: string;
  nationality: string;
  document_number: string;
  phone_number: string;
  email: string;
  address: string;
  version: number;
  status: KycStatus;
  created_at: string;
  updated_at: string;
  identity_document_id: string | null;
  selfie_id: string | null;
  verification_id: string | null;
}

export interface BankKycPackage {
  submission?: {
    id: string;
    status: KycStatus;
    version: number;
    created_at: string;
    updated_at: string;
  };
  user?: {
    wallet_address: string;
    full_name: string;
    date_of_birth: string;
    country: string;
    nationality: string;
    phone_number: string;
    email: string;
    address: string;
    document_number: string;
  };
  documents?: {
    document_type: string | null;
    identity_document: string | null;
    selfie: string | null;
  };
  verification?: {
    verifier_wallet: string;
    remarks: string;
    verified_at: string;
  };
}

export interface BankKycResponse {
  user_wallet: string;
  ipfs_cid: string;
  data_hash: string;
  verified_at: number;
  kyc_data: BankKycPackage;
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function getAuthHeaders(): Record<string, string> {
  const token = localStorage.getItem("access_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isFormData = options.body instanceof FormData;
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...getAuthHeaders(),
      ...(options.headers as Record<string, string> | undefined),
    },
    ...options,
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const message =
      data?.detail || data?.message || `Request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }

  return data as T;
}

async function requestBlob(path: string): Promise<Blob> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: getAuthHeaders(),
  });

  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const message =
      data?.detail || data?.message || `Request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }

  return response.blob();
}

export const api = {
  getLoginChallenge: (walletAddress: string) =>
    request<LoginChallenge>("/auth/nonce", {
      method: "POST",
      body: JSON.stringify({ wallet_address: walletAddress }),
    }),

  login: (payload: LoginRequest) =>
    request<LoginResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getMe: () => request<MeResponse>("/auth/me"),
  
  verifyCustomerWallet: (walletAddress: string) =>
    request<AdminActionResponse>(`/banks/verify/${walletAddress}`, {
      method: "GET",
    }),

  getUserDashboard: () => request<UserDashboardResponse>("/user/dashboard"),

  getMyKyc: () => request<KycSubmission>("/kyc/me"),

  submitKyc: (formData: FormData) =>
    request<KycSubmission>("/kyc/", {
      method: "POST",
      body: formData,
    }),

  updateKyc: (submissionId: string, formData: FormData) =>
    request<KycSubmission>(`/kyc/${submissionId}`, {
      method: "PUT",
      body: formData,
    }),

  getVerifiers: () => request<string[]>("/verifiers"),

  addVerifier: (walletAddress: string) =>
    request<AdminActionResponse>("/verifiers", {
      method: "POST",
      body: JSON.stringify({ wallet_address: walletAddress }),
    }),

  removeVerifier: (walletAddress: string) =>
    request<AdminActionResponse>(`/verifiers/${walletAddress}`, {
      method: "DELETE",
    }),

  getBanks: () => request<string[]>("/banks"),

  addBank: (walletAddress: string) =>
    request<AdminActionResponse>("/banks", {
      method: "POST",
      body: JSON.stringify({ wallet_address: walletAddress }),
    }),

  removeBank: (walletAddress: string) =>
    request<AdminActionResponse>(`/banks/${walletAddress}`, {
      method: "DELETE",
    }),

  registerBank: (payload: Record<string, unknown>) =>
    request<unknown>("/banks/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  requestVerification: (
    bankId: string | number,
    payload: Record<string, unknown>,
  ) =>
    request<unknown>(`/verification/request/${bankId}`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getMyVerificationRequests: () =>
    request<unknown[]>("/verification/my-requests"),

  getVerifierDashboard: () =>
    request<VerifierDashboard>("/verification/dashboard"),

  listSubmissions: (status: SubmissionListStatus) =>
    request<KycListItem[]>(`/verification/${status}`),

  getSubmission: (submissionId: string) =>
    request<KycSubmissionDetail>(`/verification/${submissionId}`),

  getVerifierDocument: (documentId: string) =>
    requestBlob(`/verification/documents/${documentId}`),

  approveSubmission: (submissionId: string, remarks: string) =>
    request<VerificationResult>(`/verification/${submissionId}/approve`, {
      method: "POST",
      body: JSON.stringify({ remarks }),
    }),

  rejectSubmission: (submissionId: string, remarks: string) =>
    request<VerificationResult>(`/verification/${submissionId}/reject`, {
      method: "POST",
      body: JSON.stringify({ remarks }),
    }),

  prepareSubmission: (verificationId: string) =>
    request<PrepareResult>(`/verification/${verificationId}/prepare`, {
      method: "POST",
    }),

  completeSubmission: (
    verificationId: string,
    payload: Record<string, unknown>,
  ) =>
    request<CompleteResult>(`/verification/${verificationId}/complete`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  verifyWalletOnChain: (walletAddress: string) =>
    request<unknown>(`/blockchain/verify/${walletAddress}`),

  getBankKyc: (walletAddress: string) =>
    request<BankKycResponse>(`/banks/kyc/${walletAddress}`),
};

export function saveTokens({ accessToken }: { accessToken: string }) {
  localStorage.setItem("access_token", accessToken);
}

export function clearTokens() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("wallet_address");
  localStorage.removeItem("role");
}

export function saveRole(role: string) {
  localStorage.setItem("role", role);
}

export function getStoredRole(): string | null {
  return localStorage.getItem("role");
}

export function getStoredWallet(): string | null {
  return localStorage.getItem("wallet_address");
}

export function saveWallet(address: string) {
  localStorage.setItem("wallet_address", address);
}

export function isAuthenticated(): boolean {
  return Boolean(localStorage.getItem("access_token"));
}

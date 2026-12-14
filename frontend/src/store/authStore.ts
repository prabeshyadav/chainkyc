import { create } from "zustand";
import {
  api,
  clearTokens,
  getStoredRole,
  getStoredWallet,
  isAuthenticated,
  saveRole,
  saveTokens,
  saveWallet,
} from "../api/client";
import { queryClient } from "../api/queryClient";

export interface LoginResult {
  walletAddress: string;
  role: string;
}

interface AuthState {
  walletAddress: string | null;
  role: string | null;
  authenticated: boolean;
  initializing: boolean;
  loading: boolean;
  error: string;
  connectAndLogin: () => Promise<LoginResult>;
  restoreSession: () => Promise<void>;
  logout: () => void;
  setError: (error: string) => void;
}

function toHex(text: string): string {
  const bytes = new TextEncoder().encode(text);
  return `0x${Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("")}`;
}

export const useAuthStore = create<AuthState>((set) => ({
  walletAddress: getStoredWallet(),
  role: getStoredRole(),
  authenticated: isAuthenticated(),
  initializing: isAuthenticated(),
  loading: false,
  error: "",

  connectAndLogin: async () => {
    set({ loading: true, error: "" });

    try {
      const ethereum = window.ethereum;
      if (!ethereum) {
        throw new Error("MetaMask or another Web3 wallet is required.");
      }

      await ethereum.request({
        method: "wallet_requestPermissions",
        params: [{ eth_accounts: {} }],
      });
      const [address] = (await ethereum.request({
        method: "eth_accounts",
      })) as string[];
      if (!address) {
        throw new Error("No wallet account was selected.");
      }

      const challenge = await api.getLoginChallenge(address);
      const signature = (await ethereum.request({
        method: "personal_sign",
        params: [toHex(challenge.message), address],
      })) as string;

      const session = await api.login({
        wallet_address: address,
        nonce: challenge.nonce,
        signature,
      });
      saveTokens({ accessToken: session.access_token });
      saveWallet(session.wallet_address);
      saveRole(session.role);
      set({
        walletAddress: session.wallet_address,
        role: session.role,
        authenticated: true,
      });
      return { walletAddress: session.wallet_address, role: session.role };
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Wallet login failed.";
      set({ error: message });
      throw err;
    } finally {
      set({ loading: false });
    }
  },

  restoreSession: async () => {
    if (!isAuthenticated()) {
      set({ initializing: false });
      return;
    }

    try {
      const me = await api.getMe();
      saveWallet(me.wallet_address);
      saveRole(me.role);
      set({
        walletAddress: me.wallet_address,
        role: me.role,
        authenticated: true,
      });
    } catch {
      clearTokens();
      set({ walletAddress: null, role: null, authenticated: false, error: "" });
    } finally {
      set({ initializing: false });
    }
  },

  logout: () => {
    clearTokens();
    window.ethereum
      ?.request({
        method: "wallet_revokePermissions",
        params: [{ eth_accounts: {} }],
      })
      .catch(() => {});
    queryClient.clear();
    set({ walletAddress: null, role: null, authenticated: false, error: "" });
  },

  setError: (error) => set({ error }),
}));

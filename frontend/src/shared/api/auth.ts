import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { getJson, postJson, sendJson } from "./client";

/** Sign-in and the stored profile (Feature 034). Hand-written types: the generated schema is not touched by this feature. */
export type Channel = "phone" | "email";
export type ThemeChoice = "dark" | "light" | "system";

export interface Account {
  id: string;
  channel: Channel | null;
  masked_identifier: string | null; // only the masked form ever reaches the browser
  display_name: string | null;
  investor_label: string | null;
  avatar_initials: string | null; // what the user typed; the screen derives the rest from the name
  theme_preference: ThemeChoice;
  reduced_motion: boolean;
  default_landing_view: string;
  needs_onboarding: boolean;
}

export interface MeOut {
  signed_in: boolean;
  auth_required: boolean;
  account: Account | null;
}

export interface OtpRequestedOut {
  channel: Channel;
  masked: string;
  expires_in_seconds: number;
  resend_after_seconds: number;
  dev_mode: boolean;
}

export interface SignedInOut {
  account: Account;
  is_new: boolean;
}

export interface ProfilePatch {
  display_name?: string | null;
  investor_label?: string | null;
  avatar_initials?: string | null;
  theme_preference?: ThemeChoice;
  reduced_motion?: boolean;
  default_landing_view?: string;
}

export const ME_KEY = ["auth", "me"] as const;
const PROFILE_KEY = ["auth", "profile"] as const;

/** Everything cached for one user is dropped when the user changes (sign-in, sign-out). Only the auth keys survive. */
const dropUserData = (client: QueryClient) => client.removeQueries({ predicate: (q) => q.queryKey[0] !== "auth" });

const setMe = (client: QueryClient, next: (prev: MeOut | undefined) => MeOut | undefined) => client.setQueryData<MeOut | undefined>(ME_KEY, next);

/** Signed out is a normal 200, so this never errors for a visitor. A network failure counts as signed out. */
export const useMe = () =>
  useQuery({ queryKey: ME_KEY, queryFn: ({ signal }) => getJson<MeOut>("/api/auth/me", {}, signal), staleTime: 60_000, retry: false });

export const useRequestOtp = () =>
  useMutation({ mutationFn: (body: { channel: Channel; identifier: string }) => postJson<OtpRequestedOut>("/api/auth/otp/request", body) });

export function useVerifyOtp() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { channel: Channel; identifier: string; code: string }) => postJson<SignedInOut>("/api/auth/otp/verify", body),
    onSuccess: (out) => {
      dropUserData(client);
      setMe(client, (prev) => ({ signed_in: true, auth_required: prev?.auth_required ?? false, account: out.account }));
    },
  });
}

export function useSaveProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationKey: PROFILE_KEY,
    mutationFn: (patch: ProfilePatch) => sendJson<Account>("PATCH", "/api/auth/profile", patch),
    onSuccess: (account) => setMe(client, (prev) => (prev ? { ...prev, account } : prev)),
  });
}

export function useLogout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => postJson<void>("/api/auth/logout", {}),
    onSuccess: () => {
      dropUserData(client);
      setMe(client, (prev) => ({ signed_in: false, auth_required: prev?.auth_required ?? false, account: null }));
    },
  });
}

import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";

import { useMe, useSaveProfile } from "../shared/api/auth";
import { diffFromAccount, profileFromAccount } from "./accountProfile";
import { setProfile, useProfile } from "./profile";

const SAVE_DELAY_MS = 500;

/** Keeps this device's profile and the signed-in account in step. The account's saved choices are loaded once per account; after that
 * only the fields that differ are saved, after a short pause. Signed out, it does nothing. If the server requires an account and there
 * is none, it sends the visitor to sign in. */
export function useAccountSync() {
  const me = useMe();
  const [profile] = useProfile();
  const { mutate } = useSaveProfile();
  const navigate = useNavigate();
  const account = me.data?.account ?? null;
  const loadedFor = useRef<string | null>(null);
  const settling = useRef(false); // true from loading an account's choices until this device's profile has caught up with them

  useEffect(() => {
    if (account && loadedFor.current !== account.id) {
      loadedFor.current = account.id;
      settling.current = true;
      setProfile(profileFromAccount(account)); // re-renders with the loaded profile; until then nothing is saved
    }
  }, [account]);

  useEffect(() => {
    if (!account || loadedFor.current !== account.id) return;
    const patch = diffFromAccount(profile, account);
    if (settling.current) {
      if (Object.keys(patch).length === 0) settling.current = false;
      return;
    }
    if (Object.keys(patch).length === 0) return;
    const timer = window.setTimeout(() => mutate(patch), SAVE_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [profile, account, mutate]);

  useEffect(() => {
    if (me.data?.auth_required && !me.data.signed_in) navigate("/login", { replace: true });
  }, [me.data, navigate]);
}

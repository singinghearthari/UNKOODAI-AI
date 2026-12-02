"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  BilingualApiError,
  checkBackendHealth,
  fetchVaultState,
  upsertEmergencyProfile,
  type BackendHealthResponse,
} from "@/lib/api";
import {
  getDefaultVaultId,
  isDemoModeEnabled,
  isFirebaseConfigured,
  saveAuditToVault,
  saveLocalEmergencyProfile,
  subscribeCaregiverAuth,
  subscribeToEmergencyProfile,
  subscribeToVaultPrescriptions,
  type CaregiverUser,
} from "@/lib/firebase";
import type {
  BiomarkerPoint,
  EmergencyProfile,
  LanguageCode,
  PrescriptionAuditResult,
} from "@/types/unkooda";

interface VaultContextValue {
  vaultId: string;
  setVaultId: (nextVaultId: string) => void;
  preferredLang: LanguageCode;
  setPreferredLang: (lang: LanguageCode) => void;
  demoMode: boolean;
  setDemoMode: (enabled: boolean) => void;
  toggleDemoMode: () => void;
  user: CaregiverUser | null;
  firebaseReady: boolean;
  backendStorageMode: string;
  backendOnline: boolean;
  backendHealth: BackendHealthResponse | null;
  vaultSyncError: { en: string; ta: string } | null;
  vaultLoading: boolean;
  refreshVault: () => Promise<void>;
  audits: PrescriptionAuditResult[];
  biomarkers: BiomarkerPoint[];
  activeAudit: PrescriptionAuditResult | null;
  setActiveAudit: (audit: PrescriptionAuditResult) => void;
  recordAuditResult: (audit: PrescriptionAuditResult) => Promise<void>;
  emergencyProfile: EmergencyProfile | null;
  updateEmergencyProfile: (profile: EmergencyProfile) => void;
}

const VaultContext = createContext<VaultContextValue | null>(null);

function mergeAuditsById(
  primary: PrescriptionAuditResult[],
  secondary: PrescriptionAuditResult[]
): PrescriptionAuditResult[] {
  const mergedMap = new Map<string, PrescriptionAuditResult>();
  for (const item of [...primary, ...secondary]) {
    if (!mergedMap.has(item.audit_id)) {
      mergedMap.set(item.audit_id, item);
    }
  }
  return Array.from(mergedMap.values())
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .slice(0, 25);
}

export function VaultProvider({ children }: { children: React.ReactNode }) {
  const [vaultId, setVaultId] = useState<string>(() => getDefaultVaultId());
  const [preferredLang, setPreferredLang] = useState<LanguageCode>("ta");
  const [demoMode, setDemoMode] = useState<boolean>(() => isDemoModeEnabled());
  const [user, setUser] = useState<CaregiverUser | null>(null);
  const [audits, setAudits] = useState<PrescriptionAuditResult[]>([]);
  const [biomarkers, setBiomarkers] = useState<BiomarkerPoint[]>([]);
  const [selectedAudit, setSelectedAudit] =
    useState<PrescriptionAuditResult | null>(null);
  const [emergencyProfile, setEmergencyProfile] =
    useState<EmergencyProfile | null>(null);
  const [backendStorageMode, setBackendStorageMode] = useState<string>("checking");
  const [backendOnline, setBackendOnline] = useState<boolean>(false);
  const [backendHealth, setBackendHealth] =
    useState<BackendHealthResponse | null>(null);
  const [vaultSyncError, setVaultSyncError] = useState<{
    en: string;
    ta: string;
  } | null>(null);
  const [loadedVaultKey, setLoadedVaultKey] = useState<string>("");
  const vaultLoading = loadedVaultKey !== vaultId;

  useEffect(() => {
    const unsubAuth = subscribeCaregiverAuth((nextUser) => {
      setUser(nextUser);
    });
    return () => unsubAuth();
  }, []);

  useEffect(() => {
    const unsubRx = subscribeToVaultPrescriptions(
      vaultId,
      (nextAudits) => {
        if (nextAudits.length > 0) {
          setAudits((prev) => mergeAuditsById(nextAudits, prev));
        }
      },
      (err) => {
        setVaultSyncError({
          en: `Firestore listener error: ${err.message}`,
          ta: `Firestore இணைப்பு பிழை: ${err.message}`,
        });
      }
    );
    const unsubProf = subscribeToEmergencyProfile(
      vaultId,
      (nextProfile) => {
        if (nextProfile) {
          setEmergencyProfile(nextProfile);
        }
      },
      (err) => {
        setVaultSyncError({
          en: `Firestore profile listener error: ${err.message}`,
          ta: `Firestore சுயவிவர பிழை: ${err.message}`,
        });
      }
    );
    return () => {
      unsubRx();
      unsubProf();
    };
  }, [vaultId, user?.uid]);

  const refreshVault = useCallback(async () => {
    try {
      const [snapshot, health] = await Promise.all([
        fetchVaultState(vaultId),
        checkBackendHealth().catch(() => null),
      ]);
      setBackendOnline(true);
      if (health) setBackendHealth(health);
      setBackendStorageMode(snapshot.storage_mode);
      setAudits(snapshot.prescriptions);
      setBiomarkers(snapshot.biomarkers ?? []);
      setEmergencyProfile(snapshot.profile ?? null);
      setVaultSyncError(null);
    } catch (err) {
      setBackendOnline(false);
      if (err instanceof BilingualApiError) {
        setVaultSyncError({ en: err.message, ta: err.messageTa });
      } else {
        setVaultSyncError({
          en:
            err instanceof Error
              ? err.message
              : "Failed to sync family vault from backend.",
          ta: "குடும்ப பெட்டக தரவை சர்வரில் இருந்து பெற முடியவில்லை.",
        });
      }
    } finally {
      setLoadedVaultKey(vaultId);
    }
  }, [vaultId]);

  useEffect(() => {
    const initialTimer = setTimeout(() => {
      void refreshVault();
    }, 0);
    const timer = setInterval(() => {
      void refreshVault();
    }, 3500);

    return () => {
      clearTimeout(initialTimer);
      clearInterval(timer);
    };
  }, [refreshVault]);

  const activeAudit = useMemo(() => {
    if (selectedAudit && selectedAudit.vault_id === vaultId) {
      return selectedAudit;
    }
    return audits[0] ?? null;
  }, [audits, selectedAudit, vaultId]);

  const recordAuditResult = useCallback(
    async (audit: PrescriptionAuditResult) => {
      setSelectedAudit(audit);
      setAudits((prev) => mergeAuditsById([audit], prev));
      if (audit.biomarkers.length > 0) {
        setBiomarkers((prev) => [...prev, ...audit.biomarkers]);
      }
      await saveAuditToVault(audit);
      await refreshVault();
    },
    [refreshVault]
  );

  const updateEmergencyProfile = useCallback((profile: EmergencyProfile) => {
    setEmergencyProfile(profile);
    saveLocalEmergencyProfile(profile);
    void upsertEmergencyProfile(profile).catch((err) => {
      setVaultSyncError({
        en:
          err instanceof Error
            ? err.message
            : "Failed to persist emergency profile to backend.",
        ta: "அவசர மருத்துவ சுயவிவரத்தை சர்வரில் சேமிக்க முடியவில்லை.",
      });
    });
  }, []);

  const toggleDemoMode = useCallback(() => {
    if (!isDemoModeEnabled()) {
      setDemoMode(false);
      return;
    }
    setDemoMode((prev) => !prev);
  }, []);

  const value = useMemo<VaultContextValue>(
    () => ({
      vaultId,
      setVaultId,
      preferredLang,
      setPreferredLang,
      demoMode,
      setDemoMode,
      toggleDemoMode,
      user,
      firebaseReady: isFirebaseConfigured(),
      backendStorageMode,
      backendOnline,
      backendHealth,
      vaultSyncError,
      vaultLoading,
      refreshVault,
      audits,
      biomarkers,
      activeAudit,
      setActiveAudit: setSelectedAudit,
      recordAuditResult,
      emergencyProfile,
      updateEmergencyProfile,
    }),
    [
      vaultId,
      preferredLang,
      demoMode,
      toggleDemoMode,
      user,
      backendStorageMode,
      backendOnline,
      backendHealth,
      vaultSyncError,
      vaultLoading,
      refreshVault,
      audits,
      biomarkers,
      activeAudit,
      recordAuditResult,
      emergencyProfile,
      updateEmergencyProfile,
    ]
  );

  return (
    <VaultContext.Provider value={value}>{children}</VaultContext.Provider>
  );
}

export function useVault(): VaultContextValue {
  const ctx = useContext(VaultContext);
  if (!ctx) {
    throw new Error("useVault must be used within a VaultProvider");
  }
  return ctx;
}

"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { fetchVaultPrescriptions } from "@/lib/api";
import {
  getDefaultVaultId,
  isFirebaseConfigured,
  saveAuditToVault,
  saveLocalEmergencyProfile,
  subscribeCaregiverAuth,
  subscribeToEmergencyProfile,
  subscribeToVaultPrescriptions,
  type CaregiverUser,
} from "@/lib/firebase";
import {
  DEFAULT_DEMO_EMERGENCY_PROFILE,
  DEMO_LAB_RESULT,
  DEMO_RX_RESULT,
} from "@/lib/samples";
import type {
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
  audits: PrescriptionAuditResult[];
  activeAudit: PrescriptionAuditResult;
  setActiveAudit: (audit: PrescriptionAuditResult) => void;
  recordAuditResult: (audit: PrescriptionAuditResult) => Promise<void>;
  emergencyProfile: EmergencyProfile;
  updateEmergencyProfile: (profile: EmergencyProfile) => void;
}

const VaultContext = createContext<VaultContextValue | null>(null);

export function VaultProvider({ children }: { children: React.ReactNode }) {
  const [vaultId, setVaultId] = useState<string>(() => getDefaultVaultId());
  const [preferredLang, setPreferredLang] = useState<LanguageCode>("ta");
  // Keep Live Gemini API mode as the explicit default
  const [demoMode, setDemoMode] = useState<boolean>(false);
  const [user, setUser] = useState<CaregiverUser | null>(null);
  const [audits, setAudits] = useState<PrescriptionAuditResult[]>([
    DEMO_RX_RESULT,
    DEMO_LAB_RESULT,
  ]);
  const [selectedAudit, setSelectedAudit] =
    useState<PrescriptionAuditResult | null>(null);
  const [emergencyProfile, setEmergencyProfile] = useState<EmergencyProfile>(
    DEFAULT_DEMO_EMERGENCY_PROFILE
  );

  useEffect(() => {
    const unsubAuth = subscribeCaregiverAuth((nextUser) => {
      setUser(nextUser);
    });
    return () => unsubAuth();
  }, []);

  useEffect(() => {
    const unsubRx = subscribeToVaultPrescriptions(vaultId, (nextAudits) => {
      if (nextAudits.length > 0) {
        setAudits(nextAudits);
      }
    });
    const unsubProf = subscribeToEmergencyProfile(vaultId, (nextProfile) => {
      setEmergencyProfile(nextProfile);
    });
    return () => {
      unsubRx();
      unsubProf();
    };
  }, [vaultId]);

  // Real-time mobile-to-web backend sync when Firebase web keys are absent
  useEffect(() => {
    if (demoMode || isFirebaseConfigured()) return;

    let cancelled = false;
    const syncFromBackend = async () => {
      try {
        const remoteAudits = await fetchVaultPrescriptions(vaultId);
        if (cancelled || remoteAudits.length === 0) return;
        setAudits((prev) => {
          const mergedMap = new Map<string, PrescriptionAuditResult>();
          for (const item of [...remoteAudits, ...prev]) {
            if (!mergedMap.has(item.audit_id)) {
              mergedMap.set(item.audit_id, item);
            }
          }
          return Array.from(mergedMap.values())
            .sort((a, b) => b.created_at.localeCompare(a.created_at))
            .slice(0, 25);
        });
      } catch {
        // Backend offline; keep local demo state silently
      }
    };

    void syncFromBackend();
    const timer = setInterval(() => {
      void syncFromBackend();
    }, 3500);

    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [vaultId, demoMode]);

  const activeAudit = useMemo(() => {
    if (selectedAudit && selectedAudit.vault_id === vaultId) {
      return selectedAudit;
    }
    return audits[0] ?? DEMO_RX_RESULT;
  }, [audits, selectedAudit, vaultId]);

  const recordAuditResult = useCallback(
    async (audit: PrescriptionAuditResult) => {
      setSelectedAudit(audit);
      setAudits((prev) => [
        audit,
        ...prev.filter((item) => item.audit_id !== audit.audit_id),
      ]);
      await saveAuditToVault(audit);
    },
    []
  );

  const updateEmergencyProfile = useCallback((profile: EmergencyProfile) => {
    setEmergencyProfile(profile);
    saveLocalEmergencyProfile(profile);
  }, []);

  const toggleDemoMode = useCallback(() => {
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
      audits,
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
      audits,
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

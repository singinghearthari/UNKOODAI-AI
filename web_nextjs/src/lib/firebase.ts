import { getApp, getApps, initializeApp, type FirebaseApp } from "firebase/app";
import {
  createUserWithEmailAndPassword,
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  type Auth,
  type User,
} from "firebase/auth";
import {
  collection,
  doc,
  getFirestore,
  limit,
  onSnapshot,
  orderBy,
  query,
  setDoc,
  type Firestore,
} from "firebase/firestore";

import {
  DEFAULT_DEMO_EMERGENCY_PROFILE,
  DEMO_LAB_RESULT,
  DEMO_RX_RESULT,
} from "@/lib/samples";
import type {
  BiomarkerPoint,
  EmergencyProfile,
  PrescriptionAuditResult,
} from "@/types/unkooda";

export interface CaregiverUser {
  uid: string;
  email: string;
  displayName: string;
  isDemo: boolean;
}

const LOCAL_VAULT_EVENT = "unkooda_local_vault_updated";
const LOCAL_AUDITS_PREFIX = "unkooda_audits_";
const LOCAL_PROFILE_PREFIX = "unkooda_profile_";
const LOCAL_DEMO_AUTH_KEY = "unkooda_demo_auth_active";

export function getDefaultVaultId(): string {
  return process.env.NEXT_PUBLIC_DEFAULT_VAULT_ID?.trim() || "demo-family-vault";
}

export function isFirebaseConfigured(): boolean {
  return Boolean(
    process.env.NEXT_PUBLIC_FIREBASE_API_KEY?.trim() &&
      process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID?.trim()
  );
}

let cachedServices: { app: FirebaseApp; auth: Auth; db: Firestore } | null = null;

export function getFirebaseServices(): {
  app: FirebaseApp;
  auth: Auth;
  db: Firestore;
} | null {
  if (typeof window === "undefined" || !isFirebaseConfigured()) {
    return null;
  }
  if (cachedServices) {
    return cachedServices;
  }

  const firebaseConfig = {
    apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
    authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
    projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
    storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET,
    messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
    appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
  };

  const app = getApps().length > 0 ? getApp() : initializeApp(firebaseConfig);
  const auth = getAuth(app);
  const db = getFirestore(app);
  cachedServices = { app, auth, db };
  return cachedServices;
}

function toCaregiverUser(user: User): CaregiverUser {
  return {
    uid: user.uid,
    email: user.email ?? "caregiver@unkooda.ai",
    displayName: user.displayName ?? user.email ?? "Family Caregiver",
    isDemo: false,
  };
}

export const DEMO_CAREGIVER_USER: CaregiverUser = {
  uid: "demo-caregiver-erode",
  email: "caregiver@unkooda.demo",
  displayName: "Karthik S. (Demo Caregiver)",
  isDemo: true,
};

export function subscribeCaregiverAuth(
  onUser: (user: CaregiverUser | null) => void
): () => void {
  const services = getFirebaseServices();
  if (!services) {
    const active =
      typeof window !== "undefined" &&
      window.localStorage.getItem(LOCAL_DEMO_AUTH_KEY) !== "false";
    onUser(active ? DEMO_CAREGIVER_USER : null);
    const handler = () => {
      const enabled =
        window.localStorage.getItem(LOCAL_DEMO_AUTH_KEY) !== "false";
      onUser(enabled ? DEMO_CAREGIVER_USER : null);
    };
    window.addEventListener("storage", handler);
    window.addEventListener(LOCAL_VAULT_EVENT, handler);
    return () => {
      window.removeEventListener("storage", handler);
      window.removeEventListener(LOCAL_VAULT_EVENT, handler);
    };
  }

  return onAuthStateChanged(services.auth, (fbUser) => {
    onUser(fbUser ? toCaregiverUser(fbUser) : null);
  });
}

export async function signInWithGooglePopup(): Promise<CaregiverUser> {
  const services = getFirebaseServices();
  if (!services) {
    window.localStorage.setItem(LOCAL_DEMO_AUTH_KEY, "true");
    window.dispatchEvent(new Event(LOCAL_VAULT_EVENT));
    return DEMO_CAREGIVER_USER;
  }
  const provider = new GoogleAuthProvider();
  const result = await signInWithPopup(services.auth, provider);
  return toCaregiverUser(result.user);
}

export async function signInWithEmailPassword(
  email: string,
  password: string
): Promise<CaregiverUser> {
  const services = getFirebaseServices();
  if (!services) {
    window.localStorage.setItem(LOCAL_DEMO_AUTH_KEY, "true");
    window.dispatchEvent(new Event(LOCAL_VAULT_EVENT));
    return {
      ...DEMO_CAREGIVER_USER,
      email: email || DEMO_CAREGIVER_USER.email,
      displayName: email ? email.split("@")[0] : DEMO_CAREGIVER_USER.displayName,
    };
  }
  const cred = await signInWithEmailAndPassword(services.auth, email, password);
  return toCaregiverUser(cred.user);
}

export async function signUpWithEmailPassword(
  email: string,
  password: string
): Promise<CaregiverUser> {
  const services = getFirebaseServices();
  if (!services) {
    window.localStorage.setItem(LOCAL_DEMO_AUTH_KEY, "true");
    window.dispatchEvent(new Event(LOCAL_VAULT_EVENT));
    return {
      ...DEMO_CAREGIVER_USER,
      email: email || DEMO_CAREGIVER_USER.email,
    };
  }
  const cred = await createUserWithEmailAndPassword(
    services.auth,
    email,
    password
  );
  return toCaregiverUser(cred.user);
}

export async function signOutCaregiver(): Promise<void> {
  const services = getFirebaseServices();
  if (!services) {
    window.localStorage.setItem(LOCAL_DEMO_AUTH_KEY, "false");
    window.dispatchEvent(new Event(LOCAL_VAULT_EVENT));
    return;
  }
  await signOut(services.auth);
}

function readLocalAudits(vaultId: string): PrescriptionAuditResult[] {
  if (typeof window === "undefined") return [DEMO_RX_RESULT, DEMO_LAB_RESULT];
  const raw = window.localStorage.getItem(`${LOCAL_AUDITS_PREFIX}${vaultId}`);
  if (!raw) {
    const initial =
      vaultId === getDefaultVaultId() ? [DEMO_RX_RESULT, DEMO_LAB_RESULT] : [];
    if (initial.length > 0) {
      window.localStorage.setItem(
        `${LOCAL_AUDITS_PREFIX}${vaultId}`,
        JSON.stringify(initial)
      );
    }
    return initial;
  }
  try {
    return JSON.parse(raw) as PrescriptionAuditResult[];
  } catch {
    return [];
  }
}

export function publishAuditToLocalVault(audit: PrescriptionAuditResult): void {
  if (typeof window === "undefined") return;
  const existing = readLocalAudits(audit.vault_id).filter(
    (a) => a.audit_id !== audit.audit_id
  );
  const updated = [audit, ...existing].slice(0, 25);
  window.localStorage.setItem(
    `${LOCAL_AUDITS_PREFIX}${audit.vault_id}`,
    JSON.stringify(updated)
  );
  window.dispatchEvent(new Event(LOCAL_VAULT_EVENT));
}

export async function saveAuditToVault(
  audit: PrescriptionAuditResult
): Promise<void> {
  publishAuditToLocalVault(audit);

  const services = getFirebaseServices();
  if (!services) return;

  try {
    const rxRef = doc(
      services.db,
      "vaults",
      audit.vault_id,
      "prescriptions",
      audit.audit_id
    );
    await setDoc(rxRef, audit);
  } catch {
    // Keep local demo cache intact if Firestore permissions require sign-in first
  }
}

export function subscribeToVaultPrescriptions(
  vaultId: string,
  onAudits: (audits: PrescriptionAuditResult[]) => void,
  onError?: (err: Error) => void
): () => void {
  const services = getFirebaseServices();
  if (!services) {
    onAudits(readLocalAudits(vaultId));
    const syncHandler = () => onAudits(readLocalAudits(vaultId));
    window.addEventListener("storage", syncHandler);
    window.addEventListener(LOCAL_VAULT_EVENT, syncHandler);
    return () => {
      window.removeEventListener("storage", syncHandler);
      window.removeEventListener(LOCAL_VAULT_EVENT, syncHandler);
    };
  }

  const rxQuery = query(
    collection(services.db, "vaults", vaultId, "prescriptions"),
    orderBy("created_at", "desc"),
    limit(25)
  );

  return onSnapshot(
    rxQuery,
    (snapshot) => {
      const items = snapshot.docs.map(
        (snap) => snap.data() as PrescriptionAuditResult
      );
      onAudits(items.length > 0 ? items : readLocalAudits(vaultId));
    },
    (err) => {
      onError?.(err);
      onAudits(readLocalAudits(vaultId));
    }
  );
}

export function subscribeToVaultBiomarkers(
  vaultId: string,
  onPoints: (points: BiomarkerPoint[]) => void
): () => void {
  const services = getFirebaseServices();
  if (!services) {
    const deriveLocalPoints = () =>
      readLocalAudits(vaultId).flatMap((a) => a.biomarkers);
    onPoints(deriveLocalPoints());
    const syncHandler = () => onPoints(deriveLocalPoints());
    window.addEventListener("storage", syncHandler);
    window.addEventListener(LOCAL_VAULT_EVENT, syncHandler);
    return () => {
      window.removeEventListener("storage", syncHandler);
      window.removeEventListener(LOCAL_VAULT_EVENT, syncHandler);
    };
  }

  const bioQuery = query(
    collection(services.db, "vaults", vaultId, "biomarkers"),
    orderBy("date", "asc"),
    limit(100)
  );
  return onSnapshot(
    bioQuery,
    (snapshot) => {
      onPoints(snapshot.docs.map((snap) => snap.data() as BiomarkerPoint));
    },
    () => {
      onPoints(readLocalAudits(vaultId).flatMap((a) => a.biomarkers));
    }
  );
}

export function readLocalEmergencyProfile(vaultId: string): EmergencyProfile {
  if (typeof window === "undefined") return DEFAULT_DEMO_EMERGENCY_PROFILE;
  const raw = window.localStorage.getItem(`${LOCAL_PROFILE_PREFIX}${vaultId}`);
  if (!raw) {
    return { ...DEFAULT_DEMO_EMERGENCY_PROFILE, vault_id: vaultId };
  }
  try {
    return JSON.parse(raw) as EmergencyProfile;
  } catch {
    return { ...DEFAULT_DEMO_EMERGENCY_PROFILE, vault_id: vaultId };
  }
}

export function saveLocalEmergencyProfile(profile: EmergencyProfile): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(
    `${LOCAL_PROFILE_PREFIX}${profile.vault_id}`,
    JSON.stringify(profile)
  );
  window.dispatchEvent(new Event(LOCAL_VAULT_EVENT));
}

export function subscribeToEmergencyProfile(
  vaultId: string,
  onProfile: (profile: EmergencyProfile) => void
): () => void {
  const services = getFirebaseServices();
  if (!services) {
    onProfile(readLocalEmergencyProfile(vaultId));
    const syncHandler = () => onProfile(readLocalEmergencyProfile(vaultId));
    window.addEventListener("storage", syncHandler);
    window.addEventListener(LOCAL_VAULT_EVENT, syncHandler);
    return () => {
      window.removeEventListener("storage", syncHandler);
      window.removeEventListener(LOCAL_VAULT_EVENT, syncHandler);
    };
  }

  const cardRef = doc(
    services.db,
    "vaults",
    vaultId,
    "emergency_pass",
    "public_card"
  );
  return onSnapshot(
    cardRef,
    (snap) => {
      if (snap.exists()) {
        onProfile(snap.data() as EmergencyProfile);
      } else {
        onProfile(readLocalEmergencyProfile(vaultId));
      }
    },
    () => {
      onProfile(readLocalEmergencyProfile(vaultId));
    }
  );
}

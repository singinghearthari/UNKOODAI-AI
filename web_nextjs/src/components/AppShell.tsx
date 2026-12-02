"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  Database,
  FileText,
  Languages,
  LogIn,
  LogOut,
  QrCode,
  ShieldCheck,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";

import { SafetyDisclaimerFooter } from "@/components/SafetyDisclaimerFooter";
import { UnkoodaLogo } from "@/components/UnkoodaLogo";
import { useVault } from "@/components/VaultProvider";
import {
  signInWithEmailPassword,
  signInWithGooglePopup,
  signOutCaregiver,
  signUpWithEmailPassword,
} from "@/lib/firebase";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    vaultId,
    setVaultId,
    preferredLang,
    setPreferredLang,
    user,
    firebaseReady,
    backendOnline,
    backendHealth,
    backendStorageMode,
    emergencyProfile,
  } = useVault();

  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSignUp, setIsSignUp] = useState(false);
  const [authError, setAuthError] = useState("");
  const [vaultDraft, setVaultDraft] = useState(vaultId);
  const [editingVault, setEditingVault] = useState(false);

  const emergencyHref = emergencyProfile?.public_token
    ? `/emergency/${encodeURIComponent(emergencyProfile.public_token)}`
    : "/emergency/unregistered";

  const navItems = [
    {
      href: "/",
      label: "Live Vault",
      subLabel: "Scans & Triage",
      icon: Activity,
    },
    {
      href: "/analytics",
      label: "Analytics & Savings",
      subLabel: "Jan Aushadhi & Labs",
      icon: BarChart3,
    },
    {
      href: "/doctor-brief",
      label: "Doctor Brief",
      subLabel: "1-Page Print / PDF",
      icon: FileText,
    },
    {
      href: emergencyHref,
      label: "Emergency Pass",
      subLabel: "Public Medical QR",
      icon: QrCode,
      isEmergency: true,
    },
  ];

  const handleEmailAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError("");
    try {
      if (isSignUp) {
        await signUpWithEmailPassword(email, password);
      } else {
        await signInWithEmailPassword(email, password);
      }
      setAuthModalOpen(false);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const handleGoogleAuth = async () => {
    setAuthError("");
    try {
      await signInWithGooglePopup();
      setAuthModalOpen(false);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Google Sign-In failed");
    }
  };

  return (
    <>
      <div className="flex min-h-screen bg-slate-50 text-slate-900">
        {/* Persistent MedTech Left Navigation Rail */}
        <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-slate-200 bg-white lg:flex print:hidden">
          <div className="space-y-6 p-5">
            <Link href="/" className="flex items-center gap-3">
              <UnkoodaLogo size={42} framed />
              <div>
                <div className="flex items-center gap-1.5">
                  <span className="text-base font-extrabold tracking-tight text-slate-900">
                    UNKOODA AI
                  </span>
                  <span className="rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-bold text-teal-800 ring-1 ring-teal-200">
                    உன்கூட
                  </span>
                </div>
                <p className="text-[11px] font-medium text-slate-500">
                  Caregiver Command Center
                </p>
              </div>
            </Link>

            <nav className="space-y-1.5" aria-label="Primary Sidebar Navigation">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href.split("/").slice(0, 2).join("/"));
                return (
                  <Link
                    key={item.label}
                    href={item.href}
                    className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 transition-all ${
                      active
                        ? item.isEmergency
                          ? "bg-rose-50 text-rose-900 ring-1 ring-rose-200"
                          : "bg-teal-50 text-teal-950 ring-1 ring-teal-200 shadow-2xs"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <Icon
                      className={`h-4 w-4 shrink-0 ${
                        active
                          ? item.isEmergency
                            ? "text-rose-600"
                            : "text-teal-700"
                          : item.isEmergency
                            ? "text-rose-500"
                            : "text-slate-500"
                      }`}
                    />
                    <div className="min-w-0">
                      <div className="truncate text-xs font-bold">
                        {item.label}
                      </div>
                      <div className="truncate text-[10px] text-slate-500">
                        {item.subLabel}
                      </div>
                    </div>
                  </Link>
                );
              })}
            </nav>

            {/* Vault Switcher Card */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3.5">
              <div className="mb-1.5 flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-slate-500">
                <span>Active Family Vault</span>
                <Database className="h-3.5 w-3.5 text-teal-700" />
              </div>
              {editingVault ? (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (vaultDraft.trim()) setVaultId(vaultDraft.trim());
                    setEditingVault(false);
                  }}
                  className="flex items-center gap-1"
                >
                  <input
                    type="text"
                    value={vaultDraft}
                    onChange={(e) => setVaultDraft(e.target.value)}
                    aria-label="Family Vault ID"
                    className="min-w-0 flex-1 rounded-lg border border-teal-300 bg-white px-2 py-1 text-xs text-slate-900 focus:outline-none"
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-teal-700 px-2.5 py-1 text-xs font-bold text-white"
                  >
                    Set
                  </button>
                </form>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setVaultDraft(vaultId);
                    setEditingVault(true);
                  }}
                  className="flex w-full items-center justify-between rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left text-xs font-semibold text-slate-800 hover:border-teal-300"
                >
                  <span className="truncate">{vaultId}</span>
                  <span className="text-[10px] text-teal-700">Switch</span>
                </button>
              )}
              <div className="mt-2 flex items-center gap-1.5 text-[10px] text-slate-500">
                <ShieldCheck className="h-3 w-3 text-emerald-600" />
                <span>
                  Store:{" "}
                  {backendStorageMode === "cloud_firestore"
                    ? "Cloud Firestore"
                    : backendStorageMode === "local_json"
                      ? "Persistent vaults.json"
                      : "Checking..."}
                </span>
              </div>
            </div>
          </div>

          <div className="border-t border-slate-200 p-4 text-[11px] text-slate-500">
            <div className="font-semibold text-slate-700">
              Google ADK + Gemini Stack
            </div>
            <p className="mt-0.5 leading-snug">
              Multimodal Live · Search Grounding · Code Execution · Cloud TTS
            </p>
          </div>
        </aside>

        {/* Right Main Area */}
        <div className="flex min-w-0 flex-1 flex-col">
          {/* Top Health & Control Bar */}
          <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm print:hidden">
            <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
              <div className="flex items-center gap-3 lg:hidden">
                <Link href="/" className="flex items-center gap-2">
                  <UnkoodaLogo size={34} framed />
                  <span className="text-sm font-extrabold text-slate-900">
                    UNKOODA AI
                  </span>
                </Link>
              </div>

              <div className="hidden items-center gap-2 text-xs font-semibold text-slate-600 lg:flex">
                <span>Vault:</span>
                <code className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-800">
                  {vaultId}
                </code>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {/* Live Backend & WebSocket Health Pill */}
                <div
                  className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${
                    backendOnline
                      ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                      : "border-rose-200 bg-rose-50 text-rose-900"
                  }`}
                  title={
                    backendOnline
                      ? `FastAPI online (${backendHealth?.gemini_model ?? "Gemini"} · WS /ws/v1/live-triage ready)`
                      : "Cannot reach FastAPI backend on configured API_BASE_URL"
                  }
                >
                  {backendOnline ? (
                    <Wifi className="h-3.5 w-3.5 text-emerald-600" />
                  ) : (
                    <WifiOff className="h-3.5 w-3.5 text-rose-600" />
                  )}
                  <span>
                    {backendOnline
                      ? `Backend & WS Online · ${backendHealth?.gemini_model ?? "Live"}`
                      : "Backend Offline"}
                  </span>
                </div>

                {/* Global Tamil / English Switcher */}
                <button
                  type="button"
                  onClick={() =>
                    setPreferredLang(preferredLang === "ta" ? "en" : "ta")
                  }
                  className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50 px-3 py-1.5 text-xs font-bold text-teal-950 hover:bg-teal-100"
                  aria-label="Toggle Tamil or English language"
                >
                  <Languages className="h-3.5 w-3.5 text-teal-700" />
                  <span>{preferredLang === "ta" ? "தமிழ் / EN" : "EN / தமிழ்"}</span>
                </button>

                {/* Caregiver Auth */}
                {user ? (
                  <div className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-2.5 py-1 text-xs">
                    <span className="max-w-28 truncate font-semibold text-slate-800">
                      {user.displayName}
                    </span>
                    <button
                      type="button"
                      onClick={() => void signOutCaregiver()}
                      className="text-slate-500 hover:text-slate-900"
                      title="Sign out"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setAuthModalOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-slate-800"
                  >
                    <LogIn className="h-3.5 w-3.5" />
                    Sign In
                  </button>
                )}
              </div>
            </div>

            {/* Mobile horizontal nav */}
            <div className="flex items-center gap-1.5 overflow-x-auto border-t border-slate-100 px-4 py-2 lg:hidden">
              {navItems.map((item) => {
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href.split("/").slice(0, 2).join("/"));
                return (
                  <Link
                    key={item.label}
                    href={item.href}
                    className={`whitespace-nowrap rounded-lg px-2.5 py-1 text-xs font-bold ${
                      active
                        ? item.isEmergency
                          ? "bg-rose-50 text-rose-900"
                          : "bg-teal-50 text-teal-900"
                        : "text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </div>
          </header>

          <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
            {children}
          </main>

          <SafetyDisclaimerFooter />
        </div>
      </div>

      {authModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Family Caregiver Sign In
                </h2>
                <p className="text-xs text-slate-500">
                  {firebaseReady
                    ? "Firebase Auth connected to Family Vault"
                    : "Configure NEXT_PUBLIC_FIREBASE_* in root .env for cloud login"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setAuthModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <button
              type="button"
              onClick={() => void handleGoogleAuth()}
              className="w-full rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              Continue with Google
            </button>

            <div className="my-4 flex items-center gap-3 text-xs text-slate-400">
              <div className="h-px flex-1 bg-slate-200" />
              <span>OR EMAIL</span>
              <div className="h-px flex-1 bg-slate-200" />
            </div>

            <form onSubmit={(e) => void handleEmailAuth(e)} className="space-y-3">
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="caregiver@family.in"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Password"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
              {authError && (
                <p className="text-xs font-medium text-rose-600">{authError}</p>
              )}
              <button
                type="submit"
                className="w-full rounded-xl bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-800"
              >
                {isSignUp ? "Create Caregiver Account" : "Sign In with Email"}
              </button>
            </form>

            <button
              type="button"
              onClick={() => setIsSignUp(!isSignUp)}
              className="mt-3 w-full text-center text-xs font-medium text-teal-700 hover:underline"
            >
              {isSignUp
                ? "Already have an account? Sign In"
                : "New caregiver? Register with Email"}
            </button>
          </div>
        </div>
      )}
    </>
  );
}

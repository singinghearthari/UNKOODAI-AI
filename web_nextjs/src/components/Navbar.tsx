"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  FileText,
  Languages,
  LogIn,
  LogOut,
  QrCode,
  ShieldCheck,
  X,
} from "lucide-react";

import { UnkoodaLogo } from "@/components/UnkoodaLogo";
import { useVault } from "@/components/VaultProvider";
import {
  signInWithEmailPassword,
  signInWithGooglePopup,
  signOutCaregiver,
  signUpWithEmailPassword,
} from "@/lib/firebase";

export function Navbar() {
  const pathname = usePathname();
  const {
    vaultId,
    setVaultId,
    preferredLang,
    setPreferredLang,
    demoMode,
    toggleDemoMode,
    user,
    firebaseReady,
    emergencyProfile,
  } = useVault();

  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSignUp, setIsSignUp] = useState(false);
  const [authError, setAuthError] = useState("");
  const [vaultDraft, setVaultDraft] = useState(vaultId);
  const [editingVault, setEditingVault] = useState(false);

  const navItems = [
    { href: "/", label: "Caregiver Hub", icon: Activity },
    { href: "/analytics", label: "Savings & Labs", icon: BarChart3 },
    { href: "/doctor-brief", label: "Doctor Brief", icon: FileText },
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

  const emergencyToken =
    emergencyProfile.public_token || "unkooda-demo-emergency-token";

  return (
    <>
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm print:hidden">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <Link href="/" className="flex items-center gap-2.5">
              <UnkoodaLogo size={38} framed />
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-base font-bold tracking-tight text-slate-900">
                    UNKOODA AI
                  </span>
                  <span className="rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-teal-800 ring-1 ring-teal-200">
                    உன்கூட
                  </span>
                </div>
                <p className="text-[11px] font-medium text-slate-500">
                  &ldquo;With You&rdquo; in Every Dose
                </p>
              </div>
            </Link>

            <nav className="ml-2 hidden items-center gap-1 md:flex">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                      active
                        ? "bg-teal-50 text-teal-900 ring-1 ring-teal-200"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {item.label}
                  </Link>
                );
              })}
              <Link
                href={`/emergency/${encodeURIComponent(emergencyToken)}`}
                className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
              >
                <QrCode className="h-3.5 w-3.5" />
                Emergency ID
              </Link>
            </nav>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Family Vault selector */}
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
                  className="w-36 rounded-lg border border-teal-300 px-2 py-1 text-xs text-slate-900 focus:outline-none"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-teal-700 px-2 py-1 text-xs font-semibold text-white"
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
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                title="Switch Family Vault ID"
              >
                <ShieldCheck className="h-3.5 w-3.5 text-teal-700" />
                <span>Vault: {vaultId}</span>
              </button>
            )}

            {/* Live Gemini vs. Deterministic Demo Mode Toggle */}
            <button
              type="button"
              onClick={toggleDemoMode}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                demoMode
                  ? "border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100"
                  : "border-emerald-300 bg-emerald-50 text-emerald-900 hover:bg-emerald-100"
              }`}
              title={
                demoMode
                  ? "Deterministic Demo Mode active (uses sample fixtures). Click to return to Live Gemini API mode."
                  : "Live Gemini ADK mode active (default). Click to switch to deterministic Demo Mode."
              }
              aria-label="Toggle Demo Mode"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  demoMode ? "bg-amber-500" : "bg-emerald-500"
                }`}
              />
              <span>{demoMode ? "Demo Mode" : "Live Gemini"}</span>
            </button>

            {/* Tamil / English Language Toggle */}
            <button
              type="button"
              onClick={() =>
                setPreferredLang(preferredLang === "ta" ? "en" : "ta")
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-800 hover:bg-slate-50"
              aria-label="Toggle Tamil and English language"
            >
              <Languages className="h-3.5 w-3.5 text-teal-700" />
              <span>{preferredLang === "ta" ? "தமிழ் / TA" : "English / EN"}</span>
            </button>

            {/* Auth / Demo pill */}
            {user ? (
              <div className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs">
                <span className="max-w-32 truncate font-medium text-slate-800">
                  {user.displayName}
                </span>
                {user.isDemo && (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                    Demo
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => void signOutCaregiver()}
                  className="ml-1 text-slate-500 hover:text-slate-800"
                  title="Sign out"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setAuthModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <LogIn className="h-3.5 w-3.5" />
                Caregiver Sign In
              </button>
            )}
          </div>
        </div>

        {/* Mobile sub-navigation */}
        <div className="flex items-center gap-1 overflow-x-auto border-t border-slate-100 px-4 py-1.5 md:hidden">
          {navItems.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`whitespace-nowrap rounded-md px-2.5 py-1 text-xs font-semibold ${
                  active
                    ? "bg-teal-50 text-teal-900"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
          <Link
            href={`/emergency/${encodeURIComponent(emergencyToken)}`}
            className="whitespace-nowrap rounded-md px-2.5 py-1 text-xs font-semibold text-rose-700"
          >
            Emergency ID
          </Link>
        </div>
      </header>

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
                    : "Local Demo Mode active (Firebase keys optional)"}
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
              {firebaseReady
                ? "Continue with Google"
                : "Enter as Demo Caregiver (Instant Access)"}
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

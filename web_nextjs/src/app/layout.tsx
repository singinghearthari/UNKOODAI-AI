import type { Metadata } from "next";

import "./globals.css";
import { ClinicalErrorBoundary } from "@/components/ClinicalErrorBoundary";
import { Navbar } from "@/components/Navbar";
import { SafetyDisclaimerFooter } from "@/components/SafetyDisclaimerFooter";
import { VaultProvider } from "@/components/VaultProvider";

export const metadata: Metadata = {
  title: 'UNKOODA AI — "With You" in Every Dose',
  description:
    "Bilingual (Tamil & English) multi-agent clinical prescription auditor, Jan Aushadhi savings analyzer, and family caregiver portal powered by Google ADK & Gemini.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
        <VaultProvider>
          <Navbar />
          <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
            <ClinicalErrorBoundary sectionName="UNKOODA AI Portal">
              {children}
            </ClinicalErrorBoundary>
          </main>
          <SafetyDisclaimerFooter />
        </VaultProvider>
      </body>
    </html>
  );
}

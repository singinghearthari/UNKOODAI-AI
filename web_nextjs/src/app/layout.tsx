import type { Metadata } from "next";

import "./globals.css";
import { AppShell } from "@/components/AppShell";
import { ClinicalErrorBoundary } from "@/components/ClinicalErrorBoundary";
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
      <body className="min-h-screen bg-slate-50 text-slate-900">
        <VaultProvider>
          <AppShell>
            <ClinicalErrorBoundary sectionName="UNKOODA AI Portal">
              {children}
            </ClinicalErrorBoundary>
          </AppShell>
        </VaultProvider>
      </body>
    </html>
  );
}

import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

function loadRootEnv(): Record<string, string> {
  const rootEnvPath = path.resolve(process.cwd(), "..", ".env");
  const parsed: Record<string, string> = {};
  if (!fs.existsSync(rootEnvPath)) {
    return parsed;
  }

  const content = fs.readFileSync(rootEnvPath, "utf-8");
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;
    const withoutExport = line.startsWith("export ") ? line.slice(7).trim() : line;
    const eqIndex = withoutExport.indexOf("=");
    if (eqIndex <= 0) continue;

    const key = withoutExport.slice(0, eqIndex).trim();
    let value = withoutExport.slice(eqIndex + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    parsed[key] = value;
  }
  return parsed;
}

const rootEnv = loadRootEnv();

function readEnv(key: string, fallback = ""): string {
  return process.env[key] ?? rootEnv[key] ?? fallback;
}

const nextConfig: NextConfig = {
  images: {
    unoptimized: true,
  },
  env: {
    NEXT_PUBLIC_API_BASE_URL: readEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000"),
    NEXT_PUBLIC_WS_BASE_URL: readEnv("NEXT_PUBLIC_WS_BASE_URL", "ws://localhost:8000"),
    NEXT_PUBLIC_DEMO_MODE: readEnv("NEXT_PUBLIC_DEMO_MODE", "false"),
    NEXT_PUBLIC_DEFAULT_VAULT_ID: readEnv("NEXT_PUBLIC_DEFAULT_VAULT_ID", "demo-family-vault"),
    NEXT_PUBLIC_FIREBASE_API_KEY: readEnv("NEXT_PUBLIC_FIREBASE_API_KEY"),
    NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN: readEnv("NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN"),
    NEXT_PUBLIC_FIREBASE_PROJECT_ID: readEnv("NEXT_PUBLIC_FIREBASE_PROJECT_ID"),
    NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET: readEnv("NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET"),
    NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID: readEnv("NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID"),
    NEXT_PUBLIC_FIREBASE_APP_ID: readEnv("NEXT_PUBLIC_FIREBASE_APP_ID"),
    NEXT_PUBLIC_FIREBASE_MEASUREMENT_ID: readEnv("NEXT_PUBLIC_FIREBASE_MEASUREMENT_ID"),
  },
};

export default nextConfig;

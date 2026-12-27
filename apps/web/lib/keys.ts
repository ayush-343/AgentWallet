import type { AgentApiKey } from "../types";

/** What a new key can be allowed to buy. The policy still decides about every purchase. */
export const KEY_CATEGORIES = [
  "cloud_compute",
  "saas_subscriptions",
  "developer_tools",
  "office_supplies",
  "stationery",
  "hardware",
];

const CATEGORY_NAMES: Record<string, string> = {
  cloud_compute: "Cloud services",
  saas_subscriptions: "Software and AI services",
};

export function categoryName(code: string): string {
  const words = code.replaceAll("_", " ");
  return CATEGORY_NAMES[code] ?? words[0].toUpperCase() + words.slice(1);
}

export type KeyState = "active" | "expired" | "revoked";

export function keyState(key: AgentApiKey, now = new Date()): KeyState {
  if (!key.is_active) return "revoked";
  return key.expires_at && new Date(key.expires_at) <= now ? "expired" : "active";
}

const ORDER: KeyState[] = ["active", "expired", "revoked"];

/** Keys that still work first. */
export function byKeyState(keys: AgentApiKey[], now = new Date()): AgentApiKey[] {
  return keys.toSorted((a, b) => ORDER.indexOf(keyState(a, now)) - ORDER.indexOf(keyState(b, now)));
}

const MAX_RUPEES = 9_999_999_999;

/** The limit as typed, in paise. Empty means that the key has no limit of its own. */
export function parseLimit(text: string): { paise: number | null } | { error: string } {
  const digits = text.replace(/[₹,\s]/g, "");
  if (!text.trim()) return { paise: null };
  const amount = Number(digits);
  if (!/^\d+(\.\d{1,2})?$/.test(digits) || amount > MAX_RUPEES) {
    return { error: "Enter an amount in rupees, such as 2,000." };
  }
  if (amount < 1) return { error: "The limit must be at least ₹1." };
  return { paise: Math.round(amount * 100) };
}

export function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function whenUsed(iso: string | null, now = new Date()): string {
  if (!iso) return "Never";
  const date = new Date(iso);
  if (date.toDateString() !== now.toDateString()) return shortDate(iso);
  return `Today, ${date.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })}`;
}

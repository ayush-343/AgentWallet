import { useSyncExternalStore } from "react";
import type { IconName } from "../components/icons";

export type Screen = "buy" | "approvals" | "budget" | "policy" | "keys" | "audit" | "results";

export const SCREENS: { id: Screen; label: string; icon: IconName }[] = [
  { id: "buy", label: "Buy", icon: "cart" },
  { id: "approvals", label: "Approvals", icon: "inbox" },
  { id: "budget", label: "Budget", icon: "pie" },
  { id: "policy", label: "Policy", icon: "shield" },
  { id: "keys", label: "Agent keys", icon: "key" },
  { id: "audit", label: "Audit log", icon: "list" },
  { id: "results", label: "Test results", icon: "flask" },
];

function current(): Screen {
  const id = window.location.hash.slice(1);
  return SCREENS.find((screen) => screen.id === id)?.id ?? "buy";
}

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

/** The open screen. It lives in the address, so Back, reload and links work. */
export function useScreen(): Screen {
  return useSyncExternalStore(subscribe, current, () => "buy");
}

export function goTo(screen: Screen) {
  window.location.hash = screen;
}

"use client";

import { useEffect, useRef } from "react";
import { SCREENS, type Screen } from "../lib/screens";
import type { Policy } from "../types";
import { Icon } from "./icons";

interface SidebarProps {
  screen: Screen;
  waiting: number;
  policy: Policy | null;
  /** Only matters on small screens, where the navigation covers the page. */
  isOpen: boolean;
  onClose: () => void;
  onOpenGuide: () => void;
}

export function Sidebar({ screen, waiting, policy, isOpen, onClose, onOpenGuide }: SidebarProps) {
  const navRef = useRef<HTMLElement>(null);

  // On small screens the menu works like a dialog: the focus goes in, and back to the button that opened it
  useEffect(() => {
    const nav = navRef.current;
    if (!isOpen || !nav) return;
    const opener = document.activeElement as HTMLElement | null;
    nav.querySelector<HTMLElement>("[aria-current]")?.focus();
    return () => {
      const focused = document.activeElement;
      if (focused === document.body || nav.contains(focused)) opener?.focus();
    };
  }, [isOpen]);

  return (
    <>
      {isOpen && (
        <button type="button" aria-label="Close the menu" onClick={onClose} className="lg:hidden fixed inset-0 z-30 bg-ink/45" />
      )}
      <nav
        ref={navRef}
        aria-label="Main"
        onBlur={({ relatedTarget }) => {
          if (isOpen && relatedTarget && !navRef.current?.contains(relatedTarget)) onClose();
        }}
        onKeyDown={(event) => event.key === "Escape" && onClose()}
        className={`fixed inset-y-0 left-0 z-40 w-[232px] bg-white border-r border-line px-3 pb-4 flex-col lg:flex ${isOpen ? "flex" : "hidden"}`}
      >
        <p className="h-16 shrink-0 flex items-center gap-2.5 px-3 text-lg font-bold tracking-heading">
          <Icon name="wallet" className="size-6 text-blue" />
          AgentWallet
        </p>
        <ul className="mt-3 space-y-1">
          {SCREENS.map(({ id, label, icon }) => {
            const isCurrent = id === screen;
            return (
              <li key={id}>
                <a
                  href={`#${id}`}
                  onClick={onClose}
                  aria-current={isCurrent ? "page" : undefined}
                  className={`flex items-center gap-3 h-10 px-3 rounded transition-colors duration-150 ${
                    isCurrent ? "bg-blue-tint text-blue-dark font-semibold" : "text-body font-medium hover:bg-hover"
                  }`}
                >
                  <Icon name={icon} className={isCurrent ? "size-5 text-blue" : "size-5 text-mute"} />
                  {label}
                  {id === "approvals" && waiting > 0 && (
                    <span className="ml-auto min-w-6 h-6 px-1.5 rounded-full bg-amber-tint border border-amber-line text-amber text-xs font-semibold grid place-items-center">
                      <span>{waiting}<span className="sr-only"> waiting</span></span>
                    </span>
                  )}
                </a>
              </li>
            );
          })}
        </ul>
        <div className="mt-auto pt-6 space-y-3">
          <button
            type="button"
            onClick={() => {
              onClose();
              onOpenGuide();
            }}
            className="w-full flex items-center gap-3 h-10 px-3 rounded text-body font-medium hover:bg-hover transition-colors duration-150"
          >
            <Icon name="book" className="size-5 text-mute" />
            Connect an agent
          </button>
          <p className="px-3 text-sm text-mute break-words">
            {policy ? <>Policy in force: {policy.name}, version {policy.version}</> : "No policy in force"}
          </p>
        </div>
      </nav>
    </>
  );
}

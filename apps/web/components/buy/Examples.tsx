"use client";

import { useEffect, useRef, useState } from "react";
import { PRESET_PROMPTS } from "../../lib/buy";
import { Icon } from "../icons";
import { Button } from "../ui";

interface ExampleListProps {
  onPick: (prompt: string) => void;
  disabled: boolean;
}

/** Ready-made requests. A click runs one at once. */
export function ExampleList({ onPick, disabled }: ExampleListProps) {
  return (
    <ul className="divide-y divide-line">
      {PRESET_PROMPTS.map(({ prompt, desc }) => (
        <li key={prompt}>
          <button
            type="button"
            onClick={() => onPick(prompt)}
            disabled={disabled}
            className="group flex w-full items-center gap-4 px-5 sm:px-6 py-3.5 text-left transition-colors duration-150 hover:bg-hover focus-visible:-outline-offset-2 disabled:pointer-events-none disabled:opacity-55"
          >
            <span className="min-w-0 flex-1">
              <span className="block font-semibold text-pretty">{prompt}</span>
              <span className="block mt-0.5 text-mute">{desc}</span>
            </span>
            <Icon name="right" className="size-5 text-mute group-hover:text-blue" />
          </button>
        </li>
      ))}
    </ul>
  );
}

/** The same examples behind a button, for when a run has taken their place. */
export function ExamplesMenu({ onPick, disabled }: ExampleListProps) {
  const [isOpen, setIsOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isOpen) return;
    const onPointer = (event: PointerEvent) => {
      if (!menuRef.current?.contains(event.target as Node)) setIsOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setIsOpen(false);
      menuRef.current?.querySelector("button")?.focus();
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [isOpen]);

  return (
    <div ref={menuRef}>
      <Button onClick={() => setIsOpen(!isOpen)} aria-expanded={isOpen} disabled={disabled}>
        Examples
        <Icon name="down" className={`size-5 -mr-1 transition-transform ${isOpen ? "rotate-180" : ""}`} />
      </Button>
      {isOpen && (
        <div className="arrive absolute inset-x-0 top-full z-10 mt-2 overflow-hidden rounded-lg border border-line bg-white shadow-dialog">
          <ExampleList
            disabled={disabled}
            onPick={(prompt) => {
              setIsOpen(false);
              onPick(prompt);
            }}
          />
        </div>
      )}
    </div>
  );
}

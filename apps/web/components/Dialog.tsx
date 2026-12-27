"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { Icon } from "./icons";

interface DialogProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
  /** Buttons at the bottom, main action first in reading order. */
  actions?: ReactNode;
  width?: string;
}

/** The browser's own dialog: it keeps the focus inside, and Escape closes it. Render it only while open. */
export function Dialog({ title, onClose, children, actions, width = "max-w-md" }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby="dialog-title"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => event.target === ref.current && onClose()}
      className={`arrive m-auto w-[calc(100%-2rem)] ${width} max-h-[calc(100dvh-2rem)] rounded-lg bg-white p-0 text-ink shadow-dialog open:flex flex-col overflow-hidden`}
    >
      <header className="flex items-center justify-between gap-4 pl-6 pr-4 py-4 border-b border-line">
        <h2 id="dialog-title" className="text-lg font-semibold tracking-heading">{title}</h2>
        <button type="button" onClick={onClose} aria-label="Close" className="grid place-items-center size-9 rounded text-mute hover:bg-hover hover:text-ink transition-colors">
          <Icon name="close" />
        </button>
      </header>
      <div className="px-6 py-5 overflow-y-auto">{children}</div>
      {actions && <footer className="flex flex-wrap gap-3 px-6 py-4 border-t border-line">{actions}</footer>}
    </dialog>
  );
}

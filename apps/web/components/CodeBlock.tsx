"use client";

import { useEffect, useState } from "react";
import { Button } from "./ui";

interface CodeBlockProps {
  /** Names the code, for everyone: it is shown above it. */
  label: string;
  code: string;
  /** Breaks long lines instead of scrolling sideways. For keys, not for programs. */
  wrap?: boolean;
  onCopied?: () => void;
}

const RESULTS = {
  copied: "Copied",
  failed: "Could not copy. Select the text and copy it yourself.",
};

export function CodeBlock({ label, code, wrap = false, onCopied }: CodeBlockProps) {
  const [result, setResult] = useState<keyof typeof RESULTS | null>(null);

  useEffect(() => {
    if (result !== "copied") return;
    const timer = setTimeout(() => setResult(null), 2500);
    return () => clearTimeout(timer);
  }, [result]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setResult("copied");
      onCopied?.();
    } catch {
      setResult("failed");
    }
  };

  return (
    <div className="min-w-0 rounded border border-line bg-page">
      <div className="flex items-center justify-between gap-3 border-b border-line pl-4 pr-1.5 py-1.5">
        <p className="min-w-0 text-sm font-medium text-body">{label}</p>
        <Button look="quiet" size="sm" icon={result === "copied" ? "check" : "copy"} onClick={copy}>
          {result === "copied" ? RESULTS.copied : <>Copy<span className="sr-only"> {label}</span></>}
        </Button>
      </div>
      <pre
        tabIndex={0}
        role="region"
        aria-label={label}
        className={`px-4 py-3 font-mono text-sm text-ink ${wrap ? "whitespace-pre-wrap break-all" : "overflow-x-auto"}`}
      >
        {code}
      </pre>
      <p role="status" className={result === "failed" ? "px-4 pb-3 text-sm text-red" : "sr-only"}>
        {result && RESULTS[result]}
      </p>
    </div>
  );
}

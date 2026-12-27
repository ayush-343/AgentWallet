"use client";

import { Button, Notice } from "../components/ui";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="min-h-dvh grid place-items-center p-6">
      <Notice tone="bad" className="max-w-lg" action={<Button size="sm" onClick={reset}>Try again</Button>}>
        <strong className="block font-semibold">This page stopped working</strong>
        {error.message || "Try again. If it happens again, reload the page."}
      </Notice>
    </main>
  );
}

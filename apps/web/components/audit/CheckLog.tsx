"use client";

import { useState } from "react";
import { api } from "../../lib/api";
import type { AuditVerification } from "../../types";
import { Button, Notice, Panel } from "../ui";

function verdict({ problem, count }: AuditVerification): string {
  if (problem) return problem.sequence === null ? "The log has a problem" : `The log has a problem at record ${problem.sequence}`;
  if (count === 0) return "The log is empty, so there is nothing to check";
  return count === 1 ? "The log is valid. Its only record was checked." : `The log is valid. All ${count} records were checked.`;
}

/** Checks the whole chain on the server and says what it found. */
export function CheckLog() {
  const [result, setResult] = useState<AuditVerification | null>(null);
  const [isChecking, setIsChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const check = async () => {
    setIsChecking(true);
    setError(null);
    try {
      setResult(await api.verifyAuditLog());
    } catch (err) {
      setResult(null);
      setError(err instanceof Error && err.message ? err.message : "The log could not be checked. Try again.");
    } finally {
      setIsChecking(false);
    }
  };

  return (
    <Panel aria-labelledby="check-log" className="px-5 sm:px-6 py-5">
      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4">
        <div className="flex-1 basis-72 min-w-0">
          <h2 id="check-log" className="text-lg font-semibold tracking-heading">Has anyone changed this log?</h2>
          <p className="mt-1 text-body max-w-[75ch]">
            The log is tamper-evident: each record is signed and linked to the one before. If somebody changes or removes
            one, the check shows where.
          </p>
        </div>
        <Button look="primary" onClick={check} busy={isChecking && "Checking"}>Check the log</Button>
      </div>

      <div aria-live="polite">
        {error && <Notice tone="bad" className="mt-5">{error}</Notice>}
        {result && (
          <Notice tone={result.valid ? "good" : "bad"} className="mt-5">
            <p className="font-semibold">{verdict(result)}</p>
            {result.problem && (
              <p className="mt-1">
                {result.problem.message}{" "}
                {result.count > 0 && `The ${result.count === 1 ? "record" : `${result.count} records`} before the problem passed the check. `}
                Do not rely on the rest until you know what happened.
              </p>
            )}
            {result.head_hash && (
              <p className="mt-1 text-sm text-body">
                Latest signature: <span className="font-mono break-all">{result.head_hash}</span>
                {result.valid && <span className="block">Keep a copy of it outside this app, to compare with later.</span>}
              </p>
            )}
          </Notice>
        )}
      </div>
    </Panel>
  );
}

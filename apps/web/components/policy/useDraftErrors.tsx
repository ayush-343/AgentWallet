import { useState } from "react";
import type { DraftErrors } from "../../lib/policyPreview";

/** Shows a mistake once the owner leaves the field or tries to go on, and hides it as soon as it is corrected. */
export function useDraftErrors(errors: DraftErrors) {
  const [revealed, setRevealed] = useState<string[]>([]);
  const shown = Object.fromEntries(Object.entries(errors).filter(([field]) => revealed.includes(field)));

  const reveal = () => setRevealed(Object.keys(errors));
  /** Also takes the owner to the first mistake. */
  const revealIn = (form: HTMLElement) => {
    reveal();
    requestAnimationFrame(() => form.querySelector<HTMLElement>("[aria-invalid=true]")?.focus());
  };
  return { shown, reveal, revealIn };
}

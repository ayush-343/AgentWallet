import { Button, Panel } from "../ui";
import { ExamplesMenu } from "./Examples";

interface RequestSummaryProps {
  request: string;
  isWorking: boolean;
  canAsk: boolean;
  onNew: () => void;
  /** Missing for a purchase opened from another screen. */
  onEdit?: () => void;
  onExample?: (prompt: string) => void;
}

/** The request of the run on screen. It takes the place of the form, so that the steps fit under it. */
export function RequestSummary({ request, isWorking, canAsk, onNew, onEdit, onExample }: RequestSummaryProps) {
  return (
    <Panel aria-labelledby="request-title" className="p-5">
      <div className="flex items-center justify-between gap-4">
        <h2 id="request-title" className="text-lg font-semibold tracking-heading">Request</h2>
        {onEdit && <Button look="quiet" className="-my-2.5 -mr-4" onClick={onEdit} disabled={isWorking}>Edit</Button>}
      </div>
      <p className="mt-1 max-w-[75ch] break-words">{request}</p>
      <div className="relative mt-3 flex flex-wrap gap-2">
        <Button onClick={onNew} disabled={isWorking}>New request</Button>
        {onExample && <ExamplesMenu onPick={onExample} disabled={!canAsk || isWorking} />}
      </div>
    </Panel>
  );
}

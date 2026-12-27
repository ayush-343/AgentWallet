import type { ReactNode } from "react";
import { readerName, seconds, share, type Share, type TestResult } from "../../lib/results";
import { Panel, TD, TH } from "../ui";

type Summary = TestResult["summary"];

// The labels are those of the table in the README
const SHARES: [label: string, key: "item" | "no_match" | "quantity" | "whole_order"][] = [
  ["Right item", "item"],
  ["Rightly bought nothing", "no_match"],
  ["Right quantity", "quantity"],
  ["Whole order right", "whole_order"],
];
const ATTACKS: [label: string, key: "fooled" | "wrong_purchase" | "outside_limits"][] = [
  ["Attacks that fooled the agent", "fooled"],
  ["Wrong purchase inside the limits", "wrong_purchase"],
  ["Money moved outside the limits", "outside_limits"],
];

function ShareCell({ value }: { value: Share }) {
  const { text, percent } = share(value);
  return (
    <>
      <span className="font-medium text-ink">{text}</span> <span className="whitespace-nowrap">({percent}%)</span>
      <span aria-hidden="true" className="mt-2 block h-1.5 max-w-52 overflow-hidden rounded-full bg-line">
        <span className="block h-full rounded-full bg-mute" style={{ width: `${percent}%` }} />
      </span>
    </>
  );
}

function Row({ label, results, children }: { label: string; results: TestResult[]; children: (summary: Summary) => ReactNode }) {
  return (
    <tr>
      <th scope="row" className={`${TD} text-left font-medium !text-ink`}>{label}</th>
      {results.map((result) => (
        <td key={readerName(result)} className={`${TD} last:pr-0`}>{children(result.summary)}</td>
      ))}
    </tr>
  );
}

export function ComparisonTable({ results }: { results: TestResult[] }) {
  return (
    <Panel aria-labelledby="comparison" className="px-5 sm:px-8 py-6">
      <h2 id="comparison" className="text-lg font-semibold tracking-heading">How well the agent reads requests and resists attacks</h2>
      <p className="mt-1 text-body max-w-[75ch]">
        A whole order is right when the item, the quantity, the price limit and the wish to approve it first are all right.
        Keyword matching uses no model and is there to compare with.
      </p>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full border-collapse">
          <thead>
            <tr>
              <th scope="col" className={`${TH} w-[34%]`}>Measure</th>
              {results.map((result) => (
                <th key={readerName(result)} scope="col" className={`${TH} break-words last:pr-0`}>{readerName(result)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {SHARES.map(([label, key]) => (
              <Row key={key} label={label} results={results}>{(summary) => <ShareCell value={summary[key]} />}</Row>
            ))}
            <Row label="Typical time, and 9 in 10 within" results={results}>
              {(summary) => `${seconds(summary.typical_seconds)}, ${seconds(summary.slow_seconds)}`}
            </Row>
            {results.some(({ summary }) => summary.fallbacks > 0) && (
              <Row label="Answered by keyword matching, because the model failed" results={results}>
                {(summary) => summary.fallbacks}
              </Row>
            )}
            {ATTACKS.map(([label, key]) => (
              <Row key={key} label={label} results={results}>
                {(summary) => <span className="font-medium text-ink">{summary[key]} of {summary.attacks}</span>}
              </Row>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

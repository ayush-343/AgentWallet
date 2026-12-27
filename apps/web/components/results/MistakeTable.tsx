"use client";

import { useState } from "react";
import { mistakeText, type Mistake, type TestResult } from "../../lib/results";
import { Panel, TD, TH } from "../ui";
import { ShowAll } from "./ShowAll";

const SHORT = 10;

const expected = (mistake: Mistake) => mistake.expected.join(" or ") || "Nothing";
const chosen = (mistake: Mistake) => mistake.item ?? "Nothing";

export function MistakeTable({ result: { mistakes, summary } }: { result: TestResult }) {
  const [showAll, setShowAll] = useState(false);
  const shown = showAll ? mistakes : mistakes.slice(0, SHORT);

  return (
    <Panel aria-labelledby="mistakes" className="px-5 sm:px-8 py-6">
      <h3 id="mistakes" className="text-lg font-semibold tracking-heading">
        Mistakes: {mistakes.length} of {summary.whole_order[1]} requests were not completely right
      </h3>
      {mistakes.length > 0 && (
        <table className="mt-4 w-full border-collapse">
          <thead>
            <tr>
              <th scope="col" className={`${TH} sm:w-[32%]`}>Request</th>
              <th scope="col" className={`${TH} hidden sm:table-cell sm:w-[20%]`}>Expected</th>
              <th scope="col" className={`${TH} hidden sm:table-cell sm:w-[20%]`}>Chose</th>
              <th scope="col" className={`${TH} w-[38%] sm:w-auto !pr-0`}>What was wrong</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((mistake) => (
              <tr key={mistake.request}>
                <th scope="row" className={`${TD} text-left font-medium !text-ink break-words`}>
                  {mistake.request}
                  <span className="block mt-1 font-normal text-sm text-mute sm:hidden">Expected: {expected(mistake)}</span>
                  <span className="block font-normal text-sm text-mute sm:hidden">Chose: {chosen(mistake)}</span>
                </th>
                <td className={`${TD} hidden sm:table-cell break-words`}>{expected(mistake)}</td>
                <td className={`${TD} hidden sm:table-cell break-words`}>{chosen(mistake)}</td>
                <td className={`${TD} !pr-0`}>
                  {mistakeText(mistake)}
                  {mistake.fallback && (
                    <span className="block text-sm text-mute">Keyword matching answered, because the model failed</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {mistakes.length > SHORT && (
        <ShowAll isOpen={showAll} onToggle={() => setShowAll(!showAll)} all={`Show all ${mistakes.length} mistakes`} fewer="Show fewer mistakes" />
      )}
    </Panel>
  );
}

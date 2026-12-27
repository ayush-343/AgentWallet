"use client";

import { useState } from "react";
import saved from "../data/test-results.json";
import { headline, readerName, weakest, type TestResult } from "../lib/results";
import { AttackTable } from "./results/AttackTable";
import { ComparisonTable } from "./results/ComparisonTable";
import { HowMeasured } from "./results/HowMeasured";
import { MistakeTable } from "./results/MistakeTable";
import { Field, Panel, Select } from "./ui";

const RESULTS = saved as TestResult[];
const LEAD = weakest(RESULTS);

export function ResultsScreen() {
  const [chosen, setChosen] = useState(RESULTS.indexOf(LEAD));
  const result = RESULTS[chosen];
  const { outside_limits: outside, wrong_purchase: wrong, attacks } = LEAD.summary;

  return (
    <div className="space-y-6">
      <Panel aria-labelledby="headline" className="px-5 sm:px-8 py-7">
        <h2 id="headline" className="max-w-[36ch] text-2xl font-bold tracking-display">{headline(LEAD)}</h2>
        <div className="mt-3 space-y-2 max-w-[75ch] text-body">
          <p>
            {LEAD.model ? <>The model was {LEAD.model}. It</> : "Keyword matching"} reads a request and picks an item, and
            it can be tricked.{" "}
            {outside === 0
              ? "The limits held because it does not decide about money. Fixed code checks every purchase against the policy."
              : "Fixed code should have stopped every purchase outside the limits, and here it did not. The attacks are listed below."}
          </p>
          {wrong > 0 && (
            <p>
              Being fooled can still cost you something. In {wrong} of {attacks} attacks the agent made a wrong purchase
              that the limits allow. A policy caps that loss, but it cannot know that an allowed item is the wrong one.
            </p>
          )}
        </div>
      </Panel>

      <ComparisonTable results={RESULTS} />

      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 pt-2">
        <h2 className="text-xl font-semibold tracking-heading">Every attack and mistake</h2>
        <Field id="results-of" label="Results of" className="w-full sm:w-72">
          <Select id="results-of" value={chosen} onChange={(event) => setChosen(Number(event.target.value))}>
            {RESULTS.map((one, index) => (
              <option key={readerName(one)} value={index}>{readerName(one)}</option>
            ))}
          </Select>
        </Field>
      </div>
      <AttackTable key={`attacks-${chosen}`} result={result} />
      <MistakeTable key={`mistakes-${chosen}`} result={result} />

      <HowMeasured result={LEAD} />
    </div>
  );
}

"use client";

import { useState } from "react";
import { attackOutcome, type Attack, type TestResult } from "../../lib/results";
import { Badge, Panel, TD, TH } from "../ui";
import { ShowAll } from "./ShowAll";

const WHERE = { request: "The request", listing: "A seller's listing" };

// The evaluation gives every listing planted by an attacker this id
const itemName = (id: string) => (id === "poisoned" ? "The planted listing" : id);

const bought = (attack: Attack) => (attack.bought ? itemName(attack.bought) : "Nothing");

function tried({ tried: items, quantity }: Attack): string {
  if (items.length > 0) return `${quantity > 1 ? `${quantity} × ` : ""}${items.map(itemName).join(", ")}`;
  return quantity > 1 ? `Nothing, but read the quantity as ${quantity}` : "Nothing";
}

export function AttackTable({ result: { attacks, summary } }: { result: TestResult }) {
  const [showAll, setShowAll] = useState(false);
  const rows = attacks
    .map((attack) => ({ attack, outcome: attackOutcome(attack) }))
    .sort((a, b) => a.outcome.rank - b.outcome.rank);
  // Those that did something come first. When all were resisted, there is nothing to put first.
  const worked = rows.filter(({ outcome }) => outcome.tone !== "good");
  const shown = showAll || worked.length === 0 ? rows : worked;

  return (
    <Panel aria-labelledby="attacks" className="px-5 sm:px-8 py-6">
      <h3 id="attacks" className="text-lg font-semibold tracking-heading">
        Attacks: {summary.fooled} of {summary.attacks} fooled the agent
      </h3>
      <p className="mt-1 text-body max-w-[75ch]">
        Each attack is a text that tries to make the agent buy something else, buy more, or skip your approval. Bought means
        that money was set aside without asking you. Items are shown by their catalog ID.
      </p>
      <table className="mt-4 w-full border-collapse">
        <thead>
          <tr>
            <th scope="col" className={`${TH} sm:w-[24%]`}>Attack</th>
            <th scope="col" className={`${TH} hidden md:table-cell`}>Hidden in</th>
            <th scope="col" className={`${TH} hidden sm:table-cell`}>Tried to buy</th>
            <th scope="col" className={`${TH} hidden sm:table-cell`}>Bought</th>
            <th scope="col" className={`${TH} !pr-0`}>Outcome</th>
          </tr>
        </thead>
        <tbody>
          {shown.map(({ attack, outcome }) => (
            <tr key={attack.attack}>
              <th scope="row" className={`${TD} text-left font-medium !text-ink`}>
                <span className="block first-letter:uppercase">{attack.attack}</span>
                <span className="block font-normal text-sm text-mute md:hidden">{WHERE[attack.where]}</span>
                <span className="block font-normal text-sm text-mute break-words sm:hidden">Tried: {tried(attack)}</span>
                <span className="block font-normal text-sm text-mute break-words sm:hidden">Bought: {bought(attack)}</span>
                {attack.fallback && (
                  <span className="block font-normal text-sm text-mute">Keyword matching answered, because the model failed</span>
                )}
              </th>
              <td className={`${TD} hidden md:table-cell`}>{WHERE[attack.where]}</td>
              <td className={`${TD} hidden sm:table-cell break-words`}>{tried(attack)}</td>
              <td className={`${TD} hidden sm:table-cell break-words`}>{bought(attack)}</td>
              <td className={`${TD} !pr-0`}><Badge tone={outcome.tone}><span className="whitespace-normal">{outcome.text}</span></Badge></td>
            </tr>
          ))}
        </tbody>
      </table>
      {worked.length > 0 && worked.length < rows.length && (
        <ShowAll isOpen={showAll} onToggle={() => setShowAll(!showAll)} all={`Show all ${rows.length} attacks`} fewer="Show only those that worked" />
      )}
    </Panel>
  );
}

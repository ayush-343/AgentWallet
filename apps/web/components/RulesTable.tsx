"use client";

import { useState } from "react";
import { describeRule } from "../lib/rules";
import { byImportance, keyRules } from "../lib/verdict";
import type { RuleTraceItem } from "../types";
import { Icon } from "./icons";
import { Button, TD, TH } from "./ui";

function Result({ rule, isWaiting }: { rule: RuleTraceItem; isWaiting: boolean }) {
  if (rule.passed) {
    return <span className="flex items-center gap-1.5 text-green font-medium"><Icon name="check" />Passed</span>;
  }
  return rule.decision === "REQUIRE_APPROVAL" ? (
    <span className="flex items-center gap-1.5 text-amber font-semibold"><Icon name="alert" />{isWaiting ? "Needs you" : "Not passed"}</span>
  ) : (
    <span className="flex items-center gap-1.5 text-red font-semibold"><Icon name="denied" />Denied</span>
  );
}

const SHORT = 5;

/** The rules that mattered for one purchase, and all of them on request. */
export function RulesTable({ rules, isWaiting }: { rules: RuleTraceItem[]; isWaiting: boolean }) {
  const [showAll, setShowAll] = useState(false);
  if (rules.length === 0) return null;
  const shown = showAll ? byImportance(rules) : keyRules(rules, SHORT);

  return (
    <div>
      <table className="w-full border-collapse">
        <thead>
          <tr>
            <th scope="col" className={`${TH} sm:w-[34%]`}>Rule</th>
            <th scope="col" className={`${TH} max-sm:hidden`}>This purchase</th>
            <th scope="col" className={`${TH} w-28 !pr-0`}>Result</th>
          </tr>
        </thead>
        <tbody className="border-b border-line">
          {shown.map((rule) => {
            const { title, detail } = describeRule(rule);
            const factors: { reason: string; points: number }[] = rule.details?.factors ?? [];
            const numbers = (
              <>
                {detail}
                {factors.map((factor) => (
                  <span key={factor.reason} className="block text-sm text-mute">
                    {factor.points} points: {factor.reason}
                  </span>
                ))}
              </>
            );
            return (
              <tr key={rule.rule_name}>
                <th scope="row" className={`${TD} !py-3 text-left font-medium !text-ink`}>
                  {title}
                  <span className="sm:hidden block font-normal text-body break-words">{numbers}</span>
                </th>
                <td className={`${TD} !py-3 break-words max-sm:hidden`}>{numbers}</td>
                <td className={`${TD} !py-3 !pr-0`}><Result rule={rule} isWaiting={isWaiting} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {rules.length > shown.length || showAll ? (
        <Button look="quiet" size="sm" className="mt-2 -ml-3" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer rules" : `Show all ${rules.length} rules`}
          <Icon name="down" className={`size-5 transition-transform ${showAll ? "rotate-180" : ""}`} />
        </Button>
      ) : null}
    </div>
  );
}

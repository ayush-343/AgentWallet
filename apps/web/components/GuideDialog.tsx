"use client";

import { goTo } from "../lib/screens";
import { Dialog } from "./Dialog";
import { ConnectTabs } from "./keys/ConnectTabs";
import { Button } from "./ui";

const STEPS: [title: string, text: string][] = [
  [
    "The agent asks",
    "It says what it needs in plain words, or names an exact item. A language model may pick the item, but it never decides about money.",
  ],
  [
    "The wallet checks every rule",
    "Fixed code compares the purchase with your policy, with the envelope (the budget for that category) and with the key's own limits. It approves, asks you, or denies, and gives the reasons.",
  ],
  [
    "You decide when a rule says so",
    "The purchase waits in Approvals. No money is held for it until you approve.",
  ],
  [
    "The amount is held",
    "An approved amount is set aside before it is paid, so two agents cannot spend the same money. An unpaid hold is released after 15 minutes.",
  ],
  [
    "The payment is checked and recorded",
    "A verified payment turns the held amount into spending. A failed one returns it to the budget. Requests, decisions, budget changes and payments all go into the tamper-evident audit log.",
  ],
];

const TOOLS: [name: string, use: string][] = [
  ["search_catalog", "Find an item"],
  ["get_wallet_status", "Read the budget and the limits"],
  ["check_budget", "See whether an amount still fits"],
  ["request_purchase", "Ask the wallet to buy"],
];

const H3 = "mt-8 text-lg font-semibold tracking-heading";

export function GuideDialog({ onClose }: { onClose: () => void }) {
  return (
    <Dialog
      title="Connect an agent"
      width="max-w-4xl"
      onClose={onClose}
      actions={
        <>
          <Button
            look="primary"
            onClick={() => {
              onClose();
              goTo("keys");
            }}
          >
            Go to Agent keys
          </Button>
          <Button onClick={onClose}>Close</Button>
        </>
      }
    >
      <p className="max-w-[75ch] text-body">
        Create a key for the agent under Agent keys, then use it in place of YOUR_AGENT_KEY in one of these
        samples. They expect the AgentWallet API at localhost:8000.
      </p>
      <div className="mt-3">
        <ConnectTabs />
      </div>

      <h3 className={H3}>What the agent can use over MCP</h3>
      <dl className="mt-2 grid sm:grid-cols-[max-content_1fr] gap-x-6 sm:gap-y-1.5">
        {TOOLS.map(([name, use]) => (
          <div key={name} className="contents">
            <dt className="font-mono text-sm leading-[1.375rem]">{name}</dt>
            <dd className="mb-2 sm:mb-0 text-body">{use}</dd>
          </div>
        ))}
      </dl>

      <h3 className={H3}>What happens to a purchase</h3>
      <ol className="mt-2 list-decimal pl-5 space-y-3 marker:text-mute">
        {STEPS.map(([title, text]) => (
          <li key={title} className="pl-1.5 max-w-[75ch]">
            <p className="font-medium">{title}</p>
            <p className="text-body">{text}</p>
          </li>
        ))}
      </ol>
      <p className="mt-4 max-w-[75ch] text-body">
        Without Razorpay keys, payments are simulated and marked as simulated. With test keys they go through
        Razorpay&apos;s test mode. No real money moves in either.
      </p>

      <h3 className={H3}>What a key never allows</h3>
      <p className="mt-1 max-w-[75ch] text-body">
        An agent cannot approve purchases, change limits, create keys or see what other agents bought. It never
        gets card details.
      </p>
    </Dialog>
  );
}

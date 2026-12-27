"use client";

import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { MCP_CONFIG, PYTHON_AGENT } from "../../lib/snippets";
import { CodeBlock } from "../CodeBlock";

interface Way {
  id: string;
  name: string;
  intro: ReactNode;
  codeLabel: string;
  code: string;
}

const WAYS: Way[] = [
  {
    id: "mcp",
    name: "MCP",
    intro: (
      <>
        For Claude Desktop, Cursor or another app that speaks MCP, the protocol that gives an AI model
        tools. Add this to the app&apos;s MCP settings, and change the path to your copy of AgentWallet.
      </>
    ),
    codeLabel: "MCP settings",
    code: MCP_CONFIG,
  },
  {
    id: "http",
    name: "Python over HTTP",
    intro: (
      <>
        For an agent you write yourself. Any language that can send HTTP requests works the same way: put
        the key in the Authorization header.
      </>
    ),
    codeLabel: "Python example",
    code: PYTHON_AGENT,
  },
];

interface ConnectTabsProps {
  /** Filled into the samples, so that they work as copied. */
  agentKey?: string;
  onCopied?: () => void;
}

/** The ways to connect an agent, each with a sample to copy. */
export function ConnectTabs({ agentKey, onCopied }: ConnectTabsProps) {
  const [current, setCurrent] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const way = WAYS[current];

  const handleKey = (event: KeyboardEvent) => {
    const targets: Record<string, number> = {
      ArrowRight: (current + 1) % WAYS.length,
      ArrowLeft: (current + WAYS.length - 1) % WAYS.length,
      Home: 0,
      End: WAYS.length - 1,
    };
    const next = targets[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setCurrent(next);
    tabs.current[next]?.focus();
  };

  return (
    <div className="min-w-0">
      <div role="tablist" aria-label="Ways to connect" onKeyDown={handleKey} className="flex gap-6 border-b border-line">
        {WAYS.map(({ id, name }, index) => (
          <button
            key={id}
            ref={(tab) => {
              tabs.current[index] = tab;
            }}
            type="button"
            role="tab"
            id={`connect-tab-${id}`}
            aria-selected={index === current}
            aria-controls="connect-panel"
            tabIndex={index === current ? 0 : -1}
            onClick={() => setCurrent(index)}
            className={`-mb-px h-11 border-b-2 font-medium transition-colors duration-150 ${
              index === current ? "border-blue text-blue" : "border-transparent text-mute hover:text-ink"
            }`}
          >
            {name}
          </button>
        ))}
      </div>
      <div role="tabpanel" id="connect-panel" aria-labelledby={`connect-tab-${way.id}`} className="pt-4">
        <p className="mb-3 max-w-[75ch] text-body">{way.intro}</p>
        <CodeBlock
          key={way.id}
          label={way.codeLabel}
          code={agentKey ? way.code.replace("YOUR_AGENT_KEY", agentKey) : way.code}
          onCopied={onCopied}
        />
      </div>
    </div>
  );
}

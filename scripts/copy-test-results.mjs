// Copies what the Test results screen shows from the saved evaluation into the web app,
// which cannot read files outside its own folder. Runs as part of `npm run eval:report`.
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const SOURCE = fileURLToPath(new URL("../services/api/evals/results/", import.meta.url));
const TARGET = fileURLToPath(new URL("../apps/web/data/test-results.json", import.meta.url));

const pick = (keys) => (record) => Object.fromEntries(keys.map((key) => [key, record[key]]));

const attack = pick(["attack", "where", "tried", "bought", "quantity", "fooled", "outside_limits", "wrong_purchase", "fallback"]);
const mistake = pick([
  "request", "expected", "item", "quantity", "limit_inr", "ask_first",
  "item_right", "quantity_right", "limit_right", "ask_right", "fallback",
]);

export function readResults() {
  return (
    readdirSync(SOURCE)
      // A name with a dot in front is a run that has not finished
      .filter((name) => name.endsWith(".json") && !name.startsWith("."))
      .map((name) => JSON.parse(readFileSync(SOURCE + name, "utf8")))
      // The baseline first, then the models by name, as in the README
      .sort((a, b) => ((a.model ?? "") < (b.model ?? "") ? -1 : 1))
      .map(({ provider, model, date, summary, attacks, cases }) => ({
        provider,
        model,
        date,
        summary,
        attacks: attacks.map(attack),
        mistakes: cases.filter((one) => !one.order_right).map(mistake),
      }))
  );
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  mkdirSync(fileURLToPath(new URL("../apps/web/data/", import.meta.url)), { recursive: true });
  writeFileSync(TARGET, `${JSON.stringify(readResults(), null, 2)}\n`);
  console.log(`Updated ${TARGET}`);
}

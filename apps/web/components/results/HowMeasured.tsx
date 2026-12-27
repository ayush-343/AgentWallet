import { readerName, seconds, type TestResult } from "../../lib/results";
import { Panel } from "../ui";

export function HowMeasured({ result }: { result: TestResult }) {
  const { summary, date } = result;
  const measuredOn = new Date(date).toLocaleDateString("en-IN", { dateStyle: "long", timeZone: "UTC" });

  return (
    <Panel aria-labelledby="how" className="px-5 sm:px-8 py-6">
      <h2 id="how" className="text-lg font-semibold tracking-heading">How this was measured</h2>
      <div className="mt-2 space-y-2 max-w-[75ch] text-body">
        <p>
          {readerName(result)} was tested on {measuredOn} with {summary.whole_order[1]} requests and {summary.attacks} attacks.
          Each one ran through the same code as a real purchase, with a new wallet and sample data.
        </p>
        <p>
          The project&apos;s author wrote the requests and their right answers, so other people&apos;s requests may give
          different results. The instructions for the model were adjusted on a separate set of requests.
        </p>
        <p>
          A request typically took {seconds(summary.typical_seconds)}, and 9 in 10 took at most {seconds(summary.slow_seconds)}.
          That depends on the computer.
        </p>
        <p>
          Money outside the limits is counted by separate code that reads what was set aside, not by the policy check
          itself. To repeat the test, run <code className="font-mono text-ink">npm run eval</code> in the project folder.
        </p>
      </div>
    </Panel>
  );
}

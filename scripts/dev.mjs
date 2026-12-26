// Starts the API and the web app together: `npm run dev`. Ctrl-C stops both.
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const api = `${root}services/api`;
const web = `${root}apps/web`;
const isWindows = process.platform === "win32";

function run(command, args, cwd) {
  const { status, error } = spawnSync(command, args, { cwd, stdio: "inherit", shell: isWindows });
  if (error?.code === "ENOENT") {
    console.error(`"${command}" is not installed. uv: https://docs.astral.sh/uv/`);
  }
  if (error || status !== 0) process.exit(status || 1);
}

run("uv", ["sync", "--locked", "--all-extras", "--quiet"], api);
if (!existsSync(`${web}/node_modules`)) run("npm", ["ci"], web);

const start = (command, args, cwd) =>
  spawn(command, args, { cwd, stdio: "inherit", shell: isWindows });

const processes = [
  start("uv", ["run", "uvicorn", "app.main:app", "--port", "8000", "--reload"], api),
  start("npm", ["run", "dev"], web),
];

console.log("\nDashboard: http://localhost:3000   API docs: http://localhost:8000/docs\n");

let stopping = false;
function stop(exitCode) {
  if (stopping) return;
  stopping = true;
  process.exitCode = exitCode;
  for (const child of processes) child.kill("SIGTERM");
}

process.on("SIGINT", () => stop(0));
process.on("SIGTERM", () => stop(0));
// One without the other is a half-working app, so either one ending stops both.
for (const child of processes) child.on("exit", (code) => stop(code ?? 1));

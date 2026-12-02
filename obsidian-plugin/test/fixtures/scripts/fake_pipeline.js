// A stand-in for scripts/pipeline.py in the runner tests. Modes (first argument):
//   lines   two log lines on stderr, the last without a newline, then the JSON answer on stdout
//   tree    starts a grandchild that runs until killed (like an AI agent), prints its pid, then waits
const { spawn } = require("child_process");
const mode = process.argv[2];
if (mode === "lines") {
  process.stderr.write("== grade_recall\n  ok ABCD1003_recall_L1.md");
  process.stdout.write(JSON.stringify({ command: "mark", ok: true, outcome: "done", message: [] }) + "\n");
} else if (mode === "tree") {
  const g = spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"], { stdio: "ignore" });
  process.stderr.write(`grandchild ${g.pid}\n`);
  setInterval(() => {}, 1000);
}

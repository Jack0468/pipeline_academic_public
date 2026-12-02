// Tests of the plugin's runner (no Obsidian needed): `npm test`.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const runner = require("./out/runner.cjs");
const here = path.dirname(fileURLToPath(import.meta.url));
const fake = path.join(here, "fixtures", "scripts", "fake_pipeline.js");

test("Python is looked for in the project's own environments before the launchers", () => {
  const win = runner.pythonCandidates("", "C:\\code\\pipeline", "win32", "C:\\Users\\me", { ProgramData: "C:\\ProgramData" });
  assert.deepEqual(win[0], ["C:\\code\\pipeline\\.venv\\Scripts\\python.exe"]);
  assert.ok(win.some((c) => c[0] === "C:\\Users\\me\\.conda\\envs\\pipeline_academic\\python.exe"));
  assert.deepEqual(win.slice(-2), [["py", "-3"], ["python"]]);
  const nix = runner.pythonCandidates("/usr/bin/python3.12", "/home/me/pa", "linux", "/home/me", {});
  assert.deepEqual(nix[0], ["/usr/bin/python3.12"]);                      // what you set comes first
  assert.deepEqual(nix[1], ["/home/me/pa/.venv/bin/python"]);
  assert.ok(nix.some((c) => c[0] === "/home/me/miniconda3/envs/pipeline_academic/bin/python"));
  assert.deepEqual(nix.slice(-2), [["python3"], ["python"]]);
});

test("every log line reaches the panel, the last one too, and the answer is read", async () => {
  const lines = [];
  const r = runner.run([process.execPath], fake, ["lines"], (l) => lines.push(l));
  const { answer, code } = await r.done;
  assert.equal(code, 0);
  assert.deepEqual(lines, ["== grade_recall", "  ok ABCD1003_recall_L1.md"]);
  assert.equal(answer.outcome, "done");
});

function alive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

test("Stop ends the whole run, including what it started (an AI agent)", async () => {
  let grandchild = null;
  const got = new Promise((resolve) => {
    const r = runner.run([process.execPath], fake, ["tree"], (l) => {
      const m = /grandchild (\d+)/.exec(l);
      if (m) {
        grandchild = Number(m[1]);
        resolve(r);
      }
    });
  });
  const r = await got;
  assert.ok(alive(grandchild), "the grandchild should be running before Stop");
  r.stop();
  await r.done;
  for (let i = 0; i < 50 && alive(grandchild); i++) await new Promise((ok) => setTimeout(ok, 100));
  assert.ok(!alive(grandchild), "Stop left the grandchild running");
});

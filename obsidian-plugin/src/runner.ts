// Runs `python scripts/pipeline.py <command> --json` and returns its JSON answer. The plugin's only link to the
// pipeline: no network, no secrets, arguments passed as a list (never through a shell).
import { ChildProcess, spawn, spawnSync } from "child_process";
import * as fs from "fs";
import * as path from "path";

export interface Answer {
  command: string;
  ok: boolean;
  [key: string]: unknown;
}

export interface Run {
  done: Promise<{ answer: Answer | null; code: number | null; log: string[] }>;
  stop: () => void;
}

/** Python 3.10+ found on this machine: the configured path first, then the usual launchers. */
export function findPython(configured: string): string[] | null {
  const tries: string[][] = [];
  if (configured.trim()) tries.push([configured.trim()]);
  if (process.platform === "win32") tries.push(["py", "-3"], ["python"]);
  else tries.push(["python3"], ["python"]);
  for (const cmd of tries) {
    const r = spawnSync(cmd[0], [...cmd.slice(1), "--version"], { encoding: "utf-8", windowsHide: true });
    const m = /Python (\d+)\.(\d+)/.exec(`${r.stdout ?? ""}${r.stderr ?? ""}`);
    if (r.status === 0 && m && (Number(m[1]) > 3 || (Number(m[1]) === 3 && Number(m[2]) >= 10))) return cmd;
  }
  return null;
}

/** The pipeline script inside the configured folder, or null if it isn't there. */
export function pipelineScript(folder: string): string | null {
  const p = path.join(folder.trim(), "scripts", "pipeline.py");
  return folder.trim() && fs.existsSync(p) ? p : null;
}

export function run(python: string[], script: string, args: string[], onLine: (line: string) => void): Run {
  const child: ChildProcess = spawn(python[0], [...python.slice(1), script, ...args, "--json"], {
    cwd: path.dirname(path.dirname(script)),
    env: { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUNBUFFERED: "1" },
    windowsHide: true,
  });
  const log: string[] = [];
  let out = "";
  let partial = "";
  child.stdout?.on("data", (b: Buffer) => (out += b.toString("utf-8")));
  child.stderr?.on("data", (b: Buffer) => {
    const lines = (partial + b.toString("utf-8")).split(/\r?\n/);
    partial = lines.pop() ?? "";
    for (const ln of lines) {
      log.push(ln);
      onLine(ln);
    }
  });
  const done = new Promise<{ answer: Answer | null; code: number | null; log: string[] }>((resolve) => {
    child.on("error", (e) => resolve({ answer: null, code: null, log: [...log, String(e)] }));
    child.on("close", (code) => {
      if (partial) log.push(partial);
      const last = out.trim().split(/\r?\n/).pop() ?? "";
      let answer: Answer | null = null;
      try {
        answer = JSON.parse(last) as Answer;
      } catch {
        answer = null;
      }
      resolve({ answer, code, log });
    });
  });
  return { done, stop: () => child.kill() };
}

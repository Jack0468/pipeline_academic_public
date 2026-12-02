// Runs `python scripts/pipeline.py <command> --json` and returns its JSON answer. The plugin's only link to the
// pipeline: no network, no secrets, arguments passed as a list (never through a shell).
import { ChildProcess, spawn, spawnSync } from "child_process";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";

/** The last line pipeline.py prints with --json. `outcome` says how a step command ended (docs: outcome.py). */
export interface Answer {
  command: string;
  ok: boolean;
  outcome?: "done" | "stopped" | "failed";
  message?: string[];
  handoff?: string | null;
  [key: string]: unknown;
}

export interface Run {
  done: Promise<{ answer: Answer | null; code: number | null; log: string[] }>;
  stop: () => void;
}

export interface Found {
  cmd: string[];
  hasPackages: boolean;     // false: the right Python, but pyyaml and the rest aren't installed in it yet
}

/** The Pythons to try, most specific first: the configured path, then the project's own environments (a .venv in
 * the pipeline folder, a conda environment called pipeline_academic), then the usual launchers. */
export function pythonCandidates(configured: string, folder: string, platform: string = process.platform,
                                 home: string = os.homedir(), env: NodeJS.ProcessEnv = process.env): string[][] {
  const win = platform === "win32";
  const p = win ? path.win32 : path.posix;
  const bin = win ? ["python.exe"] : ["bin", "python"];
  const out: string[][] = [];
  if (configured.trim()) out.push([configured.trim()]);
  if (folder.trim()) out.push([p.join(folder.trim(), ".venv", ...(win ? ["Scripts", "python.exe"] : ["bin", "python"]))]);
  const programData = env.ProgramData ?? "C:\\ProgramData";
  const roots = win
    ? [p.join(home, ".conda"), p.join(home, "miniconda3"), p.join(home, "anaconda3"), p.join(home, "miniforge3"),
       p.join(programData, "miniconda3"), p.join(programData, "anaconda3")]
    : [p.join(home, ".conda"), p.join(home, "miniconda3"), p.join(home, "anaconda3"), p.join(home, "miniforge3"),
       "/opt/conda"];
  for (const r of roots) out.push([p.join(r, "envs", "pipeline_academic", ...bin)]);
  out.push(...(win ? [["py", "-3"], ["python"]] : [["python3"], ["python"]]));
  return out;
}

const PROBE = "import sys; v = sys.version_info; print('PY', v[0], v[1]); import yaml, pymupdf, dotenv; print('PACKAGES')";

/** Python 3.10+ on this machine, preferring one that already has the pipeline's packages. */
export function findPython(configured: string, folder = ""): Found | null {
  let fallback: Found | null = null;
  for (const cmd of pythonCandidates(configured, folder)) {
    if (path.isAbsolute(cmd[0]) && !fs.existsSync(cmd[0])) continue;       // cheap: no process for a missing file
    const r = spawnSync(cmd[0], [...cmd.slice(1), "-c", PROBE], { encoding: "utf-8", windowsHide: true, timeout: 20000 });
    const m = /PY (\d+) (\d+)/.exec(r.stdout ?? "");
    if (!m || Number(m[1]) < 3 || (Number(m[1]) === 3 && Number(m[2]) < 10)) continue;
    if ((r.stdout ?? "").includes("PACKAGES")) return { cmd, hasPackages: true };
    fallback = fallback ?? { cmd, hasPackages: false };
  }
  return fallback;
}

/** The pipeline script inside the configured folder, or null if it isn't there. */
export function pipelineScript(folder: string): string | null {
  const p = path.join(folder.trim(), "scripts", "pipeline.py");
  return folder.trim() && fs.existsSync(p) ? p : null;
}

/** Stops a run and everything it started: the step scripts and any AI agent below them, not just pipeline.py. */
export function stopTree(child: ChildProcess, platform: string = process.platform): void {
  if (child.pid === undefined || child.exitCode !== null) return;
  if (platform === "win32") {
    spawn("taskkill", ["/PID", String(child.pid), "/T", "/F"], { windowsHide: true }).on("error", () => child.kill());
    return;
  }
  try {
    process.kill(-child.pid, "SIGTERM");              // the whole process group (spawned detached)
  } catch {
    child.kill("SIGTERM");
  }
}

export function run(python: string[], script: string, args: string[], onLine: (line: string) => void): Run {
  const child: ChildProcess = spawn(python[0], [...python.slice(1), script, ...args, "--json"], {
    cwd: path.dirname(path.dirname(script)),
    env: { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUNBUFFERED: "1" },
    windowsHide: true,
    detached: process.platform !== "win32",           // its own process group, so Stop can end all of it
  });
  const log: string[] = [];
  let out = "";
  let partial = "";
  const emit = (ln: string) => {
    log.push(ln);
    onLine(ln);
  };
  child.stdout?.on("data", (b: Buffer) => (out += b.toString("utf-8")));
  child.stderr?.on("data", (b: Buffer) => {
    const lines = (partial + b.toString("utf-8")).split(/\r?\n/);
    partial = lines.pop() ?? "";
    lines.forEach(emit);
  });
  const done = new Promise<{ answer: Answer | null; code: number | null; log: string[] }>((resolve) => {
    child.on("error", (e) => resolve({ answer: null, code: null, log: [...log, String(e)] }));
    child.on("close", (code) => {
      if (partial) emit(partial);                       // a last line without a newline still reaches the panel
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
  return { done, stop: () => stopTree(child) };
}

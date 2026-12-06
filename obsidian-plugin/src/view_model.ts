// What the panel says, kept apart from Obsidian so it can be tested (test/view_model.test.mjs). main.ts draws it.
import type { Answer } from "./runner";

export const ACTIONS = {
  refresh: { label: "Update my plan", busy: "Updating your plan", ai: false },
  mark: { label: "Check my attempts", busy: "Checking your attempts", ai: true },
  practice: { label: "Practise my gaps", busy: "Writing a practice paper on your gaps", ai: true },
} as const;
export type Action = keyof typeof ACTIONS;

export type Status = "gap" | "shaky" | "untested" | "solid";
export interface Unit {
  code: string;
  name: string;
  days_to_exam: number;
  sat: boolean;
  gaps?: Record<Status, string[]>;
  gaps_note?: string;
  recall_notes?: Record<string, string>;     // lecture label -> its recall note
  assignments?: Assignment[];
  quizzes?: Quiz[];
  retests?: Retest[];
}

export interface Result {
  kind: "done" | "stopped" | "failed";
  text: string;
  handoff?: string | null;
}

/** "1 day", "3 days". */
export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** The result of an action in one sentence: what happened and what to do next. */
export function summary(action: Action, answer: Answer | null, log: string[] = []): Result {
  return summaryFor(ACTIONS[action].label, answer, log);
}

/** The same, for any labelled run (a toolbox tool). */
export function summaryFor(label: string, answer: Answer | null, log: string[] = []): Result {
  if (!answer) return { kind: "failed", text: `${label}: it stopped before it finished. The log says why.` };
  const outcome = answer.outcome ?? (answer.ok ? "done" : "failed");      // (an older pipeline has no outcome)
  const why = (answer.message ?? []).find((m) => m.trim()) ?? "";
  const warning = ((answer.warnings as string[] | undefined) ?? []).find((w) => w.trim());
  if (outcome === "done") return { kind: "done", text: `${label}: done.` + (warning ? ` Note: ${warning}` : "") };
  if (outcome === "stopped") {
    if (answer.handoff) {
      return { kind: "stopped", handoff: answer.handoff, text: `${label}: waiting for your chat AI. Open the hand-off ` +
        `folder, paste the task into the chat, save the answer as reply.md there, then press ${label} again.` };
    }
    return { kind: "stopped", text: "AI quota used up for now: everything finished is kept. Press " +
      `${label} again after it resets.` };
  }
  const steps = ((answer.steps as { step: string; ok: boolean }[] | undefined) ?? []).filter((s) => !s.ok);
  const where = why || (steps.length ? `a problem in ${steps.map((s) => s.step).join(", ")}` : log.slice(-1)[0] ?? "");
  return { kind: "failed", text: `${label}: ${where.replace(/^\s*(FAIL|STOPPED)\s*:?\s*/, "") || "a step failed"}. ` +
    "The log has the details." };
}

/** The line under a unit's name: progress first, then what is left, never a wall of deficits. */
export function progressLine(gaps: Record<Status, string[]> | undefined): string {
  if (!gaps) return "No lecture check yet: press Update my plan.";
  const n = (s: Status) => gaps[s]?.length ?? 0;
  const total = n("gap") + n("shaky") + n("untested") + n("solid");
  const checked = total - n("untested");
  if (!total) return "No lectures found yet: Check setup shows where the slides are looked for.";
  if (!checked) return `${plural(total, "lecture")}, none checked yet: answer one lecture's recall prompts on ` +
    "paper and scan it to start.";
  return `${checked} of ${plural(total, "lecture")} checked · ${n("solid")} solid` +
    (n("gap") ? ` · ${plural(n("gap"), "gap")} to fix` : "") + (n("shaky") ? ` · ${n("shaky")} shaky` : "");
}

/** "Exam today", "Exam tomorrow", "Exam in 12 days". */
export function examLine(days: number): string {
  return days <= 0 ? "Exam today" : days === 1 ? "Exam tomorrow" : `Exam in ${days} days`;
}

export interface Block { title: string; start: string; end: string; steps?: string[] }

export interface Today {
  heading: string;          // "Now" during a block, otherwise "Next"
  title: string;
  steps: string[];
  start: string;
  end: string;
}

/** The first card: the block under way or the next one, with what to do in it. Null when there is no plan. */
export function today(blocks: Block[], now: Date): Today | null {
  const b = blocks[0];
  if (!b) return null;
  const on = new Date(b.start) <= now && now < new Date(b.end);
  return { heading: on ? "Now" : "Next", title: b.title, steps: b.steps ?? [], start: b.start, end: b.end };
}

export interface Retest { lecture: string; items: string[]; note: string }

/** "L3: prompts 2, 4 and 7" for tonight's evening review. */
export function retestLine(r: Retest): string {
  const items = r.items.map((x) => x.replace(/^(?:prompt|q)\s*/i, ""));
  const list = items.length > 1 ? `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}` : items[0] ?? "";
  return `${r.lecture}: ${items.length === 1 ? "prompt" : "prompts"} ${list}`;
}

export interface Tool {
  id: string; label: string; when: string; ai: boolean; confirm: boolean; modes?: string[];
  unit?: boolean;           // false: not for one unit (the subject planner)
}

/** Buttons a note can carry in a ```study-loop block (the marks page has `buttons: refresh-marks, refresh`). */
export const BLOCK_BUTTONS: Record<string, { label: string; title: string }> = {
  "refresh-marks": { label: "Refresh marks",
    title: "Re-reads your results workbook and rewrites this page (a few seconds, no AI)" },
  refresh: { label: "Refresh marks and re-plan",
    title: "Also re-plans your study blocks with the new weights and updates your vault pages, Canvas and calendar " +
      "(about a minute, no AI)" },
};

/** The known buttons a ```study-loop block asks for, in its order. */
export function blockButtons(source: string): string[] {
  const m = /^\s*buttons\s*:\s*(.+)$/im.exec(source);
  return (m ? m[1].split(",") : []).map((s) => s.trim()).filter((id) => id in BLOCK_BUTTONS);
}

// --- Modes (docs/PLAN_MODES.md): the panel shows what fits the part of the year; search reaches everything ---

export type Mode = "planning" | "study" | "assignment" | "exam";
export const MODES: { id: Mode; label: string }[] = [
  { id: "planning", label: "Semester planning" },
  { id: "study", label: "Regular study" },
  { id: "assignment", label: "Assignment help" },
  { id: "exam", label: "Exam season" },
];

export interface PanelAction {
  id: string;
  label: string;
  when: string;
  ai: boolean;
  modes: Mode[];
  kind: "action" | "tool" | "add-unit";
  confirm?: boolean;
}

const ALL: Mode[] = ["planning", "study", "assignment", "exam"];
export const CORE: PanelAction[] = [
  { id: "add-unit", label: "Add a unit", ai: false, modes: ["planning"], kind: "add-unit",
    when: "A unit from its code, exam date and slides folder." },
  { id: "refresh", label: ACTIONS.refresh.label, ai: false, modes: ALL, kind: "action",
    when: "Your plan, calendar, vault pages and knowledge gaps, about a minute." },
  { id: "mark", label: ACTIONS.mark.label, ai: true, modes: ["study", "exam"], kind: "action",
    when: "Checks the scans you added against the slides." },
  { id: "practice", label: ACTIONS.practice.label, ai: true, modes: ["exam", "study"], kind: "action",
    when: "A practice paper on a unit's gap, shaky and untested lectures, in the exam's format." },
];
/** The one obvious next step in each mode. */
export const PRIMARY: Record<Mode, string> = { planning: "add-unit", study: "mark", assignment: "refresh", exam: "practice" };

/** Every action the panel can run: the core ones and the toolbox from status. */
export function allActions(tools: Tool[]): PanelAction[] {
  return [...CORE, ...tools.map((t) => ({ id: t.id, label: t.label, when: t.when, ai: t.ai, confirm: t.confirm,
    modes: (t.modes ?? ["study"]) as Mode[], kind: "tool" as const }))];
}

/** A mode's actions: its primary one, then the rest split into No AI and Uses AI. */
export function actionsFor(mode: Mode, tools: Tool[]): { primary: PanelAction | null; noAi: PanelAction[]; ai: PanelAction[] } {
  const here = allActions(tools).filter((a) => a.modes.includes(mode));
  const primary = here.find((a) => a.id === PRIMARY[mode]) ?? null;
  const rest = here.filter((a) => a !== primary);
  return { primary, noAi: rest.filter((a) => !a.ai), ai: rest.filter((a) => a.ai) };
}

/** Actions whose name or purpose matches a search, from every mode. */
export function findActions(query: string, tools: Tool[]): PanelAction[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return allActions(tools).filter((a) => words.every((w) => `${a.label} ${a.when}`.toLowerCase().includes(w)));
}

// --- Assignment help (docs/PLAN_MODES.md, sections 3 and 4) ---

export interface Assignment { name: string; slug: string; due: string; days_left: number; ai: string; gear: number }
export interface Quiz { name: string; slug: string; closes: string; open: boolean; ai: string; check_now: boolean }

/** "Lab report 2: due in 9 days · AI allowed · gear 1, hints". */
export function assignmentLine(a: Assignment): string {
  const due = a.days_left <= 0 ? "due today" : a.days_left === 1 ? "due tomorrow" : `due in ${a.days_left} days`;
  const rule = a.ai === "allowed" ? "AI allowed" : a.ai === "not allowed" ? "AI not allowed" : "AI rules not checked yet";
  return `${a.name}: ${due} · ${rule} · ${a.gear === 2 ? "gear 2, full help" : "gear 1, hints"}`;
}

/** Why gear 2 can't be switched on, or "" when it can. */
export function gear2Blocked(a: Assignment): string {
  if (a.ai === "not allowed") return "Its rules don't allow AI, so assignment help is off: study the course content instead.";
  if (a.ai !== "allowed") return "Check the assignment's AI rules first; if they allow AI, set `ai: allowed` for it in the unit config.";
  return "";
}

/** "Quiz 3: closes in 2 days · the checker runs after it closes" (the integrity gate, in words). */
export function quizLine(q: Quiz, now: Date): string {
  if (!q.open) return `${q.name}: closed · check your answers against the slides`;
  const days = Math.max(0, Math.ceil((new Date(q.closes).getTime() - now.getTime()) / 86400000));
  const when = days === 0 ? "closes today" : days === 1 ? "closes tomorrow" : `closes in ${days} days`;
  return q.check_now ? `${q.name}: ${when} · AI allowed by its rules, so the checker can run now`
    : `${q.name}: ${when} · the checker runs after it closes (its rules don't allow AI, or haven't been checked)`;
}

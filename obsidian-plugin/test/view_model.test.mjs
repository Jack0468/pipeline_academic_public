// Tests of what the panel says (no Obsidian needed): `npm test`.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const vm = require("./out/view_model.cjs");

test("a finished action says done", () => {
  assert.deepEqual(vm.summary("refresh", { command: "refresh", ok: true, outcome: "done" }),
    { kind: "done", text: "Update my plan: done." });
});

test("a waiting hand-off says what to do and where, not 'failed'", () => {
  const r = vm.summary("mark", { command: "mark", ok: false, outcome: "stopped", handoff: "C:/h/abc",
    message: ["STOPPED: hand-off written to C:/h/abc: paste the prompt"] });
  assert.equal(r.kind, "stopped");
  assert.equal(r.handoff, "C:/h/abc");
  assert.match(r.text, /waiting for your chat AI.*reply\.md.*Check my attempts again/);
});

test("a quota stop is a stop, read from the outcome, not from the word quota in the log", () => {
  const r = vm.summary("practice", { command: "practice", ok: false, outcome: "stopped", message: ["STOPPED: daily AI quota"] });
  assert.equal(r.kind, "stopped");
  assert.match(r.text, /quota used up/);
  const ok = vm.summary("mark", { command: "mark", ok: true, outcome: "done" }, ["a note about quota"]);
  assert.equal(ok.kind, "done");                                   // the old regex called this a quota stop
});

test("a failure says why, from the engine's own line", () => {
  const r = vm.summary("mark", { command: "mark", ok: false, outcome: "failed",
    message: ["FAIL ABCD1003 recall_L1.pdf: agent crashed"] });
  assert.equal(r.kind, "failed");
  assert.equal(r.text, "Check my attempts: ABCD1003 recall_L1.pdf: agent crashed. The log has the details.");
  assert.equal(vm.summary("mark", null).kind, "failed");
});

test("an older pipeline without an outcome still works", () => {
  assert.equal(vm.summary("refresh", { command: "refresh", ok: true }).kind, "done");
  const r = vm.summary("refresh", { command: "refresh", ok: false, steps: [{ step: "marks", ok: false }] });
  assert.match(r.text, /a problem in marks/);
});

test("the unit line shows progress first and never says 'nothing tested' when lectures are solid", () => {
  const g = (gap, shaky, untested, solid) => ({ gap, shaky, untested, solid });
  assert.equal(vm.progressLine(g([], [], [], ["L1", "L2"])), "2 of 2 lectures checked · 2 solid");
  assert.equal(vm.progressLine(g(["L3"], ["L4"], ["L5"], ["L1", "L2"])),
    "4 of 5 lectures checked · 2 solid · 1 gap to fix · 1 shaky");
  assert.match(vm.progressLine(g([], [], ["L1", "L2", "L3"], [])), /^3 lectures, none checked yet/);
  assert.match(vm.progressLine(g([], [], [], [])), /No lectures found yet/);
  assert.match(vm.progressLine(undefined), /press Update my plan/);
});

test("plurals and exam days are words a person would write", () => {
  assert.equal(vm.plural(1, "day"), "1 day");
  assert.equal(vm.plural(3, "day"), "3 days");
  assert.equal(vm.examLine(0), "Exam today");
  assert.equal(vm.examLine(1), "Exam tomorrow");
  assert.equal(vm.examLine(12), "Exam in 12 days");
});

test("a refresh that finished with a warning says so (an expired Google login), still as done", () => {
  const r = vm.summary("refresh", { command: "refresh", ok: true, outcome: "done",
    warnings: ["Google Calendar busy times weren't refreshed (usually the login expired)"] });
  assert.equal(r.kind, "done");
  assert.match(r.text, /^Update my plan: done\. Note: Google Calendar busy times weren't refreshed/);
});

test("the Today card shows the block under way, else the next one, with its steps", () => {
  const blocks = [{ title: "ABCD1003 cover: L1, L2", start: "2099-11-16T09:00+11:00", end: "2099-11-16T10:30+11:00",
    steps: ["Blurt", "Check against the slides"] }];
  const during = vm.today(blocks, new Date("2099-11-16T09:30+11:00"));
  assert.equal(during.heading, "Now");
  assert.deepEqual(during.steps, ["Blurt", "Check against the slides"]);
  assert.equal(vm.today(blocks, new Date("2099-11-16T08:00+11:00")).heading, "Next");
  assert.equal(vm.today([], new Date()), null);
});

test("tonight's re-tests read like a list a person would write", () => {
  assert.equal(vm.retestLine({ lecture: "L3", items: ["2", "4", "7"], note: "x" }), "L3: prompts 2, 4 and 7");
  assert.equal(vm.retestLine({ lecture: "L1", items: ["Prompt 5"], note: "x" }), "L1: prompt 5");
});

test("a note's study-loop block becomes its buttons, unknown ones ignored", () => {
  assert.deepEqual(vm.blockButtons("buttons: refresh-marks, refresh\n"), ["refresh-marks", "refresh"]);
  assert.deepEqual(vm.blockButtons("buttons: refresh, rm-rf"), ["refresh"]);
  assert.deepEqual(vm.blockButtons("nothing here"), []);
  assert.match(vm.BLOCK_BUTTONS["refresh-marks"].title, /no AI/);
});

const TOOLS = [
  { id: "recall", label: "Prepare new lectures", when: "recall prompts per lecture", ai: true, confirm: false, modes: ["study", "planning"] },
  { id: "handbook", label: "Draft the exam handbook", when: "open-book exams", ai: true, confirm: false, modes: ["exam"] },
  { id: "inputs", label: "Check what the pipeline reads", when: "slides found", ai: false, confirm: false, modes: ["planning", "study"] },
  { id: "share", label: "Share with classmates", when: "copy to the shared folder", ai: false, confirm: true, modes: ["study", "exam"] },
];

test("each mode shows its primary action, then No AI and Uses AI groups", () => {
  const study = vm.actionsFor("study", TOOLS);
  assert.equal(study.primary.id, "mark");
  assert.deepEqual(study.noAi.map((a) => a.id), ["refresh", "inputs", "share"]);
  assert.deepEqual(study.ai.map((a) => a.id), ["practice", "recall"]);
  assert.ok(study.ai.every((a) => a.ai) && study.noAi.every((a) => !a.ai));
  const exam = vm.actionsFor("exam", TOOLS);
  assert.equal(exam.primary.id, "practice");
  assert.ok(!exam.noAi.concat(exam.ai).some((a) => a.id === "recall"));     // not exam-season work
  assert.equal(vm.actionsFor("planning", TOOLS).primary.id, "add-unit");
});

test("search finds any action from any mode, by name or purpose", () => {
  assert.deepEqual(vm.findActions("handbook", TOOLS).map((a) => a.id), ["handbook"]);
  assert.deepEqual(vm.findActions("open-book", TOOLS).map((a) => a.id), ["handbook"]);
  assert.deepEqual(vm.findActions("", TOOLS), []);
  assert.ok(vm.findActions("unit", TOOLS).some((a) => a.id === "add-unit"));
});

test("assignments and quizzes are described plainly, with the integrity gate in words", () => {
  const a = { name: "Lab report 2", slug: "lab_report_2", due: "", days_left: 9, ai: "allowed", gear: 1 };
  assert.equal(vm.assignmentLine(a), "Lab report 2: due in 9 days · AI allowed · gear 1, hints");
  assert.equal(vm.gear2Blocked(a), "");
  assert.match(vm.gear2Blocked({ ...a, ai: "not allowed" }), /don't allow AI/);
  assert.match(vm.gear2Blocked({ ...a, ai: "unknown" }), /Check the assignment's AI rules/);
  const now = new Date("2099-03-26T12:00:00+11:00");
  const q = { name: "Quiz 3", slug: "quiz_3", closes: "2099-03-28T23:59+11:00", open: true, ai: "not allowed", check_now: false };
  assert.match(vm.quizLine(q, now), /closes in 3 days · the checker runs after it closes/);
  assert.match(vm.quizLine({ ...q, open: false, check_now: true }, now), /closed · check your answers/);
});

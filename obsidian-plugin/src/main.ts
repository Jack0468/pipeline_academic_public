// Study loop: one panel and three actions for pipeline_academic (docs/FRONTEND_OPTIONS.md, "Design of the plugin").
// All the work happens in the Python pipeline; this file only runs it and shows the result. The wording lives in
// view_model.ts (tested without Obsidian).
import {
  App, ItemView, Modal, Notice, Plugin, PluginSettingTab, Setting, SuggestModal, WorkspaceLeaf, setIcon,
} from "obsidian";
import { Answer, Found, Run, findPython, pipelineScript, run } from "./runner";
import {
  ACTIONS, Action, Assignment, BLOCK_BUTTONS, Block, MODES, Mode, PanelAction, Quiz, Result, Tool, Unit, actionsFor,
  assignmentLine, blockButtons, examLine, findActions, gear2Blocked, plural, progressLine, quizLine, retestLine, summary,
  summaryFor, today,
} from "./view_model";

const VIEW = "study-loop-panel";

interface Settings {
  pythonPath: string;        // empty: find Python automatically
  pipelineFolder: string;    // the folder that holds scripts/pipeline.py
}
const DEFAULTS: Settings = { pythonPath: "", pipelineFolder: "" };

interface Check { check: string; status: "ok" | "warn" | "fail"; fix: string }

export default class StudyLoop extends Plugin {
  settings: Settings = { ...DEFAULTS };
  current: Run | null = null;             // the running action (one at a time); status and doctor may run beside it
  private python: { key: string; found: Found | null } | null = null;

  async onload() {
    this.settings = { ...DEFAULTS, ...(await this.loadData()) };
    this.registerView(VIEW, (leaf) => new StudyPanel(leaf, this));
    this.addRibbonIcon("graduation-cap", "Open study panel", () => this.openPanel());
    this.addCommand({ id: "open-panel", name: "Open study panel", callback: () => this.openPanel() });
    this.addCommand({ id: "update-plan", name: ACTIONS.refresh.label, callback: () => this.act("refresh") });
    this.addCommand({ id: "check-attempts", name: ACTIONS.mark.label, callback: () => this.act("mark") });
    this.addCommand({ id: "practise-gaps", name: ACTIONS.practice.label, callback: () => this.act("practice") });
    this.addCommand({ id: "check-setup", name: "Check setup", callback: () => this.openPanel(true) });
    this.addSettingTab(new StudyLoopSettings(this.app, this));
    // A ```study-loop block in a note is drawn as buttons (the marks page: Refresh marks; Refresh marks and re-plan)
    this.registerMarkdownCodeBlockProcessor("study-loop", (source, el) => this.drawBlock(source, el));
  }

  drawBlock(source: string, el: HTMLElement) {
    const row = el.createDiv({ cls: "study-loop-actions study-loop-inline" });
    for (const id of blockButtons(source)) {
      const b = row.createEl("button", { text: BLOCK_BUTTONS[id].label, attr: { title: BLOCK_BUTTONS[id].title } });
      b.addEventListener("click", async () => {
        b.disabled = true;
        try {
          if (id === "refresh") await this.act("refresh");
          else await this.quick(["refresh-marks"], BLOCK_BUTTONS[id].label);
        } finally {
          b.disabled = false;
        }
      });
    }
  }

  /** A short command from a note's button: no panel log, one notice with the result. The note itself is rewritten,
   * and Obsidian shows the new version. */
  async quick(args: string[], label: string) {
    if (this.current) return new Notice("Something is already running: wait for it, or press Stop in the study panel.");
    const notice = new Notice(`${label}...`, 0);
    const { answer, log } = await this.call(args, () => {}, true);
    notice.hide();
    if (log[0] !== "busy") new Notice(summaryFor(label, answer, log).text, 8000);
  }

  async onunload() {
    this.current?.stop();
  }

  async saveSettings() {
    this.python = null;                   // a new folder or Python path: look again
    await this.saveData(this.settings);
  }

  async openPanel(setup = false) {
    let leaf = this.app.workspace.getLeavesOfType(VIEW)[0];
    if (!leaf) {
      leaf = this.app.workspace.getRightLeaf(false) ?? this.app.workspace.getLeaf(true);
      await leaf.setViewState({ type: VIEW, active: true });
    }
    this.app.workspace.revealLeaf(leaf);
    const view = leaf.view;
    if (view instanceof StudyPanel) await (setup ? view.showSetup() : view.refreshPanel());
  }

  panel(): StudyPanel | null {
    const v = this.app.workspace.getLeavesOfType(VIEW)[0]?.view;
    return v instanceof StudyPanel ? v : null;
  }

  openSettings() {
    const setting = (this.app as unknown as { setting?: { open(): void; openTabById(id: string): void } }).setting;
    if (!setting) return new Notice("Open Settings, then Study loop, to set it up.");
    setting.open();
    setting.openTabById(this.manifest.id);
  }

  /** Python (looked for once, then remembered) and the pipeline script, or a message that says what to set. */
  locate(): { python: string[]; script: string } | string {
    const script = pipelineScript(this.settings.pipelineFolder);
    if (!script) return "Set the pipeline folder in this plugin's settings: the folder with scripts/pipeline.py.";
    const key = `${this.settings.pythonPath}|${this.settings.pipelineFolder}`;
    if (this.python?.key !== key) this.python = { key, found: findPython(this.settings.pythonPath, this.settings.pipelineFolder) };
    const found = this.python.found;
    if (!found) return "Python 3.10 or newer wasn't found. Install it, or set its path in this plugin's settings.";
    return { python: found.cmd, script };
  }

  /** Runs a pipeline command; the log streams to `onLine`. An action runs alone (`exclusive`); a look at the status
   * or the setup never waits for it, so opening the panel during a run still shows your units. */
  async call(args: string[], onLine: (l: string) => void = () => {}, exclusive = false):
      Promise<{ answer: Answer | null; log: string[] }> {
    const where = this.locate();
    if (typeof where === "string") return { answer: null, log: [where] };
    if (exclusive && this.current) {
      new Notice("Something is already running: wait for it, or press Stop in the study panel.");
      return { answer: null, log: ["busy"] };
    }
    const r = run(where.python, where.script, args, onLine);
    if (!exclusive) return r.done;
    this.current = r;
    this.panel()?.setBusy(true);
    try {
      return await r.done;
    } finally {
      this.current = null;
      this.panel()?.setBusy(false);
    }
  }

  async act(action: Action) {
    if (this.current) return new Notice("Something is already running: wait for it, or press Stop in the study panel.");
    let args: string[] = [action];
    if (action === "practice") {
      const unit = await this.chooseUnit("Which unit? A new practice paper on its gaps");
      if (!unit) return;
      args = ["practice", "--unit", unit.code];
    }
    await this.runAndShow(ACTIONS[action].busy, args, (a, l) => summary(action, a, l), action === "practice");
  }

  /** A toolbox tool, for one unit; a tool that writes outside the vault (sharing) asks first. */
  async runTool(tool: Tool) {
    if (this.current) return new Notice("Something is already running: wait for it, or press Stop in the study panel.");
    if (tool.unit === false) {                         // not for one unit (the subject planner)
      if (tool.confirm && !(await confirmModal(this.app, `${tool.label}?`, tool.when))) return;
      return this.runAndShow(tool.label, ["tool", tool.id], (a, l) => summaryFor(tool.label, a, l), false);
    }
    const unit = await this.chooseUnit(`${tool.label}: for which unit?`);
    if (!unit) return;
    if (tool.confirm && !(await confirmModal(this.app, `${tool.label} for ${unit.code}?`, tool.when))) return;
    await this.runAndShow(`${tool.label} (${unit.code})`, ["tool", tool.id, "--unit", unit.code],
      (a, l) => summaryFor(tool.label, a, l), false);
  }

  async chooseUnit(prompt: string): Promise<Unit | null> {
    const units = ((await this.call(["status"])).answer?.units as Unit[] | undefined)?.filter((u) => !u.sat) ?? [];
    if (!units.length) {
      new Notice("No unit with an exam still to come.");
      return null;
    }
    return units.length === 1 ? units[0] : pickUnit(this.app, units, prompt);
  }

  /** Runs one command with its log in the panel, then says what happened and links what it wrote. */
  async runAndShow(busy: string, args: string[], describe: (a: Answer | null, log: string[]) => Result, openPaper: boolean) {
    await this.openPanel();
    const panel = this.panel();
    panel?.startLog(busy);
    const { answer, log } = await this.call(args, (l) => panel?.logLine(l), true);
    if (log[0] === "busy") return;
    const result = describe(answer, log);
    const changed = (answer?.changed as string[] | undefined) ?? [];
    panel?.endLog(result, changed);
    new Notice(result.text, 10000);
    // Attempt first: a new practice paper opens by itself; its solutions only open from inside it.
    const paper = changed.find((p) => /mock_exam_\d+\.md$/.test(p));
    if (openPaper && paper) await this.app.workspace.openLinkText(paper, "", false);
    await panel?.refreshPanel();
  }
}

function pickUnit(app: App, units: Unit[], prompt: string): Promise<Unit | null> {
  return new Promise((resolve) => {
    let chosen: Unit | null = null;
    const m = new (class extends SuggestModal<Unit> {
      getSuggestions(q: string) {
        return units.filter((u) => `${u.code} ${u.name}`.toLowerCase().includes(q.toLowerCase()));
      }
      renderSuggestion(u: Unit, el: HTMLElement) {
        el.createEl("div", { text: `${u.code} ${u.name}` });
        el.createEl("small", { text: `${examLine(u.days_to_exam)}; ${plural(u.gaps?.gap.length ?? 0, "gap")}` });
      }
      onChooseSuggestion(u: Unit) {
        chosen = u;
      }
      onClose() {
        setTimeout(() => resolve(chosen), 0);      // onChooseSuggestion runs before onClose
      }
    })(app);
    m.setPlaceholder(prompt);
    m.open();
  });
}

/** The Add a unit form: the questions a student can answer; pipeline.py add-unit writes the config. */
class AddUnitModal extends Modal {
  plugin: StudyLoop;
  constructor(app: App, plugin: StudyLoop) {
    super(app);
    this.plugin = plugin;
  }
  onOpen() {
    this.titleEl.setText("Add a unit");
    const v = { code: "", name: "", exam: "", writing: "120", reading: "10", notes: "closed", sheets: "1", slides: "",
      marks: "", student: "" };
    const el = this.contentEl;
    const text = (name: string, desc: string, key: keyof typeof v, placeholder = "", type = "text") =>
      new Setting(el).setName(name).setDesc(desc).addText((c) => {
        c.inputEl.type = type;
        c.setPlaceholder(placeholder).setValue(v[key]).onChange((x) => (v[key] = x.trim()));
      });
    text("Unit code", "As on your timetable, for example BIOL1007.", "code", "BIOL1007");
    text("Unit name", "", "name", "From Molecules to Ecosystems");
    text("Exam starts", "The date and time of the final exam (change it later if it moves).", "exam", "", "datetime-local");
    text("Writing time (minutes)", "", "writing", "120", "number");
    text("Reading time (minutes)", "", "reading", "10", "number");
    let sheets: Setting | null = null;
    new Setting(el).setName("What you may bring").addDropdown((d) => d
      .addOptions({ closed: "Nothing (closed book)", open: "Anything (open book)", sheet: "My own notes sheet(s)" })
      .setValue(v.notes).onChange((x) => {
        v.notes = x;
        sheets?.settingEl.toggle(x === "sheet");
      }));
    sheets = text("How many A4 sheets", "Double-sided.", "sheets", "1", "number");
    sheets.settingEl.toggle(false);
    text("Slides folder", "The folder with this unit's lecture slides (PDFs; subfolders count). Leave empty to get a " +
      "folder to put them in.", "slides", "C:\\Users\\you\\OneDrive\\uni\\BIOL1007\\Lectures");
    text("Total marks (optional)", "Sets the exam pace; leave empty if you don't know.", "marks", "100", "number");
    text("What you study (optional)", "So the questions are pitched at you, for example 'a second-year nursing " +
      "student'.", "student", "a first-year biology student");
    const row = el.createDiv({ cls: "study-loop-actions" });
    const go = row.createEl("button", { text: "Add the unit", cls: "mod-cta" });
    row.createEl("button", { text: "Cancel" }).addEventListener("click", () => this.close());
    go.addEventListener("click", async () => {
      if (!v.code || !v.name || !v.exam) return new Notice("The unit code, its name and the exam time are needed.");
      const args = ["add-unit", "--code", v.code, "--name", v.name, "--exam", v.exam.slice(0, 16),
        "--writing", v.writing || "120", "--reading", v.reading || "10", "--notes", v.notes];
      if (v.notes === "sheet") args.push("--sheets", v.sheets || "1");
      if (v.slides) args.push("--slides", v.slides);
      if (v.marks) args.push("--marks", v.marks);
      if (v.student) args.push("--student", v.student);
      go.disabled = true;
      const { answer, log } = await this.plugin.call(args, () => {}, true);
      go.disabled = false;
      if (!answer?.ok) {
        const why = ((answer?.message as string[] | undefined) ?? log).filter((x) => x.trim()).slice(-1)[0];
        return new Notice(`Not added: ${why ?? "see the log"}`, 10000);
      }
      this.close();
      const note = ((answer.message as string[] | undefined) ?? [])[0];
      new Notice(`Added ${v.code}${note ? ` (${note})` : ""}. Updating your plan...`, 8000);
      await this.plugin.act("refresh");
    });
  }
  onClose() {
    this.contentEl.empty();
  }
}

/** Yes or no, with the reason shown. */
function confirmModal(app: App, title: string, body: string): Promise<boolean> {
  return new Promise((resolve) => {
    let yes = false;
    const m = new (class extends Modal {
      onOpen() {
        this.titleEl.setText(title);
        this.contentEl.createEl("p", { text: body });
        const row = this.contentEl.createDiv({ cls: "study-loop-actions" });
        row.createEl("button", { text: "Go ahead", cls: "mod-cta" }).addEventListener("click", () => {
          yes = true;
          this.close();
        });
        row.createEl("button", { text: "Cancel" }).addEventListener("click", () => this.close());
      }
      onClose() {
        resolve(yes);
      }
    })(app);
    m.open();
  });
}

/** Opens a folder in the system's file manager (the hand-off folder). */
function openFolder(folder: string) {
  const electron = (window as unknown as { require?: (m: string) => { shell?: { openPath(p: string): Promise<string> } } })
    .require?.("electron");
  if (electron?.shell) void electron.shell.openPath(folder);
  else new Notice(`The hand-off folder: ${folder}`, 0);
}

class StudyPanel extends ItemView {
  plugin: StudyLoop;
  body!: HTMLElement;
  logBox: HTMLElement | null = null;
  logEl: HTMLElement | null = null;
  buttons: HTMLButtonElement[] = [];
  tools: Tool[] = [];
  head!: HTMLElement;
  status: Answer | null = null;
  mode: Mode | null = null;          // the tab you chose; null: the suggested one
  suggested: Mode = "study";
  reason = "";

  constructor(leaf: WorkspaceLeaf, plugin: StudyLoop) {
    super(leaf);
    this.plugin = plugin;
  }
  getViewType() { return VIEW; }
  getDisplayText() { return "Study"; }
  getIcon() { return "graduation-cap"; }

  async onOpen() {
    const root = this.contentEl;
    root.empty();
    root.addClass("study-loop");
    this.head = root.createDiv({ cls: "study-loop-head" });
    this.body = root.createDiv();
    await this.refreshPanel();
  }

  async onClose() {}

  /** While an action runs the action buttons are off, so a second press can't start a second run. */
  setBusy(busy: boolean) {
    for (const b of this.buttons) b.disabled = busy;
  }

  async refreshPanel() {
    if (!this.body) return;
    const { answer, log } = await this.plugin.call(["status"]);
    if (typeof this.plugin.locate() === "string") return this.showSetup();
    if (!answer || !answer.ok) return this.showError(log);
    const units = (answer.units as Unit[]) ?? [];
    if (!units.length) return this.showSetup();
    this.tools = (answer.tools as Tool[] | undefined) ?? [];
    this.status = answer;
    const suggested = answer.suggested_mode as { id: Mode; reason: string } | undefined;
    this.suggested = suggested?.id ?? "study";
    this.reason = suggested?.reason ?? "";
    this.drawHead();
    this.drawMode();
  }

  /** The mode tabs (the suggested one marked), the search box, and the mode's actions. */
  drawHead() {
    const mode = this.mode ?? this.suggested;
    this.head.empty();
    this.buttons = [];
    const tabs = this.head.createDiv({ cls: "study-loop-tabs", attr: { role: "tablist", "aria-label": "Modes" } });
    for (const m of MODES) {
      const tab = tabs.createEl("button", { text: m.label, cls: "study-loop-tab" + (m.id === mode ? " is-active" : ""),
        attr: { role: "tab", "aria-selected": String(m.id === mode) } });
      if (m.id === this.suggested) {
        tab.addClass("is-suggested");
        tab.setAttr("title", `Suggested: ${this.reason}`);
      }
      tab.addEventListener("click", () => {
        this.mode = m.id;
        this.drawHead();
        this.drawMode();
      });
    }
    if (this.suggested && mode === this.suggested && this.reason) {
      this.head.createEl("p", { text: `Suggested for now: ${this.reason}.`, cls: "study-loop-muted" });
    }
    const search = this.head.createEl("input", { type: "search", cls: "study-loop-search",
      attr: { placeholder: "Find an action", "aria-label": "Find an action in any mode" } });
    const results = this.head.createDiv();
    const groups = this.head.createDiv();
    search.addEventListener("input", () => {
      results.empty();
      const found = findActions(search.value, this.tools);
      groups.toggle(!search.value.trim());
      if (search.value.trim() && !found.length) results.createEl("p", { text: "No action matches.", cls: "study-loop-muted" });
      this.actionRow(results, found);
    });
    const { primary, noAi, ai } = actionsFor(mode, this.tools);
    if (primary) this.actionRow(groups, [primary], true);
    if (noAi.length) {
      groups.createEl("div", { text: "No AI", cls: "study-loop-group" });
      this.actionRow(groups, noAi);
    }
    if (ai.length) {
      groups.createEl("div", { text: "Uses AI", cls: "study-loop-group" });
      this.actionRow(groups, ai);
    }
    this.setBusy(!!this.plugin.current);
  }

  /** Buttons for actions; an action that uses AI carries the AI icon (with words for screen readers). */
  actionRow(parent: HTMLElement, actions: PanelAction[], primary = false) {
    const row = parent.createDiv({ cls: "study-loop-actions" });
    for (const a of actions) {
      const b = row.createEl("button", { cls: primary ? "mod-cta" : "", attr: { title: a.when } });
      if (a.ai) {
        const icon = b.createSpan({ cls: "study-loop-ai", attr: { "aria-label": "Uses your AI", title: "Uses your AI" } });
        setIcon(icon, "sparkles");
      }
      b.appendText(a.label);
      b.addEventListener("click", () => this.run(a));
      this.buttons.push(b);
    }
  }

  async run(a: PanelAction) {
    if (a.kind === "add-unit") return this.addUnit();
    if (a.kind === "action") return this.plugin.act(a.id as Action);
    const tool = this.tools.find((x) => x.id === a.id);
    if (tool) await this.plugin.runTool(tool);
  }

  /** The cards for the mode: study (today, re-tests, units, blocks), exam (units and their gaps, today, blocks),
   * planning (units, blocks), assignment (assignments, blocks). */
  drawMode() {
    const mode = this.mode ?? this.suggested;
    const answer = this.status;
    if (!answer) return;
    const units = (answer.units as Unit[]) ?? [];
    const open = units.filter((x) => !x.sat);
    const blocks = (answer.next_blocks as Block[]) ?? [];
    this.body.empty();
    if (mode === "study" || mode === "exam") this.todayCard(blocks);
    if (mode === "study") this.retestCard(open);
    if (mode === "assignment") this.assignmentCard(open);
    this.body.createEl("h3", { text: "Your units", cls: "study-loop-heading" });
    if (!open.length) this.body.createEl("p", { text: "No unit with an exam still to come: Add a unit for the next one.",
      cls: "study-loop-muted" });
    for (const u of open) this.unitCard(u);
    if (mode === "planning") this.body.createEl("button", { text: "Add a unit" }).addEventListener("click", () => this.addUnit());
    const hours = Number(answer.week_hours ?? 0);
    this.body.createEl("h3", { text: hours ? `Next study blocks · ${hours} h this week` : "Next study blocks",
      cls: "study-loop-heading" });
    const next = this.body.createDiv({ cls: "study-loop-card" });
    if (!blocks.length) next.createEl("p", { text: "No plan yet: press Update my plan.", cls: "study-loop-muted" });
    const list = next.createEl("ul");
    for (const b of blocks) list.createEl("li", { text: `${when(b.start)} to ${time(b.end)}: ${b.title}` });
    const sat = units.filter((x) => x.sat);
    if (sat.length) this.body.createEl("p", { text: `Exams sat: ${sat.map((x) => x.code).join(", ")}`, cls: "study-loop-muted" });
  }

  /** Assignment help (docs/PLAN_MODES.md, sections 3 and 4): each open assignment in its gear, and the quizzes. */
  assignmentCard(units: Unit[]) {
    this.body.createEl("h3", { text: "Assignments", cls: "study-loop-heading" });
    const items = units.flatMap((u) => (u.assignments ?? []).map((a) => ({ u, a })));
    const card = this.body.createDiv({ cls: "study-loop-card" });
    if (!items.length) card.createEl("p", { text: "No open assignments. List them under `assignments:` in the unit's " +
      "config (name, due date, and whether its rules allow AI), and they appear here.", cls: "study-loop-muted" });
    for (const { u, a } of items) this.assignmentRow(card, u, a);
    const quizzes = units.flatMap((u) => (u.quizzes ?? []).map((q) => ({ u, q })));
    if (!quizzes.length) return;
    this.body.createEl("h3", { text: "Quizzes", cls: "study-loop-heading" });
    const qc = this.body.createDiv({ cls: "study-loop-card" });
    for (const { u, q } of quizzes) {
      const row = qc.createDiv({ cls: "study-loop-task" });
      row.createEl("p", { text: `${u.code} ${quizLine(q, new Date())}` });
      if (!q.check_now) continue;
      this.taskButton(row, "Check my answers", true, () => this.plugin.runAndShow(`Checking ${q.name}`,
        ["quiz", "--unit", u.code, "--quiz", q.slug], (r, l) => summaryFor(`Check ${q.name}`, r, l), false));
    }
  }

  assignmentRow(card: HTMLElement, u: Unit, a: Assignment) {
    const row = card.createDiv({ cls: "study-loop-task" });
    row.createEl("p", { text: `${u.code} ${assignmentLine(a)}` });
    const run = (label: string, args: string[]) => this.plugin.runAndShow(label, args,
      (r, l) => summaryFor(label, r, l), false);
    const task = ["--unit", u.code, "--assignment", a.slug];
    if (a.gear === 2) {
      this.taskButton(row, "Help me finish (gear 2)", true, () => run(`Finishing ${a.name}`, ["assignment", ...task]));
      this.taskButton(row, "Back to hints (gear 1)", false, () => run(`Back to hints for ${a.name}`, ["gear", ...task, "--to", "1"]));
      return;
    }
    const blocked = gear2Blocked(a);     // both gears follow the assignment's AI rule (unknown counts as not allowed)
    if (blocked) {
      row.createEl("p", { text: blocked, cls: "study-loop-muted" });
      return;
    }
    this.taskButton(row, "Hints on my working (gear 1)", true, () => run(`Hints for ${a.name}`, ["assignment", ...task]));
    this.taskButton(row, "Switch to full help (gear 2)", false, async () => {
      const go = await confirmModal(this.app, `Full help for ${a.name}?`, "Gear 1 makes you work it out (hints only), which " +
        "is how the assignment teaches you the content. Gear 2 drafts from your working to get full marks, with an AI-use " +
        "declaration that records when you switched. Switch once you've worked through it yourself.");
      if (go) await run(`Gear 2 for ${a.name}`, ["gear", ...task, "--to", "2"]);
    });
  }

  taskButton(parent: HTMLElement, label: string, ai: boolean, onClick: () => unknown) {
    const b = parent.createEl("button", { attr: { title: ai ? "Uses your AI" : "No AI" } });
    if (ai) {
      const icon = b.createSpan({ cls: "study-loop-ai", attr: { "aria-label": "Uses your AI" } });
      setIcon(icon, "sparkles");
    }
    b.appendText(label);
    b.addEventListener("click", () => void onClick());
    this.buttons.push(b);
  }

  /** First: what to do now (or next), step by step. */
  todayCard(blocks: Block[]) {
    const t = today(blocks, new Date());
    this.body.createEl("h3", { text: "Today", cls: "study-loop-heading" });
    const card = this.body.createDiv({ cls: "study-loop-card study-loop-today" });
    if (!t) {
      card.createEl("p", { text: "No study block planned yet: press Update my plan.", cls: "study-loop-muted" });
      return;
    }
    card.createEl("strong", { text: `${t.heading}: ${t.title}` });
    card.createEl("p", { text: `${when(t.start)} to ${time(t.end)}`, cls: "study-loop-muted" });
    if (t.steps.length) {
      const ol = card.createEl("ol", { cls: "study-loop-steps" });
      for (const s of t.steps) ol.createEl("li", { text: s });
    }
    const plan = card.createEl("a", { text: "Open the study plan", href: "#" });
    plan.addEventListener("click", (e) => {
      e.preventDefault();
      this.app.workspace.openLinkText("00_dashboard/study_plan.md", "", false);
    });
  }

  /** Tonight's evening review: what to redo, from the recall checks of the last 3 days. */
  retestCard(units: Unit[]) {
    const rows = units.flatMap((u) => (u.retests ?? []).map((r) => ({ u, r })));
    this.body.createEl("h3", { text: "Tonight's re-tests", cls: "study-loop-heading" });
    const card = this.body.createDiv({ cls: "study-loop-card" });
    if (!rows.length) {
      card.createEl("p", { text: "Nothing to re-test tonight. Checked attempts add their misses here.",
        cls: "study-loop-muted" });
      return;
    }
    const list = card.createEl("ul");
    for (const { u, r } of rows) {
      const a = list.createEl("li").createEl("a", { text: `${u.code} ${retestLine(r)}`, href: "#" });
      a.addEventListener("click", (e) => {
        e.preventDefault();
        this.app.workspace.openLinkText(r.note, "", false);
      });
    }
  }

  unitCard(u: Unit) {
    const card = this.body.createDiv({ cls: "study-loop-card" });
    card.createEl("h4", { text: `${u.code} ${u.name}` });
    card.createEl("p", { text: examLine(u.days_to_exam) });
    card.createEl("p", { text: progressLine(u.gaps), cls: "study-loop-muted" });
    if (!u.gaps) return;
    const chips = card.createDiv({ cls: "study-loop-chips" });
    for (const status of ["gap", "shaky"] as const) {           // untested lectures are a count in the line above
      for (const label of u.gaps[status]) {
        const chip = chips.createEl("button", { text: `${label} · ${status}`, cls: `study-loop-chip is-${status}` });
        const note = u.recall_notes?.[label] ?? u.gaps_note;
        chip.setAttr("aria-label", `${label}: ${status}; open ${u.recall_notes?.[label] ? "its recall note" : "the gaps note"}`);
        chip.addEventListener("click", () => {
          if (note) this.app.workspace.openLinkText(note, "", false);
          else new Notice("No note for it yet: press Update my plan.");
        });
      }
    }
  }

  /** The status couldn't be read: say so, show the last lines, and offer a retry. Not the setup list. */
  showError(log: string[]) {
    this.body.empty();
    const card = this.body.createDiv({ cls: "study-loop-card", attr: { role: "alert" } });
    card.createEl("h4", { text: "Couldn't read your study status" });
    const tail = log.filter((l) => l.trim()).slice(-3);
    if (tail.length) card.createEl("pre", { text: tail.join("\n"), cls: "study-loop-log" });
    const row = card.createDiv({ cls: "study-loop-actions" });
    row.createEl("button", { text: "Try again", cls: "mod-cta" }).addEventListener("click", () => this.refreshPanel());
    row.createEl("button", { text: "Check setup" }).addEventListener("click", () => this.showSetup());
  }

  async showSetup() {
    this.body.empty();
    this.body.createEl("h3", { text: "Get started", cls: "study-loop-heading" });
    const where = this.plugin.locate();
    if (typeof where === "string") {
      this.body.createEl("p", { text: where });
    } else {
      const { answer } = await this.plugin.call(["doctor"]);
      const checks = (answer?.checks as Check[] | undefined) ?? [];
      if (!checks.length) this.body.createEl("p", { text: "The setup check didn't answer. Try again.", cls: "study-loop-muted" });
      const list = this.body.createEl("ul", { cls: "study-loop-checks" });
      for (const c of checks) {
        const li = list.createEl("li", { cls: `is-${c.status}` });
        li.createEl("strong", { text: `${c.status === "ok" ? "Ready" : c.status === "warn" ? "Optional" : "To do"}: ` });
        li.appendText(c.check);
        if (c.fix) li.createEl("div", { text: c.fix, cls: "study-loop-muted" });
      }
    }
    const row = this.body.createDiv({ cls: "study-loop-actions" });
    row.createEl("button", { text: "Check again", cls: "mod-cta" }).addEventListener("click", () => this.refreshPanel());
    if (typeof where !== "string") row.createEl("button", { text: "Add a unit" }).addEventListener("click", () => this.addUnit());
    row.createEl("button", { text: "Open plugin settings" }).addEventListener("click", () => this.plugin.openSettings());
  }

  addUnit() {
    new AddUnitModal(this.app, this.plugin).open();
  }

  startLog(title: string) {
    this.logBox?.remove();                             // the whole previous card, not just its log
    const box = this.contentEl.createDiv({ cls: "study-loop-card", attr: { "aria-live": "polite" } });
    const head = box.createDiv({ cls: "study-loop-loghead" });
    head.createEl("strong", { text: `${title}...` });
    const stop = head.createEl("button", { text: "Stop" });
    stop.addEventListener("click", () => this.plugin.current?.stop());
    this.logEl = box.createEl("pre", { cls: "study-loop-log" });
    this.logBox = box;
    this.contentEl.insertBefore(box, this.body);
  }
  logLine(line: string) {
    if (!this.logEl) return;
    this.logEl.appendText(line + "\n");
    this.logEl.scrollTop = this.logEl.scrollHeight;
  }
  /** Ends the log: the Stop button goes, the result is said in a sentence, and every note the action wrote is
   * listed as a link (a hand-off also gets a button for its folder). */
  endLog(result: Result, changed: string[] = []) {
    const box = this.logBox;
    if (!box) return;
    box.querySelector("button")?.remove();
    const head = box.querySelector("strong");
    if (head) head.setText(result.kind === "done" ? "Done" : result.kind === "stopped" ? "Stopped for now" : "Didn't finish");
    box.createEl("p", { text: result.text, cls: `study-loop-result is-${result.kind}`, attr: { role: "status" } });
    if (result.handoff) {
      const folder = result.handoff;
      box.createEl("button", { text: "Open the hand-off folder", cls: "mod-cta" }).addEventListener("click", () => openFolder(folder));
    }
    if (!changed.length) return;
    box.createEl("p", { text: "Notes written or changed:", cls: "study-loop-muted" });
    const list = box.createEl("ul");
    for (const rel of changed.filter((p) => !/_solutions\.md$/.test(p) || !changed.some((q) => q === p.replace("_solutions", "")))) {
      const link = list.createEl("li").createEl("a", { text: rel.replace(/\.md$/, ""), href: "#" });
      link.addEventListener("click", (e) => {
        e.preventDefault();
        this.app.workspace.openLinkText(rel, "", false);
      });
    }
  }
}

function when(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

function time(iso: string): string {
  return new Date(iso).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

class StudyLoopSettings extends PluginSettingTab {
  plugin: StudyLoop;
  constructor(app: App, plugin: StudyLoop) {
    super(app, plugin);
    this.plugin = plugin;
  }
  display() {
    const el = this.containerEl;
    el.empty();
    const folder = new Setting(el)
      .setName("Pipeline folder")
      .addText((t) => t.setPlaceholder("C:\\Users\\you\\pipeline_academic").setValue(this.plugin.settings.pipelineFolder)
        .onChange(async (v) => {
          this.plugin.settings.pipelineFolder = v;
          await this.plugin.saveSettings();
          describeFolder();
        }));
    const describeFolder = () => folder.setDesc(pipelineScript(this.plugin.settings.pipelineFolder)
      ? "Found scripts/pipeline.py here."
      : "The folder you downloaded pipeline_academic to (it holds scripts/pipeline.py). Not found yet.");
    describeFolder();
    new Setting(el)
      .setName("Python")
      .setDesc("Leave empty to find it automatically (the pipeline folder's .venv, a conda environment called " +
        "pipeline_academic, then the usual launchers), or give the full path to python.")
      .addText((t) => t.setPlaceholder("found automatically").setValue(this.plugin.settings.pythonPath)
        .onChange(async (v) => { this.plugin.settings.pythonPath = v; await this.plugin.saveSettings(); }));
  }
}

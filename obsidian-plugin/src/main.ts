// Study loop: one panel and three actions for pipeline_academic (docs/FRONTEND_OPTIONS.md, "Design of the plugin").
// All the work happens in the Python pipeline; this file only runs it and shows the result.
import { App, ItemView, Notice, Plugin, PluginSettingTab, Setting, SuggestModal, WorkspaceLeaf } from "obsidian";
import { Answer, Run, findPython, pipelineScript, run } from "./runner";

const VIEW = "study-loop-panel";

interface Settings {
  pythonPath: string;        // empty: find Python automatically
  pipelineFolder: string;    // the folder that holds scripts/pipeline.py
}
const DEFAULTS: Settings = { pythonPath: "", pipelineFolder: "" };

interface Unit {
  code: string;
  name: string;
  days_to_exam: number;
  sat: boolean;
  gaps?: Record<"gap" | "shaky" | "untested" | "solid", string[]>;
  gaps_note?: string;
}
interface Block { title: string; start: string; end: string }
interface Check { check: string; status: "ok" | "warn" | "fail"; fix: string }

const ACTIONS = {
  refresh: { label: "Update my plan", busy: "Updating your plan", ai: false },
  mark: { label: "Check my attempts", busy: "Checking your attempts", ai: true },
  practice: { label: "Practise my gaps", busy: "Writing a practice paper on your gaps", ai: true },
} as const;
type Action = keyof typeof ACTIONS;

export default class StudyLoop extends Plugin {
  settings: Settings = { ...DEFAULTS };
  current: Run | null = null;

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
  }

  async onunload() {
    this.current?.stop();
  }

  async saveSettings() {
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

  /** Python and the pipeline script, or a message that says what to set. */
  locate(): { python: string[]; script: string } | string {
    const script = pipelineScript(this.settings.pipelineFolder);
    if (!script) return "Set the pipeline folder in this plugin's settings (the folder with scripts/pipeline.py).";
    const python = findPython(this.settings.pythonPath);
    if (!python) return "Python 3.10 or newer wasn't found. Install it, or set its path in this plugin's settings.";
    return { python, script };
  }

  /** Runs a pipeline command; the log streams to the panel. */
  async call(args: string[], onLine: (l: string) => void = () => {}): Promise<{ answer: Answer | null; log: string[] }> {
    const where = this.locate();
    if (typeof where === "string") {
      new Notice(where, 10000);
      return { answer: null, log: [where] };
    }
    if (this.current) {
      new Notice("Something is already running: wait for it, or press Stop in the study panel.");
      return { answer: null, log: [] };
    }
    this.current = run(where.python, where.script, args, onLine);
    try {
      return await this.current.done;
    } finally {
      this.current = null;
    }
  }

  async act(action: Action) {
    let args: string[] = [action];
    if (action === "practice") {
      const units = ((await this.call(["status"])).answer?.units as Unit[] | undefined)?.filter((u) => !u.sat) ?? [];
      if (!units.length) return new Notice("No unit with an exam still to come.");
      const unit = await pickUnit(this.app, units);
      if (!unit) return;
      args = ["practice", "--unit", unit.code];
    }
    await this.openPanel();
    const panel = this.panel();
    panel?.startLog(ACTIONS[action].busy);
    const notice = new Notice(`${ACTIONS[action].busy}...`, 0);
    const { answer, log } = await this.call(args, (l) => panel?.logLine(l));
    notice.hide();
    const changed = (answer?.changed as string[] | undefined) ?? [];
    panel?.endLog(changed);
    new Notice(summary(action, answer, log), 10000);
    // Attempt first: a new practice paper opens by itself; its solutions only open from inside it.
    const paper = changed.find((p) => /mock_exam_\d+\.md$/.test(p));
    if (action === "practice" && paper) await this.app.workspace.openLinkText(paper, "", false);
    await panel?.refreshPanel();
  }
}

function summary(action: Action, answer: Answer | null, log: string[]): string {
  const text = log.join("\n");
  if (/quota/i.test(text) && ACTIONS[action].ai) return "AI quota used up for today: what is done is kept. Try again after it resets.";
  if (!answer) return `${ACTIONS[action].label}: it stopped before it finished. The log in the study panel says why.`;
  if (answer.ok) return `${ACTIONS[action].label}: done.`;
  const failed = ((answer.steps as { step: string; ok: boolean }[] | undefined) ?? []).filter((s) => !s.ok).map((s) => s.step);
  return `${ACTIONS[action].label}: finished with problems in ${failed.join(", ") || "one step"}. See the log.`;
}

function pickUnit(app: App, units: Unit[]): Promise<Unit | null> {
  return new Promise((resolve) => {
    let chosen: Unit | null = null;
    const m = new (class extends SuggestModal<Unit> {
      getSuggestions(q: string) {
        return units.filter((u) => `${u.code} ${u.name}`.toLowerCase().includes(q.toLowerCase()));
      }
      renderSuggestion(u: Unit, el: HTMLElement) {
        el.createEl("div", { text: `${u.code} ${u.name}` });
        el.createEl("small", { text: `exam in ${u.days_to_exam} day(s); ${u.gaps?.gap.length ?? 0} gap(s)` });
      }
      onChooseSuggestion(u: Unit) {
        chosen = u;
      }
      onClose() {
        setTimeout(() => resolve(chosen), 0);      // onChooseSuggestion runs before onClose
      }
    })(app);
    m.setPlaceholder("Which unit? A new practice paper on its gaps");
    m.open();
  });
}

class StudyPanel extends ItemView {
  plugin: StudyLoop;
  body!: HTMLElement;
  logEl: HTMLElement | null = null;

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
    const bar = root.createDiv({ cls: "study-loop-actions" });
    for (const a of Object.keys(ACTIONS) as Action[]) {
      const b = bar.createEl("button", { text: ACTIONS[a].label, cls: a === "refresh" ? "mod-cta" : "" });
      b.addEventListener("click", () => this.plugin.act(a));
    }
    this.body = root.createDiv();
    await this.refreshPanel();
  }

  async onClose() {}

  async refreshPanel() {
    if (!this.body) return;
    const { answer } = await this.plugin.call(["status"]);
    if (!answer || !answer.ok) return this.showSetup();
    this.body.empty();
    const units = (answer.units as Unit[]) ?? [];
    if (!units.length) return this.showSetup();
    for (const u of units.filter((x) => !x.sat)) this.unitCard(u);
    const blocks = (answer.next_blocks as Block[]) ?? [];
    const next = this.body.createDiv({ cls: "study-loop-card" });
    next.createEl("h4", { text: "Next study blocks" });
    if (!blocks.length) next.createEl("p", { text: "No plan yet: press Update my plan.", cls: "study-loop-muted" });
    const list = next.createEl("ul");
    for (const b of blocks) list.createEl("li", { text: `${when(b.start)}: ${b.title}` });
    const sat = units.filter((x) => x.sat);
    if (sat.length) this.body.createEl("p", { text: `Exams sat: ${sat.map((x) => x.code).join(", ")}`, cls: "study-loop-muted" });
  }

  unitCard(u: Unit) {
    const card = this.body.createDiv({ cls: "study-loop-card" });
    card.createEl("h4", { text: `${u.code} ${u.name}` });
    card.createEl("p", { text: u.days_to_exam === 0 ? "Exam today" : `Exam in ${u.days_to_exam} day(s)` });
    if (!u.gaps) return;
    const chips = card.createDiv({ cls: "study-loop-chips" });
    for (const status of ["gap", "shaky", "untested"] as const) {
      for (const label of u.gaps[status]) {
        const chip = chips.createEl("button", { text: `${label} · ${status}`, cls: `study-loop-chip is-${status}` });
        chip.setAttr("aria-label", `${label}: ${status}; open the knowledge gaps note`);
        chip.addEventListener("click", () => {
          if (u.gaps_note) this.app.workspace.openLinkText(u.gaps_note, "", false);
          else new Notice("No gaps note yet: press Update my plan.");
        });
      }
    }
    const solid = u.gaps.solid.length;
    card.createEl("p", { text: chips.childElementCount ? `${solid} solid` : `Nothing tested yet. ${solid} solid.`,
      cls: "study-loop-muted" });
  }

  async showSetup() {
    this.body.empty();
    this.body.createEl("h4", { text: "Get started" });
    const where = this.plugin.locate();
    if (typeof where === "string") {
      this.body.createEl("p", { text: where });
      return;
    }
    const { answer } = await this.plugin.call(["doctor"]);
    const checks = (answer?.checks as Check[] | undefined) ?? [];
    const list = this.body.createEl("ul", { cls: "study-loop-checks" });
    for (const c of checks) {
      const li = list.createEl("li", { cls: `is-${c.status}` });
      li.createEl("strong", { text: `${c.status === "ok" ? "Ready" : c.status === "warn" ? "Optional" : "To do"}: ` });
      li.appendText(c.check);
      if (c.fix) li.createEl("div", { text: c.fix, cls: "study-loop-muted" });
    }
    const again = this.body.createEl("button", { text: "Check again", cls: "mod-cta" });
    again.addEventListener("click", () => this.refreshPanel());
  }

  startLog(title: string) {
    this.logEl?.remove();
    const box = this.contentEl.createDiv({ cls: "study-loop-card" });
    const head = box.createDiv({ cls: "study-loop-loghead" });
    head.createEl("strong", { text: title });
    const stop = head.createEl("button", { text: "Stop" });
    stop.addEventListener("click", () => this.plugin.current?.stop());
    this.logEl = box.createEl("pre", { cls: "study-loop-log" });
    this.contentEl.insertBefore(box, this.body);
  }
  logLine(line: string) {
    if (!this.logEl) return;
    this.logEl.appendText(line + "\n");
    this.logEl.scrollTop = this.logEl.scrollHeight;
  }
  /** Ends the log: the Stop button goes, and every note the action wrote is listed as a link. */
  endLog(changed: string[] = []) {
    const box = this.logEl?.parentElement;
    box?.querySelector("button")?.remove();
    if (!box) return;
    box.createEl("p", { text: changed.length ? "Notes written or changed:" : "No notes changed.", cls: "study-loop-muted" });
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

class StudyLoopSettings extends PluginSettingTab {
  plugin: StudyLoop;
  constructor(app: App, plugin: StudyLoop) {
    super(app, plugin);
    this.plugin = plugin;
  }
  display() {
    const el = this.containerEl;
    el.empty();
    new Setting(el)
      .setName("Pipeline folder")
      .setDesc("The folder you downloaded pipeline_academic to (it holds scripts/pipeline.py).")
      .addText((t) => t.setPlaceholder("C:\\Users\\you\\pipeline_academic").setValue(this.plugin.settings.pipelineFolder)
        .onChange(async (v) => { this.plugin.settings.pipelineFolder = v; await this.plugin.saveSettings(); }));
    new Setting(el)
      .setName("Python")
      .setDesc("Leave empty to find it automatically, or give the full path to python (for example a conda environment's).")
      .addText((t) => t.setPlaceholder("found automatically").setValue(this.plugin.settings.pythonPath)
        .onChange(async (v) => { this.plugin.settings.pythonPath = v; await this.plugin.saveSettings(); }));
  }
}

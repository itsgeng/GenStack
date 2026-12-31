// Optional: node tests/dashboard.cjs with Playwright and Chromium or GENSTACK_CHROME.
"use strict";

const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { chromium } = require("playwright");
const viewer = join(__dirname, "../genstack/assets/dashboard.html");

const phases = ["worker", "soft", "hard", "lead", "passed"];
const tasks = Array.from({ length: 100 }, (_, i) => {
  const phase = phases[i % phases.length];
  const id = String(i + 1).padStart(3, "0");
  const task = {
    id, phase, goal: "Task " + id, worker: "Worker " + id, soft: "Reviewer " + id,
    effort: "high", attempt: 1, integration: false, eta: null, verdict: null,
  };
  if (phase === "hard" || phase === "lead") {
    Object.assign(task, { hard: "Auditor " + id, hard_effort: "xhigh", verdict: "UNDECIDED" });
  }
  if (phase === "passed") Object.assign(task, { verdict: "PASS", reviewed_by: "soft" });
  return task;
});
tasks[3].retry_action = "replace";
tasks[8].retry_action = "replan";
tasks[4].reused = true;
const snapshot = {
  name: "Sample project", phase: "working", cycle: 1, version: 1, milestones: [], step: 0,
  dashboard: { agent: "Viewer", effort: "low", status: "ready" }, tasks,
};

async function checkDashboard(page) {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.setDefaultTimeout(5000);
  await page.clock.setFixedTime(new Date("2026-01-01T12:00:00Z"));
  // Keep the viewer's normal refresh loop without reading or writing a project feed.
  await page.route("**/*", route => {
    switch (new URL(route.request().url()).pathname) {
      case "/dashboard.html":
        return route.fulfill({ path: viewer });
      case "/demo.html":
        return route.fulfill({
          contentType: "text/html",
          body: readFileSync(viewer, "utf8").replace(">null</script>", ">" + JSON.stringify([snapshot]) + "</script>"),
        });
      case "/dashboard-data.js":
        return route.fulfill({
          contentType: "text/javascript",
          body: `window.genstackUpdate(${JSON.stringify(snapshot)});`,
        });
      default:
        return route.abort();
    }
  });
  await page.goto("https://dashboard.test/dashboard.html");

  const cards = page.locator("#lanes .task:visible");
  const board = page.locator("#board");
  const columns = board.locator("#columns .column");
  async function expectSelection(task) {
    const column = board.locator(`.column[data-phase="${task.phase}"]`);
    const focused = column.locator('button.ticket:focus[aria-pressed="true"]');
    await focused.filter({ hasText: task.goal }).waitFor();
    const inspector = board.locator("#inspector").filter({ hasText: task.goal });
    await inspector.filter({ hasText: task.worker }).waitFor();
  }
  async function checkWidth() {
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert.ok(overflow <= 0, `Page overflows the viewport by ${overflow}px`);
  }
  const wake = page.getByRole("status", { name: "Orchestrator wake" });
  const due_utc = "2026-01-01T12:10:00Z";
  const scheduled_utc = "2026-01-01T12:09:45Z";
  async function checkWake(plan, expected) {
    // A refreshed plan can change without a ledger write.
    snapshot.wake = plan;
    await page.evaluate(data => window.genstackUpdate(data), snapshot);
    if (expected) {
      assert.match(await wake.innerText(), expected);
      await checkWidth();
    } else {
      assert.ok(await page.locator("#wake").isHidden());
    }
  }

  await page.locator("#orchestrator").waitFor();
  await cards.first().waitFor();
  assert.ok(await page.locator("#wake").isHidden());
  await checkWake({ action: "wait", due_utc }, /In-session ETA.*12:10/);
  await checkWake({ action: "arm", due_utc }, /Heartbeat needed.*12:10/);
  await checkWake({ action: "replace", due_utc, scheduled_utc }, /Reschedule heartbeat.*12:10/);
  await checkWake({ action: "scheduled", due_utc, scheduled_utc: null });
  await checkWake({ action: "scheduled", due_utc, scheduled_utc }, /Heartbeat scheduled.*12:09/);
  const collapsed = await cards.count();
  assert.ok(collapsed > 4 && collapsed < 80, "Expected a compact desktop row");
  assert.equal(await cards.evaluateAll(nodes => new Set(nodes.map(n => n.offsetTop)).size), 1);
  await page.click("#expand");
  assert.equal(await cards.count(), 80);
  await checkWidth();
  await page.click("#expand");
  assert.equal(await cards.count(), collapsed);

  const target = tasks[1];
  await cards.filter({ hasText: target.goal }).click();
  await expectSelection(target);
  assert.deepEqual(await columns.evaluateAll(nodes => nodes.map(n => n.dataset.phase)), phases);
  for (const [index, phase] of phases.entries()) {
    const tickets = columns.nth(index).locator("button.ticket:visible");
    const ids = await tickets.evaluateAll(nodes => nodes.map(n => n.dataset.task));
    assert.deepEqual(ids.sort(), tasks.filter(t => t.phase === phase).map(t => t.id));
  }
  await checkWidth();

  // Move both the selected ticket's column and its array index on the next poll.
  tasks.unshift(tasks.pop());
  Object.assign(target, { phase: "worker", attempt: 2, verdict: "FAIL", reviewed_by: "soft", goal: "Updated task" });
  snapshot.version++;
  await expectSelection(target);

  await page.keyboard.press("/");
  await page.locator("#search").waitFor();
  await page.keyboard.press("Escape");
  await page.locator("#modal").waitFor({ state: "hidden" });
  assert.ok(await board.isVisible());
  await page.keyboard.press("Escape");
  await page.locator("#lanes .task:focus").filter({ hasText: target.goal }).waitFor();

  await page.setViewportSize({ width: 360, height: 740 });
  await page.click("#boardOpen");
  await board.waitFor();
  await checkWidth();
  const next = tasks.find(t => t.id === "004");
  await board.locator("button.ticket").filter({ hasText: next.goal }).click();
  await expectSelection(next);
  for (const [id, note] of [["004", "Replace pair"], ["009", "Replan task"], ["005", "Pass reused"]]) {
    const ticket = board.locator(`button.ticket[data-task="${id}"]`);
    assert.ok((await ticket.innerText()).includes(note));
    await ticket.click();
    await board.locator("#inspector").filter({ hasText: note }).waitFor();
    await checkWidth();
  }
  await page.clock.setFixedTime(new Date("2026-01-01T12:09:50Z"));
  await wake.filter({ hasText: "Heartbeat overdue · Check now" }).waitFor();
  await checkWake({ action: "cancel", due_utc: null, scheduled_utc }, /Heartbeat cancellation pending/);
  await checkWake({ action: "check", due_utc }, /^Check now$/);
  await checkWake({ action: "stop", due_utc: null });
  await page.click("#mapBack");
  await cards.first().waitFor();
  await page.clock.setFixedTime(new Date("2026-01-01T12:10:01Z"));
  await checkWake({ action: "wait", due_utc }, /ETA overdue · Check now/);
  await checkWidth();
  const result = tasks.find(t => t.id === "098");
  await page.click("#find");
  await page.fill("#search", result.hard);
  await page.locator("#records button").click();
  await expectSelection(result);
  assert.match(await board.locator("#inspector").innerText(), /Hard audit/);

  // The final reviewer uses the Hard slot but must not inherit its earlier PASS.
  const integration = {
    id: "I", goal: "Check the build", worker: "Verifier", soft: "First reviewer",
    integration: true, effort: "high", attempt: 1, provisional: "soft", verdict: "PASS",
  };
  const inspector = board.locator("#inspector");
  const ticket = board.locator('button.ticket[data-task="I"]');
  async function review(fields, label) {
    snapshot.tasks = [{ ...integration, ...fields }];
    snapshot.version++;
    await page.evaluate(data => window.genstackUpdate(data), snapshot);
    assert.equal(await columns.count(), 5);
    assert.ok((await ticket.innerText()).includes(label));
    assert.match(await inspector.innerText(), /Provisional pass/);
    await checkWidth();
  }
  await review({ phase: "lead", retry_action: "challenge" }, "Dispatch final review");
  assert.equal(await inspector.locator("#decisionNote").count(), 0);
  await page.click("#mapBack");
  assert.match(await page.locator("#action").innerText(), /Dispatch final review/);
  assert.match(await cards.first().innerText(), /Final review/);
  await cards.first().click();
  const active = { phase: "hard", hard: "Independent reviewer", hard_effort: "max" };
  await review(active, "Final review");
  assert.equal(await board.locator('[data-phase="hard"]').getAttribute("aria-label"), "Final review");
  assert.match(await inspector.innerText(), /Final review · Max/);
  assert.doesNotMatch(await inspector.innerText(), /Hard audit|Escalated|Last verdict/);
  await page.setViewportSize({ width: 1280, height: 735 });
  const escalated = { ...active, provisional: "hard", provisional_hard: "Prior auditor", provisional_effort: "xhigh" };
  await review(escalated, "Final review");
  await inspector.locator(".person").filter({ hasText: "Prior auditor" }).filter({ hasText: "Hard audit · Extra High" }).waitFor();
  await inspector.locator(".person").filter({ hasText: active.hard }).filter({ hasText: "Final review · Max" }).waitFor();
  await review({ ...escalated, phase: "lead", verdict: "UNDECIDED" }, "Needs decision");
  assert.match(await inspector.innerText(), /Final review · UNDECIDED/);
  await review({ ...escalated, phase: "lead", verdict: "FAIL", retry_action: "rebuild" }, "Rebuild required");
  assert.match(await inspector.innerText(), /Final review · FAIL/);
  assert.match(await inspector.innerText(), /Rebuild required/);
  snapshot.phase = "awaiting_approval";
  await review({ ...escalated, phase: "passed" }, "Final review passed");
  assert.match(await inspector.innerText(), /Final review · PASS/);

  snapshot.wake = { action: "scheduled", due_utc, scheduled_utc };
  await page.goto("https://dashboard.test/demo.html");
  await cards.first().waitFor();
  await page.locator('#sync[data-state="demo"]').waitFor();
  assert.ok(await page.locator("#wake").isHidden());
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.GENSTACK_CHROME });
  try {
    await checkDashboard(await browser.newPage({
      viewport: { width: 1280, height: 735 }, timezoneId: "UTC", locale: "en-US",
    }));
    console.log("Dashboard smoke test passed.");
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});

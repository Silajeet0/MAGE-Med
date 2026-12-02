// Real Chrome DevTools smoke. Credentials enter only via stdin, never reports.
import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { setTimeout as delay } from "node:timers/promises";
let input = "";
for await (const chunk of process.stdin) input += chunk;
const config = JSON.parse(input);
const child = spawn(
  config.chrome ?? "/usr/bin/google-chrome",
  [
    "--headless=new",
    "--no-sandbox",
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--no-first-run",
    `--user-data-dir=${config.directory}/chrome`,
    `--remote-debugging-port=${config.debugPort}`,
    "about:blank",
  ],
  { stdio: "ignore" },
);
let debugCall;
let socket;
let stage = "browser_start";
try {
  let target;
  for (let i = 0; i < 100; i++) {
    try {
      const targets = await (
        await fetch(`http://127.0.0.1:${config.debugPort}/json/list`)
      ).json();
      target = targets.find((t) => t.type === "page");
      if (target) break;
    } catch {}
    await delay(100);
  }
  if (!target) throw new Error("chrome_unavailable");
  socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.onopen = resolve;
    socket.onerror = reject;
  });
  let serial = 0;
  const pending = new Map();
  socket.onmessage = (e) => {
    const event = JSON.parse(e.data);
    const task = pending.get(event.id);
    if (task) {
      pending.delete(event.id);
      event.error
        ? task.reject(new Error("cdp_request_failed"))
        : task.resolve(event.result);
    }
  };
  const call = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = ++serial;
      pending.set(id, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    });
  debugCall = call;
  const evaluate = async (expression) => {
    const response = await call("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (response.exceptionDetails) throw new Error("browser_evaluation_failed");
    return response.result.value;
  };
  const wait = async (expression, timeout = 20000) => {
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) {
      if (await evaluate(expression)) return;
      if (
        stage === "workflow" &&
        (await evaluate('document.body.textContent.includes("FAILED")'))
      )
        throw new Error("workflow_failed");
      await delay(250);
    }
    throw new Error("browser_condition_timeout");
  };
  const fill = async (selector, value) =>
    evaluate(
      `(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('missing_field');const proto=e.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(e,${JSON.stringify(value)});e.dispatchEvent(new Event('input',{bubbles:true}));})()`,
    );
  const click = async (selector) =>
    evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
  const text = (phrase) =>
    `document.body.textContent.includes(${JSON.stringify(phrase)})`;
  const accessible = async () => {
    const tree = await call("Accessibility.getFullAXTree");
    const interactive = new Set([
      "button",
      "link",
      "textbox",
      "combobox",
      "searchbox",
    ]);
    if (
      tree.nodes.some(
        (n) =>
          !n.ignored &&
          interactive.has(n.role?.value) &&
          !n.name?.value?.trim(),
      )
    )
      throw new Error("unnamed_interactive_control");
    if (
      !(await evaluate(
        "document.querySelectorAll('main').length===1 && document.querySelectorAll('h1').length===1",
      ))
    )
      throw new Error("missing_page_landmark");
  };
  await call("Page.enable");
  await call("Emulation.setDeviceMetricsOverride", {
    width: 1440,
    height: 1000,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await call("Page.navigate", { url: config.url });
  stage = "login";
  await wait(`document.querySelector('input[name=username]')!==null`);
  stage = "login_submit";
  await fill('input[name="username"]', config.username);
  await fill('input[name="password"]', config.password);
  await evaluate("document.querySelector('form').requestSubmit()");
  await wait(text("Your clinical workspace"));
  await accessible();
  stage = "patient_explorer";
  await click('a[href="/patients"]');
  await wait(
    `document.querySelector('select[aria-label=Patient] option[value="${config.patient}"]')!==null`,
  );
  await evaluate(
    `(()=>{const e=document.querySelector('select[aria-label=Patient]');e.value=${JSON.stringify(config.patient)};e.dispatchEvent(new Event('change',{bubbles:true}));})()`,
  );
  await wait(`document.querySelector('.timeline-entry')!==null`);
  await wait(`document.querySelector('button.note-button')!==null`);
  await click("button.note-button");
  await wait(`document.querySelector('.note-content pre')!==null`);
  if (!(await evaluate(text("SYNTHETIC"))))
    throw new Error("synthetic_label_missing");
  await accessible();
  await mkdir(config.directory, { recursive: true });
  const screenshot = await call("Page.captureScreenshot", { format: "png" });
  await writeFile(
    `${config.directory}/patient-explorer.png`,
    Buffer.from(screenshot.data, "base64"),
  );
  stage = "workflow";
  await click('a[href="/assistant"]');
  await wait(
    `document.querySelector('textarea[aria-label="Clinical evidence question"]')!==null`,
  );
  await fill(
    'textarea[aria-label="Clinical evidence question"]',
    config.question,
  );
  await evaluate(
    "[...document.querySelectorAll('button')].find(e=>e.textContent==='Start clinical workflow').click()",
  );
  await wait(text("AWAITING_REVIEW"), 620000);
  stage = "review";
  await wait(text("Evidence-linked synthesis"));
  await accessible();
  const assistant = await call("Page.captureScreenshot", { format: "png" });
  await writeFile(
    `${config.directory}/clinical-assistant.png`,
    Buffer.from(assistant.data, "base64"),
  );
  await wait(
    `document.querySelector('textarea[placeholder^="Record your research"]')!==null`,
  );
  await fill(
    'textarea[placeholder^="Record your research"]',
    "Explicit automated browser test review of a fictional research packet only; not clinical validation.",
  );
  await evaluate(
    "[...document.querySelectorAll('button')].find(e=>e.textContent==='Approve research packet').click()",
  );
  await wait(text("COMPLETED"));
  await wait(text("APPROVE"));
  stage = "operations";
  await click('a[href="/operations"]');
  await wait(text("Patient graph projection"));
  await wait(
    `document.querySelector('select[aria-label="Trace run"] option[value]')!==null`,
  );
  await evaluate(
    "(()=>{const e=document.querySelector('select[aria-label=\"Trace run\"]');const option=[...e.options].find(o=>o.value);e.value=option.value;e.dispatchEvent(new Event('change',{bubbles:true}));})()",
  );
  await wait(text("mcp_server_call"));
  await wait(text("a2a_completed"));
  await wait(
    "[...document.querySelectorAll('table')].some(t=>t.caption?.textContent==='Patient graph nodes' && t.tBodies[0]?.rows.length>0)",
  );
  await accessible();
  await call("Emulation.setDeviceMetricsOverride", {
    width: 390,
    height: 844,
    deviceScaleFactor: 1,
    mobile: true,
  });
  await delay(400);
  const overflow = await evaluate(
    "document.documentElement.scrollWidth>window.innerWidth+2",
  );
  if (overflow) throw new Error("mobile_horizontal_overflow");
  const mobile = await call("Page.captureScreenshot", { format: "png" });
  await writeFile(
    `${config.directory}/operations-mobile.png`,
    Buffer.from(mobile.data, "base64"),
  );
  console.log(
    JSON.stringify({
      status: "passed",
      browser: "real_chrome_cdp",
      data: "synthetic_backend_only",
      workflow: "clinical_intelligence",
      review: "APPROVE",
      routes_visited: 4,
      mobile_width: 390,
      horizontal_overflow: false,
      accessibility: "chrome_ax_named_controls_and_page_landmarks",
    }),
  );
} catch (error) {
  if (debugCall) {
    try {
      const shot = await debugCall("Page.captureScreenshot", { format: "png" });
      await writeFile(
        `${config.directory}/failure.png`,
        Buffer.from(shot.data, "base64"),
      );
      const debug = await debugCall("Runtime.evaluate", {
        expression:
          "JSON.stringify({title:document.title,path:location.pathname,rootChildren:document.getElementById('root')?.childElementCount,bodyText:document.body.innerText.slice(0,300)})",
        returnByValue: true,
      });
      await writeFile(
        `${config.directory}/browser-diagnostic.json`,
        debug.result.value,
      );
    } catch {}
  }
  console.log(
    JSON.stringify({ status: "failed", stage, error: error.message }),
  );
  process.exitCode = 1;
} finally {
  socket?.close();
  child.kill("SIGTERM");
}

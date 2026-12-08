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
let lastCondition = "";
let activeWorkflowId = null;
const runPanelExpression =
  "[...document.querySelectorAll('section.panel')].find(s=>s.querySelector('h2')?.textContent==='Run status')";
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
    lastCondition = expression;
    if (
      stage === "operations" ||
      stage === "interactive_graph" ||
      stage === "execution_timeline" ||
      stage.startsWith("graph_")
    ) {
      timeout = Math.max(timeout, Math.min(config.graphTimeoutMs ?? 0, 180000));
    }
    const deadline = Date.now() + timeout;
    while (Date.now() < deadline) {
      // Filters legitimately unmount selectors while the scoped request loads.
      try {
        if (await evaluate(expression)) return;
      } catch (error) {
        if (error.message !== "browser_evaluation_failed") throw error;
      }
      if (
        stage === "workflow" &&
        activeWorkflowId !== null &&
        (await evaluate(
          `${runPanelExpression}?.querySelector('code')?.textContent===${JSON.stringify(activeWorkflowId)} && ${runPanelExpression}?.querySelector('.badge')?.textContent==='FAILED'`,
        ))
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
  // Delay an authentic response later to exercise stale-response guards.
  // Neither the request nor response body is replaced with fixture data.
  await evaluate(`(()=>{
    const nativeFetch=window.fetch.bind(window);
    window.__delayPatient='';window.__responseDelayed=false;
    window.fetch=async(...args)=>{
      const response=await nativeFetch(...args);
      if(window.__delayPatient && String(args[0]).includes('/patients/'+window.__delayPatient+'/notes')){
        window.__responseDelayed=true;
        await new Promise(resolve=>setTimeout(resolve,700));
      }
      return response;
    };
  })()`);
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
  if (config.foreignPatient) {
    stage = "patient_isolation";
    const selectPatient = async (patient) =>
      evaluate(
        `(()=>{const e=document.querySelector('select[aria-label=Patient]');e.value=${JSON.stringify(patient)};e.dispatchEvent(new Event('change',{bubbles:true}));})()`,
      );
    await selectPatient(config.foreignPatient);
    await wait(text(config.foreignPatient));
    await wait(text("No records in this scope"));
    if (
      await evaluate(
        "document.querySelector('.note-content pre')!==null || document.querySelector('.timeline-entry')!==null",
      )
    )
      throw new Error("patient_switch_retained_source_data");
    await evaluate(
      `window.__delayPatient=${JSON.stringify(config.patient)};window.__responseDelayed=false`,
    );
    await selectPatient(config.patient);
    await wait("window.__responseDelayed===true");
    await selectPatient(config.foreignPatient);
    await delay(1000);
    await wait(text(config.foreignPatient));
    if (
      await evaluate(
        "document.querySelector('.note-content pre')!==null || document.querySelector('.timeline-entry')!==null || document.body.textContent.includes('HbA1c')",
      )
    )
      throw new Error("delayed_response_cross_patient_leak");
    await evaluate("window.__delayPatient=''");
    await selectPatient(config.patient);
    await wait("document.querySelector('button.note-button')!==null");
    await click("button.note-button");
    await wait("document.querySelector('.note-content pre')!==null");
    stage = "api_authorization";
    const scopeResult = await evaluate(`(async()=>{
      const login=await fetch('/api/v1/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:${JSON.stringify(config.restrictedUsername)},password:${JSON.stringify(config.password)}})});
      const token=(await login.json()).access_token;
      const foreign=${JSON.stringify(config.foreignPatient)};
      const headers={Authorization:'Bearer '+token,'X-Patient-Scope':foreign};
      const denied=await fetch('/api/v1/patients/'+foreign+'/notes',{headers});
      const deniedBody=await denied.text();
      const unauthenticated=await fetch('/api/v1/patients');
      const listed=await fetch('/api/v1/patients',{headers:{Authorization:'Bearer '+token}});
      const patients=await listed.json();
      return {denied:denied.status,unauthenticated:unauthenticated.status,
        foreignListed:patients.items?.some(p=>p.patient_id===foreign),
        leakedForeignName:deniedBody.includes('UI_ISOLATION')};
    })()`);
    if (
      scopeResult.denied !== 403 ||
      scopeResult.unauthenticated !== 401 ||
      scopeResult.foreignListed ||
      scopeResult.leakedForeignName
    )
      throw new Error("browser_api_patient_scope_failed");
  }
  stage = "workflow";
  await click('a[href="/assistant"]');
  await wait(
    `document.querySelector('textarea[aria-label="Clinical evidence question"]')!==null`,
  );
  if (config.existingWorkflowId) {
    const existingLink = `a[href="/assistant?run=${config.existingWorkflowId}"]`;
    await wait(
      `document.querySelector(${JSON.stringify(existingLink)})!==null`,
    );
    await click(existingLink);
    activeWorkflowId = config.existingWorkflowId;
  } else {
    await fill(
      'textarea[aria-label="Clinical evidence question"]',
      config.question,
    );
    if (config.reference) await click('input[type="checkbox"]');
    const priorWorkflowId = await evaluate(
      `${runPanelExpression}?.querySelector('code')?.textContent??null`,
    );
    await evaluate(
      "[...document.querySelectorAll('button')].find(e=>e.textContent==='Start clinical workflow').click()",
    );
    await wait(
      `${runPanelExpression}?.querySelector('code')?.textContent && ${runPanelExpression}?.querySelector('code')?.textContent!==${JSON.stringify(priorWorkflowId)}`,
    );
    activeWorkflowId = await evaluate(
      `${runPanelExpression}.querySelector('code').textContent`,
    );
  }
  await wait(
    `${runPanelExpression}?.querySelector('code')?.textContent===${JSON.stringify(activeWorkflowId)} && ${runPanelExpression}?.querySelector('.badge')?.textContent==='AWAITING_REVIEW'`,
    620000,
  );
  stage = "review";
  await wait(text("Evidence-linked synthesis"));
  stage = "evidence_navigation";
  await wait("document.querySelector('a[href^=\"#evidence-\"]')!==null");
  await click('a[href^="#evidence-"]');
  if (
    !(await evaluate(
      "!!document.getElementById(decodeURIComponent(location.hash.slice(1)))",
    ))
  )
    throw new Error("evidence_link_target_missing");
  if (config.reference) {
    await wait(text("External biomedical evidence"));
    await wait("document.querySelector('a[href^=\"#reference-ref:\"]')!==null");
    await click('a[href^="#reference-ref:"]');
    if (
      !(await evaluate(
        "!!document.getElementById(decodeURIComponent(location.hash.slice(1)))",
      ))
    )
      throw Error("reference_source_anchor_missing");
    await wait(text("NEEDS_HUMAN_REVIEW"));
  }
  stage = "review";
  await accessible();
  const assistant = await call("Page.captureScreenshot", { format: "png" });
  await writeFile(
    `${config.directory}/clinical-assistant.png`,
    Buffer.from(assistant.data, "base64"),
  );
  if (!config.readinessOnly) {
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
    await wait(
      `${runPanelExpression}?.querySelector('.badge')?.textContent==='COMPLETED'`,
    );
    await wait(text("APPROVE"));
  }
  stage = "operations";
  await click('a[href="/operations"]');
  await wait(text("Patient graph projection"));
  await wait(
    `document.querySelector('select[aria-label="Trace run"] option[value]')!==null`,
  );
  await evaluate(
    `(()=>{const e=document.querySelector('select[aria-label="Trace run"]');e.value=${JSON.stringify(activeWorkflowId)};e.dispatchEvent(new Event('change',{bubbles:true}));})()`,
  );
  await wait(text("mcp_server_call"));
  await wait(text("a2a_completed"));
  await wait(
    "[...document.querySelectorAll('table')].some(t=>t.caption?.textContent==='Patient graph nodes' && t.tBodies[0]?.rows.length>0)",
  );
  stage = "interactive_graph";
  await wait(
    "document.querySelectorAll('.graph-canvas canvas').length>0",
    45000,
  );
  await wait(
    "document.querySelector('select[aria-label=\"Select graph node\"] option[value]')!==null",
  );
  const change = async (label, value) =>
    evaluate(
      `(()=>{const e=document.querySelector('select[aria-label="'+${JSON.stringify(label)}+'"]');e.value=${JSON.stringify(value)};e.dispatchEvent(new Event('change',{bubbles:true}));})()`,
    );
  const chooseKind = async (kind) => {
    const id = await evaluate(
      `[...document.querySelector('select[aria-label="Select graph node"]').options].find(o=>o.textContent.startsWith(${JSON.stringify(kind)}+' ·'))?.value`,
    );
    if (!id) throw Error("graph_kind_missing_" + kind);
    await change("Select graph node", id);
  };
  stage = "graph_node_selection";
  await chooseKind("Observation");
  await wait(
    "document.querySelector('[aria-label=\"Selected graph node\"]')!==null",
  );
  stage = "graph_source";
  await wait(
    "document.querySelector('[aria-label=\"Selected graph node\"]').textContent.includes('unverified')",
  );
  await evaluate(
    "[...document.querySelectorAll('button')].find(b=>b.textContent==='Inspect authorized source').click()",
  );
  await wait(text("raw_content"));
  await change(
    "Select graph relationship",
    await evaluate(
      'document.querySelector(\'select[aria-label="Select graph relationship"] option[value]:not([value=""])\').value',
    ),
  );
  await wait(
    "document.querySelector('[aria-label=\"Selected graph relationship\"]')!==null",
  );
  const oldViewport = await evaluate(
    "document.querySelector('output[aria-label=\"Graph viewport\"]').textContent",
  );
  await click('button[aria-label="Zoom graph in"]');
  if (
    oldViewport ===
    (await evaluate(
      "document.querySelector('output[aria-label=\"Graph viewport\"]').textContent",
    ))
  )
    throw Error("graph_zoom_did_not_change");
  await evaluate(
    "[...document.querySelectorAll('button')].find(b=>b.textContent==='Fit graph').click()",
  );
  stage = "graph_reference_paths";
  if (config.reference) {
    await chooseKind("EvidenceChunk");
    await wait(
      "document.querySelector('[aria-label=\"Selected graph node\"] blockquote')!==null",
    );
    await change(
      "Highlight real graph path",
      await evaluate(
        'document.querySelector(\'select[aria-label="Highlight real graph path"] option[value]:not([value=""])\').value',
      ),
    );
    await wait(text("Highlighted"));
    await change("Graph tier", "biomedical_concepts");
    await wait(
      "[...document.querySelector('select[aria-label=\"Select graph node\"]').options].filter(o=>o.value).every(o=>o.textContent.startsWith('ClinicalConcept'))",
    );
  }
  stage = "graph_expansion";
  await evaluate(
    "[...document.querySelectorAll('button')].find(b=>b.textContent==='Reset graph view').click()",
  );
  await wait(
    "[...document.querySelector('select[aria-label=\"Select graph node\"]').options].some(o=>o.textContent.startsWith('Observation'))",
    45000,
  );
  await chooseKind("Observation");
  const expansionCenter = await evaluate(
    "document.querySelector('select[aria-label=\"Select graph node\"]').value",
  );
  await wait(
    `document.querySelector('[aria-label="Selected graph node"]')?.textContent.includes(${JSON.stringify(expansionCenter)}) && [...document.querySelectorAll('button')].some(b=>b.textContent.startsWith('Expand selected neighborhood') && !b.disabled)`,
  );
  await evaluate(
    "[...document.querySelectorAll('button')].find(b=>b.textContent.startsWith('Expand selected neighborhood')).click()",
  );
  await wait(
    `document.querySelector('.graph-canvas')?.dataset.center===${JSON.stringify(expansionCenter)} && document.querySelector('.graph-canvas')?.dataset.nodeCount<=200`,
    45000,
  );
  await change("Graph relationship filter", "MAPS_TO");
  await wait(
    "[...document.querySelector('select[aria-label=\"Select graph relationship\"]').options].filter(o=>o.value).every(o=>o.textContent.startsWith('MAPS_TO'))",
  );
  await evaluate(
    "[...document.querySelectorAll('button')].find(b=>b.textContent==='Reset graph view').click()",
  );
  await fill('input[aria-label="Graph from date"]', "1900-01-01");
  await fill('input[aria-label="Graph to date"]', "1900-01-02");
  await wait(
    "![...document.querySelector('select[aria-label=\"Select graph node\"]').options].some(o=>o.textContent.startsWith('Observation'))",
  );
  await evaluate(
    "[...document.querySelectorAll('button')].find(b=>b.textContent==='Reset graph view').click()",
  );
  if (config.foreignPatient) {
    await change("Patient", config.foreignPatient);
    await wait(text("Patient graph projection is absent"));
    if (await evaluate("document.querySelector('.graph-canvas')!==null"))
      throw Error("graph_patient_switch_leak");
    await change("Patient", config.patient);
    await wait(
      "document.querySelectorAll('.graph-canvas canvas').length>0",
      45000,
    );
  }
  stage = "execution_timeline";
  // Patient switching intentionally clears the previous patient's run selection.
  await wait(
    'document.querySelector(\'select[aria-label="Trace run"] option[value]:not([value=""])\')!==null',
  );
  await change("Trace run", activeWorkflowId);
  await wait(text("Actual execution stages"), 45000);
  await wait(text("Executed model"));
  // Selecting the run starts a fresh scoped graph request; await it before
  // desktop/mobile snapshots and responsive assertions.
  await wait(
    "document.querySelectorAll('.graph-canvas canvas').length>0 && Number(document.querySelector('.graph-canvas')?.dataset.nodeCount)>0",
    45000,
  );
  await accessible();
  await evaluate(
    "document.querySelector('.graph-filters').scrollIntoView({block:'start'})",
  );
  const graphShot = await call("Page.captureScreenshot", { format: "png" });
  await writeFile(
    `${config.directory}/interactive-graph.png`,
    Buffer.from(graphShot.data, "base64"),
  );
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
      workflow: config.reference
        ? "clinical_intelligence_reference"
        : "clinical_intelligence",
      graph:
        "actual_cytoscape_nodes_edges_sources_filters_paths_zoom_and_scope",
      review: config.readinessOnly ? "AWAITING_REVIEW_no_action" : "APPROVE",
      inspected_workflow: activeWorkflowId,
      graph_wait_budget_ms: config.graphTimeoutMs ?? 45000,
      routes_visited: 4,
      patient_isolation: config.foreignPatient
        ? "actual_switch_and_delayed_response"
        : "not_run",
      api_scope: config.foreignPatient
        ? "actual_401_403_and_filtered_listing"
        : "not_run",
      evidence_navigation: "resolved_actual_anchor",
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
          "JSON.stringify({title:document.title,path:location.pathname,rootChildren:document.getElementById('root')?.childElementCount,bodyText:document.body.innerText.slice(-18000),canvasCount:document.querySelectorAll('.graph-canvas canvas').length,graphPanel:[...document.querySelectorAll('section.panel')].find(s=>s.querySelector('h2')?.textContent==='Interactive knowledge graph')?.innerText.slice(0,5000),graphCenter:document.querySelector('.graph-canvas')?.dataset.center})",
        returnByValue: true,
      });
      await writeFile(
        `${config.directory}/browser-diagnostic.json`,
        debug.result.value,
      );
    } catch {}
  }
  console.log(
    JSON.stringify({
      status: "failed",
      stage,
      lastCondition,
      error: error.message,
    }),
  );
  process.exitCode = 1;
} finally {
  socket?.close();
  child.kill("SIGTERM");
}

// Shared by reference intake and selective verification. Never sleep to seek a Deck.
import fs from "node:fs";
import path from "node:path";
import { sleep } from "./edge.mjs";

export async function setupCapture(cdp) {
  await cdp.eval("(" + hideUI.toString() + ")()");
}

function hideUI() {
  if (document.getElementById("dadCaptureRules")) return;
  const style = document.createElement("style");
  style.id = "dadCaptureRules";
  style.dataset.htmlDeckEditorUi = "";
  style.textContent = [
    ".dad-hud, .dad-overview, .dm-top, .dm-side, .dm-bar, #dmFocus, #dmBox,",
    "[data-html-deck-editor-ui]:not(#dadStudio,.dad-shutter,.dad-flash-layer)",
    "{display:none!important}",
    "#dmPick{left:0!important;top:0!important;width:100vw!important;height:100vh!important}",
  ].join(" ");
  document.head.append(style);
  const stage = document.querySelector("deck-stage");
  const rule = document.createElement("style");
  rule.textContent = ".tapzones,.overlay{display:none!important}";
  stage.shadowRoot?.append(rule);
}

export async function photograph(cdp, out, name) {
  await cdp.eval("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))");
  const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
  fs.writeFileSync(path.join(out, name), Buffer.from(shot.data, "base64"));
  return name;
}

export async function captureSegment(cdp, out, page, step, count, times = null) {
  const stats = await cdp.eval("ClickPresenter.getStats().slides");
  if (!stats[page - 1] || step < 0 || step > stats[page - 1].steps)
    throw Error("不存在的页或步进 " + page + ":" + step);
  await setupCapture(cdp);
  const max = await cdp.eval(
    "(async()=>{const m=ClickPresenter.motion;m.seek(" +
      page +
      "," +
      step +
      ",0);" +
      "document.querySelector('deck-stage').setEditorInsets({});await document.fonts.ready;" +
      "await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));return m.inspect().maxFrame})()",
  );
  const slots = times
    ? times.map((t) => Math.round(t * 60))
    : Array.from({ length: count }, (_, i) => Math.round((i * max) / (count - 1)));
  if (slots.some((n) => n < 0 || n > max)) throw Error("采样时间超过本段 " + (max / 60).toFixed(3) + " 秒");
  const frames = [];
  try {
    for (const n of new Set(slots)) {
      const at = await cdp.eval("ClickPresenter.motion.frame(" + n + ").frame");
      if (at !== n) throw Error("帧定位失败 " + at + " / " + n);
      const file = await photograph(cdp, out, "p" + page + "-s" + step + "-f" + n + ".png");
      frames.push({ file, frame: n, time: n / 60 });
    }
    return { kind: "segment", page, step, max, frames, clock: "deck-60fps" };
  } finally {
    await cdp.eval("ClickPresenter.motion.close()");
  }
}

// Local, trusted HTML. A timed screenshot of an arbitrary script is an observation,
// not a frame-exact seek. Use native CSS time or prepareFrame when available.
export async function sampleHTML(cdp, origin, name, out, opts) {
  const url = origin + "/" + encodeURIComponent(name);
  await cdp.send("Fetch.enable", { patterns: [{ urlPattern: "*" }] });
  cdp.ws.addEventListener("message", (ev) => {
    const { method, params } = JSON.parse(String(ev.data));
    if (method !== "Fetch.requestPaused") return;
    const { requestId, request } = params;
    const local = request.url.startsWith(origin + "/") || /^(data|blob):/.test(request.url);
    const action = local
      ? cdp.send("Fetch.continueRequest", { requestId })
      : cdp.send("Fetch.failRequest", { requestId, errorReason: "BlockedByClient" });
    action.catch(() => {});
  });
  await cdp.send("Page.navigate", { url });
  const until = Date.now() + 15000;
  while (
    !(await cdp
      .eval("location.origin===" + JSON.stringify(origin) + " && document.readyState==='complete'")
      .catch(() => false))
  ) {
    if (Date.now() > until) throw Error("HTML 加载超时");
    await sleep(50);
  }
  await cdp.eval("document.fonts.ready.then(()=>true)");
  const metadata = await cdp.eval("(" + describe.toString() + ")(" + opts.page + ")");
  const errors = cdp.events.filter((e) => e.method === "Runtime.exceptionThrown");
  if (errors.length) throw Error("参考页脚本报错 " + errors[0].params.exceptionDetails.text);
  if (metadata.deck) {
    return { ...(await captureSegment(cdp, out, opts.page, opts.step, opts.count, opts.times)), metadata };
  }
  if (opts.page !== 1 || opts.step !== 0) throw Error("仅 Deck 参考支持指定页和步进");
  const clock = metadata.prepare ? "prepareFrame" : metadata.cssOnly ? "web-animations" : "realtime-estimate";
  const frames = [];
  const times =
    opts.times || Array.from({ length: opts.count }, (_, i) => (opts.duration * i) / (opts.count - 1));
  const begin = Date.now();
  for (const time of times) {
    if (metadata.prepare) await cdp.eval("Promise.resolve(window.prepareFrame(" + time + ")).then(()=>true)");
    else if (metadata.cssOnly)
      await cdp.eval("document.getAnimations().forEach(a=>{a.pause();a.currentTime=" + time * 1000 + "})");
    else await sleep(Math.max(0, begin + time * 1000 - Date.now()));
    const actual = clock === "realtime-estimate" ? await cdp.eval("performance.now()/1000") : time;
    const file = await photograph(cdp, out, "html-" + frames.length + ".png");
    frames.push({ file, time: actual });
  }
  return { kind: "html", metadata, clock, frames };
}

function describe(page) {
  const deck = !!window.ClickPresenter?.motion;
  const root = deck ? document.querySelectorAll("deck-stage>section")[page - 1] : document.body;
  if (!root) throw Error("找不到目标页");
  const elements = [...root.querySelectorAll("h1,h2,[data-fx],[data-morph],[data-step]")].slice(0, 32);
  return {
    deck,
    prepare: typeof window.prepareFrame === "function",
    cssOnly: !document.querySelector("script,canvas,video") && document.getAnimations().length > 0,
    title: document.title,
    transition: root.dataset.transition || null,
    elements: elements.map((el) => ({
      tag: el.localName,
      attributes: Object.fromEntries(
        [...el.attributes].filter((a) => /^data-(fx|step|morph)/.test(a.name)).map((a) => [a.name, a.value]),
      ),
      font: getComputedStyle(el).fontFamily,
      size: getComputedStyle(el).fontSize,
    })),
    animations: document
      .getAnimations()
      .slice(0, 20)
      .map((a) => a.effect?.getTiming()),
  };
}

export async function captureTransition(cdp, out, from, to, count) {
  await setupCapture(cdp);
  if (!(await cdp.eval("!!ClickPresenter.transition?.seek"))) throw Error("此工程未装配 V4 转场运行时");
  const seek = (p) => cdp.eval("ClickPresenter.transition.seek(" + from + "," + to + "," + p + ")");
  const frames = [];
  try {
    const meta = await seek(0);
    for (let i = 0; i < count; i++) {
      const progress = i / (count - 1);
      const { time } = await seek(progress);
      const file = await photograph(cdp, out, "t" + from + "-" + to + "-" + i + ".png");
      frames.push({ file, progress, time });
    }
    const mid = Math.floor(count / 2);
    await seek(frames[mid].progress);
    const rewind = await photograph(cdp, out, "t" + from + "-" + to + "-rewind.png");
    return {
      kind: "transition",
      ...meta,
      frames,
      rewind,
      compare: frames[mid].file,
      clock: "deck-transition",
    };
  } finally {
    await cdp.eval("ClickPresenter.transition.finish()");
  }
}

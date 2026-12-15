// Runs inside the same isolated Edge session as verify_deck. No recording of the user's browser.
import fs from "node:fs";
import path from "node:path";

export async function auditMotion(cdp) {
  return cdp.eval("(" + check.toString() + ")()");
}
function check() {
  const motion = window.ClickPresenter?.motion;
  if (!motion) return null;
  const stats = ClickPresenter.getStats();
  const checks = [];
  const mark = () => {
    const slide = document.querySelector("deck-stage > [data-deck-active]");
    const all = slide.querySelectorAll(
      "[data-fx], [data-step], [data-fx] *, [data-dad-draw-progress], svg [stroke-dasharray]",
    );
    return Array.from(all, (el) => [
      el.getAttribute("style"),
      el.textContent,
      el.getAttribute("data-step-shown"),
    ]);
  };
  try {
    motion.open();
    for (const s of stats.slides) {
      for (let step = 0; step <= s.steps; step++) {
        motion.seek(s.index + 1, step, 0);
        const info = motion.inspect();
        const first = JSON.stringify(mark());
        const middle = Math.floor(info.maxFrame * 0.4);
        motion.frame(middle);
        const a = JSON.stringify(mark());
        motion.frame(info.maxFrame);
        const last = JSON.stringify(mark());
        motion.frame(middle);
        const b = JSON.stringify(mark());
        checks.push({
          page: s.index + 1,
          step,
          maxFrame: info.maxFrame,
          repeatable: a === b,
          changed: !info.selector || first !== last,
          positioned: info.page === s.index + 1 && info.step === step && motion.inspect().frame === middle,
        });
      }
    }
    const html = motion.cleanHTML();
    const copy = new DOMParser().parseFromString(html, "text/html");
    const clean =
      !copy.querySelector(
        "#dadStudio,[data-dad-leaving],[data-dad-preview],[data-step-shown],[data-presenter-editing]",
      ) && copy.querySelectorAll("deck-stage > section").length === stats.totalSlides;
    return {
      ok: clean && checks.length > 0 && checks.every((c) => c.repeatable && c.positioned && c.changed),
      clean,
      checks,
    };
  } finally {
    motion.close();
  }
}

export async function captureCue(cdp, file, id, outDir) {
  const request = JSON.parse(fs.readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
  if (request.format !== "dad.motion.notes/1" || !Array.isArray(request.notes))
    throw new Error("需要动效面板导出的 motion-notes.json");
  const note = id ? request.notes.find((n) => n.id === id) : request.notes.at(-1);
  if (!note?.target) throw new Error("在批注文件中找不到目标");
  const deck = await cdp.eval("document.title");
  if (deck !== request.deck) throw new Error("批注与演示标题不一致，已停止定位");
  const state = await cdp.eval("(" + locate.toString() + ")(" + JSON.stringify(note) + ")");
  const screenshot = "motion-cue.png";
  const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
  fs.writeFileSync(path.join(outDir, screenshot), Buffer.from(shot.data, "base64"));
  const matches =
    state.label === note.target.label &&
    state.selector === note.target.selector &&
    state.frame === note.target.frame &&
    JSON.stringify(state.settings) === JSON.stringify(note.target.settings);
  return { id: note.id, screenshot, matches, state, region: note.region };
}

async function locate(note) {
  const motion = window.ClickPresenter?.motion;
  if (!motion) throw new Error("此演示未加载动效面板");
  motion.locate(note);
  const stage = document.querySelector("deck-stage");
  const studio = document.querySelector("#dadStudio");
  // Hide host controls in this temporary capture session while keeping the flash layer.
  for (const el of document.querySelectorAll("[data-html-deck-editor-ui]")) {
    if (el !== studio) el.style.setProperty("display", "none", "important");
  }
  for (const el of studio.querySelectorAll(".dm-top, .dm-side, .dm-bar, #dmFocus, #dmBox")) {
    el.hidden = true;
  }
  Object.assign(studio.querySelector("#dmPick").style, {
    left: "0",
    top: "0",
    width: "100vw",
    height: "100vh",
  });
  stage.setEditorInsets({});
  await document.fonts.ready;
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  return motion.inspect();
}

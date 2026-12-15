// Run against a freshly scaffolded Deck. Replace only the in-memory DOM.
import assert from "node:assert/strict";
import path from "node:path";
import { withBrowser, sleep } from "../scripts/edge.mjs";

await withBrowser(path.resolve(process.argv[2] || "decks/city-shade"), async (cdp, origin) => {
  await cdp.send("Page.navigate", { url: origin + "/index.html" });
  for (let i = 0; i < 100; i++) {
    if (await cdp.eval("!!window.ClickPresenter?.transition").catch(() => false)) break;
    await sleep(100);
  }
  await cdp.eval("document.fonts.ready.then(()=>true)");
  await cdp.eval("(" + fixture.toString() + ")()");
  await sleep(150);
  const check = async (fn) => cdp.eval("(" + fn.toString() + ")()");
  const result = await check(exercise);
  for (const [label, valid] of Object.entries(result)) assert.ok(valid, label);
  for (const key of ["e", "m"]) {
    await cdp.eval("ClickPresenter.transition.seek(1,2,.45)");
    for (const type of ["keyDown", "keyUp"])
      await cdp.send("Input.dispatchKeyEvent", { type, key, code: "Key" + key.toUpperCase() });
    await sleep(100);
    assert.ok(await cdp.eval(key === "e" ? "editor.isActive" : "ClickPresenter.motion.active"), key);
    assert.ok(
      await cdp.eval("!document.querySelector('[data-dad-leaving]') && !ClickPresenter.transition.active"),
      "clean " + key,
    );
    for (const type of ["keyDown", "keyUp"])
      await cdp.send("Input.dispatchKeyEvent", { type, key, code: "Key" + key.toUpperCase() });
    await sleep(100);
  }
  // Compare a genuine white-on-white composite against a clean white stage.
  await cdp.eval(
    "document.head.append(Object.assign(document.createElement('style'),{textContent:'deck-stage{background:black!important}section>*{display:none!important}.dad-hud{display:none!important}'})); ClickPresenter.transition.seek(1,2,0)",
  );
  const pixel = async () =>
    (
      await cdp.send("Page.captureScreenshot", {
        format: "png",
        clip: { x: 600, y: 400, width: 100, height: 100, scale: 1 },
      })
    ).data;
  const base = await pixel();
  await cdp.eval("ClickPresenter.transition.seek(1,2,.5)");
  assert.equal(await pixel(), base, "white midpoint");
  await cdp.send("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-reduced-motion", value: "reduce" }],
  });
  await sleep(120);
  const reduced = await cdp.eval("ClickPresenter.transition.seek(3,4,.4)");
  assert.equal(reduced.mode, "none");
  assert.equal(reduced.duration, 0);
  assert.equal(reduced.morphs, 0);
  assert.ok(!cdp.events.some((e) => e.method === "Runtime.exceptionThrown"), "runtime errors");
  console.log(JSON.stringify({ ...result, editor: true, studio: true, white: true, reduced: true }));
});

function fixture() {
  const stage = document.querySelector("deck-stage");
  ClickPresenter.revealAll();
  stage.innerHTML = ["none", "crossfade", "none", "shutter"]
    .map(
      (mode, i) =>
        '<section class="slide" data-transition="' +
        mode +
        '" style="background:white;z-index:auto">' +
        '<h1 data-morph="title" data-fx="split" style="position:absolute;left:' +
        (90 + 140 * i) +
        'px;top:90px">TEST</h1>' +
        '<div data-morph="stamp" data-fx="stamp" style="position:absolute;left:' +
        (100 + 180 * i) +
        'px;top:420px">PIXEL</div>' +
        "<canvas></canvas></section>",
    )
    .join("");
  for (const canvas of stage.querySelectorAll("canvas")) canvas.getContext("2d").fillRect(0, 0, 10, 10);
}
function exercise() {
  const stage = document.querySelector("deck-stage");
  const [a, b, c, d] = stage.querySelectorAll("section");
  const C = ClickPresenter,
    T = C.transition;
  const state = () =>
    Array.from(
      stage.querySelectorAll("section,section *,.dad-shutter-blade"),
      (el) => el.style.cssText + "|" + el.textContent,
    ).join("\n");
  const clean = () =>
    !document.querySelector("[data-dad-leaving]") &&
    [a, b, c, d].every(
      (el) =>
        el.style.zIndex === "auto" && !el.style.opacity && !el.style.pointerEvents && !el.style.visibility,
    );
  const r = {};
  for (const [from, to, mode] of [
    [1, 2, "crossfade"],
    [2, 1, "crossfade"],
    [2, 3, "none"],
    [3, 4, "shutter"],
    [4, 3, "shutter"],
  ]) {
    const m = T.seek(from, to, 0.37);
    const before = state();
    if (from === 1) {
      r.split = m.morphs === 2 && b.querySelector("h1").children.length === 4;
      r.canvas = !!a.querySelector("canvas").getContext("2d").getImageData(0, 0, 1, 1).data[3];
      r.crossfade = a.style.opacity === "1" && +b.style.opacity > 0 && +b.style.opacity < 1;
    }
    T.seek(from, to, 1);
    T.seek(from, to, 0);
    T.seek(from, to, 0.37);
    r["seek" + from + to] = m.mode === mode && before === state();
    T.finish();
    r["restore" + from + to] = clean() && b.querySelector("h1").childElementCount === 0;
  }
  T.seek(1, 2, 0.22);
  const doc = new DOMParser().parseFromString(C.motion.cleanHTML(), "text/html");
  r.export =
    clean() &&
    !doc.querySelector("[data-dad-leaving],[data-dad-preview],#dadStudio") &&
    [...doc.querySelectorAll("deck-stage>section")].every((s) => !s.style.opacity && !s.style.visibility);
  T.seek(1, 2, 0.21);
  C.next();
  C.prev();
  C.prev();
  C.next();
  T.finish();
  r.rapid = clean() && stage.index === 1;
  a.style.setProperty("display", "none", "important");
  r.fallback = T.seek(1, 2, 0.6).mode === "none";
  T.finish();
  a.style.removeProperty("display");
  return r;
}

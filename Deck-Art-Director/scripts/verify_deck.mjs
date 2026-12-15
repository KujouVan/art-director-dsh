/**
 * 零依赖本机 Edge/Chrome 无头浏览器视觉验收器（Node 24 原生 fetch + WebSocket + CDP）
 * 用法：node verify_deck.mjs <deck_dir> [--out <verify_dir>]
 */
import { auditMotion, captureCue } from "./motion_checks.mjs";
import { captureSegment, captureTransition } from "./frames.mjs";
import fs from "node:fs";
import path from "node:path";
import { withBrowser, sleep } from "./edge.mjs";

async function main() {
  const args = process.argv.slice(2);
  if (!args[0]) {
    console.error("Usage: node verify_deck.mjs <deck_dir> [--out <verify_dir>]");
    process.exit(2);
  }
  const arg = (name) => (args.includes(name) ? args[args.indexOf(name) + 1] : null);
  const cueFile = arg("--cue");
  const deckDir = path.resolve(args[0]);
  const outIdx = args.indexOf("--out");
  const verifyDir =
    outIdx >= 0 && args[outIdx + 1] ? path.resolve(args[outIdx + 1]) : path.join(deckDir, "verify");
  const slidesOut = path.join(verifyDir, "slides");
  fs.mkdirSync(slidesOut, { recursive: true });

  await withBrowser(deckDir, async (cdp, origin, browserPath) => {
    // 1. 验收所有页终态（?verify=all）
    const baseUrl = `${origin}/index.html`;
    await cdp.send("Page.navigate", { url: `${baseUrl}?verify=all` });
    const waitReady = async () => {
      const deadline = Date.now() + 30000;
      while (Date.now() < deadline) {
        await sleep(100);
        if (
          await cdp
            .eval(
              "document.readyState==='complete' && !!window.ClickPresenter && !!document.querySelector('deck-stage')",
            )
            .catch(() => false)
        ) {
          await cdp.eval("document.fonts.ready.then(()=>true)");
          return;
        }
      }
      throw new Error("演示加载超时，请检查 runtime 和 index.html");
    };
    await waitReady();

    await cdp.eval(`(async () => {
      if (document.fonts && document.fonts.ready) await document.fonts.ready;
      const imgs = Array.from(document.querySelectorAll('img'));
      await Promise.all(imgs.map(img => img.complete ? null : new Promise(r => { img.onload = r; img.onerror = r; })));
      return true;
    })()`);
    await sleep(400);

    const meta = await cdp.eval(`(() => {
      const stage = document.querySelector('deck-stage#deckStage, deck-stage');
      const slides = stage ? Array.from(stage.children).filter(el => !['TEMPLATE','SCRIPT','STYLE'].includes(el.tagName)) : [];
      const fonts = Array.from(document.fonts || []).map(f => ({ family: f.family, weight: f.weight, status: f.status }));
      return {
        title: document.title,
        slideCount: slides.length,
        hasEditor: Boolean(window.editor && window.HtmlDeckEditor),
        hasClickPresenter: Boolean(window.ClickPresenter),
        presenterStats: window.ClickPresenter ? window.ClickPresenter.getStats() : null,
        fonts,
      };
    })()`);

    const slideReports = [];
    for (let i = 0; i < meta.slideCount; i++) {
      await cdp.eval(`(() => {
        const stage = document.querySelector('deck-stage#deckStage, deck-stage');
        if (stage && typeof stage.goTo === 'function') stage.goTo(${i});
        if (window.ClickPresenter) window.ClickPresenter.revealAll(${i});
        const overlay = stage?.shadowRoot?.querySelector('.overlay');
        if (overlay) overlay.removeAttribute('data-visible');
        document.querySelector('.dad-hud')?.removeAttribute('data-visible');
      })()`);
      await sleep(650);

      const audit = await cdp.eval(`(() => {
        const stage = document.querySelector('deck-stage#deckStage, deck-stage');
        const slides = Array.from(stage.children).filter(el => !['TEMPLATE','SCRIPT','STYLE'].includes(el.tagName));
        const slide = slides[${i}];
        const sr = slide.getBoundingClientRect();
        const brokenImages = [];
        slide.querySelectorAll('img').forEach(img => {
          if (!img.complete || img.naturalWidth === 0) {
            brokenImages.push(img.getAttribute('src') || '(no src)');
          }
        });
        const overflowText = [];
        const outOfBounds = [];
        slide.querySelectorAll('*').forEach(el => {
          if (el.closest('[data-allow-bleed], svg')) return;
          if (el.hasAttribute('data-allow-bleed')) return;
          const cs = getComputedStyle(el);
          if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) === 0) return;
          const txt = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join('');
          if (!txt) return;
          const r = el.getBoundingClientRect();
          if (r.width === 0 || r.height === 0) return;
          if (el.scrollHeight > el.clientHeight + 6 && cs.overflowY !== 'visible') {
            overflowText.push({ text: txt.slice(0, 36), scrollH: el.scrollHeight, clientH: el.clientHeight });
          }
          if (r.left < sr.left - 8 || r.top < sr.top - 8 || r.right > sr.right + 8 || r.bottom > sr.bottom + 8) {
            outOfBounds.push({
              text: txt.slice(0, 36),
              rect: { l: Math.round(r.left - sr.left), t: Math.round(r.top - sr.top), r: Math.round(r.right - sr.left), b: Math.round(r.bottom - sr.top) }
            });
          }
        });
        return {
          index: ${i + 1},
          label: slide.getAttribute('data-label') || slide.getAttribute('data-screen-label') || ('Slide ' + ${i + 1}),
          brokenImages,
          overflowText: overflowText.slice(0, 8),
          outOfBounds: outOfBounds.slice(0, 8),
          stepCount: new Set(Array.from(slide.querySelectorAll('[data-step]')).map(e => e.getAttribute('data-step'))).size,
          morphIds: Array.from(slide.querySelectorAll('[data-morph]')).map(e => e.getAttribute('data-morph')),
        };
      })()`);

      const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
      const fileName = `slide-${String(i + 1).padStart(2, "0")}.png`;
      const outPath = path.join(slidesOut, fileName);
      fs.writeFileSync(outPath, Buffer.from(shot.data, "base64"));
      audit.screenshot = path.relative(verifyDir, outPath).replace(/\\/g, "/");
      slideReports.push(audit);
    }

    // Drive the real keyboard handlers. Do not assume all decks have one step on page one.
    await cdp.send("Page.navigate", { url: baseUrl });
    await waitReady();
    await sleep(800);
    const press = async (key, code) => {
      for (const type of ["keyDown", "keyUp"]) await cdp.send("Input.dispatchKeyEvent", { type, key, code });
      await cdp.eval("new Promise(r=>{ requestAnimationFrame(()=>r(true)); setTimeout(()=>r(false),300); })");
    };
    const readState = () =>
      cdp.eval(`({
      slide: document.querySelector("deck-stage").index,
      shown: document.querySelectorAll("section.slide.active [data-step-shown='true']").length
    })`);
    const before = await readState();
    const initial = slideReports[before.slide];
    const hasGsap = await cdp.eval("!!(window.gsap && window.ClickPresenter?.hasGsap)");
    if (initial?.stepCount) await press("ArrowRight", "ArrowRight");
    const after = await readState();
    if (initial && slideReports.length > before.slide + 1) {
      await cdp.eval("ClickPresenter.revealAll(" + before.slide + ")");
      await press("ArrowRight", "ArrowRight");
    }
    const nav = await readState();
    const morphPlaying = await cdp.eval(
      "!!window.gsap && [...document.querySelectorAll('section.active [data-morph]')].some(el=>gsap.getTweensOf(el).some(t=>t.vars.data==='dad-transition'))",
    );
    await press("e", "KeyE");
    const editorToggled = await cdp.eval("!!window.editor?.isActive");
    if (editorToggled) await press("e", "KeyE");
    const editorClosed = await cdp.eval("!window.editor?.isActive");
    const interaction = {
      hasGsap,
      beforeSlide: before.slide,
      beforeShown: before.shown,
      afterSlide: after.slide,
      afterShown: after.shown,
      slideAfterNav: nav.slide,
      morphPlaying,
      editorToggled,
      editorClosed,
    };
    await sleep(350);
    const version = await cdp.eval("window.ClickPresenter?.version || ''");
    const v3 = parseInt(version, 10) >= 3;
    const motion = await auditMotion(cdp);
    const cue = cueFile ? await captureCue(cdp, cueFile, arg("--note-id"), verifyDir) : null;
    const interactiveOk = Boolean(
      initial &&
      editorToggled &&
      editorClosed &&
      (!initial.stepCount || (after.slide === before.slide && after.shown > before.shown)) &&
      nav.slide === Math.min(before.slide + 1, slideReports.length - 1) &&
      (!v3 || (hasGsap && motion?.ok)),
    );

    if (cue && arg("--samples")) await cdp.eval("ClickPresenter.motion.close()");
    const samples = [];
    for (const opt of JSON.parse(arg("--samples") || "[]")) {
      const [a, b] = opt.pair;
      const sample =
        opt.kind === "segment"
          ? await captureSegment(cdp, verifyDir, a, b, opt.count)
          : await captureTransition(cdp, verifyDir, a, b, opt.count);
      samples.push(sample);
    }
    const consoleErrors = cdp.events
      .filter(
        (e) =>
          e.method === "Runtime.exceptionThrown" ||
          (e.method === "Runtime.consoleAPICalled" && e.params?.type === "error"),
      )
      .map((e) =>
        e.method === "Runtime.exceptionThrown"
          ? e.params?.exceptionDetails?.exception?.description ||
            e.params?.exceptionDetails?.text ||
            "Exception"
          : (e.params?.args || []).map((a) => a.value ?? a.description ?? "").join(" "),
      );

    const report = {
      ok:
        interactiveOk &&
        !meta.fonts.some((f) => f.status === "error") &&
        consoleErrors.length === 0 &&
        slideReports.every(
          (s) => s.brokenImages.length === 0 && s.overflowText.length === 0 && s.outOfBounds.length === 0,
        ),
      deckDir,
      browser: browserPath,
      title: meta.title,
      slideCount: meta.slideCount,
      hasEditor: meta.hasEditor,
      hasClickPresenter: meta.hasClickPresenter,
      loadedFonts: meta.fonts.filter((f) => f.status === "loaded").map((f) => `${f.family}:${f.weight}`),
      failedFonts: meta.fonts.filter((f) => f.status === "error").map((f) => `${f.family}:${f.weight}`),
      interaction,
      motion,
      cue,
      samples,
      consoleErrors,
      slides: slideReports,
    };

    const reportPath = path.join(verifyDir, "verify-report.json");
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2), "utf-8");
    console.log(JSON.stringify(report, null, 2));
  });
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

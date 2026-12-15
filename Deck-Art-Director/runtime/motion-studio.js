/* 分段动效面板。预览状态不写入正文，只有手动调整的参数进入 HTML。 */
(() => {
  const fps = 60;
  const { textPresets, effects, eases, limits, attrs, entries, makeClip, clamp, validate } =
    window.DeckMotion;
  const icon = (paths) =>
    '<svg viewBox="0 0 24 24" aria-hidden="true" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="' +
    paths +
    '"/></svg>';
  const playIcon = icon("M7 4L20 12L7 20Z"),
    pauseIcon = icon("M8 5V19M16 5V19");
  // Anchor registers the E shortcut on window during its DOMContentLoaded mount.
  // Keep that shortcut out of the preview dialog, including its keyup fallback.
  function shieldPreview(event) {
    if (event.key.toLowerCase() === "e" && document.querySelector("#dmGallery[open]")) {
      event.stopImmediatePropagation();
    }
  }
  window.addEventListener("keydown", shieldPreview, true);
  window.addEventListener("keyup", shieldPreview, true);
  function mount(host) {
    const { stage, getSlides, currentSlide, getStepGroups } = host;
    const root = document.createElement("div");
    root.id = "dadStudio";
    root.setAttribute("data-html-deck-editor-ui", "");
    root.setAttribute("role", "region");
    root.setAttribute("aria-label", "动效编辑");
    root.hidden = true;
    root.innerHTML = `
      <div class="dm-top">
        <strong>${icon("M3 7L9 3L15 7L9 11ZM9 11L15 7L21 11L15 15ZM3 15L9 11L15 15L9 19Z")} 动效</strong>
        <select id="dmPage" aria-label="页面"></select>
        <select id="dmStep" aria-label="步进"></select>
        <button id="dmSave">保存 HTML</button>
        <button id="dmClose" title="退出动效 (M / Esc)" aria-label="退出动效">${icon("M6 6L18 18M18 6L6 18")}</button>
      </div>
      <div id="dmPick" aria-label="单击选中动效，拖拽框选批注"><div id="dmFocus"></div><div id="dmBox"></div></div>
      <aside class="dm-side">
        <div class="dm-section">
          <div class="dm-line"><b>动效参数</b><button id="dmUndo">撤销</button></div>
          <select id="dmTarget" aria-label="目标元素"></select>
          <button id="dmBrowse" aria-haspopup="dialog" hidden>
            ${icon("M3 7V4H16V7 M9.5 4V19 M6 19H13 M16 12L21 15L16 18Z")} 文字预设
            <span>预览 ${Object.keys(textPresets).length} 种效果</span>
          </button>
          <div id="dmParams">
            <label>效果<select id="dmFx"></select></label>
            <label>缓动<select id="dmEase"></select></label>
            <div id="dmSliders"></div>
          </div>
          <p id="dmHint"></p>
        </div>
        <div class="dm-section">
          <div class="dm-line"><b>帧批注</b><button id="dmClearBox">取消框选</button></div>
          <p id="dmMeta"></p>
          <textarea id="dmNote" maxlength="2000" rows="2" placeholder="例如，让标题晚 0.2 秒出现" aria-label="修改意见"></textarea>
          <div class="dm-line dm-actions"><button id="dmAdd">添加批注</button><button id="dmImport">应用 AI 修改</button></div>
          <div id="dmList"></div>
          <div class="dm-line dm-actions" id="dmDelivery"><button id="dmCopy">复制给 AI</button><button id="dmExport">导出批注</button></div>
          <div id="dmChanges" hidden>
            <textarea id="dmJson" rows="4" placeholder="粘贴 Agent 返回的参数 JSON" aria-label="粘贴参数修改"></textarea>
            <div class="dm-line dm-actions"><button id="dmApply">应用并重播</button><button id="dmCancel">取消</button></div>
          </div>
          <p id="dmStatus" aria-live="polite"></p>
        </div>
      </aside>
      <dialog id="dmGallery" aria-labelledby="dmGalleryTitle">
        <header><b id="dmGalleryTitle">文字动效预设</b><button id="dmDismiss" aria-label="关闭预览">${icon("M6 6L18 18M18 6L6 18")}</button></header>
        <div class="dm-gallery-body">
          <div id="dmChoices" aria-label="选择预设"></div>
          <div class="dm-preview">
            <div id="dmPreviewWindow">
              <div id="dmSample"></div>
              <div class="dm-preview-controls">
                <button id="dmPreviewToggle" aria-label="播放或暂停预设"></button>
                <input id="dmPreviewTime" type="range" min="0" step="1" aria-label="预设预览帧">
                <output id="dmPreviewSeconds"></output>
              </div>
            </div>
            <div class="dm-preset-title"><b id="dmPresetName"></b><code id="dmPresetKey"></code></div>
            <p id="dmPresetAbout"></p>
            <div class="dm-preset-actions">
              <button id="dmRepeat">${icon("M4 10A8 8 0 1 1 5 17M4 4V10H10")} 重播</button>
              <button id="dmUse">应用预设</button>
            </div>
          </div>
        </div>
      </dialog>
      <div class="dm-bar">
        <div class="dm-transport">
          <button id="dmReplay" title="从头重播 (P)" aria-label="重播">${icon("M4 10A8 8 0 1 1 5 17M4 4V10H10")}</button>
          <button id="dmPrev" title="上一帧 (←)" aria-label="上一帧">${icon("M5 5V19M18 5L8 12L18 19Z")}</button>
          <button id="dmPlay" title="播放或暂停 (空格)" aria-label="播放或暂停">${playIcon}</button>
          <button id="dmNext" title="下一帧 (→)" aria-label="下一帧">${icon("M19 5V19M6 5L16 12L6 19Z")}</button>
          <output id="dmTime"></output><span id="dmLength"></span>
          <span class="dm-fps">60 fps</span>
        </div>
        <div id="dmTrack">
          <div id="dmTicks"></div><div id="dmClip"></div><div id="dmMarks"></div><i id="dmCursor"></i>
          <input id="dmSeek" type="range" min="0" step="1" aria-label="当前帧">
        </div>
      </div>`;
    document.body.append(root);
    root.tabIndex = -1;
    const $ = (id) => root.querySelector("#dm" + id);
    const pick = $("Pick"),
      side = root.querySelector(".dm-side"),
      bar = root.querySelector(".dm-bar");
    let active = false,
      step = 0,
      selected = 0,
      items = [],
      clip = null,
      frame = 0,
      total = 1,
      player = 0,
      region = null;
    let cssAnimations = [],
      origin = null,
      changed = false,
      impact = null;
    const dirty = new Map();
    function updateDirty() {
      changed = dirty.size > 0;
      $("Save").textContent = changed ? "保存 HTML ·" : "保存 HTML";
    }
    function saved() {
      dirty.clear();
      updateDirty();
    }
    if (window.editor?.markSourceSaved) {
      const original = window.editor.markSourceSaved.bind(window.editor);
      window.editor.markSourceSaved = (...args) => {
        const result = original(...args);
        saved();
        return result;
      };
    }
    const history = [];
    const storeKey = "dad.motion.v1:" + location.pathname + ":" + document.title;
    let notes = [];
    try {
      const saved = JSON.parse(localStorage.getItem(storeKey) || "[]");
      if (Array.isArray(saved)) notes = saved.filter((n) => n && typeof n.text === "string" && n.target);
    } catch {}
    const status = (msg) => {
      $("Status").textContent = msg;
    };
    const fill = (el, pairs, value) => {
      el.replaceChildren(...pairs.map(([v, s]) => new Option(s, String(v))));
      el.value = String(value);
    };
    const time = () => frame / fps;
    const labelStep = (n) => (n ? "第 " + n + " 步" : "开场");
    const target = () => items[selected];
    const size = () => ({ w: stage.designWidth || 1920, h: stage.designHeight || 1080 });
    const notify = (name, detail) =>
      currentSlide().dispatchEvent(new CustomEvent("dad:" + name, { bubbles: true, detail }));
    const patchKeys = Object.keys(attrs);
    const snapshot = (el) => Object.fromEntries(patchKeys.map((k) => [k, el.getAttribute(attrs[k])]));
    function restore(el, values) {
      for (const k of patchKeys) {
        if (values[k] === null) el.removeAttribute(attrs[k]);
        else el.setAttribute(attrs[k], values[k]);
      }
    }
    function describe(el, slide) {
      const path = [];
      for (let node = el; node && node !== slide; node = node.parentElement) {
        path.unshift(
          node.localName + ":nth-child(" + ([...node.parentElement.children].indexOf(node) + 1) + ")",
        );
      }
      return path.join(" > ");
    }
    function keyFor(el, slide) {
      return el.id ? "#" + CSS.escape(el.id) : describe(el, slide);
    }
    function ref() {
      const item = target();
      return {
        page: stage.index + 1,
        step,
        frame,
        fps,
        seconds: +time().toFixed(6),
        slide: currentSlide().dataset.label || "",
        selector: item?.selector || "",
        label: item?.label || "整页",
        settings: item ? { ...item.p } : null,
        allowedEffects: item?.allowed || [],
      };
    }
    // Keep working state outside the upper editor. Its clean HTML exporter is also used by E.
    if (window.editor?.cleanCloneForExport) {
      const clean = window.editor.cleanCloneForExport.bind(window.editor);
      window.editor.cleanCloneForExport = (clone, options) => {
        clean(clone, options);
        const stageCopy = clone.querySelector("deck-stage");
        if (!stageCopy) return;
        for (const a of ["data-presenter-editing", "data-dad-preview"]) stageCopy.removeAttribute(a);
        stageCopy
          .querySelectorAll("[data-dad-leaving]")
          .forEach((el) => el.removeAttribute("data-dad-leaving"));
        stageCopy
          .querySelectorAll("[data-step-shown]")
          .forEach((el) => el.removeAttribute("data-step-shown"));
        stageCopy.querySelectorAll("[data-dad-draw-progress]").forEach((el) => {
          for (const prop of ["stroke-dasharray", "stroke-dashoffset", "stroke-miterlimit"])
            el.style.removeProperty(prop);
        });
      };
    }
    function cleanHTML() {
      if (!window.editor?.buildExportHtml) throw new Error("当前演示没有加载 HTML 编辑器");
      pause();
      const saved = frame;
      const show = active;
      if (show) release();
      try {
        return window.editor.buildExportHtml();
      } finally {
        if (show) build(saved, selected);
      }
    }
    function save() {
      try {
        window.editor.downloadText(cleanHTML(), "index.html", "text/html;charset=utf-8");
        saved();
        status("已下载 HTML。放回原演示目录即可使用，批注单独保存。");
      } catch (e) {
        status(e.message);
      }
    }

    function layout() {
      if (!active) return;
      const compact = matchMedia("(max-width:760px)").matches;
      const top = root.querySelector(".dm-top").offsetHeight;
      stage.setEditorInsets({
        top: top + 8,
        right: compact ? 0 : side.offsetWidth + 12,
        bottom: bar.offsetHeight + (compact ? side.offsetHeight : 0) + 8,
      });
      const r = currentSlide().getBoundingClientRect();
      Object.assign(pick.style, {
        top: r.top + "px",
        left: r.left + "px",
        width: r.width + "px",
        height: r.height + "px",
      });
      drawSelection();
    }
    function place(el, box) {
      el.hidden = !box;
      if (!box) return;
      const { w, h } = size();
      Object.assign(el.style, {
        left: (100 * box.x) / w + "%",
        top: (100 * box.y) / h + "%",
        width: (100 * box.w) / w + "%",
        height: (100 * box.h) / h + "%",
      });
    }
    function bounds(el) {
      const rect = el.getBoundingClientRect(),
        s = pick.getBoundingClientRect(),
        { w, h } = size();
      return {
        x: Math.round(((rect.left - s.left) * w) / s.width),
        y: Math.round(((rect.top - s.top) * h) / s.height),
        w: Math.round((rect.width * w) / s.width),
        h: Math.round((rect.height * h) / s.height),
      };
    }
    function drawSelection() {
      const el = target()?.el;
      place($("Focus"), !player && !region && el ? bounds(el) : null);
      place($("Box"), region);
      $("ClearBox").hidden = !region;
    }
    function seek(n) {
      if (!clip) return;
      frame = clamp(Math.round(n), 0, total);
      const t = time();
      clip.seek(t);
      for (const { animation } of cssAnimations) animation.currentTime = t * 1000;
      notify("frame", { slideIndex: stage.index, step, time: t, frame, fps });
      if (impact) {
        const x = Math.max(0, 1 - t / 0.52);
        const k = t >= 0.34 ? 0 : 1 - window.gsap.parseEase("elastic.out(1.6, 0.35)")(t / 0.34);
        const ratio = pick.clientWidth / size().w;
        pick.style.setProperty("--dm-impact", impact);
        pick.style.setProperty("--dm-amount", String(0.92 * x ** 4));
        currentSlide().style.translate = -7 * k + "px " + 4 * k + "px";
        pick.style.translate = -7 * k * ratio + "px " + 4 * k * ratio + "px";
      }
      $("Seek").value = frame;
      $("Time").textContent = t.toFixed(3) + " s";
      $("Length").textContent = "/ " + (total / fps).toFixed(3) + " s  ·  " + frame + " / " + total + " 帧";
      $("Cursor").style.left = (100 * frame) / total + "%";
      $("Meta").textContent =
        labelStep(step) +
        " · " +
        frame +
        " 帧" +
        (region
          ? " · 框选 " + region.w + " × " + region.h
          : " · " + (target()?.label.slice(0, 12) || "整页"));
      drawSelection();
    }
    function pause() {
      cancelAnimationFrame(player);
      player = 0;
      $("Play").innerHTML = playIcon;
      if (active && clip) drawSelection();
    }
    function play(restart = false) {
      pause();
      if (restart || frame === total) seek(0);
      const start = performance.now() - time() * 1000;
      $("Play").innerHTML = pauseIcon;
      function tick(now) {
        const f = Math.floor(((now - start) * fps) / 1000);
        if (f !== frame) seek(f);
        if (frame >= total) pause();
        else player = requestAnimationFrame(tick);
      }
      player = requestAnimationFrame(tick);
    }
    let originalTranslate = "";
    function release() {
      pause();
      clip?.dispose();
      if (impact) {
        pick.style.removeProperty("--dm-impact");
        pick.style.removeProperty("--dm-amount");
        pick.style.removeProperty("translate");
        currentSlide().style.translate = originalTranslate;
        impact = null;
      }
      clip = null;
    }
    function restoreCSS() {
      for (const { animation, initial, running } of cssAnimations) {
        animation.currentTime = initial;
        if (running) animation.play();
      }
      cssAnimations = [];
    }
    function segment(page, number, at = null, index = null) {
      release();
      restoreCSS();
      const slides = getSlides();
      const dest = clamp(page, 1, slides.length);
      if (stage.index !== dest - 1) stage.goTo(dest - 1);
      const groups = getStepGroups(currentSlide());
      step = clamp(number, 0, groups.length);
      region = null;
      host.setStep(step);
      fill(
        $("Page"),
        slides.map((s, i) => [i + 1, i + 1 + " / " + slides.length + "  " + (s.dataset.label || "")]),
        dest,
      );
      fill(
        $("Step"),
        Array.from({ length: groups.length + 1 }, (_, i) => [i, labelStep(i)]),
        step,
      );
      cssAnimations = currentSlide()
        .getAnimations({ subtree: true })
        .filter((a) => a instanceof CSSAnimation)
        .map((animation) => {
          const state = {
            animation,
            initial: animation.currentTime,
            running: animation.playState === "running",
          };
          animation.pause();
          return state;
        });
      layout();
      build(at, index);
      status("");
    }
    function build(at = frame, index = selected) {
      release();
      const slide = currentSlide();
      items = entries(slide, getStepGroups(slide), step);
      items.forEach((i) => {
        i.selector = keyFor(i.el, slide);
        const text = i.el.textContent.trim();
        const hasChildEffect = i.el.querySelector("[data-step], [data-fx]");
        // Read before creating any transient SplitText wrappers or decoded glyphs.
        i.text = text.replace(/\s+/g, " ");
        i.canTypeset =
          !!text &&
          !hasChildEffect &&
          !(i.el instanceof SVGElement) &&
          !i.el.querySelector(
            "svg, img, canvas, video, audio, input, textarea, button, [contenteditable=true]",
          );
        i.allowed = Object.keys(effects).filter((fx) => {
          if (fx === i.p.fx) return true;
          if (Object.hasOwn(textPresets, fx)) return i.canTypeset;
          if (fx === "count") return /\d/.test(text) && !hasChildEffect;
          if (fx === "draw") return !!(i.el instanceof SVGElement || i.el.querySelector("svg"));
          return true;
        });
      });
      if (index === null) index = items.findIndex((i) => i.el.matches("h1,h2,h3,[data-title]"));
      selected = clamp(index, 0, Math.max(0, items.length - 1));
      fill(
        $("Target"),
        items.length ? items.map((it, i) => [i, i + 1 + "   " + it.label]) : [[0, "整页"]],
        selected,
      );
      clip = makeClip(items);
      originalTranslate = slide.style.translate;
      const timing = { step, slideIndex: stage.index, duration: clip.duration };
      notify("duration", timing);
      if (timing.flashColor && !matchMedia("(prefers-reduced-motion: reduce)").matches)
        impact = timing.flashColor;
      total = Math.max(1, Math.ceil((timing.duration || 1) * fps - 1e-7));
      $("Seek").max = total;
      refreshControls();
      seek(at === null ? total : at);
    }
    function refreshControls() {
      const item = target();
      $("Target").disabled = !item;
      $("Params").hidden = !item;
      $("Browse").hidden = !item?.canTypeset;
      $("Undo").disabled = !history.length;
      $("Hint").textContent = item
        ? "单击画面选中本段元素，拖拽框选区域。"
        : "本段没有可调元素。可以框选画面留批注。";
      $("Clip").hidden = !item;
      if (item) {
        const { p } = item;
        fill(
          $("Fx"),
          item.allowed.map((k) => [k, effects[k][0]]),
          p.fx,
        );
        fill($("Ease"), Object.entries(eases), p.ease);
        for (const key of Object.keys(limits)) {
          const group = $(key);
          group.hidden = ["distance", "blur"].includes(key) && !effects[p.fx][key === "distance" ? 3 : 4];
          for (const input of group.querySelectorAll("input")) {
            input.value = p[key];
          }
        }
        const start = (p.delay * fps) / total;
        $("Clip").style.left = start * 100 + "%";
        $("Clip").style.width = Math.min(1 - start, (p.duration * fps) / total) * 100 + "%";
      }
      const ticks = $("Ticks");
      ticks.replaceChildren();
      for (let i = 0; i <= 5; i++) {
        const mark = document.createElement("span");
        mark.textContent = ((total * i) / 5 / fps).toFixed(2);
        ticks.append(mark);
      }
      drawMarks();
    }
    function change(patch) {
      const it = target();
      if (!it) throw new Error("这段没有可修改的元素");
      validate(patch);
      const fx = patch.fx || it.p.fx;
      if (!it.allowed.includes(fx)) throw new Error("所选元素不支持这个效果");
      if (("distance" in patch && !effects[fx][3]) || ("blur" in patch && !effects[fx][4]))
        throw new Error("当前效果不支持这项位移或模糊设置");
      const el = it.el;
      const before = snapshot(el);
      release();
      if (patch.fx && patch.fx !== it.p.fx) {
        for (const k of ["distance", "blur", "ease", "duration"]) el.removeAttribute(attrs[k]);
      }
      for (const [k, v] of Object.entries(patch)) el.setAttribute(attrs[k], v);
      try {
        build();
      } catch (e) {
        restore(el, before);
        build();
        throw e;
      }
      history.push({ el, before, page: stage.index + 1, step, selected, frame });
      if (history.length > 100) history.shift();
      if (!dirty.has(el)) dirty.set(el, before);
      if (JSON.stringify(snapshot(el)) === JSON.stringify(dirty.get(el))) dirty.delete(el);
      updateDirty();
      $("Undo").disabled = false;
      status("调整已生效，保存 HTML 后可在其他设备放映。");
    }
    function undo() {
      const record = history.pop();
      if (!record) return;
      release();
      if (!dirty.has(record.el)) dirty.set(record.el, snapshot(record.el));
      restore(record.el, record.before);
      if (JSON.stringify(record.before) === JSON.stringify(dirty.get(record.el))) dirty.delete(record.el);
      updateDirty();
      segment(record.page, record.step, record.frame, record.selected);
      status("已撤销上一次调整");
    }

    function drawMarks() {
      const marks = $("Marks");
      marks.replaceChildren();
      for (const note of notes) {
        if (note.target.page !== stage.index + 1 || note.target.step !== step) continue;
        const tick = document.createElement("i");
        tick.style.left = 100 * clamp(note.target.frame / total, 0, 1) + "%";
        marks.append(tick);
      }
    }
    function drawNotes() {
      const list = $("List");
      list.replaceChildren();
      $("Delivery").hidden = !notes.length;
      for (const note of notes) {
        const row = document.createElement("div");
        row.className = "dm-line";
        const jump = document.createElement("button"),
          remove = document.createElement("button");
        const t = note.target;
        jump.textContent = t.page + " 页 · " + labelStep(t.step) + " · " + t.frame + " 帧  " + note.text;
        jump.title = note.text;
        jump.onclick = () => safe(() => locate(t, note.region));
        remove.innerHTML = icon("M7 7L17 17M17 7L7 17");
        remove.title = "删除批注";
        remove.onclick = () => {
          notes = notes.filter((n) => n !== note);
          saveNotes();
        };
        row.append(jump, remove);
        list.append(row);
      }
      drawMarks();
    }
    function saveNotes() {
      drawNotes();
      try {
        localStorage.setItem(storeKey, JSON.stringify(notes));
        status("批注已保存在本机，可复制给 Agent。");
      } catch {
        status("浏览器无法保存批注，请先导出。");
      }
    }
    function addNote() {
      pause();
      const text = $("Note").value.trim();
      if (!text) {
        status("请写下希望调整的地方");
        $("Note").focus();
        return;
      }
      const note = {
        id: Date.now().toString(36),
        text,
        target: ref(),
        region: region || null,
        elementBounds: target() ? bounds(target().el) : null,
      };
      notes.push(note);
      $("Note").value = "";
      saveNotes();
      return note;
    }
    function handoff() {
      return {
        format: "dad.motion.notes/1",
        deck: document.title,
        source:
          location.protocol === "file:"
            ? decodeURI(location.pathname).replace(/^\/([a-z]:\/)/i, "$1")
            : location.pathname,
        canvas: size(),
        notes,
        limits,
        eases: Object.keys(eases),
        effects: Object.keys(effects),
        textPresets: Object.fromEntries(Object.entries(textPresets).map(([id, p]) => [id, p[0]])),
        instruction:
          '仅处理批注所指的动效。用 python scripts/verify_deck.py <演示目录> --cue <批注文件> --out <临时目录> 还原最后一条批注（可加 --note-id）。按需返回一条 JSON，格式为 {"id":"对应批注 id","changes":{"delay":0.25}}。支持 duration / delay 秒、distance / blur 像素、ease 和 fx。涉及布局或自定义绘制时局部改源文件并重新验收，不要重写整份演示。',
      };
    }
    function locate(t, box) {
      if (
        !Number.isInteger(t.page) ||
        !Number.isInteger(t.step) ||
        t.page < 1 ||
        t.page > getSlides().length ||
        t.step < 0
      )
        throw new Error("页面或步进无效");
      const slide = getSlides()[t.page - 1],
        groups = getStepGroups(slide);
      if (t.step > groups.length || (t.slide && slide.dataset.label !== t.slide))
        throw new Error("原页面或步进已改变，请重新批注");
      const candidates = entries(slide, groups, t.step);
      const index = candidates.findIndex((i) => keyFor(i.el, slide) === t.selector);
      if (t.selector && index < 0) throw new Error("找不到原批注元素，请重新选择");
      const f = t.fps ? Math.round((t.frame * fps) / t.fps) : t.frame;
      if (!Number.isFinite(f)) throw new Error("帧位置无效");
      segment(t.page, t.step, f, index);
      region = box || null;
      seek(f);
    }
    function apply(input) {
      const patch = typeof input === "string" ? JSON.parse(input) : input;
      const note = notes.find((n) => n.id === patch?.id);
      if (!note || !note.target.selector) throw new Error("请使用当前演示中指向具体元素的批注 ID");
      validate(patch.changes);
      locate(note.target, note.region);
      const it = target();
      if (it.label !== note.target.label || JSON.stringify(it.p) !== JSON.stringify(note.target.settings))
        throw new Error("目标或参数已改变，未覆盖现有调整。请重新批注。");
      change(patch.changes);
      $("Changes").hidden = true;
      $("Json").value = "";
      status("已应用至 " + it.label.slice(0, 16) + "，可撤销。");
      play(true);
    }
    function safe(action) {
      try {
        return action();
      } catch (e) {
        status(e instanceof SyntaxError ? "请粘贴有效的 JSON 对象" : e.message);
      }
    }
    function open() {
      if (active || host.isEditing()) return;
      const elapsed = host.enter();
      active = true;
      stage.setAttribute("data-dad-preview", "");
      root.hidden = false;
      drawNotes();
      segment(stage.index + 1, host.getStep(), elapsed === null ? null : Math.round(elapsed * fps));
      root.querySelector(".dm-side").scrollTop = 0;
      root.focus({ preventScroll: true });
    }
    function close() {
      if (!active) return;
      dismissGallery();
      release();
      restoreCSS();
      notify("frameend", { step, slideIndex: stage.index });
      active = false;
      root.hidden = true;
      stage.removeAttribute("data-dad-preview");
      stage.setEditorInsets({});
      host.setStep(step);
      host.leave();
    }
    function focusItem(index) {
      selected = index;
      region = null;
      $("Target").value = index;
      refreshControls();
      seek(frame);
    }
    const coord = (e) => {
      const { w, h } = size(),
        r = pick.getBoundingClientRect();
      return {
        x: Math.round(w * clamp((e.clientX - r.left) / r.width, 0, 1)),
        y: Math.round(h * clamp((e.clientY - r.top) / r.height, 0, 1)),
      };
    };
    const area = (a, b) => ({
      x: Math.min(a.x, b.x),
      y: Math.min(a.y, b.y),
      w: Math.abs(a.x - b.x),
      h: Math.abs(a.y - b.y),
    });
    pick.onpointerdown = (e) => {
      if (e.button !== 0) return;
      pause();
      pick.setPointerCapture(e.pointerId);
      origin = coord(e);
    };
    pick.onpointermove = (e) => {
      if (!origin) return;
      const box = area(origin, coord(e));
      if (box.w > 6 && box.h > 6) {
        region = box;
        drawSelection();
      }
    };
    pick.onpointercancel = () => {
      origin = null;
    };
    pick.onpointerup = (e) => {
      if (!origin) return;
      const pt = coord(e),
        box = area(origin, pt);
      origin = null;
      const drag = box.w > 6 && box.h > 6;
      const candidates = items
        .map((item, i) => {
          const r = bounds(item.el);
          const x = drag ? box.x + box.w / 2 : pt.x,
            y = drag ? box.y + box.h / 2 : pt.y;
          const intersects = x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h;
          return { i, intersects, area: r.w * r.h };
        })
        .filter((c) => c.intersects)
        .sort((a, b) => a.area - b.area);
      if (candidates.length) focusItem(candidates[0].i);
      region = drag ? box : null;
      seek(frame);
      if (drag) $("Note").focus();
    };
    function adjust(k, v) {
      safe(() => {
        change({ [k]: v });
        play(true);
      });
    }
    for (const [key, name] of Object.entries({
      duration: "时长",
      delay: "延迟",
      distance: "位移",
      blur: "模糊",
    })) {
      const [min, max, stepSize] = limits[key];
      const row = document.createElement("div");
      row.id = "dm" + key;
      const unit = stepSize < 1 ? "秒" : "px";
      row.innerHTML = "<span>" + name + "</span>";
      for (const type of ["range", "number"]) {
        const input = document.createElement("input");
        Object.assign(input, { type, min, max, step: stepSize });
        input.setAttribute("aria-label", name + "（" + unit + "）");
        input.oninput = () => {
          if (type === "range") row.querySelector("input[type=number]").value = input.value;
        };
        input.onchange = () => {
          if (!input.value || !input.validity.valid) {
            input.value = target().p[key];
            status("可调范围 " + min + " – " + max + " " + unit);
            return;
          }
          adjust(key, +input.value);
        };
        row.append(input);
      }
      row.append(unit);
      $("Sliders").append(row);
    }
    // The gallery runs a second clip against a disposable text node. It never
    // changes the slide or history until the user chooses Apply.
    const gallery = $("Gallery");
    const sample = $("Sample");
    let trial = null,
      trialRaf = 0,
      trialFrame = 0,
      trialMax = 1,
      trialKey = "",
      trialItem = null;
    function pauseTrial() {
      cancelAnimationFrame(trialRaf);
      trialRaf = 0;
      $("PreviewToggle").innerHTML = playIcon;
    }
    function clearTrial() {
      pauseTrial();
      trial?.dispose();
      trial = null;
      sample.replaceChildren();
    }
    function dismissGallery() {
      if (!gallery.open) return;
      clearTrial();
      gallery.close();
      trialItem = null;
    }
    function seekTrial(n) {
      if (!trial) return;
      trialFrame = clamp(Math.round(n), 0, trialMax);
      trial.seek(trialFrame / fps);
      $("PreviewTime").value = trialFrame;
      $("PreviewSeconds").textContent = (trialFrame / fps).toFixed(2) + " s";
    }
    function playTrial(restart = false) {
      pauseTrial();
      if (!trial) return;
      if (restart || trialFrame === trialMax) seekTrial(0);
      const start = performance.now() - (trialFrame * 1000) / fps;
      $("PreviewToggle").innerHTML = pauseIcon;
      function tick(now) {
        if (!trial) return;
        seekTrial(((now - start) * fps) / 1000);
        if (trialFrame >= trialMax) pauseTrial();
        else trialRaf = requestAnimationFrame(tick);
      }
      trialRaf = requestAnimationFrame(tick);
    }
    function previewText(fx) {
      const item = trialItem;
      if (!item || !item.allowed.includes(fx)) return;
      clearTrial();
      trialKey = fx;
      const [name, duration, ease, distance, blur, about] = textPresets[fx];
      const chosen = fx === item.p.fx;
      for (const btn of $("Choices").querySelectorAll("button")) {
        btn.setAttribute("aria-pressed", String(fx === btn.dataset.preset));
      }
      $("PresetName").textContent = name;
      $("PresetKey").textContent = fx;
      $("PresetAbout").textContent = about;
      $("Use").textContent = chosen ? "正在使用" : "应用预设";
      $("Use").disabled = chosen;
      const graphemes = Array.from(
        new Intl.Segmenter(undefined, { granularity: "grapheme" }).segment(item.text),
        (x) => x.segment,
      );
      const display = graphemes.length <= 36 ? item.text : graphemes.slice(0, 35).join("") + "…";
      const style = getComputedStyle(item.el);
      sample.textContent = display;
      sample.style.fontFamily = style.fontFamily;
      sample.style.fontWeight = style.fontWeight;
      sample.style.whiteSpace = "nowrap";
      sample.style.fontSize = "54px";
      // Use real glyph widths for CJK, mixed numerals and narrow Latin text.
      previewWidth = $("PreviewWindow").clientWidth;
      const maxWidth = previewWidth - 50;
      const px = (54 * maxWidth) / Math.max(1, sample.scrollWidth);
      sample.style.fontSize = clamp(px < 22 ? px * 1.8 : px, 15, 58) + "px";
      sample.style.whiteSpace = px < 22 ? "normal" : "nowrap";
      const p = chosen ? { ...item.p, delay: 0 } : { fx, duration, ease, distance, blur, delay: 0 };
      trial = makeClip([{ el: sample, p }]);
      trialMax = Math.max(1, Math.ceil(trial.duration * fps - 1e-7));
      $("PreviewTime").max = trialMax;
      if (matchMedia("(prefers-reduced-motion: reduce)").matches) seekTrial(trialMax);
      else playTrial(true);
    }
    for (const [index, [id, [name]]] of Object.entries(textPresets).entries()) {
      if (index === 0 || index === 5) {
        const caption = document.createElement("span");
        caption.textContent = index === 0 ? "字形与空间" : "解码与刷新";
        $("Choices").append(caption);
      }
      const button = document.createElement("button");
      button.dataset.preset = id;
      button.textContent = name;
      button.onclick = () => previewText(id);
      $("Choices").append(button);
    }
    $("Browse").onclick = () => {
      const item = target();
      if (!item?.canTypeset) return;
      pause();
      trialItem = item;
      gallery.showModal();
      previewText(Object.hasOwn(textPresets, item.p.fx) ? item.p.fx : "split");
    };
    $("PreviewTime").oninput = (e) => {
      pauseTrial();
      seekTrial(+e.target.value);
    };
    $("PreviewToggle").onclick = () => (trialRaf ? pauseTrial() : playTrial());
    $("Repeat").onclick = () => playTrial(true);
    $("Dismiss").onclick = dismissGallery;
    gallery.oncancel = (e) => {
      e.preventDefault();
      dismissGallery();
    };
    $("Use").onclick = () => {
      const current = trialItem;
      dismissGallery();
      if (current === target() && current.el.isConnected) adjust("fx", trialKey);
    };
    // Refit the specimen if the viewport is resized while the dialog stays open.
    let previewWidth = 0;
    const previewObserver = new ResizeObserver(() => {
      const w = $("PreviewWindow").clientWidth;
      if (gallery.open && trial && w && w !== previewWidth) {
        const current = trialFrame,
          running = !!trialRaf;
        previewText(trialKey);
        pauseTrial();
        seekTrial(current);
        if (running && current < trialMax) playTrial();
      }
      previewWidth = w;
    });
    previewObserver.observe($("PreviewWindow"));
    $("Page").onchange = (e) => segment(+e.target.value, 0);
    $("Step").onchange = (e) => segment(stage.index + 1, +e.target.value);
    $("Target").onchange = (e) => focusItem(+e.target.value);
    $("Fx").onchange = (e) => adjust("fx", e.target.value);
    $("Ease").onchange = (e) => adjust("ease", e.target.value);
    $("Save").onclick = save;
    $("Undo").onclick = undo;
    $("Close").onclick = close;
    $("Replay").onclick = () => play(true);
    $("Play").onclick = () => (player ? pause() : play());
    $("Seek").oninput = (e) => {
      pause();
      seek(+e.target.value);
    };
    $("Next").onclick = () => {
      pause();
      seek(frame + 1);
    };
    $("Prev").onclick = () => {
      pause();
      seek(frame - 1);
    };
    $("Note").onfocus = pause;
    $("Add").onclick = addNote;
    $("ClearBox").onclick = () => {
      region = null;
      seek(frame);
    };
    $("Import").onclick = () => {
      $("Changes").hidden = false;
      $("Json").focus();
    };
    $("Cancel").onclick = () => {
      $("Changes").hidden = true;
    };
    $("Apply").onclick = () => safe(() => apply($("Json").value.trim()));
    $("Export").onclick = () =>
      window.editor.downloadText(
        JSON.stringify(handoff(), null, 2),
        "motion-notes.json",
        "application/json;charset=utf-8",
      );
    $("Copy").onclick = async () => {
      try {
        await navigator.clipboard.writeText(JSON.stringify(handoff(), null, 2));
        status("已复制批注，请粘贴给 Agent。");
      } catch {
        status("无法访问剪贴板，请用「导出批注」。");
      }
    };
    function keydown(e) {
      if (!active || e.isComposing) return;
      if (gallery.open) {
        if (e.key === "Escape") {
          e.preventDefault();
          dismissGallery();
        } else if (e.key === " " && !e.target.matches("button,input")) {
          e.preventDefault();
          $("PreviewToggle").click();
        }
        // Let native dialog tab navigation and range keys work, but don't page the stage.
        if (e.key !== "Tab") e.stopImmediatePropagation();
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopImmediatePropagation();
        close();
        return;
      }
      if (e.metaKey || e.altKey || e.ctrlKey) return;
      if (e.target.matches?.("input[type=number],textarea,[contenteditable=true]")) return;
      const key = e.key.toLowerCase();
      if (key !== "m" && e.target.matches?.("select,input[type=range]:not(#dmSeek)")) return;
      const actions = {
        m: close,
        p: () => play(true),
        " ": () => (player ? pause() : play()),
        arrowright: () => {
          pause();
          seek(frame + 1);
        },
        arrowleft: () => {
          pause();
          seek(frame - 1);
        },
        home: () => {
          pause();
          seek(0);
        },
        end: () => {
          pause();
          seek(total);
        },
        pagedown: () => segment(stage.index + 2, 0),
        pageup: () => segment(stage.index, 0),
      };
      if (key === "e") {
        close();
        return;
      }
      if (!Object.hasOwn(actions, key) && !/^[0-9rfg]$/.test(key)) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (!e.repeat || key.startsWith("arrow")) actions[key]?.();
    }
    window.addEventListener("keydown", keydown, true);
    window.addEventListener("resize", layout);
    window.addEventListener("beforeunload", (event) => {
      if (changed) {
        event.preventDefault();
        event.returnValue = "";
      }
    });
    const guard = document.createElement("style");
    guard.textContent =
      ":host([data-dad-preview]) .overlay,:host([data-dad-preview]) .tapzones{display:none!important}";
    stage.shadowRoot?.append(guard);
    return {
      get active() {
        return active;
      },
      open,
      close,
      pause,
      play,
      apply,
      handoff,
      cleanHTML,
      inspect: () => ({ ...ref(), maxFrame: total, playing: !!player, active }),
      seek(page, step, frame) {
        open();
        segment(page, step, frame);
        return ref();
      },
      frame(n) {
        pause();
        seek(n);
        return ref();
      },
      locate(note) {
        open();
        locate(note.target, note.region);
        return ref();
      },
    };
  }
  window.DeckMotionStudio = { mount };
})();

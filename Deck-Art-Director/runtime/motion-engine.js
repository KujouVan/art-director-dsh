/* 每一段用同一个可定位的时间轴驱动。只在播放或预览期间借用 DOM。 */
(() => {
  const G = window.gsap;
  // Shared by the studio, direct data-fx authoring and Agent handoffs.
  // Label, duration, easing, distance, blur and a short preview description.
  const textPresets = {
    split: ["逐字破出", 0.62, "dadSharp", 44, 8, "逐字向上翻出，落定时由虚转实。"],
    "type-wave": ["波浪错峰", 0.68, "back.out(1.35)", 50, 0, "沿基线依次弹起，再柔和落回原位。"],
    "type-flip": ["立体翻牌", 0.72, "power3.out", 14, 0, "沿竖轴逐字翻转，适合短标题和数字。"],
    "type-mask": ["幕布揭字", 0.56, "power3.out", 24, 0, "用水平遮罩自下而上揭开文字。"],
    "type-focus": ["中心聚焦", 0.75, "power2.out", 34, 12, "字距从两侧收紧，焦点由中心向外推开。"],
    scramble: ["字符解码", 0.72, "dadSharp", 16, 0, "以字母和符号滚动解码，适合英文副标。"],
    "type-terminal": ["终端扫描", 0.95, "none", 0, 0, "光标逐字扫过，方块依次还原为原文。"],
    "type-glitch": ["故障切片", 0.74, "sine.inOut", 12, 0, "字符短促横移、闪断，再从右向左锁定。"],
    "type-digits": ["数码刷新", 0.87, "sine.out", 18, 0, "数字快速轮换，逐位停在原文上。"],
    "type-hybrid": ["翻转解码", 1.06, "power2.out", 38, 5, "文字旋转上升，符号随字形落定而解码。"],
  };
  const effects = {
    ...textPresets,
    wipe: ["遮罩揭幕", 0.56, "dadSharp", 34, 6],
    left: ["左侧切入", 0.58, "dadSharp", 58, 5],
    right: ["右侧切入", 0.58, "dadSharp", 58, 5],
    stamp: ["落印", 0.56, "dadSlam", 12, 8],
    count: ["数字滚动", 0.72, "power3.out", 0, 6],
    draw: ["路径描边", 0.78, "dadSharp", 0, 0],
    "zoom-bg": ["背景推近", 1.15, "power2.out", 0, 0],
    fade: ["淡入", 0.5, "sine.out", 0, 0],
  };
  const eases = {
    dadSharp: "利落收尾",
    dadSlam: "轻微过冲",
    "power2.out": "柔和减速",
    "power3.out": "快速减速",
    "power4.out": "强力减速",
    "sine.out": "平滑减速",
    "sine.inOut": "缓入缓出",
    "back.out(1.35)": "弹性回落",
    none: "匀速",
  };
  const limits = {
    duration: [0.05, 15, 0.01],
    delay: [0, 15, 0.01],
    distance: [0, 480, 1],
    blur: [0, 40, 1],
  };
  const attrs = {
    fx: "data-fx",
    duration: "data-fx-duration",
    delay: "data-fx-delay",
    ease: "data-fx-ease",
    distance: "data-fx-distance",
    blur: "data-fx-blur",
  };
  const clamp = (n, a, b) => Math.min(b, Math.max(a, n));
  const has = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);
  function options(el, defaultDelay = 0) {
    let fx = el.dataset.fx || el.dataset.stepAnim || "wipe";
    if (fx === "scale") fx = "stamp";
    if (!has(effects, fx)) fx = "wipe";
    const [, duration, ease, distance, blur] = effects[fx];
    const p = { fx, duration, ease, distance, blur, delay: defaultDelay };
    if (has(eases, el.dataset.fxEase)) p.ease = el.dataset.fxEase;
    for (const [key, [min, max]] of Object.entries(limits)) {
      const raw = el.getAttribute(attrs[key]);
      if (raw?.trim() && Number.isFinite(Number(raw))) p[key] = clamp(+raw, min, max);
    }
    return p;
  }
  function validate(patch) {
    if (!patch || typeof patch !== "object" || Array.isArray(patch) || !Object.keys(patch).length)
      throw new Error("修改内容为空");
    for (const [k, v] of Object.entries(patch)) {
      if (k === "fx" || k === "ease") {
        if (typeof v === "string" && has(k === "fx" ? effects : eases, v)) continue;
      } else if (has(limits, k) && Number.isFinite(v) && v >= limits[k][0] && v <= limits[k][1]) continue;
      throw new Error("不支持的参数或数值越界 · " + k);
    }
  }
  // A child's effects belong to its nearest step, even when the parent is a nested step.
  function entries(slide, groups, step) {
    const roots = groups[step - 1]?.list || [];
    const entries = [];
    for (const el of slide.querySelectorAll("[data-step],[data-fx]")) {
      const owner = el.closest("[data-step]");
      if (step ? !roots.includes(owner) : owner) continue;
      const def = step ? Math.max(0, roots.indexOf(owner)) * 0.08 : 0;
      const text = (el.alt || el.getAttribute("aria-label") || el.textContent || "")
        .trim()
        .replace(/\s+/g, " ");
      const label = text.slice(0, 40) || el.id || el.classList[0] || el.tagName;
      entries.push({ el, label, def, p: options(el, def) });
    }
    return entries;
  }
  function makeClip(items, morphing = new Set()) {
    const tl = G.timeline({ paused: true, smoothChildTiming: false });
    const cleanups = [],
      updates = [];
    // t drives text too. Random ScrambleText output and cumulative counters cannot be rewound.
    function textEffect(el, p, count) {
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let node;
      const chars = "01/#_-+ABCDEF";
      while ((node = walker.nextNode())) {
        const target = node,
          text = target.data;
        if (!text.trim()) continue;
        const number = text.match(/-?\d+(?:\.\d+)?/);
        if (count && !number) continue;
        const decimals = number?.[0].split(".")[1]?.length || 0;
        const letters = Array.from(text);
        const ease = G.parseEase(p.ease) || G.parseEase("power3.out");
        updates.push((t) => {
          const f = clamp((t - p.delay) / p.duration, 0, 1);
          if (f >= 1) {
            target.data = text;
            return;
          }
          if (count) target.data = text.replace(number[0], (+number[0] * ease(f)).toFixed(decimals));
          else
            target.data = letters
              .map((c, i) =>
                i < Math.floor(f * letters.length) || /\s/.test(c)
                  ? c
                  : chars[(i * 17 + Math.floor(f * 24) * 7) % chars.length],
              )
              .join("");
        });
        cleanups.push(() => {
          target.data = text;
        });
        if (count) break;
      }
    }
    // ScrambleText chooses random character tables. Use a single placeholder glyph
    // so that all tables are equivalent. The decoration is indexed by absolute time.
    // A detached text node keeps HTML metacharacters and nested markup out of innerHTML.
    function decode(chars, p) {
      const original = chars.map((el) => el.textContent);
      const n = chars.length;
      const mask = "▓";
      const rtl = p.fx === "type-glitch";
      const proxy = document.createTextNode(mask.repeat(n));
      const alphabet =
        p.fx === "type-digits" ? "0135792468" : p.fx === "type-glitch" ? "#/%*+—" : "AC04EF±/7";
      const usable = window.ScrambleTextPlugin && G.plugins.scrambleText;
      const ease = G.parseEase(p.ease) || G.parseEase("none");
      if (usable) {
        // The plugin writes a reveal mask, one cell per SplitText grapheme. Actual
        // glyphs stay intact, including emoji and multi-code-point combinations.
        tl.to(
          proxy,
          {
            duration: p.duration,
            ease: p.ease,
            lazy: false,
            scrambleText: { text: "●".repeat(n), chars: mask, tweenLength: false, rightToLeft: rtl },
          },
          p.delay,
        );
      }
      const widths = chars.map((el) => getComputedStyle(el).width);
      chars.forEach((el, i) => {
        el.style.width = widths[i];
        el.style.textAlign = "center";
      });
      updates.push((time) => {
        const f = clamp((time - p.delay) / p.duration, 0, 1);
        const tick = Math.floor(f * 31);
        const fallback = Math.round(clamp(ease(f), 0, 1) * n);
        for (let i = 0; i < n; i++) {
          const order = rtl ? n - i - 1 : i;
          const shown = f === 1 || (f > 0 && (usable ? proxy.data[i] === "●" : order < fallback));
          let glyph = original[i];
          if (!shown && glyph.trim()) {
            if (p.fx === "type-terminal") {
              glyph = i === 0 || (usable ? proxy.data[i - 1] === "●" : i === fallback) ? "▌" : "░";
            } else {
              glyph = alphabet[(i * 13 + tick * 7 + Math.floor((i * tick) / 5)) % alphabet.length];
            }
          }
          if (chars[i].textContent !== glyph) chars[i].textContent = glyph;
          if (p.fx === "type-glitch") {
            const pulse = !shown && (tick + i * 3) % 5 < 2;
            chars[i].style.translate = pulse ? ((tick + i) % 2 ? 1 : -1) * p.distance + "px" : "none";
            chars[i].style.textShadow = pulse ? "-2px 0 #38dcff, 2px 0 #ff4068" : "none";
            chars[i].style.opacity = !shown && (tick + i) % 7 === 0 ? "0.3" : "1";
          }
        }
      });
    }
    function letterMotion(el, p, tween, soft, sharp) {
      const split = new window.SplitText(el, { type: "chars" });
      cleanups.push(() => split.revert());
      const { chars } = split;
      const n = chars.length;
      if (!n) return;
      const d = p.distance,
        gap = Math.min(0.05, 1.1 / Math.max(1, n - 1));
      switch (p.fx) {
        case "type-wave":
          tween(
            chars,
            { opacity: 0, y: d, rotation: 6, transformOrigin: "50% 100%" },
            { opacity: 1, y: 0, rotation: 0, stagger: gap },
          );
          break;
        case "type-flip":
          tween(
            chars,
            { opacity: 0, x: -d, rotationY: -98, transformOrigin: "0% 50%", transformPerspective: 650 },
            { opacity: 1, x: 0, rotationY: 0, stagger: gap * 0.85 },
          );
          break;
        case "type-mask":
          tween(
            chars,
            { clipPath: "inset(100% 0% 0% 0%)", y: d },
            { clipPath: "inset(0% 0% 0% 0%)", y: 0, stagger: gap * 0.42 },
          );
          break;
        case "type-focus":
          tween(
            chars,
            { ...soft, x: (i) => ((2 * i + 1 - n) * d) / Math.max(1, n - 1), scale: 1.12 },
            { ...sharp, x: 0, scale: 1, stagger: { from: "center", each: gap } },
          );
          break;
        case "type-terminal":
        case "type-glitch":
        case "type-digits":
        case "type-hybrid":
          decode(chars, p);
          if (p.fx === "type-hybrid") {
            tween(
              chars,
              { ...soft, y: d, rotationX: 76, transformPerspective: 670, transformOrigin: "50% 100%" },
              { ...sharp, y: 0, rotationX: 0, stagger: gap * 0.6 },
            );
          } else if (p.fx === "type-digits") {
            tween(
              chars,
              { opacity: 0.32, y: (i) => (i % 2 ? -d : d) },
              { opacity: 1, y: 0, stagger: gap * 0.36 },
            );
          } else {
            tween(el, { opacity: 0.46 }, { opacity: 1 });
          }
          break;
        default:
          tween(
            chars,
            {
              ...soft,
              y: d,
              rotationX: -52,
              scale: 1.18,
              transformPerspective: 900,
              transformOrigin: "50% 80%",
            },
            { ...sharp, y: 0, rotationX: 0, scale: 1, stagger: 0.032 },
          );
      }
    }
    function add({ el, p }) {
      const { fx, duration, delay, blur, distance: d } = p;
      let ease = p.ease;
      if (!window.CustomEase && ease.startsWith("dad"))
        ease = ease === "dadSharp" ? "power4.out" : "back.out(1.35)";
      // Overshoot can otherwise write blur(-x), which CSS silently ignores, retaining the preceding frame.
      const tween = (target, from, to) => {
        // Morph owns only the shared element's pose and opacity. SplitText runs on child
        // glyphs, while blur, clipping, counters and decoding remain independent.
        if (morphing.has(target)) {
          from = { ...from };
          to = { ...to };
          for (const prop of ["x", "y", "scale", "scaleX", "scaleY", "opacity"]) {
            delete from[prop];
            delete to[prop];
          }
          if (!Object.keys(to).length) return;
        }
        const vars = { ...to, duration, ease, immediateRender: true, lazy: false };
        if (to.filter === "blur(0px)")
          vars.modifiers = { filter: (value) => (value.startsWith("blur(-") ? "blur(0px)" : value) };
        tl.fromTo(target, from, vars, delay);
      };
      const soft = { opacity: 0, filter: "blur(" + blur + "px)" };
      const sharp = { opacity: 1, filter: "blur(0px)" };
      if (
        has(textPresets, fx) &&
        fx !== "scramble" &&
        window.SplitText &&
        el.textContent.trim() &&
        !el.querySelector("[data-fx],[data-step]")
      ) {
        letterMotion(el, { ...p, ease }, tween, soft, sharp);
      } else if (
        fx === "draw" &&
        window.DrawSVGPlugin &&
        (el instanceof SVGElement || el.querySelector("svg"))
      ) {
        const sel = "path,line,polyline,polygon,circle,rect,ellipse";
        const paths = el.matches(sel) ? [el] : [...el.querySelectorAll(sel)];
        if (paths.length) tween(paths, { drawSVG: "0%" }, { drawSVG: "100%", stagger: 0.08 });
        else tween(el, { opacity: 0 }, { opacity: 1 });
      } else if (fx === "count" || fx === "scramble") {
        textEffect(el, { ...p, ease }, fx === "count");
        if (fx === "count") tween(el, { ...soft, scale: 1.35 }, { ...sharp, scale: 1 });
        else tween(el, { opacity: 0.15, x: -d }, { opacity: 1, x: 0 });
      } else if (fx === "zoom-bg") {
        tween(
          el,
          { scale: 1.075, filter: "brightness(.76) contrast(1.12)" },
          { scale: 1, filter: "brightness(1) contrast(1)" },
        );
      } else if (fx === "stamp") {
        tween(el, { ...soft, scale: 1.24, y: -d }, { ...sharp, scale: 1, y: 0 });
      } else if (fx === "fade") {
        tween(el, { opacity: 0 }, { opacity: 1 });
      } else if (fx === "left" || fx === "right") {
        const sign = fx === "left" ? -1 : 1;
        tween(
          el,
          {
            ...soft,
            x: sign * d,
            clipPath:
              sign < 0
                ? "polygon(0% 0%,0% 0%,0% 100%,0% 100%)"
                : "polygon(100% 0%,100% 0%,100% 100%,100% 100%)",
          },
          {
            ...sharp,
            x: 0,
            clipPath:
              sign < 0
                ? "polygon(0% 0%,106% 0%,100% 100%,0% 100%)"
                : "polygon(-6% 0%,100% 0%,100% 100%,0% 100%)",
          },
        );
      } else {
        tween(
          el,
          { ...soft, y: d, clipPath: "polygon(0% 0%,100% 0%,100% 0%,0% 0%)" },
          { ...sharp, y: 0, clipPath: "polygon(0% 0%,100% 0%,100% 115%,0% 115%)" },
        );
      }
    }
    let disposed = false;
    function dispose() {
      if (disposed) return;
      disposed = true;
      tl.revert();
      cleanups.reverse().forEach((fn) => fn());
    }
    try {
      items.forEach(add);
    } catch (e) {
      dispose();
      throw e;
    }
    const duration = tl.duration();
    function seek(t) {
      if (disposed) return;
      tl.time(clamp(t, 0, duration), true);
      updates.forEach((update) => update(t));
    }
    seek(0);
    return { duration, seek, dispose };
  }
  window.DeckMotion = {
    textPresets,
    effects,
    eases,
    attrs,
    limits,
    options,
    validate,
    entries,
    makeClip,
    clamp,
  };
})();

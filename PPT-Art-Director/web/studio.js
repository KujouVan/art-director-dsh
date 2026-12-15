/* Shared intake. Only classic PowerPoint projects live in state.projects. */
(() => {
  const dialog = $("#studio-create"),
    form = $("#studio-form"),
    f = form.elements;
  const submit = form.querySelector("[type=submit]"),
    info = $("#studio-info");
  let data = { items: [], styles: [], available: false },
    filter = "all",
    requestId = 0,
    busy = false;
  const format = () => f.output.value;
  const show = (s, yes) => {
    $(s).hidden = !yes;
  };
  const image = (url, alt) => {
    const node = el("img");
    node.src = url;
    node.alt = alt;
    return node;
  };
  function setFilter(value) {
    filter = value;
    document
      .querySelectorAll("#studio-filter [data-format]")
      .forEach((b) => b.setAttribute("aria-pressed", b.dataset.format === value));
    render();
  }
  document
    .querySelectorAll("#studio-filter [data-format]")
    .forEach((b) => (b.onclick = () => setFilter(b.dataset.format)));
  async function reload() {
    const token = ++requestId;
    try {
      const result = await api("/api/studio/list");
      if (token !== requestId) return;
      const changed = JSON.stringify(data) !== JSON.stringify(result);
      data = result;
      if (changed || info.classList.contains("error")) render();
      info.classList.remove("error");
    } catch (e) {
      info.classList.add("error");
      info.textContent = "新建任务列表暂不可用。" + e.message;
    }
  }
  function check() {
    const web = format() === "html",
      kind = f.inputKind.value;
    const direct = !web && kind === "ppt";
    if (kind === "topic" && f.method.value === "quick") f.method.value = "chat";
    const quick = !direct && f.method.value === "quick",
      ai = !quick && !direct;
    return {
      web,
      kind,
      direct,
      quick,
      ai,
      file: kind === "ppt" || kind === "doc",
      still: f.intensity.value === "static",
    };
  }
  function sync() {
    const { web, kind, direct, quick, ai, file, still } = check();
    const chosen = !!format();
    show("#studio-details", chosen);
    submit.disabled = !chosen || busy;
    if (!chosen) {
      $("#studio-summary").textContent = "请先选择生成格式";
      submit.textContent = "下一步";
      return;
    }
    f.method.querySelector("[value=quick]").disabled = kind === "topic";
    show("#method-choice", !direct);
    show("#title-choice", !direct);
    show("#source-choice", file);
    show("#text-choice", kind === "text");
    f.source.required = file;
    f.title.required = !direct;
    f.text.required = kind === "text";
    f.pages.disabled = !ai;
    f.source.accept = kind === "ppt" ? ".pptx" : ".pdf,.docx,.txt,.md";
    $("#source-label").textContent =
      kind === "ppt" ? "选择 PPTX 原稿" : "选择 DOCX、PDF、TXT 或 Markdown";
    show("#notes-choice", ai);
    show("#ai-options", ai);
    show("#cover-choice", web);
    show("#style-options", !quick);
    show("#theme-choice", quick);
    show("#web-options", web);
    show("#reference-choice", ai);
    show("#motion-options", ai && !still);
    f.transition.disabled = f.steps.disabled = still;
    f.intensity.querySelector("[value=cinematic]").disabled = quick;
    if (quick && f.intensity.value === "cinematic") f.intensity.value = "standard";
    $("#notes-label").textContent = kind === "topic" ? "主题说明与设计要求" : "补充要求";
    const style = state.styles.find((s) => s.id === f.style.value);
    $(".studio-refs").replaceChildren(
      ...(style?.references || [])
        .filter((r) => r.kind !== "assets" && r.status !== "invalid")
        .slice(0, 3)
        .map((r) => image(refURL(r, style), style.name)),
    );
    const stillImg = $("#motion-still");
    stillImg.hidden = !f.motion.value;
    if (f.motion.value) stillImg.src = "/api/studio/motion/" + f.motion.value;
    $("#studio-route").textContent = direct
      ? "保留原稿，进入熟悉的 PowerPoint 分析、选封面和重设计流程。"
      : quick
        ? kind === "ppt"
          ? "提取文字、表格和图片重新排版。原版式、图表和动画无法直接继承。"
          : "按原文自动分页，文档仅提取文字。快速排版不会改写内容或生成插图。"
        : f.method.value === "chat"
          ? "在「我的项目」复制任务给 DeepSeek Harness、Antigravity 或 Codex，完成后点「检查并接收」。"
          : "提交后启动本机 Codex CLI，使用当前登录账号及模型额度。";
    $("#studio-next").textContent = web
      ? quick
        ? "生成后自动检查排版与动效。下载 ZIP，解压后打开 index.html。"
        : "先看封面与内容方案，再制作 HTML。完成后可查看逐页校样与动效抽帧。"
      : direct
        ? "后续可在「项目设计」更换风格、选择字体、设置原生动画。"
        : "先制作可编辑初稿，再从项目卡片进入原有 PPT 美术重设计流程。";
    $("#studio-summary").textContent = web ? "生成 HTML  ·  离线 ZIP" : "生成 PowerPoint  ·  .pptx";
    submit.textContent = direct
      ? "导入并重设计 PPTX"
      : web
        ? quick
          ? "生成 HTML"
          : "创建 HTML 提案"
        : "生成 PPTX 初稿";
  }
  async function launch() {
    if (!state) await refresh();
    await reload();
    form.reset();
    $("#studio-error").textContent = "";
    f.style.replaceChildren(...state.styles.map((s) => new Option(s.name, s.id)));
    if (selected) f.style.value = selected;
    f.motion.replaceChildren(
      new Option("由创作者决定", ""),
      ...data.styles.map((s) => new Option(s.title, s.id)),
    );
    f.method.querySelector("[value=codex]").disabled = !state.executor?.available;
    f.output[1].disabled = !data.available;
    show("#studio-unavailable", !data.available);
    sync();
    dialog.showModal();
    $(".studio-body").scrollTop = 0;
    try {
      fontData = fontData || (await api("/api/fonts"));
      const families = [
        ...new Set(
          fontData.fonts
            .filter((f) => f.render_ok !== false)
            .map((f) => f.family)
            .filter(Boolean),
        ),
      ];
      $("#studio-fonts").replaceChildren(...families.sort().map((t) => new Option(t, t)));
    } catch {
      /* A missing font catalog should not block PowerPoint intake. */
    }
  }
  $("#studio-launch").onclick = () => launch().catch((e) => toast(e.message));
  $("#studio-close").onclick = () => dialog.close();
  dialog.oncancel = (e) => {
    if (busy) e.preventDefault();
  };
  form.onchange = (e) => {
    $("#studio-error").textContent = "";
    if (e.target === f.inputKind) f.source.value = "";
    if (e.target === f.source && f.source.files[0] && !f.title.value)
      f.title.value = f.source.files[0].name.replace(/\.[^.]+$/, "").slice(0, 64);
    sync();
  };
  const upload = async (file) => (file ? { name: file.name, data: await base64(file) } : null);
  form.onsubmit = async (e) => {
    e.preventDefault();
    if (busy || !format()) return;
    const { web, kind, direct, quick, ai, file, still } = check(),
      output_format = format();
    busy = true;
    submit.disabled = true;
    $("#studio-close").disabled = true;
    form.inert = true;
    $("#studio-error").textContent = "";
    submit.textContent = "正在提交…";
    try {
      const src = file ? f.source.files[0] : null,
        ref = ai ? f.reference.files[0] : null;
      if ((src?.size || 0) + (ref?.size || 0) > 100000000) throw Error("资料和参考合计不能超过 100 MB");
      if (file && !f.source.accept.split(",").some((ext) => src.name.toLowerCase().endsWith(ext)))
        throw Error("请选择与输入类型一致的文件");
      const source = await upload(src);
      if (direct) {
        await api("/api/project", {
          ...source,
          output_format,
          style: f.style.value,
          motion_strategy: "native",
        });
      } else {
        await api("/api/studio/new", {
          output_format,
          title: f.title.value,
          source,
          reference: await upload(ref),
          text: kind === "text" ? f.text.value : "",
          notes: ai ? f.notes.value : "",
          method: f.method.value,
          style: quick ? "" : f.style.value,
          theme: quick ? f.theme.value : "atlas",
          font: web ? f.font.value.trim() : "",
          motion: web && ai && !still ? f.motion.value : "",
          pages: ai ? Number(f.pages.value) : 8,
          covers: web && ai ? Number(f.covers.value) : 1,
          intensity: web ? f.intensity.value : "standard",
          transition: web && !still ? f.transition.value : "none",
          click: web && !still && f.steps.checked,
        });
      }
      dialog.close();
      window.designProject = null;
      showPage("project");
      setFilter(output_format);
      await Promise.all([reload(), refresh()]);
      toast(direct ? "PPTX 已进入原稿分析" : output_format.toUpperCase() + " 任务已创建");
    } catch (err) {
      if (dialog.open) $("#studio-error").textContent = err.message;
      else toast(err.message);
    } finally {
      busy = false;
      form.inert = false;
      $("#studio-close").disabled = false;
      sync();
    }
  };

  function link(label, url, primary = false, download = false) {
    const a = el("a", label, "studio-link" + (primary ? " primary" : ""));
    a.href = url;
    if (download) a.download = "";
    else {
      a.target = "_blank";
      a.rel = "noopener";
    }
    return a;
  }
  function renderRow(p) {
    const web = p.output_format === "html",
      ready = ["ready", "external"].includes(p.status);
    const row = el("article", undefined, "project studio-row");
    if (p.status === "external") row.classList.add("studio-existing");
    row.dataset.outputFormat = p.output_format;
    row.dataset.updated = p.updated_at;
    row.dataset.pid = p.id;
    const url = (kind, part = "") => "/api/studio/" + kind + "/" + p.id + part;
    const proof = (name) => url("image", "/" + name + ".png") + "?v=" + p.updated_at;
    const act = async (kind, params = {}) => {
      const res = await api("/api/studio/" + kind, { id: p.id, ...params });
      await reload();
      return res;
    };
    const type =
      p.status === "external"
        ? "本地演示"
        : p.method === "quick"
          ? "快速排版"
          : p.stage === "concept"
            ? "视觉提案"
            : web
              ? "整稿制作"
              : "内容初稿";
    const labels = {
      running: "处理中",
      failed: "待修正",
      waiting: "等待聊天完成",
      interrupted: "已中断",
      choose: "待选封面",
      ready: web ? "可放映" : "初稿就绪",
      external: "可放映",
    };
    const pages =
      ready || p.proof ? p.pages + " 页" : p.method === "quick" ? "自动分页" : "目标 " + p.pages + " 页";
    row.append(
      el("span", p.output_format.toUpperCase(), "output-badge"),
      el("h2", p.title),
      el(
        "p",
        [type, pages, labels[p.status], p.rating != null ? "美术自评 " + p.rating + " 分" : ""]
          .filter(Boolean)
          .join(" · "),
        "muted",
      ),
    );
    if (p.detail && !ready) row.append(el("p", p.detail, "studio-status"));
    if (p.error || p.warning) row.append(el("p", p.error || p.warning, "studio-error"));
    const actions = el("div", undefined, "actions");
    if (p.status === "choose") {
      const grid = el("div", undefined, "studio-covers");
      for (let index = 1; index <= p.covers; index++) {
        const card = el("div"),
          photo = link("", proof("cover-" + index));
        photo.append(image(photo.href, "封面 " + index));
        card.append(
          photo,
          button("选用第 " + index + " 版，制作 HTML", () => act("choose", { cover: index }), "primary"),
        );
        grid.append(card);
      }
      row.append(grid);
      actions.append(
        button("查看内容方案", async () => {
          const res = await api(url("plan"));
          modal("HTML · 内容方案", [el("pre", res.plan, "studio-plan")]);
        }),
      );
    }
    if (p.task) {
      actions.append(
        button(
          "复制" + (web ? " HTML" : " PPTX") + " 制作任务",
          async () => {
            await navigator.clipboard.writeText(
              "请读取并完成 Art Director 工作台的 " +
                p.output_format.toUpperCase() +
                " 任务，按该文件中的路径和阶段交付。\n" +
                p.task,
            );
            toast("任务已复制，可粘贴到 DeepSeek Harness、Antigravity 或 Codex。");
          },
          "primary",
        ),
        button("检查并接收", () => act("accept")),
      );
    }
    if (["interrupted", "failed"].includes(p.status) && !(p.task && p.method === "chat"))
      actions.append(button(p.method === "codex" ? "用 Codex 重试" : "重试", () => act("retry")));
    if (p.proof && web) {
      const first = link("", proof("slide-1"));
      first.className = "studio-first";
      first.append(image(first.href, "查看首页大图"));
      row.prepend(first);
    }
    if (ready && web) {
      actions.append(
        link("放映 HTML ↗", url("play"), true),
        link("下载离线 ZIP", url("zip"), false, true),
      );
    }
    if (ready && !web) {
      actions.append(
        link("下载 PPTX 初稿", url("pptx"), false, true),
        button(
          p.ppt_project && state?.projects?.some((item) => item.id === p.ppt_project)
            ? "查看 PPTX 重设计项目"
            : "进入 PPTX 重设计",
          async () => {
            const r = await act("import-pptx", { style: selected });
            await refresh();
            const target = document.querySelector('#projects [data-pid="' + r.project + '"]');
            target?.scrollIntoView({ block: "center", behavior: "smooth" });
          },
          "primary",
        ),
      );
    }
    if (p.proof || p.font_preview) {
      actions.append(
        button(p.proof ? "看校样与抽帧" : "看标题试排", () => {
          const nodes = [];
          function add(name, label) {
            const a = link("", proof(name));
            a.append(image(a.href, label));
            nodes.push(el("h3", label), a);
          }
          if (p.font_preview) add("font", "标题字体试排");
          if (p.proof) {
            add("sheet", "全稿终态");
            add("contrast", "低对比投影模拟");
            for (let i = 0; i < p.samples; i++)
              add("sample-" + i, i === 0 ? "首页入场" : "第 1 至 2 页转场");
          }
          modal(p.title + " · 设计校样", nodes);
        }),
      );
    }
    if (p.location) actions.append(button("复制文件路径", () => copy(p.location)));
    row.append(actions);
    if (web && ready)
      row.append(
        el(
          "small",
          "放映中按 E 编辑内容，按 M 调整动效。下载后解压，双击 index.html 即可离线放映。",
          "muted",
        ),
      );
    return row;
  }
  function render() {
    const list = $("#projects");
    list.querySelectorAll(":scope > .studio-row, :scope > .empty").forEach((c) => c.remove());
    const cards = [...list.querySelectorAll(":scope > article"), ...data.items.map(renderRow)];
    let count = 0;
    cards.sort((a, b) => Number(b.dataset.updated) - Number(a.dataset.updated));
    for (const card of cards) {
      card.hidden = filter !== "all" && card.dataset.outputFormat !== filter;
      if (!card.hidden) count++;
      list.append(card);
    }
    if (!count)
      list.append(
        el(
          "div",
          "暂无" + (filter === "all" ? "" : filter.toUpperCase()) + "项目，点击右上角「新建项目」开始。",
          "empty studio-empty",
        ),
      );
    info.textContent = count + " 个项目";
  }
  window.studio = { render, reload, setFilter };
  $("#project-tab").addEventListener("click", reload);
  $("#upload-ppt").addEventListener("click", () => setFilter("pptx"));
  reload();
  setInterval(() => {
    if (!document.hidden && data.items.some((p) => p.status === "running")) reload();
  }, 2500);
  if (location.hash === "#new") $("#studio-launch").click();
})();

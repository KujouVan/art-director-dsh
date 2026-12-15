let designDraft = null,
  fontData = null;
function showPage(page) {
  window.scrollTo(0, 0);
  for (const id of ["library", "project", "design", "font"])
    $("#" + id + "-panel").hidden = id !== page;
  document.querySelector("aside").hidden = page !== "library";
  document
    .querySelector("main")
    .classList.toggle("wide-page", page !== "library");
  for (const id of ["library", "project", "font"])
    $("#" + id + "-tab")?.classList.toggle(
      "active",
      id === page || (id === "project" && page === "design"),
    );
}
$("#library-tab").onclick = () => showPage("library");
$("#project-tab").onclick = async () => {
  window.designProject = null;
  showPage("project");
  await refresh();
};
$("#upload-ppt").onclick = () => $("#ppt-picker").click();
const fontNav = button("字体库", () => openFonts());
fontNav.id = "font-tab";
document
  .querySelector("header nav")
  .insertBefore(fontNav, document.querySelector("header nav").lastElementChild);
document.querySelector("header nav").lastElementChild.textContent = "扩展设置";
function field(label, node) {
  const wrap = el("label", undefined, "design-field");
  wrap.append(el("span", label), node);
  return wrap;
}
async function openDesign(p, keep = false) {
  window.designProject = p.id;
  if (!keep)
    designDraft = {
      project: p.id,
      selection_mode: p.design_options?.selection_mode || "manual",
      style_id: p.style_id,
      title_font: p.design_options?.title_font?.id || "",
      body_font: p.design_options?.body_font?.id || "",
      cover_count: p.design_options?.cover_count || 1,
      notes: p.design_options?.notes || "",
      motion_strategy: p.motion_strategy || "hybrid",
      optimize_rounds: p.design_options?.optimize_rounds ?? 1,
      target_score: p.design_options?.target_score ?? 85,
      force_all_rounds: !!p.design_options?.force_all_rounds,
      allow_repair_regen: p.design_options?.allow_repair_regen !== false,
    };
  fontData = fontData || (await api("/api/fonts"));
  showPage("design");
  const panel = $("#design-panel");
  panel.replaceChildren();
  const heading = el("div", undefined, "heading");
  const title = el("div");
  title.append(
    el("p", "PowerPoint · PPTX 重设计", "eyebrow"),
    el("h1", "项目设计"),
    el("p", p.name),
  );
  heading.append(
    title,
    button("返回我的项目", () => $("#project-tab").click()),
  );
  panel.append(heading);
  const layout = el("div", undefined, "design-layout"),
    form = el("div", undefined, "design-form"),
    summary = el("div", undefined, "design-summary");
  const modeBar = el("div", undefined, "actions");
  const modeHelp = el("p");
  const modeButtons = [];
  for (const [value, label] of [
    ["manual", "自己选择"],
    ["ai", "AI 判断"],
  ]) {
    const b = button(label, () => {
      designDraft.selection_mode = value;
      updateMode();
    });
    modeButtons.push([value, b]);
    modeBar.append(b);
  }
  form.append(el("h2", "设计方式"), modeBar, modeHelp);
  const styles = el("div", undefined, "design-styles");
  for (const s of state.styles) {
    const b = button(
      "",
      () => {
        designDraft.style_id = s.id;
        styles.querySelectorAll("button").forEach((n) => {
          n.classList.toggle("selected", n === b);
          n.setAttribute("aria-pressed", String(n === b));
        });
      },
      "design-style" + (s.id === designDraft.style_id ? " selected" : ""),
    );
    b.setAttribute("aria-pressed", String(s.id === designDraft.style_id));
    const ref =
      s.references.find((r) => s.representative_references?.includes(r.id)) ||
      s.references[0];
    if (ref) {
      const img = el("img");
      img.src =
        ref.url ||
        fileURL(
          "styles/" +
            (s.path.includes("custom") ? "custom/" : "") +
            s.id +
            "/" +
            ref.file,
        );
      img.alt = s.name + "参考";
      img.loading = "lazy";
      b.append(img);
    } else b.append(el("span", "暂无参考图", "style-placeholder"));
    b.append(el("b", s.name));
    styles.append(b);
  }
  form.append(
    el("h2", "视觉风格"),
    el("p", "选择本项目的设计语言，参考图由 Art Director 按内容挑选。"),
    styles,
    el("h2", "字体搭配"),
  );
  const fonts = el("div", undefined, "design-fonts");
  for (const [role, label] of [
    ["title_font", "标题字体"],
    ["body_font", "正文字体"],
  ]) {
    const select = el("select");
    const auto = el("option", "自动搭配");
    auto.value = "";
    select.append(auto);
    const roles = fontData.roles || fontData.categories || [];
    const roleOrder =
      role === "body_font"
        ? ["body_reading", "quote_editorial", "section_subhead"]
        : [
            "hero_title",
            "english_title",
            "section_subhead",
            "quote_editorial",
            "body_reading",
            "metric_index",
            "latin_display_decor",
            "decor_accent",
          ];
    const allowedRoles = roles
      .filter((r) => roleOrder.includes(r.id))
      .sort((a, b) => roleOrder.indexOf(a.id) - roleOrder.indexOf(b.id));
    if (allowedRoles.length) {
      const seenInSelect = new Set();
      for (const r of allowedRoles) {
        const groupFonts = fontData.fonts.filter(
          (f) =>
            (f.role || f.category) === r.id &&
            (f.render_ok !== false || f.id === designDraft[role]) &&
            (!f.representative_id ||
              f.representative_id === f.id ||
              f.id === designDraft[role]) &&
            !seenInSelect.has(f.id),
        );
        if (!groupFonts.length) continue;
        const og = el("optgroup");
        const tierPrefix = r.tier === "decor_only" ? "【表现型】" : "【写PPT】";
        og.label = `${tierPrefix}${r.label}（${groupFonts.length}）`;
        for (const f of groupFonts) {
          seenInSelect.add(f.id);
          const langTag = f.script === "cjk" ? "中文" : "英文";
          const o = el(
            "option",
            `[${langTag}] ${f.display_name || f.full_name}` +
              (f.installed ? "" : " · 未安装"),
          );
          o.value = f.id;
          og.append(o);
        }
        select.append(og);
      }
    } else {
      for (const f of fontData.fonts) {
        const o = el("option", f.display_name || f.full_name);
        o.value = f.id;
        select.append(o);
      }
    }
    select.value = designDraft[role];
    select.onchange = () => (designDraft[role] = select.value);
    const box = el("div");
    box.append(
      field(label, select),
      button("看预览并选择", () => openFonts(role)),
    );
    fonts.append(box);
  }
  form.append(fonts);
  function updateMode() {
    const auto = designDraft.selection_mode === "ai";
    for (const [value, b] of modeButtons) {
      b.classList.toggle("primary", value === designDraft.selection_mode);
      b.setAttribute(
        "aria-pressed",
        String(value === designDraft.selection_mode),
      );
    }
    styles.hidden = auto;
    fonts.hidden = auto;
    modeHelp.textContent = auto
      ? "AI 根据原稿内容选择风格与字体；你仍可填写要求，并确认封面。"
      : "选择下方风格与字体，再填写你的设计要求。";
  }
  updateMode();
  const strategy = motionSelect(motionLabels, designDraft.motion_strategy);
  strategy.onchange = () => {
    designDraft.motion_strategy = strategy.value;
    desc.textContent = motionDescriptions[strategy.value];
  };
  const desc = el("p", motionDescriptions[strategy.value], "muted");
  const count = motionSelect(
    { 1: "单张方案", 3: "三个候选" },
    String(designDraft.cover_count),
  );
  count.onchange = () => (designDraft.cover_count = Number(count.value));

  const optRoundLabels = {
    0: "0 轮 · 仅初稿质检（最快）",
    1: "1 轮 · 标准自检优化（默认）",
    2: "2 轮 · 精修（先推翻最弱页，再修细节）",
    3: "3 轮 · 深度打磨上限",
  };
  const optRoundDescs = {
    0: "初稿渲染后只做一次 5 维视觉核验，不自动返修。",
    1: "初稿经独立裁判按 5 维扣分揪出最弱 1~2 页，自动定向修复 1 轮并做保优防退化。",
    2: "第 1 轮允许重排最弱页骨架、第 2 轮收敛为局部细节精修；达标即早停，退化自动回滚最优轮。",
    3: "最多执行 3 轮打分返修（含低反差放映模拟与历史版本保优归档）。",
  };
  const optRounds = motionSelect(optRoundLabels, String(designDraft.optimize_rounds));
  const optDesc = el("p", optRoundDescs[designDraft.optimize_rounds], "muted");
  optRounds.onchange = () => {
    designDraft.optimize_rounds = Number(optRounds.value);
    optDesc.textContent = optRoundDescs[designDraft.optimize_rounds];
  };

  const advDetails = el("details", undefined, "opt-advanced");
  advDetails.append(el("summary", "高级优化参数（早停分数 / 跑满轮次 / 返修生图）"));
  const targetInput = el("input");
  targetInput.type = "number";
  targetInput.min = "70";
  targetInput.max = "98";
  targetInput.value = String(designDraft.target_score);
  targetInput.oninput = () => {
    const v = Number(targetInput.value);
    if (v >= 70 && v <= 98) designDraft.target_score = Math.round(v);
  };
  const forceWrap = el("label", undefined, "opt-check");
  const forceBox = el("input");
  forceBox.type = "checkbox";
  forceBox.checked = !!designDraft.force_all_rounds;
  forceBox.onchange = () => (designDraft.force_all_rounds = forceBox.checked);
  forceWrap.append(forceBox, el("span", "强制跑满设定轮次（关闭达标早停，适合对照实验）"));

  const regenWrap = el("label", undefined, "opt-check");
  const regenBox = el("input");
  regenBox.type = "checkbox";
  regenBox.checked = designDraft.allow_repair_regen !== false;
  regenBox.onchange = () => (designDraft.allow_repair_regen = regenBox.checked);
  regenWrap.append(regenBox, el("span", "允许返修轮次按扣分项局部编辑或重绘 1~2 张底图"));

  advDetails.append(field("达标早停分数（70~98，默认 85）", targetInput), forceWrap, regenWrap);

  form.append(
    el("h2", "制作偏好"),
    field("动态策略", strategy),
    desc,
    field("封面方案", count),
    field("自检优化轮次", optRounds),
    optDesc,
    advDetails,
  );
  const notes = el("textarea");
  notes.rows = 5;
  notes.value = designDraft.notes;
  notes.placeholder =
    "例如：蓝色少一点，标题更醒目。第 3 页保留全部数据，正文不要太密。";
  notes.oninput = () => (designDraft.notes = notes.value);
  form.append(el("h2", "补充要求"), field("你希望怎样设计？", notes));
  summary.append(el("h2", "从初稿到新设计"));
  if (p.pages) {
    const img = el("img");
    img.src = fileURL(`projects/${p.id}/previews/original/001.png`);
    img.alt = "原稿封面";
    summary.append(img);
  }
  summary.append(
    el("p", `${p.pages} 页 · ${statuses[p.status] || p.status}`),
    el("p", "先生成封面供你选择，确认后自动完成整套重设计与检查。原稿保留。"),
  );
  const status = el("p", "", "save-status");
  async function ensureChosenFontsInstalled() {
    if (designDraft.selection_mode === "ai") return;
    let installedAny = false;
    for (const role of ["title_font", "body_font"]) {
      const fid = designDraft[role];
      const f = fid && fontData.fonts.find((x) => x.id === fid);
      if (f && !f.installed) {
        await api("/api/install-font", { font: fid });
        installedAny = true;
      }
    }
    if (installedAny) fontData = await api("/api/fonts");
  }
  summary.append(
    button(
      "保存设计选项",
      async () => {
        await ensureChosenFontsInstalled();
        await api("/api/design-options", designDraft);
        status.textContent = "已保存到本项目";
        await refresh();
      },
      "",
    ),
    button(
      "开始美术重设计",
      async () => {
        await ensureChosenFontsInstalled();
        await api("/api/start-design", designDraft);
        window.designProject = null;
        showPage("project");
        await refresh();
        toast("已开始制作封面，请在项目中查看进度与候选。");
      },
      "primary",
    ),
    status,
  );
  if (["running", "analyzing"].includes(p.status))
    summary.querySelectorAll("button").forEach((b) => (b.disabled = true));
  summary.append(
    el(
      "p",
      "生成需要本机执行环境。遇到缺失能力会显示具体原因，不会自动更换设计策略。",
      "footnote",
    ),
  );
  layout.append(form, summary);
  panel.append(layout);
}
async function openFonts(role = null) {
  fontData = await api("/api/fonts");
  showPage("font");
  const panel = $("#font-panel");
  panel.replaceChildren();
  const heading = el("div", undefined, "heading"),
    title = el("div");
  title.append(
    el("h1", "本地字体库"),
    el("p", "查看真实字形，为项目选择标题与正文字体。"),
  );
  heading.append(title);
  if (window.designProject)
    heading.append(
      button("返回项目设计", () =>
        openDesign(
          state.projects.find((p) => p.id === window.designProject),
          true,
        ),
      ),
    );
  panel.append(heading);
  const target = el("select");
  target.setAttribute("aria-label", "字体应用项目");
  const blank = el("option", "选择要应用字体的项目");
  blank.value = "";
  target.append(blank);
  for (const p of state.projects) {
    const o = el("option", p.name);
    o.value = p.id;
    target.append(o);
  }
  target.value = window.designProject || "";
  target.onchange = () => {
    const p = state.projects.find((p) => p.id === target.value);
    if (p) {
      window.designProject = p.id;
      designDraft = {
        project: p.id,
        selection_mode: p.design_options?.selection_mode || "manual",
        style_id: p.style_id,
        title_font: p.design_options?.title_font?.id || "",
        body_font: p.design_options?.body_font?.id || "",
        cover_count: p.design_options?.cover_count || 1,
        notes: p.design_options?.notes || "",
        motion_strategy: p.motion_strategy || "hybrid",
      };
    } else window.designProject = null;
    render();
  };
  const search = el("input");
  search.placeholder = "搜索字体，如：思源、兰亭、手书、Bebas";
  search.setAttribute("aria-label", "搜索字体");
  const toolbar = el("div", undefined, "toolbar");
  async function install(payload) {
    await api("/api/install-font", payload);
    fontData = await api("/api/fonts");
    render();
  }
  const uninstalledCount = fontData.fonts.filter((f) => !f.installed).length;
  const category = el("select");
  category.setAttribute("aria-label", "字体分类");
  const categoryOf = f => f.role_label || f.category_label || "通用";
  toolbar.append(target, search, category);
  if (uninstalledCount > 0) {
    toolbar.append(
      button(`一键安装全部未装字体（${uninstalledCount}）`, () =>
        install({ all: true }),
      ),
    );
  }
  let activeTier = role ? "ppt_content" : "all";
  let activeScript = role ? "cjk" : "all";
  const tierBar = el("div", undefined, "font-tier-bar");
  const languageBar = el("div", undefined, "font-scene-tabs");
  const count = el("p", undefined, "font-count"),
    list = el("div", undefined, "font-sections");
  panel.append(toolbar, tierBar, languageBar, count, list);

  const roleTierMap = Object.fromEntries(
    (fontData.roles || []).map((r) => [r.id, r.tier]),
  );
  const roleLabelsOf = (f) =>
    f.role_labels?.length ? f.role_labels : [categoryOf(f)];
  const matchesTier = (f, tier) => {
    if (tier === "all") return true;
    const rs = f.roles?.length ? f.roles : [f.role];
    return f.usage_tier === tier || rs.some((rid) => roleTierMap[rid] === tier);
  };

  function matchesFilters(f) {
    const q = search.value.trim().toLowerCase();
    if (q) {
      const hay = [
        f.display_name,
        f.family,
        f.full_name,
        f.usage_tier_label,
        ...roleLabelsOf(f),
        ...(f.traits || []),
        f.usage_tip,
        f.render_note,
        ...(f.sources || []),
      ]
        .join(" ")
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    if (!matchesTier(f, activeTier)) return false;
    if (activeScript === "cjk" && f.script !== "cjk") return false;
    if (activeScript === "latin" && f.script === "cjk") return false;
    return true;
  }

  function visibleFonts() {
    return fontData.fonts.filter(
      (f) => !f.representative_id || f.representative_id === f.id,
    );
  }

  function editFontTagsModal(f) {
    const allRoles = fontData.roles || [];
    const currentRoles = new Set(f.roles?.length ? f.roles : [f.role]);
    const boxes = [];
    const pillsWrap = el("div", undefined, "tag-pills");
    for (const r of allRoles) {
      const chk = el("input");
      chk.type = "checkbox";
      chk.value = r.id;
      chk.checked = currentRoles.has(r.id);
      boxes.push(chk);
      const pill = el("label", undefined, "tag-pill");
      pill.append(chk, el("span", r.label));
      pillsWrap.append(pill);
    }
    const traitsInput = el("input");
    traitsInput.value = (f.traits || []).join("，");
    traitsInput.placeholder = "例如：粗重，前倾，切角";

    const saveBtn = button(
      "保存标签与特征",
      async () => {
        const picked = boxes.filter((b) => b.checked).map((b) => b.value);
        if (!picked.length) throw Error("请至少勾选一个适用用途");
        const traits = traitsInput.value
          .split(/[,，、]/)
          .map((s) => s.trim())
          .filter(Boolean);
        await api("/api/font-tags", {
          font: f.id,
          roles: picked,
          traits,
        });
        fontData = await api("/api/fonts");
        $("#editor").close();
        render();
        toast("已更新字体用途标签，筛选与 AI 选字池已同步");
      },
      "primary",
    );
    modal(`设置用途与特征 · ${f.display_name || f.full_name}`, [
      el(
        "p",
        "一款字体可勾选多个适用用途（第一个勾选作为主排序分类），浏览筛选与 AI 生成候选都会读取同一份标签。",
      ),
      field("适用用途（可多选）", pillsWrap),
      field("字形特点（逗号分隔）", traitsInput),
      saveBtn,
    ]);
  }

  function buildTabs() {
    tierBar.replaceChildren();
    languageBar.replaceChildren();
    const allFonts = visibleFonts();
    const tiers = fontData.tiers || [
      { id: "ppt_content", label: "写 PPT 用字", desc: "标题、正文与引文" },
      { id: "decor_only", label: "表现型字体", desc: "编号、破型、签名与特效" },
    ];

    const tierCards = [
      ...tiers.map((t) => ({
        id: t.id,
        label: t.label,
        desc: t.desc,
        cnt: allFonts.filter((f) => matchesTier(f, t.id)).length,
      })),
      {
        id: "all",
        label: "全部用途",
        desc: "同时浏览写 PPT 用字与表现型字体",
        cnt: allFonts.length,
      },
    ];
    for (const tc of tierCards) {
      const b = button(
        "",
        () => {
          activeTier = tc.id;
          activeScript = tc.id === "ppt_content" ? "cjk" : "all";
          render();
        },
        "font-tier-btn" +
          (activeTier === tc.id ? " active" : "") +
          ` tier-${tc.id}`,
      );
      b.setAttribute("aria-pressed", String(activeTier === tc.id));
      b.append(
        el("strong", `${tc.label}（${tc.cnt}）`),
        el("small", tc.desc),
      );
      tierBar.append(b);
    }

    const tierPool = allFonts.filter((f) => matchesTier(f, activeTier));
    const langWrap = el("span", undefined, "font-lang-switch");
    for (const [sid, slabel] of [
      [
        "cjk",
        `中文（${tierPool.filter((f) => f.script === "cjk").length}）`,
      ],
      ["all", `中英全部（${tierPool.length}）`],
      [
        "latin",
        `英文（${tierPool.filter((f) => f.script !== "cjk").length}）`,
      ],
    ]) {
      const b = button(
        slabel,
        () => {
          activeScript = sid;
          render();
        },
        "font-scene-pill" + (activeScript === sid ? " active" : ""),
      );
      langWrap.append(b);
    }
    languageBar.append(langWrap);
  }

  function makeFontCard(f) {
    const isDecor = f.usage_tier === "decor_only";
    const renderBad = f.render_ok === false;
    const row = el(
        "article",
        undefined,
        "font-card" +
          (isDecor ? " font-card-decor" : " font-card-content") +
          (renderBad ? " font-card-warn" : ""),
      ),
      img = el("img");
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = 250;
      canvas.height = 40;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
      for (let i = 4; i < pixels.length; i += 4) {
        if (Math.abs(pixels[i] - pixels[0]) > 5) return;
      }
      img.replaceWith(el("p", "当前预览引擎无法显示此字体的样字", "muted"));
    };
    img.src = "/api/font-preview/" + encodeURIComponent(f.id);
    img.alt = (f.display_name || f.full_name) + "实际预览";
    img.loading = "lazy";
    const meta =
      f.cjk_glyphs >= 500
        ? `中文 ${f.cjk_glyphs.toLocaleString()} 字 · 字重 ${f.weight || 400}`
        : `纯英文 / 数字 · 字重 ${f.weight || 400}`;
    row.append(el("h3", f.display_name || f.full_name), img);
    if (renderBad) {
      row.append(
        el(
          "p",
          f.render_note || "预览空白，请先验证 PowerPoint 实际显示",
          "font-warn-note",
        ),
      );
    }
    const chips = el("div", undefined, "font-card-chips");
    chips.append(
      el(
        "span",
        f.usage_tier_label || (isDecor ? "表现型字体" : "写 PPT 用字"),
        isDecor ? "chip-tier-decor" : "chip-tier-content",
      ),
    );
    for (const rlabel of roleLabelsOf(f)) {
      chips.append(el("span", rlabel, "chip-role"));
    }
    for (const tr of f.traits || []) {
      chips.append(el("span", tr, "chip-trait"));
    }
    row.append(chips);
    if (f.usage_tip) row.append(el("p", f.usage_tip, "font-usage-tip"));
    row.append(
      el(
        "p",
        `${meta} · ${f.installed ? "已安装" : "未安装"}${f.user_overridden ? " · 已自定义标签" : ""}`,
        "muted",
      ),
    );
    if (!f.installed)
      row.append(button("安装到本机", () => install({ font: f.id })));
    const actionPairs = isDecor
      ? [["title_font", "设为标题字体"]]
      : [
          ["title_font", "设为标题字体"],
          ["body_font", "设为正文字体"],
        ];
    for (const [key, label] of actionPairs) {
      const b = button(
        designDraft?.[key] === f.id ? "已选 · " + label : label,
        async () => {
          if (!window.designProject) throw Error("请先选择应用项目");
          if (!f.installed) {
            await api("/api/install-font", { font: f.id });
            fontData = await api("/api/fonts");
          }
          designDraft[key] = f.id;
          await api("/api/design-options", designDraft);
          await refresh();
          toast("已安装并保存字体选择");
          render();
        },
      );
      b.disabled = !window.designProject || renderBad;
      row.append(b);
    }
    row.append(button("编辑用途标签", () => editFontTagsModal(f)));
    return row;
  }

  function render() {
    buildTabs();
    const pool = visibleFonts().filter(matchesFilters);
    const selected = category.value;
    const labels = [];
    for (const r of fontData.roles || []) {
      if (pool.some((f) => roleLabelsOf(f).includes(r.label)))
        labels.push(r.label);
    }
    category.replaceChildren(new Option("全部用途标签", ""));
    for (const label of labels) category.add(new Option(label, label));
    category.value = labels.includes(selected) ? selected : "";
    const matches = category.value
      ? pool.filter((f) => roleLabelsOf(f).includes(category.value))
      : pool;
    const blankCnt = matches.filter((f) => f.render_ok === false).length;
    count.textContent = `精选 ${visibleFonts().length} 款 · 原库 ${fontData.fonts.length} 款 · 当前匹配 ${matches.length} 款${blankCnt ? `（含 ${blankCnt} 款待验证显示）` : ""} · ${role === "title_font" ? "正在选择标题字体" : role === "body_font" ? "正在选择正文字体" : "支持多用途标签筛选与自定义"}`;
    list.replaceChildren();
    if (!matches.length) {
      list.append(
        el(
          "p",
          "没有匹配的字体，试试更换关键词或筛选条件。",
        ),
      );
      return;
    }
    const grid = el("div", undefined, "font-grid");
    for (const f of matches) grid.append(makeFontCard(f));
    list.append(grid);
  }
  category.onchange = render;
  search.oninput = render;
  render();
}

if (location.hash === "#projects") {
  showPage("project");
  window.addEventListener("load", () => window.scrollTo(0, 0), { once: true });
}

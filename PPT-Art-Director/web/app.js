const $ = (s) => document.querySelector(s);
let state,
  selected,
  uploadKind = "references";
function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function toast(text) {
  const notice = $("#toast");
  const editor = $("#editor");
  (editor.open ? editor : document.body).append(notice);
  notice.textContent = text;
  $("#toast").style.display = "block";
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(
    () => ($("#toast").style.display = "none"),
    7000,
  );
}
const chatExecutionHint = "Codex 后台通道未就绪；可直接通过 Antigravity / Codex 聊天窗执行并回写工作台";
function backgroundReady() {
  if (state?.executor?.available) return true;
  toast(chatExecutionHint);
  return false;
}
async function api(path, data) {
  const r = await fetch(
    path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const out = await r.json();
  if (!r.ok) {
    // Older workbenches return a host-specific message for curated packs.
    if (out.error === "精选风格包由当前 Codex 会话维护；可在聊天中要求调整图片或标注")
      throw Error("精选风格包为只读图集，可在聊天中要求调整图片或标注");
    throw Error(out.error);
  }
  return out;
}
function fileURL(path) {
  return "/files/" + path.split("/").map(encodeURIComponent).join("/");
}
function refURL(ref, s = state.styles.find((item) => item.id === selected)) {
  if (ref.url) return ref.url;
  return fileURL(
    "styles/" +
      (s.path.replaceAll("\\", "/").includes("/styles/custom/") ? "custom/" : "") +
      s.id +
      "/" +
      ref.file,
  );
}
function button(text, fn, cls) {
  const b = el("button", text, cls);
  b.onclick = async () => {
    try {
      b.disabled = true;
      await fn();
    } catch (e) {
      toast(e.message);
    } finally {
      b.disabled = false;
    }
  };
  return b;
}
async function refresh() {
  state = await api("/api/state");
  selected = selected || state.styles[0]?.id;
  drawStyles();
  drawLibrary();
  drawProjects();
}
function drawStyles() {
  $("#styles").replaceChildren(
    ...state.styles.map((s) => {
      const b = button(
        "",
        () => {
          selected = s.id;
          drawStyles();
          drawLibrary();
        },
        "style-choice" + (s.id === selected ? " active" : ""),
      );
      b.dataset.style = s.id;
      b.setAttribute("aria-pressed", String(s.id === selected));
      const representative =
        s.references.find((r) => s.representative_references?.includes(r.id)) ||
        s.references[0];
      if (representative && representative.status !== "invalid") {
        const img = el("img");
        img.src = refURL(representative,s);
        img.alt = "";
        img.loading = "lazy";
        img.className = "style-preview";
        b.append(img);
      } else b.append(el("span", "", "swatch"));
      b.append(el("span", s.name));
      return b;
    }),
  );
}
function drawLibrary(refs) {
  const s = state.styles.find((s) => s.id === selected);
  if (!s) return;
  $("#style-name").textContent = s.name;
  $("#style-description").textContent = s.description;
  for (const id of ["upload-ref", "upload-asset", "auto-tags", "import-inbox", "import-folder", "synthesize-style"])
    $("#" + id).hidden = !!s.read_only;
  $("#readonly-notice").hidden = !s.read_only;
  $("#synthesize-style").disabled = !s.references.some(r => r.kind === "references" && r.status !== "invalid") || [state.style_jobs,state.tag_jobs].some(jobs => jobs?.[selected]?.status === "running");
  refs = refs || s.references;
  $("#stats").textContent =
    `${refs.length} 张图片 · ${refs.filter((r) => r.status === "unlabeled").length} 张待标注`;
  const sj = state.style_jobs?.[selected];
  if (sj) $("#stats").textContent += " · " + (sj.status === "running" ? "AI 正在看图提炼设计规则…" : sj.status === "failed" ? "提炼失败：" + sj.error : "规则已提炼") + (sj.tag_error ? " · 补标未启动：" + sj.tag_error : "");
  const tj = state.tag_jobs?.[selected];
  if (tj)
    $("#stats").textContent +=
      ` · 标注 ${tj.done}/${tj.total}（${tj.status === "running" ? "进行中" : tj.status === "failed" ? "失败：" + tj.error : "完成"}）`;
  const gallery = $("#gallery");
  gallery.replaceChildren();
  if (!refs.length) {
    const n = el("div", undefined, "empty");
    const frames = el("div", undefined, "frames");
    frames.append(el("span"), el("span"));
    n.append(
      frames,
      el("h2", "把喜欢的设计放进来"),
      el("p", "先按风格大致归类就好，无需逐张填写专业标签。"),
      button("选择参考图片", () => $("#file-picker").click()),
    );
    gallery.append(n);
    return;
  }
  for (const ref of refs) {
    const b = button("", () => editRef(ref), "reference");
    if (ref.status !== "invalid") {
      const img = el("img");
      img.src = refURL(ref);
      img.alt = ref.notes || "视觉参考";
      img.loading = "lazy";
      b.append(img);
    }
    const info = el("div");
    info.append(
      el("b", ref.page_type?.join(" / ") || "待整理参考"),
      el(
        "small",
        ref.status === "invalid"
          ? ref.error
          : `${ref.width} × ${ref.height} · ${ref.status === "unlabeled" ? "待视觉标注" : "已标注"}`,
      ),
    );
    b.append(info);
    gallery.append(b);
  }
}
function modal(title, nodes) {
  $("#editor").classList.remove("motion-settings");
  $("#editor-title").textContent = title;
  $("#editor-body").replaceChildren(...nodes);
  $("#editor-body").scrollTop = 0;
  if (!$("#editor").open) $("#editor").showModal();
}
function editRef(ref) {
  if (ref.external) {
    const photo = el("img");
    photo.src = ref.url;
    photo.alt = ref.notes;
    const link = el("a", "查看原图");
    link.href = ref.url;
    link.target = "_blank";
    link.rel = "noopener";
    modal(ref.page_type.join(" / "), [
      photo,
      el("p", ref.notes),
      el("h3", "用于 16∶9 页面"),
      el("p", ref.landscape_adaptation || ref.adaptation),
      el("p", ref.adaptation),
      link,
    ]);
    return;
  }
  const img = el("img");
  img.src = refURL(ref);
  const label = el(
    "p",
    "可修改页型、特征、构图和来源；这些标注帮助挑选参考图。",
  );
  const input = el("div"),
    pills = el("div", undefined, "tag-pills"),
    fields = {},
    boxes = [];
  for (const type of [
    "cover",
    "section",
    "content",
    "chart",
    "comparison",
    "showcase",
    "ending",
  ]) {
    const check = el("input");
    check.type = "checkbox";
    check.value = type;
    check.checked = (ref.page_type || []).includes(type);
    boxes.push(check);
    const pill = el("label", undefined, "tag-pill");
    pill.append(check, el("span", type));
    pills.append(pill);
  }
  input.append(field("适用页型（可多选）", pills));
  for (const [key, label] of Object.entries({
    density: "密度",
    focal_point: "视觉焦点",
    features: "特征词（逗号分隔）",
    notes: "备注",
    source: "来源",
  })) {
    const node = el(key === "density" ? "select" : "input");
    if (key === "density")
      for (const val of ["", "low", "medium", "high"]) {
        const o = el("option", val || "未定");
        o.value = val;
        node.append(o);
      }
    node.value =
      key === "features"
        ? (ref.features || []).join("，")
        : (ref.composition?.[key] ?? ref[key] ?? "");
    fields[key] = node;
    input.append(field(label, node));
  }
  function tags() {
    return {
      page_type: boxes.filter((b) => b.checked).map((b) => b.value),
      features: fields.features.value
        .split(/[,，]/)
        .map((v) => v.trim())
        .filter(Boolean),
      composition: {
        ...ref.composition,
        density: fields.density.value,
        focal_point: fields.focal_point.value,
      },
      notes: fields.notes.value,
      source: fields.source.value,
    };
  }
  const actions = el("div", undefined, "actions");
  actions.append(
    button(
      "保存标注",
      async () => {
        await api("/api/tags", {
          style: selected,
          file: ref.file,
          tags: tags(),
        });
        $("#editor").close();
        await refresh();
      },
      "primary",
    ),
    button("移出图集", async () => {
      await api("/api/remove-reference", { style: selected, file: ref.file });
      $("#editor").close();
      await refresh();
    }),
  );
  modal("参考图标注", [img, label, input, actions]);
}
function labeledInput(label, control) {
  const container = el("label", label, "wizard-field");
  container.append(control);
  return container;
}

function checkbox(label, checked) {
  const input = el("input");
  input.type = "checkbox";
  input.checked = checked;
  const node = el("label", undefined, "wizard-check");
  node.append(input, document.createTextNode(label));
  return {input, node};
}

function importSummary(result) {
  return [`已导入 ${result.imported} 张，跳过 ${result.skipped} 张`, ...result.warnings,
    result.style_job ? "已启动 AI 提炼" : ""].filter(Boolean).join(" · ");
}

function wizardModes(manual, switchMode) {
  const bar = el("div", undefined, "wizard-modes");
  for (const [index, title] of ["以图建风格", "高级：手写 YAML"].entries()) {
    const active = Boolean(index) === manual;
    const tab = button(title, switchMode, active ? "primary" : "");
    tab.disabled = active;
    tab.setAttribute("aria-pressed",String(active));
    bar.append(tab);
  }
  return bar;
}
function newStyleWizard() {
  const name = el("input"), dir = el("input"), notes = el("textarea"), id = el("input");
  name.placeholder = "例如：赛博酸性杂志、极简科研白皮书";
  dir.placeholder = "可选：粘贴本机图片目录";
  notes.placeholder = "配色倾向、留白程度、想要或不想出现的元素";
  const advanced = el("details");
  advanced.append(el("summary", "自定义风格 ID"), labeledInput("留空自动生成", id));
  const inbox = checkbox("同时导入 inbox 待整理图片", false);
  const auto = checkbox("创建后由 AI 提炼规则并逐张打标", !!state.executor?.available);
  auto.input.disabled = !state.executor?.available;
  const picker = el("input");
  picker.type = "file";
  picker.multiple = true;
  picker.accept = "image/png,image/jpeg,image/webp";
  const drop = labeledInput("拖入图片，或选择图片文件", picker);
  drop.classList.add("wizard-drop");
  const previews = el("div", undefined, "wizard-previews"), count = el("small");
  const files = new Map();
  function addFiles(incoming) {
    for (const file of incoming) {
      if (!/\.(png|jpe?g|webp)$/i.test(file.name)) continue;
      const key = JSON.stringify([file.name,file.size,file.lastModified]);
      if (files.has(key)) continue;
      const url = URL.createObjectURL(file);
      files.set(key, {file,url});
      const item = el("div"), img = el("img");
      img.src = url;
      img.alt = file.name;
      item.append(img,button("移除 " + file.name, () => {
        files.delete(key);
        URL.revokeObjectURL(url);
        item.remove();
        count.textContent = `已选 ${files.size} 张`;
      }));
      previews.append(item);
    }
    count.textContent = `已选 ${files.size} 张`;
  }
  picker.onchange = () => { addFiles(picker.files); picker.value = ""; };
  drop.ondragover = e => e.preventDefault();
  drop.ondrop = e => { e.preventDefault(); addFiles(e.dataTransfer.files); };
  const form = el("div", undefined, "wizard-form");
  form.append(labeledInput("风格名称", name),drop,count,previews,labeledInput("本机图片文件夹（可选，填写绝对路径）",dir),inbox.node,
    labeledInput("审美偏好（可选）",notes),auto.node,advanced);
  if (auto.input.disabled) form.append(el("small",chatExecutionHint));
  form.append(button("创建风格",async () => {
    if (!name.value.trim()) { name.focus(); throw Error("请输入风格名称"); }
    const images = [];
    for (const {file} of files.values()) images.push({name:file.name,data:await base64(file)});
    const result = await api("/api/create-style",{name:name.value.trim(), id:id.value.trim(),local_dir:dir.value.trim(),
      notes:notes.value.trim(),from_inbox:inbox.input.checked,auto_synthesize:auto.input.checked,images});
    selected = result.style.id;
    $("#editor").close();
    await refresh();
    toast(importSummary(result));
  },"primary"));
  $("#editor").addEventListener("close", () => { for (const {url} of files.values()) URL.revokeObjectURL(url); },{once:true});
  function show() {
    modal("新建视觉风格",[wizardModes(false,()=>rules(true,show)),form]);
  }
  show();
}

function folderDialog() {
  const sid = selected, path = el("input"), kind = el("select");
  for (const [value,label] of [["references","参考图"],["assets","可用素材"]]) {
    const option = el("option",label);
    option.value = value;
    kind.append(option);
  }
  modal("导入本机文件夹",[labeledInput("绝对路径",path),labeledInput("导入为",kind),button("导入",async()=>{
    const result = await api("/api/import-style-folder",{style:sid,path:path.value.trim(),kind:kind.value});
    $("#editor").close(); await refresh(); toast(importSummary(result));
  },"primary")]);
}

function synthesisDialog() {
  if (!backgroundReady()) return;
  const sid = selected, notes = el("textarea"), chain = checkbox("同时补标未标注图片",true);
  modal("AI 提炼规则",[el("p","将从参考图提炼设计规则，当前版本会保留在历史备份中。"),labeledInput("本次调整说明（可选）",notes),chain.node,button("开始提炼",async()=>{
    await api("/api/synthesize-style",{style:sid,notes:notes.value,chain_tag:chain.input.checked});
    $("#editor").close(); await refresh();
  },"primary")]);
}

function rules(create = false, back = newStyleWizard) {
  const s = state.styles.find((s) => s.id === selected);
  const id = el("input");
  id.placeholder = "例如：my-editorial";
  id.value = create ? "" : s.id;
  id.disabled = !create;
  const input = el("textarea");
  input.value = create
    ? "id: my-style\nname: 我的风格\nversion: 1\ndescription: 描述你希望的视觉语言\ndesign_principles:\n  - 根据内容建立清晰的阅读层级\navoid:\n  - 机械重复相同构图\n"
    : s.yaml;
  input.readOnly = !create && s.read_only;
  modal(create ? "新建视觉风格" : "设计规则", [
    ...(create ? [wizardModes(true,back)] : []),
    el("label", "风格 ID"),
    id,
    el("label", "风格规则（YAML）"),
    input,
    ...(input.readOnly ? [el("p","精选图集仅供查看")] : [button(
      "保存风格",
      async () => {
        await api("/api/style", { id: id.value, yaml: input.value, create });
        selected = id.value;
        $("#editor").close();
        await refresh();
      },
      "primary",
    )]),
  ]);
}
const statuses = {
  static_reviewed: "静态画面已检查",
  local_review_pending: "文件已导出 · 等待本机续验",
  technical_verified: "已导出 · 待内容与美术检查",
  analyzing: "读取并渲染原稿",
  ready: "原稿已准备好",
  intake_failed: "导入需要处理",
  awaiting_codex: "等待 Agent 执行",
  running: "正在生成…",
  execution_interrupted: "制作已中断，可重新执行",
  execution_failed: "执行需要处理",
  execution_blocked: "执行受阻",
  choose_cover: "请选择封面",
  cover_confirmed: "封面已确认",
  verified: "已导出并渲染",
  cancelled: "已停止",
};
const optDimensionLabels = [
  ["semantics_hierarchy", "语义与层级"],
  ["figure_ground_continuity", "图文连通"],
  ["typography_editability", "字体可编辑"],
  ["deck_rhythm_anti_clone", "节奏反同构"],
  ["craft_restraint", "完成与克制"],
];
const revisionOpTypes = [
  ["auto", "自动判断"],
  ["overlay_native", "叠加原生元素"],
  ["edit_image", "局部编辑底图"],
  ["replace_bg", "更换底图"],
  ["restructure", "推翻重排本页"],
];

function appendSourceBadge(parent, host, engine) {
  const labels = new Map([
    ["antigravity", "Antigravity"], ["codex", "Codex"],
    ["nano-banana", "Nano Banana"], ["gpt-image", "GPT Image"],
  ]);
  const source = [host, engine].filter(Boolean).map(value => labels.get(value) || value);
  if (source.length) parent.append(el("span", source.join(" · "), "source-badge"));
}

function renderScoreSummary(sc, changeVer, unchangedCheck) {
  const box = el("div", undefined, "evidence-box");
  if (sc && typeof sc.total === "number") {
    const head = el("div", undefined, "evidence-head");
    head.append(
      el("strong", `自检评分：${sc.total} / 100（Round ${sc.round ?? 0}）`),
      el(
        "span",
        sc.vetoes?.length ? `命中 ${sc.vetoes.length} 项 P0 否决` : "无 P0 硬否决",
        sc.vetoes?.length ? "badge-warn" : "badge-ok",
      ),
    );
    box.append(head);
    if (sc.dimensions) {
      const bars = el("div", undefined, "score-bars");
      for (const [key, label] of optDimensionLabels) {
        const val = sc.dimensions[key];
        if (typeof val !== "number") continue;
        const row = el("div", undefined, "score-bar-row");
        const track = el("div", undefined, "score-bar-track");
        const fill = el("div", undefined, "score-bar-fill");
        fill.style.width = `${Math.max(0, Math.min(100, (val / 20) * 100))}%`;
        track.append(fill);
        row.append(el("span", label, "score-bar-label"), track, el("b", `${val}/20`));
        bars.append(row);
      }
      box.append(bars);
    }
    if (sc.weakest_pages?.length) {
      box.append(el("p", `最弱页聚焦：第 ${sc.weakest_pages.join("、")} 页`, "muted"));
    }
    if (sc.summary) box.append(el("p", sc.summary, "evidence-note"));
  }
  if (unchangedCheck && Array.isArray(unchangedCheck.checked_pages) && unchangedCheck.checked_pages.length) {
    box.append(
      el(
        "p",
        unchangedCheck.passed
          ? `未选页保护通过：第 ${unchangedCheck.checked_pages.join("、")} 页像素无意外漂移`
          : `未选页漂移警告：第 ${(unchangedCheck.changed_unexpected || []).join("、")} 页超出阈值`,
        unchangedCheck.passed ? "badge-ok" : "badge-warn",
      ),
    );
  }
  if (changeVer) {
    const lines = Array.isArray(changeVer)
      ? changeVer.map((x) => (typeof x === "string" ? x : `第 ${x.page || "?"} 页：${x.observed_change || x.detail || ""}`))
      : [String(changeVer)];
    const cvWrap = el("div", undefined, "cv-note");
    cvWrap.append(el("b", "针对用户原话的实渲染核验："));
    for (const ln of lines) cvWrap.append(el("p", ln));
    box.append(cvWrap);
  }
  return box;
}
function drawProjects() {
  const saved = new Map(
    [...document.querySelectorAll("#projects article")].map((c) => [
      c.dataset.pid,
      {
        open: [...c.querySelectorAll("details")].map((d) => d.open),
        scroll: [...c.querySelectorAll(".slides")].map((d) => d.scrollLeft),
      },
    ]),
  );
  $("#executor").textContent = state.executor?.available ? state.executor.detail : chatExecutionHint;
  $("#projects").replaceChildren();
  for (const p of state.projects) {
    const card = el("article", undefined, "project");
    card.dataset.outputFormat = "pptx";
    card.dataset.updated = p.updated_at || p.created_at || 0;
    card.append(el("span", "PPTX", "output-badge"));
    if (state.executor?.delete_available) card.append(projectMenu(p));
    card.append(
      el("h2", p.name),
      el(
        "p",
        `${statuses[p.status] || p.status} · ${p.pages} 页 · ${state.styles.find((s) => s.id === p.style_id)?.name || p.style_id}`,
        "muted",
      ),
    );
    if (p.last_host || p.last_image_engine)
      appendSourceBadge(card, p.last_host, p.last_image_engine);
    else appendSourceBadge(card, p.host, p.image_engine);
    const metaBadges = el("div", undefined, "meta-badges");
    const optRounds = p.design_options?.optimize_rounds ?? 1;
    metaBadges.append(el("span", `自检优化：${optRounds} 轮`, "score-pill"));
    if (p.latest_scorecard && typeof p.latest_scorecard.total === "number") {
      metaBadges.append(
        el(
          "span",
          `最新自检 ${p.latest_scorecard.total} 分`,
          p.latest_scorecard.vetoes?.length ? "badge-warn" : "badge-ok",
        ),
      );
    }
    if (p.unchanged_pages_check?.checked_pages?.length) {
      metaBadges.append(
        el(
          "span",
          p.unchanged_pages_check.passed ? "未选页零变动" : "未选页有漂移",
          p.unchanged_pages_check.passed ? "badge-ok" : "badge-warn",
        ),
      );
    }
    card.append(metaBadges);
    if (p.status === "running") {
      const progress = el(
        "p",
        "正在生成… 完成后会在这里显示结果。",
        "generation-status",
      );
      progress.setAttribute("role", "status");
      card.append(progress);
    }
    if (p.error) card.append(el("p", p.error, "error"));
    const actions = el("div", undefined, "actions");
    if (
      state.executor?.cancel_available &&
      (["running", "execution_interrupted"].includes(p.status) ||
        p.cleanup_required)
    )
      actions.append(
        button(
          "停止生成",
          async () => {
            const r = await api("/api/cancel", { project: p.id });
            await refresh();
            toast(r.message || "已停止生成");
          },
          "stop-generation",
        ),
      );
    if (
      [
        "local_review_pending",
        "execution_blocked",
        "execution_failed",
        "technical_verified",
        "verified",
      ].includes(p.status)
    ) {
      actions.append(
        button("本机续验已有 PPTX", async () => {
          const r = await api("/api/resume-render", { project: p.id });
          await refresh();
          toast("已完成本机渲染核验：" + (statuses[r.status] || r.status));
        }),
      );
    }
    if (p.output) {
      const receipt = p.motion_export?.audit;
      card.append(
        el("p", p.review_status || "静态检查范围未登记"),
        el(
          "p",
          receipt
            ? "动画写入记录：" +
                receipt.pages
                  .map(
                    (r) =>
                      r.page + "页 " + r.decision + "（" + r.effects + "项）",
                  )
                  .join("，")
            : "动画写入：未核验",
        ),
        el("p", "实际放映：未验证"),
      );
    }
    if (p.pages) {
      actions.append(
        button("编辑 PPT", () => lightbox(p, 1, Boolean(p.output_preview), null, null, true)),
        button("选择设计方式 · 开始制作", () => openDesign(p), "primary"),
      );
    }
    if (p.active_job && p.status !== "running")
      actions.append(
        button(
          p.status === "execution_interrupted"
            ? "重新执行中断任务"
            : "执行当前设计任务",
          async () => {
            await api("/api/run", { project: p.id });
            await refresh();
          },
          "primary",
        ),
      );
    if (p.active_job)
      actions.append(
        button("复制执行任务位置", () =>
          copy(
            state.root +
              "\\projects\\" +
              p.id +
              "\\jobs\\" +
              p.active_job +
              "\\task.md",
          ),
        ),
      );
    actions.append(
      button("本机工程归档", () =>
        modal("本机工程归档", [
          el(
            "p",
            "包含内部任务、提示词、设计要求和本机路径，仅供本机留存。对外分享请使用“交付成品”。",
          ),
          button("下载本机归档", async () => {
            const r = await api("/api/export-project", { project: p.id });
            const a = el("a");
            a.href = fileURL(r.file);
            a.download = "local-archive.zip";
            a.click();
            $("#editor").close();
          }),
        ]),
      ),
    );
    if (p.output || p.motion_export?.file)
      actions.append(
        button("交付成品", async () => {
          const r = await api("/api/export-delivery", { project: p.id });
          const a = el("a");
          a.href = fileURL(r.file);
          a.download = "delivery.zip";
          a.click();
        }),
      );
    if (p.output) actions.append(button("修改指定页面", () => revisionForm(p)));
    card.append(actions);
    if (p.covers.length) {
      const covers = el("div", undefined, "covers");
      for (const c of p.covers) {
        const b = button(
          p.selected_cover?.id === c.id ? "当前视觉锚点" : "选用这张封面",
          async () => {
            const result = await api("/api/select-cover", {
              project: p.id,
              cover: c.id,
            });
            await refresh();
            toast(
              result.status === "running"
                ? "封面已记录，开始整套制作"
                : "封面已记录，整套制作任务已准备：" + result.task_path,
            );
          },
        );
        if (c.style_id !== p.style_id) {
          b.disabled = true;
          b.textContent = "历史风格封面 · 请生成新方案";
        }
        const img = el("img");
        img.src = fileURL("projects/" + p.id + "/" + c.file);
        img.alt = "实际封面候选";
        b.prepend(img);
        appendSourceBadge(b, c.host, c.image_engine);
        covers.append(b);
      }
      card.append(covers);
    }
    const slides = el("div", undefined, "slides");
    for (let i = 1; i <= p.pages; i++) {
      const img = el("img");
      img.src = fileURL(
        `projects/${p.id}/previews/original/${String(i).padStart(3, "0")}.png`,
      );
      img.alt = `原稿第 ${i} 页`;
      img.loading = "lazy";
      img.onclick = () => lightbox(p, i, false);
      slides.append(img);
    }
    card.append(slides);
    if (p.output_preview) {
      card.append(el("p", p.review_status || "输出预览"));
      if (Array.isArray(p.versions) && p.versions.length) {
        const strip = el("div", undefined, "version-strip");
        strip.append(el("span", "版本与轮次：", "muted"));
        for (const v of p.versions) {
          const active = v.id === p.active_version_id || (!p.active_version_id && v.output_preview === p.output_preview);
          const lbl = (v.label || v.id) + (v.is_best ? " ★" : "");
          const pill = button(
            lbl,
            () => lightbox(p, 1, true, v.id),
            "version-pill" + (active ? " active" : ""),
          );
          pill.title = active ? "当前采用版本 · 点击进入审稿/圈选修改" : "点击预览此历史版本或切换采用";
          strip.append(pill);
        }
        if (p.contact_sheet)
          strip.append(button("总览图", () => lightbox(p, 1, true, p.active_version_id, "总览图"), "version-pill"));
        if (p.low_contrast_proof)
          strip.append(button("低反差模拟", () => lightbox(p, 1, true, p.active_version_id, "低反差模拟"), "version-pill"));
        card.append(strip);
      }
      if (p.latest_scorecard || p.latest_change_verification || p.unchanged_pages_check) {
        const evDetails = el("details", undefined, "evidence-details");
        evDetails.append(
          el("summary", "查看 5 维评分与修订核验证据"),
          renderScoreSummary(p.latest_scorecard, p.latest_change_verification, p.unchanged_pages_check),
        );
        card.append(evDetails);
      }
      const after = el("div", undefined, "slides");
      for (let i = 1; i <= p.pages; i++) {
        const img = el("img");
        img.src = fileURL(
          `projects/${p.id}/${p.output_preview}/${String(i).padStart(3, "0")}.png`,
        );
        img.alt = `新稿第 ${i} 页`;
        img.onclick = () => lightbox(p, i, true);
        after.append(img);
      }
      card.append(after);
    }
    if (p.output) {
      const a = el("a", "下载基础稿 PPTX");
      a.href = fileURL(`projects/${p.id}/${p.output}`);
      a.download = "redesigned.pptx";
      card.append(a);
    }
    card.dataset.pid = p.id;
    appendMotionControls(card, p);
    appendLog(card, p);
    $("#projects").append(card);
    const old = saved.get(p.id);
    if (old) {
      card
        .querySelectorAll("details")
        .forEach((d, i) => (d.open = !!old.open[i]));
      card
        .querySelectorAll(".slides")
        .forEach((d, i) => (d.scrollLeft = old.scroll[i] || 0));
    }
  }
  if (window.studio) window.studio.render();
  else if (!state.projects.length)
    $("#projects").append(
      el("div", "导入已有 PPTX，然后为项目选择风格和设计要求。", "empty"),
    );
}
async function job(p, stage, count) {
  const result = await api("/api/job", { project: p.id, stage, count });
  await refresh();
  toast("任务已准备，复制此文件位置到 Antigravity / Codex 聊天窗：" + result.task_path);
}
function coverForm(p) {
  const file = el("input");
  file.placeholder = "例如：cover-01.png（文件需放入本项目 covers 目录）";
  const source = el("input");
  source.placeholder = "生成工具、提示词记录位置，或用户提供";
  modal("登记真实封面", [
    el("p", state.root + "\\projects\\" + p.id + "\\covers"),
    el("label", "文件名"),
    file,
    el("label", "来源与生成记录"),
    source,
    button(
      "登记方案",
      async () => {
        await api("/api/register-cover", {
          project: p.id,
          file: file.value,
          provenance: source.value,
        });
        $("#editor").close();
        await refresh();
      },
      "primary",
    ),
  ]);
}
async function copy(text) {
  await navigator.clipboard.writeText(text);
  toast("已复制：" + text);
}
async function base64(file) {
  const limits = await api("/api/version");
  if (file.size > limits.max_upload_bytes)
    throw Error("文件超过 100 MB 上传限制");
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result.split(",")[1]);
    r.onerror = reject;
    r.readAsDataURL(file);
  });
}
$("#library-tab").onclick = () => {
  $("#library-panel").hidden = false;
  $("#project-panel").hidden = true;
  $("#library-tab").classList.add("active");
  $("#project-tab").classList.remove("active");
};
$("#project-tab").onclick = () => {
  $("#library-panel").hidden = true;
  $("#project-panel").hidden = false;
  $("#project-tab").classList.add("active");
  $("#library-tab").classList.remove("active");
};
$("#upload-ref").onclick = () => {
  uploadKind = "references";
  $("#file-picker").click();
};
$("#upload-asset").onclick = () => {
  uploadKind = "assets";
  $("#file-picker").click();
};
$("#file-picker").onchange = async (e) => {
  try {
    for (const f of e.target.files) {
      await api("/api/upload", {
        style: selected,
        kind: uploadKind,
        name: f.name,
        data: await base64(f),
      });
    }
    await refresh();
    toast("图片已导入；视觉标签等待分析");
  } catch (err) {
    toast(err.message);
  } finally {
    e.target.value = "";
  }
};
$("#upload-ppt").onclick = () => $("#ppt-picker").click();
$("#ppt-picker").onchange = async (e) => {
  try {
    const f = e.target.files[0];
    if (!f) return;
    toast("正在导入并渲染原稿…");
    await api("/api/project", {
      name: f.name,
      style: selected,
      data: await base64(f),
      ...(window.motionUploadOptions || {}),
    });
    await refresh();
  } catch (err) {
    toast(err.message);
  } finally {
    e.target.value = "";
  }
};
$("#rules-button").onclick = () => rules();
$("#new-style").onclick = newStyleWizard;
$("#import-folder").onclick = folderDialog;
$("#synthesize-style").onclick = synthesisDialog;
$("#search-button").onclick = async () => {
  try {
    drawLibrary(
      await api("/api/retrieve", {
        style: selected,
        query: $("#search").value,
      }),
    );
  } catch (e) {
    toast(e.message);
  }
};
$("#all-refs").onclick = () => drawLibrary();
$("#copy-inbox").onclick = () => copy(state.inbox);
$("#import-inbox").onclick = async () => {
  try {
    const r = await api("/api/import-inbox", { style: selected });
    await refresh();
    toast(`已复制 ${r.imported} 张图片到当前风格，待整理原图保留`);
  } catch (e) {
    toast(e.message);
  }
};
let progressPending = false,
  progressError = false;
async function pollProgress() {
  if (!state || document.hidden) return;
  const update = await api("/api/progress");
  const tagsChanged =
    JSON.stringify(state.tag_jobs) !== JSON.stringify(update.tag_jobs) ||
    JSON.stringify(state.style_jobs) !== JSON.stringify(update.style_jobs);
  const projectsChanged =
    JSON.stringify(state.projects) !== JSON.stringify(update.projects);
  state.projects = update.projects;
  if (projectsChanged) drawProjects();
  else
    document
      .querySelectorAll("#projects details")
      .forEach((d) => d.dispatchEvent(new Event("refresh-job-log")));
  if (tagsChanged) {
    const fresh = await api("/api/state");
    state.styles = fresh.styles;
    state.style_jobs = fresh.style_jobs;
    state.tag_jobs = fresh.tag_jobs;
    drawStyles();
    drawLibrary();
  }
}
refresh().catch((e) => toast(e.message));
setInterval(async () => {
  if (progressPending) return;
  progressPending = true;
  try {
    await pollProgress();
    progressError = false;
  } catch (e) {
    if (!progressError)
      toast("进度更新失败，请检查工作台连接。当前任务不因此停止。");
    progressError = true;
  } finally {
    progressPending = false;
  }
}, 7000);

$("#auto-tags").onclick = async () => {
  if (!backgroundReady()) return;
  try {
    const r = await api("/api/tag-references", { style: selected });
    toast(
      r.status === "running"
        ? "开始逐张看图标注，可继续浏览"
        : "没有待标注图片",
    );
    await refresh();
  } catch (e) {
    toast(e.message);
  }
};

function revisionForm(p, page, preset = {}) {
  const input = el("textarea");
  input.rows = 4;
  if (preset.instruction) input.value = preset.instruction;
  else if (page) input.value = "第 " + page + " 页：";
  input.placeholder = "例如：左上眉标旁加一组细点线，右侧大弧与云层保持不动。";

  const pagesInput = el("input");
  pagesInput.value = preset.pages ? preset.pages.join(",") : (page ? String(page) : "");
  pagesInput.placeholder = "目标页码，如 3 或 2,3（留空则不限制）";

  let selectedOp = preset.op_type || "auto";
  const opBar = el("div", undefined, "op-pills");
  const opBtns = [];
  for (const [val, lbl] of revisionOpTypes) {
    const b = button(
      lbl,
      () => {
        selectedOp = val;
        opBtns.forEach(([v, btn]) => btn.classList.toggle("active", v === selectedOp));
      },
      "op-pill" + (val === selectedOp ? " active" : ""),
    );
    opBtns.push([val, b]);
    opBar.append(b);
  }

  let shotData = null;
  const shotInput = el("input");
  shotInput.type = "file";
  shotInput.accept = "image/png,image/jpeg,image/webp";
  const shotStatus = el("span", "可选：附带参考截图", "muted");
  shotInput.onchange = async () => {
    const f = shotInput.files[0];
    if (!f) {
      shotData = null;
      shotStatus.textContent = "可选：附带参考截图";
      return;
    }
    shotData = await base64(f);
    shotStatus.textContent = "已附截图：" + f.name;
  };

  async function submitRev(autoRun) {
    if (!input.value.trim()) throw Error("请填写修改要求");
    const parsedPages = pagesInput.value
      .split(/[,，\s]+/)
      .map((s) => Number(s.trim()))
      .filter((n) => Number.isInteger(n) && n >= 1 && n <= p.pages);
    const revSpec = {
      base_version_id: preset.base_version_id || p.active_version_id || "",
      target_pages: parsedPages,
      op_type: selectedOp,
      regions: preset.regions || [],
    };
    if (shotData) revSpec.reference_image_data = shotData;
    const jobRes = await api("/api/job", {
      project: p.id,
      stage: "revision",
      instruction: input.value.trim(),
      revision_spec: revSpec,
      auto_run: !!autoRun,
    });
    $("#editor").close();
    await refresh();
    toast(
      autoRun
        ? "已启动定向修改任务（将自动核验未选页零变动）"
        : "定向修改任务已准备：" + jobRes.task_path,
    );
  }

  const btns = el("div", undefined, "actions");
  btns.append(button("准备修改任务", () => submitRev(false), "primary"));
  if (state.executor?.available)
    btns.append(button("立即后台执行修改", () => submitRev(true)));

  modal("局部定向修改", [
    el(
      "p",
      "指定目标页码、操作级别与修改原话。后端将冻结未选页面，并在渲染后自动核查像素变动与用户原话验收证据。",
    ),
    el("label", "目标页码"),
    pagesInput,
    el("label", "操作级别（避免把微调做成整页重绘）"),
    opBar,
    el("label", "修改原话"),
    input,
    el("label", "参考截图（可选）"),
    shotInput,
    shotStatus,
    btns,
  ]);
}

function projectMenu(p) {
  const menu = el("details", undefined, "project-menu");
  const trigger = el("summary", "▾");
  trigger.setAttribute("aria-label", "项目操作：" + p.name);
  const remove = button(
    "删除项目文件",
    () => {
      menu.open = false;
      modal("删除项目文件", [
        el("p", p.name),
        el(
          "p",
          "将移除本项目的导入副本、生成结果、预览和任务文件，放入工作台回收目录。外部原文件、公共图集和字体库不受影响。",
        ),
        button(
          "确认删除",
          async () => {
            const result = await api("/api/delete-project", { project: p.id });
            $("#editor").close();
            if (window.designProject === p.id) window.designProject = null;
            await refresh();
            toast(result.message);
          },
          "stop-generation",
        ),
        button("取消", () => $("#editor").close()),
      ]);
    },
    "stop-generation",
  );
  if (["running", "analyzing", "execution_interrupted"].includes(p.status)) {
    remove.disabled = true;
    remove.title = "请先停止或等待当前任务完成";
  }
  menu.append(trigger, remove);
  return menu;
}

function appendLog(card, p) {
  if (
    !p.active_job ||
    ![
      "running",
      "execution_failed",
      "execution_blocked",
      "execution_interrupted",
      "local_review_pending",
    ].includes(p.status)
  )
    return;
  const d = el("details"),
    out = el("pre"),
    elapsed = el("span");
  d.append(el("summary", "查看执行日志"), out);
  card.append(elapsed, d);
  async function load() {
    try {
      const r = await api("/api/job-log/" + encodeURIComponent(p.id));
      const sec = r.elapsed_seconds;
      elapsed.textContent =
        "已运行 " +
        String(Math.floor(sec / 60)).padStart(2, "0") +
        ":" +
        String(sec % 60).padStart(2, "0");
      if (d.open) out.textContent = r.tail || "暂无日志";
    } catch (e) {
      out.textContent = e.message;
    }
  }
  d.addEventListener("refresh-job-log", () => {
    if (d.open || p.status === "running") load();
  });
  d.ontoggle = () => {
    if (d.open) load();
  };
  if (p.status === "running") load();
}
async function lightbox(p, page, newFirst, initialVersionId = null, initialMode = null, startEditing = false) {
  const body = el("div"),
    controls = el("div", undefined, "actions lightbox-toolbar"),
    evidenceArea = el("div"),
    regionPanel = el("div", undefined, "region-panel"),
    editor = $("#editor");

  let versionList = Array.isArray(p.versions) && p.versions.length ? p.versions.slice() : [];
  if (!versionList.length && p.output_preview) {
    try {
      const vi = await api("/api/versions/" + encodeURIComponent(p.id));
      versionList = vi.versions || [];
      p.active_version_id = vi.active_version_id;
    } catch {
      versionList = [];
    }
  }
  let selectedVerId =
    initialVersionId ||
    p.active_version_id ||
    (versionList.length ? versionList[versionList.length - 1].id : null);
  let mode = initialMode || (newFirst ? "新稿" : "原稿");
  let compareBase = "original"; // "original" | "prev"
  let regionMode = false;
  let currentRegion = null; // {page, x, y, w, h}
  let selectedOp = "auto";
  let shotData = null;
  let editing = false;

  function editPage() {
    const version = mode === "新稿" ? activeVersion() : null;
    if (mode === "新稿" && !version) {
      toast("无法确认这份新稿的版本，请刷新项目后重试。");
      return;
    }
    editing = true;
    regionMode = false;
    currentRegion = null;
    const pageEditor = mountSlideEditor(editor, p, page, version, (saved) => {
      editing = false;
      if (saved) {
        p = saved;
        versionList = saved.versions;
        selectedVerId = saved.active_version_id;
        mode = "新稿";
        state.projects = state.projects.map((item) => item.id === p.id ? p : item);
        drawProjects();
      }
      modal("页面预览与编辑", [controls, body, regionPanel, evidenceArea]);
      draw();
      if (saved) toast("已保存为新版本，可在历史版本中切换");
    });
    modal(`编辑第 ${page} 页 · ${versionName(version, "原稿")}`, [pageEditor]);
  }

  function versionName(version, fallback = "新稿") {
    if (version?.stage === "manual") return version.label.split("（")[0];
    return version?.label || fallback;
  }

  function activeVersion() {
    return versionList.find((v) => v.id === selectedVerId) || null;
  }
  function prevVersion() {
    const idx = versionList.findIndex((v) => v.id === selectedVerId);
    return idx > 0 ? versionList[idx - 1] : null;
  }

  function renderRegionComposer() {
    regionPanel.replaceChildren();
    regionPanel.hidden = !regionMode;
    if (!regionMode) return;
    const ver = activeVersion();
    const regionDesc = currentRegion
      ? `x:${Math.round(currentRegion.x * 100)}% y:${Math.round(currentRegion.y * 100)}% · ${Math.round(currentRegion.w * 100)}%×${Math.round(currentRegion.h * 100)}%`
      : "尚未框选（在上方预览图拖动鼠标框选区域，或留空作用于整页）";

    const header = el("div", undefined, "region-panel-head");
    header.append(
      el("strong", `圈选修改 · ${ver ? ver.label : "当前稿"} · 第 ${page} 页`),
      el("span", regionDesc, "score-pill"),
    );
    if (currentRegion) {
      header.append(
        button("清除选区", () => {
          currentRegion = null;
          draw();
        }),
      );
    }

    const opBar = el("div", undefined, "op-pills");
    for (const [val, lbl] of revisionOpTypes) {
      opBar.append(
        button(
          lbl,
          () => {
            selectedOp = val;
            renderRegionComposer();
          },
          "op-pill" + (val === selectedOp ? " active" : ""),
        ),
      );
    }

    const noteInput = el("textarea");
    noteInput.rows = 3;
    noteInput.id = "region-instruction";
    noteInput.placeholder = `写清你想改什么、保留什么（例如：框选处的黄圈加粗放大，右侧云层和大弧不动）`;

    const shotRow = el("div", undefined, "region-shot-row");
    const shotInput = el("input");
    shotInput.type = "file";
    shotInput.accept = "image/png,image/jpeg,image/webp";
    const shotLabel = el("span", shotData ? "已附带参考截图" : "可选：附带参考截图", "muted");
    shotInput.onchange = async () => {
      const f = shotInput.files[0];
      if (!f) {
        shotData = null;
        shotLabel.textContent = "可选：附带参考截图";
        return;
      }
      shotData = await base64(f);
      shotLabel.textContent = "已附截图：" + f.name;
    };
    shotRow.append(el("span", "参考截图："), shotInput, shotLabel);

    async function submitPinned(autoRun) {
      const text = noteInput.value.trim();
      if (!text) throw Error("请填写具体修改原话");
      const revSpec = {
        base_version_id: ver ? ver.id : (p.active_version_id || ""),
        target_pages: [page],
        op_type: selectedOp,
        regions: currentRegion ? [{ ...currentRegion, note: text }] : [],
      };
      if (shotData) revSpec.reference_image_data = shotData;
      const res = await api("/api/job", {
        project: p.id,
        stage: "revision",
        instruction: `第 ${page} 页：${text}`,
        revision_spec: revSpec,
        auto_run: !!autoRun,
      });
      editor.close();
      await refresh();
      toast(
        autoRun
          ? `已启动第 ${page} 页圈选修改，完成后自动校验未选页零变动`
          : `已生成第 ${page} 页圈选修改任务（含红框标注图）：${res.task_path}`,
      );
    }

    const actRow = el("div", undefined, "actions");
    actRow.append(button("准备圈选修改任务", () => submitPinned(false), "primary"));
    if (state.executor?.available)
      actRow.append(button("立即后台执行修改", () => submitPinned(true)));
    actRow.append(
      button("取消圈选", () => {
        regionMode = false;
        currentRegion = null;
        draw();
      }),
    );

    regionPanel.append(header, opBar, noteInput, shotRow, actRow);
  }

  function makeSelectableFigure(labelText, imgSrc, allowSelect) {
    const fig = el("figure");
    fig.append(el("figcaption", labelText));
    const stage = el("div", undefined, "region-stage" + (allowSelect ? " selectable" : ""));
    const img = el("img");
    img.src = imgSrc;
    img.alt = labelText;
    img.draggable = false;
    stage.append(img);

    if (allowSelect) {
      const boxEl = el("div", undefined, "region-box");
      boxEl.hidden = !(currentRegion && currentRegion.page === page);
      function paintBox(reg) {
        if (!reg || reg.page !== page) {
          boxEl.hidden = true;
          return;
        }
        boxEl.hidden = false;
        boxEl.style.left = `${reg.x * 100}%`;
        boxEl.style.top = `${reg.y * 100}%`;
        boxEl.style.width = `${reg.w * 100}%`;
        boxEl.style.height = `${reg.h * 100}%`;
        boxEl.dataset.tag = `${Math.round(reg.x * 100)}%,${Math.round(reg.y * 100)}% ${Math.round(reg.w * 100)}%×${Math.round(reg.h * 100)}%`;
      }
      paintBox(currentRegion);
      stage.append(boxEl);

      let dragging = false, startX = 0, startY = 0;
      stage.onpointerdown = (e) => {
        if (e.button !== 0) return;
        const rect = img.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        dragging = true;
        stage.setPointerCapture(e.pointerId);
        startX = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        startY = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
        currentRegion = { page, x: startX, y: startY, w: 0.02, h: 0.02 };
        paintBox(currentRegion);
      };
      stage.onpointermove = (e) => {
        if (!dragging) return;
        const rect = img.getBoundingClientRect();
        const curX = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        const curY = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
        currentRegion = {
          page,
          x: Math.min(startX, curX),
          y: Math.min(startY, curY),
          w: Math.max(0.015, Math.abs(curX - startX)),
          h: Math.max(0.015, Math.abs(curY - startY)),
        };
        paintBox(currentRegion);
      };
      stage.onpointerup = (e) => {
        if (!dragging) return;
        dragging = false;
        try { stage.releasePointerCapture(e.pointerId); } catch {}
        renderRegionComposer();
      };
    }
    fig.append(stage);
    return fig;
  }

  function drawToolbar() {
    controls.replaceChildren();
    controls.append(
      button("上一页", () => move(-1)),
      el("span", `第 ${page} / ${p.pages} 页`, "score-pill"),
      button("下一页", () => move(1)),
    );
    if (!regionMode && (mode === "原稿" || mode === "新稿")) {
      controls.append(button("编辑本页", editPage, "primary"));
    }
    if (versionList.length) {
      const verSel = el("select");
      verSel.setAttribute("aria-label", "选择历史版本");
      for (const v of versionList) {
        const opt = el(
          "option",
          `${v.label || v.id}${v.is_best ? " ★最优" : ""}${v.id === p.active_version_id ? "（当前采用）" : ""}`,
        );
        opt.value = v.id;
        verSel.append(opt);
      }
      verSel.value = selectedVerId || versionList[versionList.length - 1].id;
      verSel.onchange = () => {
        selectedVerId = verSel.value;
        if (mode === "原稿") mode = "新稿";
        currentRegion = null;
        draw();
      };
      controls.append(verSel);
      const curVer = activeVersion();
      if (curVer && curVer.id !== p.active_version_id) {
        controls.append(
          button(
            "设为采用稿",
            async () => {
              await api("/api/select-version", { project: p.id, version_id: curVer.id });
              p.active_version_id = curVer.id;
              p.output = curVer.output;
              p.output_preview = curVer.output_preview;
              await refresh();
              p = state.projects.find((item) => item.id === p.id) || p;
              toast(`已切换采用版本：${curVer.label || curVer.id}`);
              draw();
            },
            "primary",
          ),
        );
      }
    }
    const ver = activeVersion();
    const previewRel = ver?.output_preview || p.output_preview;
    if (previewRel) {
      for (const v of ["原稿", "新稿", "并排"]) {
        controls.append(
          button(
            v,
            () => {
              mode = v;
              if (v !== "新稿") regionMode = false;
              draw();
            },
            mode === v ? "primary" : "",
          ),
        );
      }
      if (mode === "并排" && prevVersion()) {
        controls.append(
          button(
            compareBase === "original" ? "对比：原稿 vs 当前" : "对比：上一版 vs 当前",
            () => {
              compareBase = compareBase === "original" ? "prev" : "original";
              draw();
            },
          ),
        );
      }
      const csPath = ver ? ver.contact_sheet : p.contact_sheet;
      const lcPath = ver ? ver.low_contrast_proof : p.low_contrast_proof;
      if (csPath) {
        controls.append(
          button(
            "总览图",
            () => {
              mode = "总览图";
              regionMode = false;
              draw();
            },
            mode === "总览图" ? "primary" : "",
          ),
        );
      }
      if (lcPath) {
        controls.append(
          button(
            "低反差模拟",
            () => {
              mode = "低反差模拟";
              regionMode = false;
              draw();
            },
            mode === "低反差模拟" ? "primary" : "",
          ),
        );
      }
      controls.append(
        button(
          regionMode ? "退出圈选" : "⬚ 圈选修改本页",
          () => {
            regionMode = !regionMode;
            if (regionMode) mode = "新稿";
            else currentRegion = null;
            draw();
          },
          regionMode ? "primary" : "",
        ),
      );
    }
  }

  function draw() {
    drawToolbar();
    body.replaceChildren();
    evidenceArea.replaceChildren();
    const ver = activeVersion();
    const previewRel = ver?.output_preview || p.output_preview;
    const csPath = ver ? ver.contact_sheet : p.contact_sheet;
    const lcPath = ver ? ver.low_contrast_proof : p.low_contrast_proof;

    if (mode === "总览图" && csPath) {
      body.append(makeSelectableFigure(`全套总览图 · ${ver?.label || "当前版"}`, fileURL(`projects/${p.id}/${csPath}`), false));
    } else if (mode === "低反差模拟" && lcPath) {
      body.append(makeSelectableFigure(`480px 灰阶低反差放映模拟 · ${ver?.label || "当前版"}`, fileURL(`projects/${p.id}/${lcPath}`), false));
    } else if (mode === "并排" && previewRel) {
      const pv = compareBase === "prev" ? prevVersion() : null;
      const leftRel = pv ? pv.output_preview : "previews/original";
      const leftLabel = pv ? `改前 (${versionName(pv)}) 第 ${page} 页` : `原稿 第 ${page} 页`;
      const rightLabel = `改后 (${versionName(ver)}) 第 ${page} 页`;
      body.append(
        makeSelectableFigure(leftLabel, fileURL(`projects/${p.id}/${leftRel}/${String(page).padStart(3, "0")}.png`), false),
        makeSelectableFigure(rightLabel, fileURL(`projects/${p.id}/${previewRel}/${String(page).padStart(3, "0")}.png`), false),
      );
    } else if (mode === "新稿" && previewRel) {
      const lbl = `${versionName(ver)} 第 ${page} 页` + (regionMode ? "（在图上拖动鼠标框选修改区域）" : "");
      body.append(
        makeSelectableFigure(lbl, fileURL(`projects/${p.id}/${previewRel}/${String(page).padStart(3, "0")}.png`), regionMode),
      );
    } else {
      body.append(
        makeSelectableFigure(`原稿 第 ${page} 页`, fileURL(`projects/${p.id}/previews/original/${String(page).padStart(3, "0")}.png`), false),
      );
    }

    const sc = ver?.score != null ? { round: ver.round, total: ver.score, dimensions: ver.dimensions, vetoes: ver.vetoes ? Array(ver.vetoes).fill({}) : [] } : ver?.id === p.active_version_id ? p.latest_scorecard : null;
    const cv = ver?.change_verification || (ver?.id === p.active_version_id ? p.latest_change_verification : null);
    const uc = ver?.unchanged_pages_check || (ver?.id === p.active_version_id ? p.unchanged_pages_check : null);
    if (mode !== "原稿" && (sc || cv || uc)) evidenceArea.append(renderScoreSummary(sc, cv, uc));
    renderRegionComposer();
  }

  function move(step) {
    page = Math.max(1, Math.min(p.pages, page + step));
    currentRegion = null;
    draw();
  }

  modal("页面预览与编辑", [controls, body, regionPanel, evidenceArea]);
  editor.classList.add("lightbox");
  body.className = "lightbox-pages";
  editor.onkeydown = (e) => {
    if (editing) return;
    if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
    if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
      e.preventDefault();
      move(e.key === "ArrowLeft" ? -1 : 1);
    }
  };
  editor.addEventListener(
    "close",
    () => {
      editor.classList.remove("lightbox");
      editor.onkeydown = null;
    },
    { once: true },
  );
  if (startEditing) editPage();
  else draw();
}

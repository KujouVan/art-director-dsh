/* Art Director owns the flow; implementation details stay inside the adapter. */
const motionLabels = {
  static: "静态设计",
  native: "PowerPoint 原生动画（默认）",
  hybrid: "智能混合模式",
  comfyui_first: "AI 动态视觉优先",
};
const typeLabels = {
  static: "静态素材",
  none: "不添加动画",
  native_animation: "原生动画",
  comfyui_video: "AI 动态视觉",
};
const motionStatus = {
  planned: "待制作",
  submitting: "正在准备生成",
  planning: "正在设计",
  running: "正在制作",
  exporting: "正在导出",
  completed: "已完成",
  failed: "需要处理",
  cancelled: "已取消",
  unknown: "状态待核实",
  timeout: "等待超时",
};
const motionDescriptions = {
  static: "保持所有页面静态，专注内容与平面设计。",
  native: "用文字、形状和图片的简单动画表达，不使用 AI 视频。",
  hybrid: "Art Director 根据每页内容选择静态、原生动画或 AI 动态视觉。",
  comfyui_first:
    "适合动态视觉的页面优先使用 AI 视频，其余页面仍可静态或使用原生动画。",
};
statuses.motion_plan_ready = "动态方案已准备好";
function motionSelect(values, value) {
  const s = el("select");
  for (const [k, v] of Object.entries(values)) {
    const o = el("option", v);
    o.value = k;
    s.append(o);
  }
  s.value = value;
  return s;
}
async function motionSettings() {
  const summary = el("div", undefined, "motion-summary");
  const checks = el("div", undefined, "capability-list");
  const controls = el("div", undefined, "actions");
  let enabled = false;
  const toggle = button("正在检测…", async () => {
    await api("/api/motion/config", { enabled: !enabled });
    await check();
  });
  const recheck = button("重新检测", check);
  controls.append(toggle, recheck);
  const labels = {
    ready: "已就绪",
    missing: "需要处理",
    waiting: "待检测",
    unverified: "待验证",
  };
  async function check() {
    summary.textContent =
      "正在检查连接组件、入场方案、生成服务、模型及视频读取能力…";
    recheck.disabled = true;
    try {
      const s = await api("/api/motion/environment");
      enabled = s.enabled;
      summary.replaceChildren(
        el("b", s.available ? "视频环境已就绪" : "需要完成环境准备"),
        el("p", s.message),
      );
      toggle.textContent = enabled ? "停用 AI 动态视觉" : "启用 AI 动态视觉";
      checks.replaceChildren();
      for (const item of s.checks || []) {
        const row = el("div", undefined, "capability-row");
        const heading = el("div", undefined, "capability-heading");
        heading.append(
          el("b", item.title),
          el(
            "span",
            labels[item.status] || item.status,
            "capability-badge " + item.status,
          ),
        );
        row.append(heading, el("p", item.detail));
        if (item.remedy) row.append(el("p", item.remedy, "muted"));
        if (item.action === "start_service")
          row.append(
            button(
              "启动本机生成服务",
              async () => {
                const r = await api("/api/motion/start-service", {});
                toast(r.message);
                await check();
              },
              "primary",
            ),
          );
        checks.append(row);
      }
      if (s.startup?.running && !s.available)
        setTimeout(() => {
          if ($("#editor").open && $("#editor-body").contains(checks))
            check().catch((e) => toast(e.message));
        }, 5000);
      checks.append(
        el(
          "p",
          "检测时间：" +
            new Date(s.checked_at * 1000).toLocaleTimeString() +
            " · 环境就绪不代表最终 PPTX 已通过播放验收。",
          "footnote",
        ),
      );
    } catch (e) {
      summary.replaceChildren(
        el("b", "检测未完成"),
        el("p", e.message, "error"),
      );
      throw e;
    } finally {
      recheck.disabled = false;
    }
  }
  const intro = el(
    "p",
    "按页面内容选择动态表现，首尾图由 Art Director 准备。",
    "motion-intro",
  );
  const layout = el("div", undefined, "motion-settings-layout");
  const rail = el("div", undefined, "motion-settings-rail");
  rail.append(summary, controls);
  layout.append(rail, checks);
  modal("AI 动态视觉", [
    intro,
    layout,
    el(
      "p",
      "资源下载 · 尚未发布。后续从项目指定的 GitHub 仓库下载缺失资源。静态与原生动画仍可选择，系统不会替你更改项目策略。",
      "motion-download footnote",
    ),
  ]);
  $("#editor").classList.add("motion-settings");
  await check();
}
document
  .querySelector("header nav")
  .append(button("AI 动态视觉", motionSettings));
$("#upload-ppt").onclick = () => {
  const choice = motionSelect(motionLabels, "native");
  choice.setAttribute("aria-label", "新项目动态策略");
  const desc = el("p", motionDescriptions.native);
  choice.onchange = () => (desc.textContent = motionDescriptions[choice.value]);
  modal("新项目 · 动态设计", [
    el(
      "p",
      "沿用左侧选定的风格。选择希望的动态表现，Art Director 会完成具体设计和素材准备。",
    ),
    choice,
    desc,
    button(
      "选择 PPTX",
      () => {
        window.motionUploadOptions = { motion_strategy: choice.value };
        $("#editor").close();
        $("#ppt-picker").click();
      },
      "primary",
    ),
  ]);
};
async function motionProject(p) {
  const data = await api("/api/motion/project/" + p.id);
  const pl = data.plan;
  const strategy = motionSelect(motionLabels, pl.strategy);
  strategy.setAttribute("aria-label", "动态设计策略");
  const desc = el("p", motionDescriptions[strategy.value]);
  const rows = pl.pages.map((row) => ({ ...row }));
  const list = el("div");
  async function save(accepted) {
    return api("/api/motion/plan", {
      project: p.id,
      strategy: strategy.value,
      allow_comfyui: ["hybrid", "comfyui_first"].includes(strategy.value),
      pages: rows,
      accepted,
    });
  }
  async function design(auto = true, page = null, instruction = "") {
    if (!backgroundReady()) return;
    await save(false);
    const r = await api("/api/motion/design", {
      project: p.id,
      auto_execute: auto,
      page_index: page,
      instruction,
    });
    toast(r.message || "开始动态设计");
  }
  function draw() {
    list.replaceChildren();
    for (const row of rows) {
      const line = el("div", undefined, "motion-row");
      const s = motionSelect(typeLabels, row.motion_type);
      s.setAttribute("aria-label", `第 ${row.page_index + 1} 页动态方式`);
      s.onchange = () => {
        row.motion_type = s.value;
        row.user_override = true;
      };
      line.append(
        el("b", `第 ${row.page_index + 1} 页`),
        s,
        el("small", row.purpose || "等待 Art Director 规划"),
        button("调整这一页", async () => {
          await save(false);
          adjustMotionPage(p, row.page_index);
        }),
        button("重新制作这一页", () =>
          design(
            true,
            row.page_index,
            "重新制作本页动态效果，保持内容和整体风格。",
          ),
        ),
      );
      list.append(line);
    }
  }
  strategy.onchange = () => {
    desc.textContent = motionDescriptions[strategy.value];
    if (strategy.value === "static")
      for (const r of rows) {
        r.motion_type = "static";
        r.user_override = false;
      }
    if (strategy.value === "native")
      for (const r of rows)
        if (r.motion_type === "comfyui_video") {
          r.motion_type = "native_animation";
          r.user_override = false;
        }
    draw();
  };
  draw();
  const records = el("div");
  let signature = "";
  async function update() {
    if (!$("#editor").open) return;
    const current = await api("/api/motion/project/" + p.id);
    const next = JSON.stringify([
      current.tasks,
      current.export,
      current.pipeline,
      current.plan,
      current.planning,
    ]);
    if (next === signature) return;
    signature = next;
    records.replaceChildren(el("h3", "制作进度"));
    if (current.planning?.status === "running")
      records.append(el("p", "Art Director 正在设计并准备素材…"));
    if (current.planning?.error)
      records.append(el("p", current.planning.error, "error"));
    for (const [label, x] of [
      ["整套动态制作", current.pipeline],
      ["演示文稿", current.export],
    ])
      if (x) {
        records.append(
          el("p", label + "：" + (motionStatus[x.status] || x.status)),
        );
        if (x.message) records.append(el("p", x.message));
        if (x.error) records.append(el("p", x.error, "error"));
      }
    if (current.pipeline?.status === "running")
      records.append(
        button("取消后续制作", async () => {
          await api("/api/motion/cancel-plan", { project: p.id });
          await update();
        }),
      );
    if (current.export?.file) {
      const a = el("a", "下载动态演示文稿");
      a.href = fileURL(`projects/${p.id}/${current.export.file}`);
      records.append(a);
    }
    if (current.plan.updated_at !== pl.updated_at)
      records.append(button("查看最新逐页方案", () => motionProject(p)));
    for (const t of current.tasks) {
      const row = el("article", undefined, "motion-task");
      row.append(
        el(
          "b",
          `第 ${t.page_index + 1} 页 · ${motionStatus[t.status] || t.status}`,
        ),
      );
      if (t.error) {
        row.append(el("p", "本页动态制作未完成，已有内容保留。", "error"));
        const details = el("details");
        details.append(el("summary", "查看原因"), el("p", t.error));
        row.append(details);
      }
      if (t.output) {
        const video = el("video");
        video.controls = true;
        video.src = fileURL(`projects/${p.id}/${t.output}`);
        row.append(video);
      }
      if (["running", "submitting", "unknown", "timeout"].includes(t.status))
        row.append(
          button("取消", async () => {
            await api("/api/motion/cancel", { project: p.id, task: t.id });
            await update();
          }),
        );
      if (["unknown", "timeout", "running"].includes(t.status))
        row.append(
          button("继续查询", async () => {
            await api("/api/motion/resume", { project: p.id, task: t.id });
            await update();
          }),
        );
      if (["failed", "cancelled"].includes(t.status))
        row.append(
          button("重试", async () => {
            await api("/api/motion/retry", { project: p.id, task: t.id });
            await update();
          }),
        );
      if (["failed", "cancelled", "completed"].includes(t.status))
        row.append(button("调整效果", () => adjustMotionPage(p, t.page_index)));
      records.append(row);
    }
  }
  modal("动态设计 · " + p.name, [
    strategy,
    desc,
    button("保存策略", async () => {
      await save(false);
      toast("已保存本项目的设计策略");
    }),
    button("让 Art Director 完成动态设计", () => design(true), "primary"),
    button("先看方案", () => design(false)),
    el("h3", "逐页方案"),
    el(
      "p",
      "可以直接完成，也可以先看方案、调整单页。首尾帧与运动描述由 Art Director 准备。需要更换为静态或原生动画时，请在对应页明确选择。",
    ),
    list,
    button("按当前方案制作", async () => {
      const needsPlanning =
        rows.some(
          (r) =>
            r.motion_type === "comfyui_video" &&
            (!r.first || !r.last || !r.prompt),
        );
      if (needsPlanning && !backgroundReady()) return;
      await save(true);
      if (needsPlanning) {
        const r = await api("/api/motion/design", {
          project: p.id,
          auto_execute: true,
        });
        toast(r.message);
      } else {
        await api("/api/motion/execute", { project: p.id });
        toast("开始制作当前方案");
      }
    }),
    records,
  ]);
  await update();
  const timer = setInterval(() => {
    if (
      !$("#editor").open ||
      $("#editor-title").textContent !== "动态设计 · " + p.name
    ) {
      clearInterval(timer);
      return;
    }
    update().catch((e) => toast(e.message));
  }, 5000);
}
function adjustMotionPage(p, index) {
  const text = el("textarea");
  text.placeholder = "例如：人物柔和显现，线条更慢一些；或者只让背景粒子运动。";
  modal(`调整第 ${index + 1} 页动态`, [
    el(
      "p",
      "说出希望改变的效果即可。Art Director 会准备所需图片并重做这一页，其他页保留。",
    ),
    text,
    button(
      "按这个要求修改",
      async () => {
        if (!backgroundReady()) return;
        if (!text.value.trim()) throw Error("请描述希望调整的效果");
        const r = await api("/api/motion/design", {
          project: p.id,
          page_index: index,
          instruction: text.value,
          auto_execute: true,
        });
        toast(r.message);
        await motionProject(p);
      },
      "primary",
    ),
    button("返回逐页方案", () => motionProject(p)),
  ]);
}
function appendMotionControls(card, p) {
  if (p.pages)
    card
      .querySelector(".actions")
      .append(button("动态设计", () => motionProject(p)));
  const x = p.motion_export;
  if (x) {
    card.append(el("p", `动态演示文稿：${motionStatus[x.status] || x.status}`));
    if (x.error) card.append(el("p", x.error, "error"));
    if (x.file) {
      const a = el("a", "下载动态演示文稿");
      a.href = fileURL(`projects/${p.id}/${x.file}`);
      card.append(a);
    }
  }
}

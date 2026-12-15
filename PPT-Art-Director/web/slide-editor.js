// 在灯箱内编辑一页。预览和保存都以打开时的 PPTX 为基准。
function mountSlideEditor(dialog, project, page, version, finish) {
  const base = { project: project.id, page, version_id: version?.id || "original" };
  const root = el("div", undefined, "slide-editor");
  const canvas = el("div", undefined, "slide-canvas");
  const stage = el("div", undefined, "slide-artboard");
  const image = el("img");
  image.draggable = false;
  image.alt = "第 " + page + " 页预览";
  stage.append(image);
  canvas.append(stage);

  const inspector = el("div", undefined, "slide-inspector");
  const controls = el("fieldset");
  const list = el("select");
  const text = el("textarea");
  text.rows = 4;
  const status = el("p", "正在读取本页对象…", "slide-edit-status");
  status.setAttribute("role", "status");
  const hint = el("p", "点选文字后在下方修改，拖动选框调位置。", "slide-edit-hint");
  if (!version && project.output) {
    hint.textContent += "将以整份原稿为基础另存，已有新稿保留在历史版本中。";
  }
  const reset = el("button", "还原所选");
  const back = el("button", "取消");
  const save = el("button", "保存", "primary");
  const actions = el("div", undefined, "slide-edit-actions");

  function field(name, input) {
    const label = el("label");
    label.append(el("span", name), input);
    return label;
  }

  const textField = field("文字", text);
  const coordinates = el("div", undefined, "slide-coordinates");
  const positions = {};
  for (const [axis, name] of [["x", "左边距 (%)"], ["y", "上边距 (%)"]]) {
    const input = el("input");
    input.type = "number";
    input.step = "0.1";
    input.oninput = () => {
      if (!Number.isFinite(input.valueAsNumber)) return;
      updatePosition({ [axis]: input.valueAsNumber / 100 });
    };
    input.onchange = showPosition;
    positions[axis] = input;
    coordinates.append(field(name, input));
  }
  controls.append(field("页面对象", list), textField, coordinates, reset);
  controls.hidden = true;
  actions.append(back, save);
  save.disabled = true;
  inspector.append(hint, controls, status, actions);
  root.append(canvas, inspector);
  dialog.classList.add("editing-slide");

  let current;
  let objects = [];
  let saving = false;
  let disposed = false;
  let originalImage;
  let previewUrl;
  let timer;
  let rendering = false;
  let sequence = 0;
  const changes = {};
  const boxes = new Map();
  const dirty = () => Object.keys(changes).length > 0;
  const value = (item) => ({ ...item, ...changes[item.id] });
  const closeButton = dialog.querySelector(".close");

  function showMessage(message, error = false) {
    status.textContent = message;
    status.classList.toggle("error", error);
  }

  function updateButtons() {
    controls.disabled = saving;
    save.disabled = saving || !dirty();
    back.disabled = closeButton.disabled = saving;
    reset.disabled = !current || !changes[current.id];
    save.textContent = saving ? "保存中…" : "保存";
  }

  function setImage(url) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = url === originalImage ? null : url;
    image.src = url;
  }

  // 有多次连续输入时只保留最新一次预览，避免旧渲染覆盖当前页面。
  async function preview() {
    if (rendering || saving || disposed || !dirty()) return;
    const request = sequence;
    rendering = true;
    showMessage("PowerPoint 正在更新预览…");
    try {
      const result = await api("/api/slide-preview", { ...base, changes });
      if (disposed || saving || sequence !== request) return;
      const bytes = Uint8Array.from(atob(result.png), (c) => c.charCodeAt(0));
      setImage(URL.createObjectURL(new Blob([bytes], { type: "image/png" })));
      showMessage("预览已更新，尚未保存");
    } catch (error) {
      if (!disposed && !saving && sequence === request) showMessage("预览失败：" + error.message, true);
    } finally {
      rendering = false;
      if (sequence !== request && dirty() && !saving && !disposed) queuePreview();
    }
  }

  function queuePreview() {
    clearTimeout(timer);
    if (!dirty()) {
      setImage(originalImage);
      showMessage("");
    } else {
      showMessage("改动待预览");
      timer = setTimeout(preview, 600);
    }
  }

  function change(patch) {
    const pending = { ...changes[current.id], ...patch };
    for (const key of Object.keys(pending)) {
      if (current[key] === pending[key]) delete pending[key];
    }
    if (Object.keys(pending).length) changes[current.id] = pending;
    else delete changes[current.id];
    sequence++;
    updateButtons();
    queuePreview();
  }

  function positionBox(item) {
    const obj = value(item);
    const box = boxes.get(item.id);
    box.style.left = obj.x * 100 + "%";
    box.style.top = obj.y * 100 + "%";
  }

  function showPosition() {
    const obj = value(current);
    for (const axis of ["x", "y"]) {
      positions[axis].value = (obj[axis] * 100).toFixed(1);
    }
  }

  function updatePosition(coords) {
    const patch = {};
    for (const [axis, n] of Object.entries(coords)) {
      const size = axis === "x" ? current.width : current.height;
      // 允许原先出血的对象回到原位，并让移动后的对象仍可选取。
      const low = Math.min(0, current[axis]);
      const high = Math.max(1 - size, current[axis]);
      patch[axis] = Math.max(low, Math.min(high, n));
    }
    change(patch);
    positionBox(current);
  }

  function select(item) {
    if (current) boxes.get(current.id).setAttribute("aria-pressed", "false");
    current = item;
    const obj = value(item);
    list.value = item.id;
    textField.hidden = obj.text === null;
    text.value = obj.text ?? "";
    boxes.get(item.id).setAttribute("aria-pressed", "true");
    showPosition();
    updateButtons();
  }

  function updateLabel(item, box, option) {
    const label = value(item).text?.replace(/\s+/g, " ").slice(0, 48) || item.name || item.kind + " " + item.id;
    option.textContent = box.title = label;
    box.setAttribute("aria-label", item.kind + " · " + label);
  }

  function addObject(item) {
    const option = el("option");
    option.value = item.id;
    list.append(option);
    const box = el("button", undefined, "slide-hit");
    updateLabel(item, box, option);
    box.style.width = item.width * 100 + "%";
    box.style.height = item.height * 100 + "%";
    if (item.rotation) box.style.transform = "rotate(" + item.rotation + "deg)";
    if (item.text !== null) box.classList.add("text-hit");
    boxes.set(item.id, box);
    positionBox(item);
    let drag = null;
    box.onpointerdown = (event) => {
      if (event.button !== 0 || saving || !event.isPrimary) return;
      select(item);
      const obj = value(item);
      drag = { x: obj.x, y: obj.y, left: event.clientX, top: event.clientY };
      box.setPointerCapture(event.pointerId);
    };
    box.onpointermove = (event) => {
      if (!drag || saving || !box.hasPointerCapture(event.pointerId)) return;
      const dx = event.clientX - drag.left;
      const dy = event.clientY - drag.top;
      if (Math.hypot(dx, dy) < 2 && !drag.moved) return;
      drag.moved = true;
      const rect = stage.getBoundingClientRect();
      updatePosition({ x: drag.x + dx / rect.width, y: drag.y + dy / rect.height });
      showPosition();
    };
    box.onlostpointercapture = () => { drag = null; };
    box.onclick = () => { if (!saving) select(item); };
    box.ondblclick = () => {
      if (item.text !== null) {
        text.focus();
        text.select();
      }
    };
    box.onkeydown = (event) => {
      if (saving) return;
      const delta = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[event.key];
      if (!delta) return;
      event.preventDefault();
      select(item);
      const obj = value(item);
      const step = event.shiftKey ? 10 : 1;
      updatePosition({ x: obj.x + step * delta[0] / stage.clientWidth, y: obj.y + step * delta[1] / stage.clientHeight });
      showPosition();
    };
    stage.append(box);
  }

  function preventLoss(event) {
    if (dirty()) {
      event.preventDefault();
      event.returnValue = true;
    }
  }

  function dispose() {
    disposed = true;
    clearTimeout(timer);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    closeButton.disabled = false;
    dialog.classList.remove("editing-slide");
    window.removeEventListener("beforeunload", preventLoss);
    dialog.removeEventListener("cancel", onCancel);
    dialog.removeEventListener("close", dispose);
    closeButton.removeEventListener("click", onCancel);
  }

  function onCancel(event) {
    if (saving || (dirty() && !window.confirm("放弃本页尚未保存的改动？"))) {
      event.preventDefault();
      return;
    }
    if (event.target === back) {
      dispose();
      finish(null);
    }
  }

  list.onchange = () => select(objects.find((item) => item.id === list.value));
  text.oninput = () => {
    change({ text: text.value });
    updateLabel(current, boxes.get(current.id), list.selectedOptions[0]);
  };
  reset.onclick = () => {
    delete changes[current.id];
    sequence++;
    positionBox(current);
    select(current);
    updateLabel(current, boxes.get(current.id), list.selectedOptions[0]);
    queuePreview();
  };
  back.onclick = onCancel;
  dialog.addEventListener("cancel", onCancel);
  dialog.addEventListener("close", dispose);
  closeButton.addEventListener("click", onCancel);
  window.addEventListener("beforeunload", preventLoss);
  save.onclick = async () => {
    if (saving || !dirty()) return;
    clearTimeout(timer);
    saving = true;
    updateButtons();
    showMessage("正在生成新版本并检查其他页…");
    let saved;
    try {
      saved = await api("/api/slide-save", { ...base, changes });
    } catch (error) {
      saving = false;
      updateButtons();
      showMessage(error.message + " 本页改动已保留。", true);
      return;
    }
    dispose();
    finish(saved);
  };

  api("/api/slide-objects", base).then((data) => {
    if (disposed) return;
    base.revision = data.revision;
    originalImage = fileURL("projects/" + project.id + "/" + data.preview);
    setImage(originalImage);
    objects = data.objects;
    if (!objects.length) {
      hint.hidden = true;
      showMessage("本页没有可直接编辑的对象。" + (version ? "图片中的文字可通过「圈选修改本页」处理。" : "整张图片中的文字无法直接选取。"));
      return;
    }
    for (const item of objects) addObject(item);
    controls.hidden = false;
    select(objects.find((item) => item.text !== null) || objects[0]);
    showMessage("");
  }).catch((error) => showMessage(error.message, true));
  return root;
}

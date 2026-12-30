(function () {
  const PACKAGE_META = {
    pkg01_digital: {
      label: "01 定制专属歌曲 · 电子纯享版（¥99）",
      needsPhotoMv: false,
      needsAiMv: false,
      includesFrame: false,
      allowAddFrame: false,
      leadTime: "歌曲初稿 1–2 个工作日",
    },
    pkg01_frame: {
      label: "01 定制专属歌曲 · 8寸会唱歌音乐相框（¥179）",
      needsPhotoMv: false,
      needsAiMv: false,
      includesFrame: true,
      allowAddFrame: false,
      leadTime: "歌曲初稿 1–2 个工作日 · 相框定稿后 2–3 天寄出",
    },
    pkg02_photo_mv: {
      label: "02 定制专属照片 MV（¥199）",
      needsPhotoMv: true,
      needsAiMv: false,
      includesFrame: false,
      allowAddFrame: true,
      leadTime: "歌曲初稿 1–2 个工作日 · 照片 MV 2–3 个工作日",
    },
    pkg02_combo: {
      label: "02 歌 + 照片 MV + 8寸音乐相框组合（¥269）",
      needsPhotoMv: true,
      needsAiMv: false,
      includesFrame: true,
      allowAddFrame: false,
      leadTime: "歌曲 1–2 工作日 · 照片 MV 2–3 工作日 · 相框定稿后 2–3 天寄出",
    },
    pkg03_ai_30s: {
      label: "03 定制 AI 风格化 MV · 30秒高潮版（¥359）",
      needsPhotoMv: false,
      needsAiMv: true,
      includesFrame: false,
      allowAddFrame: true,
      leadTime: "歌曲初稿 1–2 个工作日 · AI MV 定妆后 3–5 个工作日",
    },
    pkg03_ai_full: {
      label: "03 定制 AI 风格化 MV · 完整剧情版（¥899起）",
      needsPhotoMv: false,
      needsAiMv: true,
      includesFrame: false,
      allowAddFrame: true,
      leadTime: "歌曲初稿 1–2 个工作日 · AI MV 定妆后 3–5 个工作日（完整版按分镜确期）",
    },
  };

  const MAX_PHOTO_BYTES = 25 * 1024 * 1024;
  const MAX_MV_PHOTOS = 30;
  const MAX_CHAR_PHOTOS = 6;

  const form = document.getElementById("intakeForm");
  const receiptView = document.getElementById("receiptView");
  const toastEl = document.getElementById("toast");

  const packageRadios = Array.from(document.querySelectorAll('input[name="packageCode"]'));
  const addFrameBox = document.getElementById("addFrameBox");
  const addFrameCheckbox = document.getElementById("addFrameCheckbox");
  const leadTimeCurrent = document.getElementById("leadTimeCurrent");
  const expectedDateInput = document.getElementById("expectedDate");
  const rushDateWarning = document.getElementById("rushDateWarning");

  const sceneChips = document.getElementById("sceneChips");
  const sceneOtherInput = document.getElementById("sceneOtherInput");
  const perspectiveChips = document.getElementById("perspectiveChips");
  const moodChips = document.getElementById("moodChips");
  const genreChips = document.getElementById("genreChips");
  const tempoChips = document.getElementById("tempoChips");
  const vocalChips = document.getElementById("vocalChips");
  const languageChips = document.getElementById("languageChips");

  const songCoverSection = document.getElementById("songCoverSection");
  const photoMvSection = document.getElementById("photoMvSection");
  const aiMvSection = document.getElementById("aiMvSection");
  const frameSection = document.getElementById("frameSection");

  const photoAspectChips = document.getElementById("photoAspectChips");
  const aiAspectChips = document.getElementById("aiAspectChips");

  const songCoverInput = document.getElementById("songCoverInput");
  const songCoverPreview = document.getElementById("songCoverPreview");
  const songCoverCountTag = document.getElementById("songCoverCountTag");

  const mvPhotoInput = document.getElementById("mvPhotoInput");
  const mvPhotoGrid = document.getElementById("mvPhotoGrid");
  const mvPhotoCountTag = document.getElementById("mvPhotoCountTag");

  const charPhotoInput = document.getElementById("charPhotoInput");
  const charPhotoGrid = document.getElementById("charPhotoGrid");
  const charPhotoCountTag = document.getElementById("charPhotoCountTag");

  const coverPhotoInput = document.getElementById("coverPhotoInput");
  const coverPhotoPreview = document.getElementById("coverPhotoPreview");
  const coverPhotoCountTag = document.getElementById("coverPhotoCountTag");

  const submitProgressWrap = document.getElementById("submitProgressWrap");
  const submitProgressLabel = document.getElementById("submitProgressLabel");
  const submitProgressPct = document.getElementById("submitProgressPct");
  const submitProgressFill = document.getElementById("submitProgressFill");
  const formError = document.getElementById("formError");
  const submitBtn = document.getElementById("submitBtn");

  const receiptIdText = document.getElementById("receiptIdText");
  const receiptSummary = document.getElementById("receiptSummary");
  const copyReceiptBtn = document.getElementById("copyReceiptBtn");
  const newIntakeBtn = document.getElementById("newIntakeBtn");

  let mvPhotos = []; // [{ id, file, url }]
  let charPhotos = []; // [{ id, file, url, note }]
  let coverPhoto = null; // { file, url }
  let songCoverPhoto = null; // { file, url }
  let lastReceiptText = "";
  let toastTimer = null;

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2400);
  }

  function showError(msg) {
    if (!msg) {
      formError.textContent = "";
      formError.classList.add("hidden");
      return;
    }
    formError.textContent = msg;
    formError.classList.remove("hidden");
    formError.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function formatSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function getSelectedPackageCode() {
    const checked = packageRadios.find((r) => r.checked);
    return checked ? checked.value : "pkg02_photo_mv";
  }

  function getSelectedState() {
    const code = getSelectedPackageCode();
    const meta = PACKAGE_META[code] || PACKAGE_META.pkg02_photo_mv;
    const addFrame = Boolean(meta.allowAddFrame && addFrameCheckbox.checked);
    const needsFrame = Boolean(meta.includesFrame || addFrame);
    const needsPhotoMv = Boolean(meta.needsPhotoMv);
    const needsAiMv = Boolean(meta.needsAiMv);
    const needsSongCover = Boolean(!needsFrame && !needsPhotoMv && !needsAiMv);
    return {
      code,
      meta,
      addFrame,
      needsFrame,
      needsPhotoMv,
      needsAiMv,
      needsSongCover,
    };
  }

  function syncDynamicSections() {
    const st = getSelectedState();

    // Highlight selected package card
    packageRadios.forEach((r) => {
      const card = r.closest(".pkg-option");
      if (card) card.classList.toggle("selected", r.checked);
    });

    // Show/hide add-frame option
    addFrameBox.classList.toggle("hidden", !st.meta.allowAddFrame);
    if (!st.meta.allowAddFrame) {
      addFrameCheckbox.checked = false;
    }

    // Dynamic material sections
    songCoverSection.classList.toggle("hidden", !st.needsSongCover);
    photoMvSection.classList.toggle("hidden", !st.needsPhotoMv);
    aiMvSection.classList.toggle("hidden", !st.needsAiMv);
    frameSection.classList.toggle("hidden", !st.needsFrame);

    // Lead time highlight
    let lt = st.meta.leadTime;
    if (st.addFrame) {
      lt += " · 8寸相框定稿后 2–3 天寄出";
    }
    leadTimeCurrent.textContent = `当前所选套餐参考工期：${lt}`;
  }

  // Chip group interaction
  function bindChipGroup(container, onChange) {
    if (!container) return;
    const mode = container.dataset.mode || "single";
    const max = Number(container.dataset.max || "2");
    container.addEventListener("click", (e) => {
      const btn = e.target.closest(".chip");
      if (!btn || !container.contains(btn)) return;
      if (mode === "single") {
        container.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
        btn.classList.add("active");
      } else {
        if (btn.classList.contains("active")) {
          btn.classList.remove("active");
        } else {
          const active = container.querySelectorAll(".chip.active");
          if (active.length >= max) {
            showToast(`最多选择 ${max} 项哦`);
            return;
          }
          btn.classList.add("active");
        }
      }
      if (typeof onChange === "function") onChange();
    });
  }

  function getChipValues(container) {
    return Array.from(container.querySelectorAll(".chip.active")).map((c) => c.dataset.value || "");
  }

  bindChipGroup(sceneChips, () => {
    const vals = getChipValues(sceneChips);
    const isOther = vals[0] === "其他";
    sceneOtherInput.classList.toggle("hidden", !isOther);
    if (isOther) sceneOtherInput.focus();
  });
  bindChipGroup(perspectiveChips);
  bindChipGroup(moodChips);
  bindChipGroup(genreChips);
  bindChipGroup(tempoChips);
  bindChipGroup(vocalChips);
  bindChipGroup(languageChips);
  bindChipGroup(photoAspectChips);
  bindChipGroup(aiAspectChips);

  // Rush date check
  function checkRushDate() {
    const val = expectedDateInput.value;
    if (!val) {
      rushDateWarning.classList.add("hidden");
      return;
    }
    const picked = new Date(`${val}T00:00:00`);
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const diffDays = Math.ceil((picked.getTime() - today.getTime()) / (24 * 3600 * 1000));
    rushDateWarning.classList.toggle("hidden", diffDays > 3);
  }
  expectedDateInput.addEventListener("change", checkRushDate);

  packageRadios.forEach((r) => r.addEventListener("change", syncDynamicSections));
  addFrameCheckbox.addEventListener("change", syncDynamicSections);

  // Pre-select package via URL query (?pkg=01|01_frame|02|02_combo|03|03_full or exact code)
  function applyUrlPreselect() {
    const params = new URLSearchParams(window.location.search);
    const raw = (params.get("pkg") || "").trim().toLowerCase();
    const alias = {
      "01": "pkg01_digital",
      "01_digital": "pkg01_digital",
      "01_frame": "pkg01_frame",
      "02": "pkg02_photo_mv",
      "02_photo": "pkg02_photo_mv",
      "02_combo": "pkg02_combo",
      "03": "pkg03_ai_30s",
      "03_30s": "pkg03_ai_30s",
      "03_full": "pkg03_ai_full",
    };
    const code = PACKAGE_META[raw] ? raw : alias[raw];
    if (code) {
      const target = packageRadios.find((r) => r.value === code);
      if (target) target.checked = true;
    }
    syncDynamicSections();
  }
  applyUrlPreselect();

  // Photo validation helper
  function validatePhotoFile(file) {
    if (!file) return "文件无效";
    if (file.size <= 0) return `「${file.name}」为空文件`;
    if (file.size > MAX_PHOTO_BYTES) return `「${file.name}」超过 25 MB 上限`;
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    const allowed = ["jpg", "jpeg", "png", "webp", "heic", "heif"];
    if (!allowed.includes(ext) && !(file.type && file.type.startsWith("image/"))) {
      return `「${file.name}」不是支持的图片格式（请上传 JPG / PNG / WebP / HEIC）`;
    }
    return "";
  }

  function isPreviewableImage(file) {
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    return ext !== "heic" && ext !== "heif";
  }

  // Render MV Photos
  function renderMvPhotos() {
    mvPhotoCountTag.textContent = `已选 ${mvPhotos.length} / ${MAX_MV_PHOTOS} 张`;
    mvPhotoGrid.innerHTML = "";
    mvPhotos.forEach((item, idx) => {
      const el = document.createElement("div");
      el.className = "thumb-item";
      const media = item.url
        ? `<img src="${item.url}" alt="照片 ${idx + 1}" />`
        : `<div class="thumb-fallback">${escapeHtml(item.file.name)}</div>`;
      el.innerHTML = `${media}<span class="thumb-idx">${idx + 1}</span><button type="button" class="thumb-remove" aria-label="删除照片">×</button>`;
      el.querySelector(".thumb-remove").addEventListener("click", () => {
        if (item.url) URL.revokeObjectURL(item.url);
        mvPhotos = mvPhotos.filter((p) => p.id !== item.id);
        renderMvPhotos();
      });
      mvPhotoGrid.appendChild(el);
    });
  }

  mvPhotoInput.addEventListener("change", () => {
    const picked = Array.from(mvPhotoInput.files || []);
    mvPhotoInput.value = "";
    for (const file of picked) {
      if (mvPhotos.length >= MAX_MV_PHOTOS) {
        showToast(`最多上传 ${MAX_MV_PHOTOS} 张照片`);
        break;
      }
      const err = validatePhotoFile(file);
      if (err) {
        showToast(err);
        continue;
      }
      mvPhotos.push({
        id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
        file,
        url: isPreviewableImage(file) ? URL.createObjectURL(file) : "",
      });
    }
    renderMvPhotos();
  });

  // Render AI Character Photos (with role note)
  function renderCharPhotos() {
    charPhotoCountTag.textContent = `已选 ${charPhotos.length} / ${MAX_CHAR_PHOTOS} 张`;
    charPhotoGrid.innerHTML = "";
    charPhotos.forEach((item, idx) => {
      const el = document.createElement("div");
      el.className = "char-item";
      const media = item.url
        ? `<img src="${item.url}" alt="人物照 ${idx + 1}" />`
        : `<div class="thumb-fallback">${escapeHtml(item.file.name)}</div>`;
      el.innerHTML = `
        <div class="char-thumb-box">
          ${media}
          <span class="thumb-idx">人物 ${idx + 1}</span>
          <button type="button" class="thumb-remove" aria-label="删除人物照">×</button>
        </div>
        <div class="char-note-wrap">
          <input class="char-note-input" type="text" maxlength="60" value="${escapeHtml(item.note)}" placeholder="人物身份，如：妈妈 / 宝宝 / 男主角" />
        </div>
      `;
      el.querySelector(".thumb-remove").addEventListener("click", () => {
        if (item.url) URL.revokeObjectURL(item.url);
        charPhotos = charPhotos.filter((p) => p.id !== item.id);
        renderCharPhotos();
      });
      el.querySelector(".char-note-input").addEventListener("input", (evt) => {
        item.note = evt.target.value;
      });
      charPhotoGrid.appendChild(el);
    });
  }

  charPhotoInput.addEventListener("change", () => {
    const picked = Array.from(charPhotoInput.files || []);
    charPhotoInput.value = "";
    for (const file of picked) {
      if (charPhotos.length >= MAX_CHAR_PHOTOS) {
        showToast(`最多上传 ${MAX_CHAR_PHOTOS} 张人物全身正面照`);
        break;
      }
      const err = validatePhotoFile(file);
      if (err) {
        showToast(err);
        continue;
      }
      charPhotos.push({
        id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
        file,
        url: isPreviewableImage(file) ? URL.createObjectURL(file) : "",
        note: "",
      });
    }
    renderCharPhotos();
  });

  // Render Song Playback Cover Photo (for song-only packages)
  function renderSongCoverPhoto() {
    songCoverPreview.innerHTML = "";
    if (!songCoverPhoto) {
      songCoverCountTag.textContent = "未选择";
      return;
    }
    songCoverCountTag.textContent = "已选择 1 张";
    const card = document.createElement("div");
    card.className = "cover-card";
    const thumb = songCoverPhoto.url
      ? `<img src="${songCoverPhoto.url}" alt="歌曲封面预览" />`
      : `<div style="width:68px;height:68px;border-radius:9px;background:#F4EAE0;display:flex;align-items:center;justify-content:center;font-size:11px;color:#7D6857;">HEIC</div>`;
    card.innerHTML = `
      ${thumb}
      <div class="cover-meta">
        <div class="cover-name">${escapeHtml(songCoverPhoto.file.name)}</div>
        <div class="cover-size">${formatSize(songCoverPhoto.file.size)}</div>
      </div>
      <button type="button" class="btn-remove-inline">移除</button>
    `;
    card.querySelector(".btn-remove-inline").addEventListener("click", () => {
      if (songCoverPhoto && songCoverPhoto.url) URL.revokeObjectURL(songCoverPhoto.url);
      songCoverPhoto = null;
      renderSongCoverPhoto();
    });
    songCoverPreview.appendChild(card);
  }

  songCoverInput.addEventListener("change", () => {
    const file = songCoverInput.files && songCoverInput.files[0];
    songCoverInput.value = "";
    if (!file) return;
    const err = validatePhotoFile(file);
    if (err) {
      showToast(err);
      return;
    }
    if (songCoverPhoto && songCoverPhoto.url) URL.revokeObjectURL(songCoverPhoto.url);
    songCoverPhoto = {
      file,
      url: isPreviewableImage(file) ? URL.createObjectURL(file) : "",
    };
    renderSongCoverPhoto();
  });

  // Render Cover Photo
  function renderCoverPhoto() {
    coverPhotoPreview.innerHTML = "";
    if (!coverPhoto) {
      coverPhotoCountTag.textContent = "未选择";
      return;
    }
    coverPhotoCountTag.textContent = "已选择 1 张";
    const card = document.createElement("div");
    card.className = "cover-card";
    const thumb = coverPhoto.url
      ? `<img src="${coverPhoto.url}" alt="相框封面预览" />`
      : `<div style="width:68px;height:68px;border-radius:9px;background:#F4EAE0;display:flex;align-items:center;justify-content:center;font-size:11px;color:#7D6857;">HEIC</div>`;
    card.innerHTML = `
      ${thumb}
      <div class="cover-meta">
        <div class="cover-name">${escapeHtml(coverPhoto.file.name)}</div>
        <div class="cover-size">${formatSize(coverPhoto.file.size)}</div>
      </div>
      <button type="button" class="btn-remove-inline">移除</button>
    `;
    card.querySelector(".btn-remove-inline").addEventListener("click", () => {
      if (coverPhoto && coverPhoto.url) URL.revokeObjectURL(coverPhoto.url);
      coverPhoto = null;
      renderCoverPhoto();
    });
    coverPhotoPreview.appendChild(card);
  }

  coverPhotoInput.addEventListener("change", () => {
    const file = coverPhotoInput.files && coverPhotoInput.files[0];
    coverPhotoInput.value = "";
    if (!file) return;
    const err = validatePhotoFile(file);
    if (err) {
      showToast(err);
      return;
    }
    if (coverPhoto && coverPhoto.url) URL.revokeObjectURL(coverPhoto.url);
    coverPhoto = {
      file,
      url: isPreviewableImage(file) ? URL.createObjectURL(file) : "",
    };
    renderCoverPhoto();
  });

  // Chunked file upload (passes 1 MB Nginx limit)
  async function uploadSinglePhoto(intakeId, uploadToken, chunkSize, category, file, note, onBytes) {
    const initRes = await fetch(`/api/intakes/${encodeURIComponent(intakeId)}/files/init`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Intake-Token": uploadToken,
      },
      body: JSON.stringify({
        category,
        filename: file.name,
        size: file.size,
        mimeType: file.type || "",
        note: note || "",
      }),
    });
    const initData = await initRes.json().catch(() => ({}));
    if (!initRes.ok) {
      throw new Error(initData.error || `照片「${file.name}」初始化上传失败`);
    }

    const uploadId = initData.uploadId;
    const step = Math.max(256 * 1024, Math.min(Number(initData.chunkSize) || chunkSize || 768 * 1024, 768 * 1024));
    let offset = 0;
    while (offset < file.size) {
      const end = Math.min(file.size, offset + step);
      const blob = file.slice(offset, end);
      const chunkRes = await fetch(
        `/api/intakes/${encodeURIComponent(intakeId)}/files/${encodeURIComponent(uploadId)}/chunk?offset=${offset}`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/octet-stream",
            "X-Intake-Token": uploadToken,
          },
          body: blob,
        }
      );
      const chunkData = await chunkRes.json().catch(() => ({}));
      if (!chunkRes.ok) {
        throw new Error(chunkData.error || `照片「${file.name}」上传中断`);
      }
      offset = end;
      if (typeof onBytes === "function") onBytes(offset);
    }

    const doneRes = await fetch(
      `/api/intakes/${encodeURIComponent(intakeId)}/files/${encodeURIComponent(uploadId)}/complete`,
      {
        method: "POST",
        headers: { "X-Intake-Token": uploadToken },
      }
    );
    const doneData = await doneRes.json().catch(() => ({}));
    if (!doneRes.ok) {
      throw new Error(doneData.error || `照片「${file.name}」保存失败`);
    }
    return doneData.file;
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch {}
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {}
    document.body.removeChild(ta);
    return ok;
  }

  // Form submit
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");

    const st = getSelectedState();
    const customerNickname = document.getElementById("customerNickname").value.trim();
    const contactInfo = document.getElementById("contactInfo").value.trim();
    const expectedDate = expectedDateInput.value.trim();

    const scenePicked = getChipValues(sceneChips)[0] || "";
    const scene = scenePicked === "其他" ? sceneOtherInput.value.trim() || "其他" : scenePicked;
    const recipientName = document.getElementById("recipientName").value.trim();
    const pronunciationNote = document.getElementById("pronunciationNote").value.trim();
    const perspective = getChipValues(perspectiveChips)[0] || "";
    const timeAnchor = document.getElementById("timeAnchor").value.trim();

    const storyMoments = document.getElementById("storyMoments").value.trim();
    const traitsOrQuotes = document.getElementById("traitsOrQuotes").value.trim();
    const coreMessage = document.getElementById("coreMessage").value.trim();
    const avoidNote = document.getElementById("avoidNote").value.trim();

    const moods = getChipValues(moodChips);
    const genres = getChipValues(genreChips);
    const tempo = getChipValues(tempoChips)[0] || "";
    const vocalType = getChipValues(vocalChips)[0] || "";
    const language = getChipValues(languageChips)[0] || "纯中文";

    const aspectRatio = st.needsPhotoMv
      ? getChipValues(photoAspectChips)[0] || "9:16"
      : st.needsAiMv
      ? getChipValues(aiAspectChips)[0] || "9:16"
      : "";
    const mvPhotoNote = st.needsPhotoMv ? document.getElementById("mvPhotoNote").value.trim() : "";

    const aiStyleRadio = document.querySelector('input[name="aiStyle"]:checked');
    const aiStyle = st.needsAiMv && aiStyleRadio ? aiStyleRadio.value : "";
    const aiExtraNote = st.needsAiMv ? document.getElementById("aiExtraNote").value.trim() : "";

    const shippingName = st.needsFrame ? document.getElementById("shippingName").value.trim() : "";
    const shippingPhone = st.needsFrame ? document.getElementById("shippingPhone").value.trim() : "";
    const shippingAddress = st.needsFrame ? document.getElementById("shippingAddress").value.trim() : "";

    const showcaseRadio = document.querySelector('input[name="allowShowcase"]:checked');
    const allowShowcase = showcaseRadio ? showcaseRadio.value === "true" : false;
    const agreedNotice = document.getElementById("agreedNotice").checked;

    // Client-side validation
    if (!customerNickname) return showError("请填写您的下单昵称");
    if (!contactInfo) return showError("请填写联系方式或下单平台账号");
    if (!scene) return showError("请选择送礼场景");
    if (!recipientName) return showError("请填写想写进歌里的称呼 / 昵称");
    if (!storyMoments) return showError("请填写 2–3 件难忘的具体小事或回忆");
    if (!coreMessage) return showError("请填写最想借这首歌对 TA 说的一句话");

    if (st.needsSongCover && !songCoverPhoto) {
      return showError("请上传 1 张照片作为歌曲播放页封面");
    }
    if (st.needsPhotoMv && mvPhotos.length < 1) {
      return showError("请至少上传 1 张照片 MV 素材（建议 8–25 张）");
    }
    if (st.needsAiMv) {
      if (!aiStyle) return showError("请选择 AI MV 画面风格");
      if (charPhotos.length < 1) return showError("请至少上传 1 张相关人物的全身正面照片");
    }
    if (st.needsFrame) {
      if (!coverPhoto) return showError("请上传 1 张 8寸音乐相框的高清封面照片");
      if (!shippingName || !shippingPhone || !shippingAddress) {
        return showError("请完整填写 8寸音乐相框的收货人姓名、手机号与详细地址");
      }
    }
    if (!agreedNotice) return showError("请先勾选确认定制须知后再提交");

    // Collect upload queue
    const uploadQueue = [];
    if (st.needsSongCover && songCoverPhoto) {
      uploadQueue.push({ category: "song_cover", file: songCoverPhoto.file, note: "" });
    }
    if (st.needsPhotoMv) {
      mvPhotos.forEach((p) => uploadQueue.push({ category: "mv_photo", file: p.file, note: "" }));
    }
    if (st.needsAiMv) {
      charPhotos.forEach((p) => uploadQueue.push({ category: "character_photo", file: p.file, note: p.note.trim() }));
    }
    if (st.needsFrame && coverPhoto) {
      uploadQueue.push({ category: "frame_cover", file: coverPhoto.file, note: "" });
    }

    submitBtn.disabled = true;
    submitBtn.textContent = uploadQueue.length ? "正在提交并上传照片…" : "正在提交采风表…";
    submitProgressWrap.classList.remove("hidden");
    submitProgressFill.style.width = "5%";
    submitProgressPct.textContent = "5%";
    submitProgressLabel.textContent = "正在创建采风排单…";

    try {
      const createRes = await fetch("/api/intakes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          packageCode: st.code,
          addFrame: st.addFrame,
          customerNickname,
          contactInfo,
          expectedDate,
          scene,
          recipientName,
          pronunciationNote,
          perspective,
          timeAnchor,
          storyMoments,
          traitsOrQuotes,
          coreMessage,
          avoidNote,
          moods,
          genres,
          tempo,
          vocalType,
          language,
          aspectRatio,
          mvPhotoNote,
          aiStyle,
          aiExtraNote,
          shippingName,
          shippingPhone,
          shippingAddress,
          allowShowcase,
          agreedNotice,
          expectFiles: uploadQueue.length > 0,
        }),
      });
      const createData = await createRes.json().catch(() => ({}));
      if (!createRes.ok) {
        throw new Error(createData.error || "提交失败，请检查填写内容后重试");
      }

      const intakeId = createData.id;
      const uploadToken = createData.uploadToken;
      const chunkSize = createData.chunkSize || 768 * 1024;

      if (uploadQueue.length > 0) {
        const totalBytes = uploadQueue.reduce((sum, item) => sum + item.file.size, 0) || 1;
        let doneBytes = 0;
        for (let i = 0; i < uploadQueue.length; i++) {
          const task = uploadQueue[i];
          submitProgressLabel.textContent = `正在上传第 ${i + 1} / ${uploadQueue.length} 张照片…`;
          await uploadSinglePhoto(
            intakeId,
            uploadToken,
            chunkSize,
            task.category,
            task.file,
            task.note,
            (fileDone) => {
              const pct = Math.min(96, Math.max(8, Math.round(((doneBytes + fileDone) / totalBytes) * 92) + 5));
              submitProgressFill.style.width = `${pct}%`;
              submitProgressPct.textContent = `${pct}%`;
            }
          );
          doneBytes += task.file.size;
        }

        submitProgressLabel.textContent = "正在完成归档确认…";
        const finRes = await fetch(`/api/intakes/${encodeURIComponent(intakeId)}/complete`, {
          method: "POST",
          headers: { "X-Intake-Token": uploadToken },
        });
        const finData = await finRes.json().catch(() => ({}));
        if (!finRes.ok) {
          throw new Error(finData.error || "照片归档确认失败，请重试");
        }
      }

      submitProgressFill.style.width = "100%";
      submitProgressPct.textContent = "100%";

      // Show receipt
      receiptIdText.textContent = intakeId;
      const pkgText = st.meta.label + (st.addFrame ? " + 加配8寸音乐相框（+¥79）" : "");
      const photoNoteLine = uploadQueue.length > 0 ? `已上传照片素材：${uploadQueue.length} 张` : "本次套餐无需上传照片素材";
      receiptSummary.innerHTML = `
        <div><strong>所选套餐：</strong>${escapeHtml(pkgText)}</div>
        <div><strong>下单昵称：</strong>${escapeHtml(customerNickname)}</div>
        <div><strong>送礼场景：</strong>${escapeHtml(scene)} · 唱给「${escapeHtml(recipientName)}」</div>
        <div><strong>参考工期：</strong>${escapeHtml(createData.leadTime || st.meta.leadTime)}</div>
        <div><strong>素材状态：</strong>${escapeHtml(photoNoteLine)}</div>
      `;
      lastReceiptText = `采风编号：${intakeId}\n套餐：${pkgText}\n昵称：${customerNickname}\n场景：${scene}（送给 ${recipientName}）`;

      form.classList.add("hidden");
      receiptView.classList.remove("hidden");
      window.scrollTo({ top: 0, behavior: "smooth" });
      showToast("采风表提交成功！");
    } catch (err) {
      showError(err && err.message ? err.message : "网络异常，请稍后重试");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "提交故事采风表 · 生成排单编号";
      submitProgressWrap.classList.add("hidden");
    }
  });

  copyReceiptBtn.addEventListener("click", async () => {
    const ok = await copyText(lastReceiptText || receiptIdText.textContent);
    showToast(ok ? "已复制编号与摘要，直接粘贴发给客服即可" : "请手动长按复制编号");
  });

  newIntakeBtn.addEventListener("click", () => {
    window.location.reload();
  });
})();

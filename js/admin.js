(function () {
  const loginView = document.getElementById("loginView");
  const dashboardView = document.getElementById("dashboardView");
  const loginForm = document.getElementById("loginForm");
  const loginUsername = document.getElementById("loginUsername");
  const loginPassword = document.getElementById("loginPassword");
  const loginError = document.getElementById("loginError");
  const loginSubmitBtn = document.getElementById("loginSubmitBtn");

  const currentUserTag = document.getElementById("currentUserTag");
  const logoutBtn = document.getElementById("logoutBtn");
  const uploadForm = document.getElementById("uploadForm");
  const uploadSubmitBtn = document.getElementById("uploadSubmitBtn");

  const songTotalBadge = document.getElementById("songTotalBadge");
  const searchInput = document.getElementById("searchInput");
  const sortOrderBtn = document.getElementById("sortOrderBtn");
  const selectAllCheckbox = document.getElementById("selectAllCheckbox");
  const selectedCountText = document.getElementById("selectedCountText");
  const clearSelectBtn = document.getElementById("clearSelectBtn");
  const generateShareBtn = document.getElementById("generateShareBtn");

  const shareResultBox = document.getElementById("shareResultBox");
  const shareResultTitle = document.getElementById("shareResultTitle");
  const shareUrlInput = document.getElementById("shareUrlInput");
  const copyShareUrlBtn = document.getElementById("copyShareUrlBtn");
  const closeShareBoxBtn = document.getElementById("closeShareBoxBtn");

  const adminSongList = document.getElementById("adminSongList");
  const toastEl = document.getElementById("toast");

  // Section tabs
  const tabSongsBtn = document.getElementById("tabSongsBtn");
  const tabVideosBtn = document.getElementById("tabVideosBtn");
  const tabIntakesBtn = document.getElementById("tabIntakesBtn");
  const tabSongsCount = document.getElementById("tabSongsCount");
  const tabVideosCount = document.getElementById("tabVideosCount");
  const tabIntakesCount = document.getElementById("tabIntakesCount");
  const songsTabPane = document.getElementById("songsTabPane");
  const videosTabPane = document.getElementById("videosTabPane");
  const intakesTabPane = document.getElementById("intakesTabPane");

  // Intake panel elements
  const intakeTotalBadge = document.getElementById("intakeTotalBadge");
  const intakeSearchInput = document.getElementById("intakeSearchInput");
  const intakeStatusFilter = document.getElementById("intakeStatusFilter");
  const copyIntakeUrlBtn = document.getElementById("copyIntakeUrlBtn");
  const refreshIntakesBtn = document.getElementById("refreshIntakesBtn");
  const adminIntakeList = document.getElementById("adminIntakeList");

  const intakeModalBackdrop = document.getElementById("intakeModalBackdrop");
  const intakeModalTitle = document.getElementById("intakeModalTitle");
  const intakeModalIdBadge = document.getElementById("intakeModalIdBadge");
  const closeIntakeModalBtn = document.getElementById("closeIntakeModalBtn");
  const intakeModalBody = document.getElementById("intakeModalBody");
  const intakeDetailStatus = document.getElementById("intakeDetailStatus");
  const intakeDetailNote = document.getElementById("intakeDetailNote");
  const saveIntakeMetaBtn = document.getElementById("saveIntakeMetaBtn");
  const copyIntakeBriefBtn = document.getElementById("copyIntakeBriefBtn");
  const downloadIntakeZipBtn = document.getElementById("downloadIntakeZipBtn");

  // MV Video panel elements
  const mvUploadForm = document.getElementById("mvUploadForm");
  const mvUploadSubmitBtn = document.getElementById("mvUploadSubmitBtn");
  const mvUploadProgressWrap = document.getElementById("mvUploadProgressWrap");
  const mvUploadProgressFill = document.getElementById("mvUploadProgressFill");
  const mvUploadProgressText = document.getElementById("mvUploadProgressText");
  const mvUploadError = document.getElementById("mvUploadError");

  const mvTotalBadge = document.getElementById("mvTotalBadge");
  const mvSearchInput = document.getElementById("mvSearchInput");
  const mvSortOrderBtn = document.getElementById("mvSortOrderBtn");
  const mvSelectAllCheckbox = document.getElementById("mvSelectAllCheckbox");
  const mvSelectedCountText = document.getElementById("mvSelectedCountText");
  const mvClearSelectBtn = document.getElementById("mvClearSelectBtn");
  const mvGenerateShareBtn = document.getElementById("mvGenerateShareBtn");

  const mvShareResultBox = document.getElementById("mvShareResultBox");
  const mvShareResultTitle = document.getElementById("mvShareResultTitle");
  const mvShareUrlInput = document.getElementById("mvShareUrlInput");
  const mvCopyShareUrlBtn = document.getElementById("mvCopyShareUrlBtn");
  const mvCloseShareBoxBtn = document.getElementById("mvCloseShareBoxBtn");
  const adminVideoList = document.getElementById("adminVideoList");

  // Edit MV modal elements
  const editVideoModalBackdrop = document.getElementById("editVideoModalBackdrop");
  const editVideoIdBadge = document.getElementById("editVideoIdBadge");
  const closeEditVideoModalBtn = document.getElementById("closeEditVideoModalBtn");
  const cancelEditVideoBtn = document.getElementById("cancelEditVideoBtn");
  const editVideoForm = document.getElementById("editVideoForm");
  const saveEditVideoBtn = document.getElementById("saveEditVideoBtn");
  const editVideoFormError = document.getElementById("editVideoFormError");

  const editVideoTitle = document.getElementById("editVideoTitle");
  const editVideoVersion = document.getElementById("editVideoVersion");
  const editVideoDownloadName = document.getElementById("editVideoDownloadName");
  const editVideoSubtitle = document.getElementById("editVideoSubtitle");
  const editVideoAllowDownload = document.getElementById("editVideoAllowDownload");

  const editVideoCoverPreview = document.getElementById("editVideoCoverPreview");
  const editVideoCoverPlaceholder = document.getElementById("editVideoCoverPlaceholder");
  const editVideoCoverStatus = document.getElementById("editVideoCoverStatus");
  const editVideoCoverFile = document.getElementById("editVideoCoverFile");
  const clearNewVideoCoverBtn = document.getElementById("clearNewVideoCoverBtn");
  const removeVideoCoverBtn = document.getElementById("removeVideoCoverBtn");

  const editVideoFileStatus = document.getElementById("editVideoFileStatus");
  const editVideoPreview = document.getElementById("editVideoPreview");
  const editVideoFile = document.getElementById("editVideoFile");
  const editNewVideoHint = document.getElementById("editNewVideoHint");
  const clearNewVideoBtn = document.getElementById("clearNewVideoBtn");
  const mvEditProgressWrap = document.getElementById("mvEditProgressWrap");
  const mvEditProgressFill = document.getElementById("mvEditProgressFill");
  const mvEditProgressText = document.getElementById("mvEditProgressText");

  // Edit modal elements
  const editModalBackdrop = document.getElementById("editModalBackdrop");
  const editSongIdBadge = document.getElementById("editSongIdBadge");
  const closeEditModalBtn = document.getElementById("closeEditModalBtn");
  const cancelEditBtn = document.getElementById("cancelEditBtn");
  const editForm = document.getElementById("editForm");
  const saveEditBtn = document.getElementById("saveEditBtn");
  const editFormError = document.getElementById("editFormError");

  const editTitle = document.getElementById("editTitle");
  const editVersion = document.getElementById("editVersion");
  const editDownloadName = document.getElementById("editDownloadName");
  const editSubtitle = document.getElementById("editSubtitle");
  const editAllowDownload = document.getElementById("editAllowDownload");

  const editCoverPreview = document.getElementById("editCoverPreview");
  const editCoverPlaceholder = document.getElementById("editCoverPlaceholder");
  const editCoverStatus = document.getElementById("editCoverStatus");
  const editCoverFile = document.getElementById("editCoverFile");
  const clearNewCoverBtn = document.getElementById("clearNewCoverBtn");
  const removeCoverBtn = document.getElementById("removeCoverBtn");

  const editAudioStatus = document.getElementById("editAudioStatus");
  const editAudioPreview = document.getElementById("editAudioPreview");
  const editAudioFile = document.getElementById("editAudioFile");
  const editNewAudioHint = document.getElementById("editNewAudioHint");
  const clearNewAudioBtn = document.getElementById("clearNewAudioBtn");

  const editLyricsStatus = document.getElementById("editLyricsStatus");
  const editLyricsFile = document.getElementById("editLyricsFile");
  const editNewLyricsHint = document.getElementById("editNewLyricsHint");
  const clearNewLyricsBtn = document.getElementById("clearNewLyricsBtn");
  const clearLyricsBtn = document.getElementById("clearLyricsBtn");
  const editLyricsText = document.getElementById("editLyricsText");

  let allSongs = [];
  let sortDesc = true; // newest first by default
  const selectedIds = new Set();
  let toastTimer = null;
  let resourceVersion = Date.now();

  // MV Video state
  let allVideos = [];
  let mvSortDesc = true;
  const selectedVideoIds = new Set();
  let editingVideo = null;
  let removeVideoCoverFlag = false;
  let videoCoverObjectUrl = null;
  let videoFileObjectUrl = null;

  let editingSong = null;
  let editOpenSeq = 0;
  let removeCoverFlag = false;
  let coverObjectUrl = null;
  let audioObjectUrl = null;
  let originalLyricsText = "";
  let lyricsReady = false;

  // Intake state
  let allIntakes = [];
  let activeIntakeDetail = null;

  function formatFileSize(bytes) {
    if (!Number.isFinite(bytes) || bytes < 0) return "";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function revokePreviewUrls() {
    if (coverObjectUrl) {
      URL.revokeObjectURL(coverObjectUrl);
      coverObjectUrl = null;
    }
    if (audioObjectUrl) {
      URL.revokeObjectURL(audioObjectUrl);
      audioObjectUrl = null;
    }
  }

  function revokeVideoPreviewUrls() {
    if (videoCoverObjectUrl) {
      URL.revokeObjectURL(videoCoverObjectUrl);
      videoCoverObjectUrl = null;
    }
    if (videoFileObjectUrl) {
      URL.revokeObjectURL(videoFileObjectUrl);
      videoFileObjectUrl = null;
    }
  }

  function uploadFormDataWithProgress(url, method, formData, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open(method, url, true);
      xhr.upload.addEventListener("progress", (evt) => {
        if (evt.lengthComputable && typeof onProgress === "function") {
          const pct = Math.min(100, Math.round((evt.loaded / evt.total) * 100));
          onProgress(pct);
        }
      });
      xhr.addEventListener("load", () => {
        let data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch {
          data = {};
        }
        resolve({ status: xhr.status, ok: xhr.status >= 200 && xhr.status < 300, data });
      });
      xhr.addEventListener("error", () => reject(new Error("网络传输失败")));
      xhr.addEventListener("abort", () => reject(new Error("上传已取消")));
      xhr.send(formData);
    });
  }

  function sendBinaryWithProgress(url, method, blob, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open(method, url, true);
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.addEventListener("progress", (evt) => {
        if (evt.lengthComputable && typeof onProgress === "function") {
          onProgress(evt.loaded, evt.total);
        }
      });
      xhr.addEventListener("load", () => {
        let data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch {
          data = {};
        }
        resolve({ status: xhr.status, ok: xhr.status >= 200 && xhr.status < 300, data });
      });
      xhr.addEventListener("error", () => reject(new Error("网络传输中断")));
      xhr.addEventListener("abort", () => reject(new Error("上传已取消")));
      xhr.send(blob);
    });
  }

  async function abortChunkUpload(uploadId) {
    if (!uploadId) return;
    await fetch(`/api/admin/uploads/${encodeURIComponent(uploadId)}`, { method: "DELETE" }).catch(() => {});
  }

  async function uploadFileInChunks(file, kind, onBytesUploaded) {
    const initRes = await fetch("/api/admin/uploads/init", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        filename: file.name,
        size: file.size,
        mimeType: file.type || "",
        kind,
      }),
    });
    if (initRes.status === 401) {
      return { unauthorized: true };
    }
    let initData = {};
    try {
      initData = await initRes.json();
    } catch {
      initData = {};
    }
    if (!initRes.ok) {
      throw new Error(formatUploadHttpError({ status: initRes.status, data: initData }));
    }

    const uploadId = initData.uploadId;
    const chunkSize = Math.max(256 * 1024, Math.min(Number(initData.chunkSize) || 768 * 1024, 768 * 1024));
    let offset = 0;

    try {
      while (offset < file.size) {
        const end = Math.min(file.size, offset + chunkSize);
        const chunkBlob = file.slice(offset, end);
        const res = await sendBinaryWithProgress(
          `/api/admin/uploads/${encodeURIComponent(uploadId)}/chunk?offset=${offset}`,
          "POST",
          chunkBlob,
          (loaded) => {
            if (typeof onBytesUploaded === "function") {
              onBytesUploaded(Math.min(file.size, offset + loaded));
            }
          }
        );
        if (res.status === 401) {
          await abortChunkUpload(uploadId);
          return { unauthorized: true };
        }
        if (!res.ok) {
          throw new Error(formatUploadHttpError(res));
        }
        offset = end;
        if (typeof onBytesUploaded === "function") {
          onBytesUploaded(offset);
        }
      }
      return { uploadId };
    } catch (err) {
      await abortChunkUpload(uploadId);
      throw err;
    }
  }

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2400);
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatDate(iso) {
    if (!iso) return "未知时间";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch {
      // fall back below
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function buildShareUrl(ids) {
    const origin = window.location.origin;
    if (ids.length === 1) {
      return `${origin}/?id=${encodeURIComponent(ids[0])}`;
    }
    return `${origin}/?ids=${ids.map((i) => encodeURIComponent(i)).join(",")}`;
  }

  function buildVideoShareUrl(ids) {
    const origin = window.location.origin;
    if (ids.length === 1) {
      return `${origin}/mv?id=${encodeURIComponent(ids[0])}`;
    }
    return `${origin}/mv?ids=${ids.map((i) => encodeURIComponent(i)).join(",")}`;
  }

  function getFilteredSortedSongs() {
    const q = searchInput.value.trim().toLowerCase();
    let list = allSongs.filter((s) => {
      if (!q) return true;
      const hay = `${s.title} ${s.version} ${s.subtitle} ${s.id}`.toLowerCase();
      return hay.includes(q);
    });
    list.sort((a, b) => {
      const ta = String(a.createdAt || "");
      const tb = String(b.createdAt || "");
      return sortDesc ? tb.localeCompare(ta) : ta.localeCompare(tb);
    });
    return list;
  }

  function updateBatchBar(visibleSongs) {
    const count = selectedIds.size;
    selectedCountText.textContent = `已选 ${count} 首`;
    clearSelectBtn.disabled = count === 0;
    generateShareBtn.disabled = count === 0;

    if (visibleSongs.length > 0 && visibleSongs.every((s) => selectedIds.has(s.id))) {
      selectAllCheckbox.checked = true;
      selectAllCheckbox.indeterminate = false;
    } else if (visibleSongs.some((s) => selectedIds.has(s.id))) {
      selectAllCheckbox.checked = false;
      selectAllCheckbox.indeterminate = true;
    } else {
      selectAllCheckbox.checked = false;
      selectAllCheckbox.indeterminate = false;
    }
  }

  function renderSongs() {
    const visible = getFilteredSortedSongs();
    songTotalBadge.textContent = String(allSongs.length);
    tabSongsCount.textContent = String(allSongs.length);
    updateBatchBar(visible);

    if (!visible.length) {
      adminSongList.innerHTML = `<p class="empty-tip">${allSongs.length ? "没有匹配的歌曲" : "曲库暂无歌曲，请从左侧上传"}</p>`;
      return;
    }

    adminSongList.innerHTML = "";
    visible.forEach((song) => {
      const isSelected = selectedIds.has(song.id);
      const card = document.createElement("div");
      card.className = `song-card${isSelected ? " selected" : ""}`;

      const verHtml = song.version ? `<span class="version-pill">${escapeHtml(song.version)}</span>` : "";
      const subHtml = song.subtitle ? `<span>${escapeHtml(song.subtitle)}</span>` : "";
      const thumbHtml = song.coverFile
        ? `<img class="song-thumb" src="/api/cover/${encodeURIComponent(song.id)}?t=${resourceVersion}" alt="${escapeHtml(song.title)} 封面" loading="lazy" />`
        : `<div class="song-thumb song-thumb-default" title="未设置自定义封面（前台随机默认）">♪</div>`;

      card.innerHTML = `
        <div class="song-left">
          <input class="song-check" type="checkbox" ${isSelected ? "checked" : ""} aria-label="选择 ${escapeHtml(song.title)}" />
          ${thumbHtml}
          <div class="song-info">
            <div class="song-title-line">
              <span class="song-name">${escapeHtml(song.title)}</span>
              ${verHtml}
            </div>
            <div class="song-meta">
              ${subHtml}
              <span class="song-id">ID: ${escapeHtml(song.id)}</span>
              <span>${escapeHtml(formatDate(song.createdAt))}</span>
            </div>
          </div>
        </div>
        <div class="song-right">
          <label class="switch-wrap ${song.allowDownload ? "on" : ""}">
            <input class="dl-toggle" type="checkbox" ${song.allowDownload ? "checked" : ""} />
            <span>${song.allowDownload ? "允许下载" : "仅试听"}</span>
          </label>
          <button class="btn-accent-soft btn-sm edit-btn" type="button">编辑</button>
          <a class="btn-ghost btn-sm" href="/?id=${encodeURIComponent(song.id)}" target="_blank" rel="noopener">预览</a>
          <button class="btn-ghost btn-sm single-share-btn" type="button">分享</button>
          <button class="btn-danger delete-btn" type="button">删除</button>
        </div>
      `;

      // Select checkbox
      const chk = card.querySelector(".song-check");
      chk.addEventListener("change", () => {
        if (chk.checked) {
          selectedIds.add(song.id);
        } else {
          selectedIds.delete(song.id);
        }
        card.classList.toggle("selected", chk.checked);
        updateBatchBar(getFilteredSortedSongs());
      });

      // Toggle download permission
      const dlToggle = card.querySelector(".dl-toggle");
      dlToggle.addEventListener("change", async () => {
        const nextVal = dlToggle.checked;
        dlToggle.disabled = true;
        try {
          const res = await fetch(`/api/admin/songs/${encodeURIComponent(song.id)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ allowDownload: nextVal }),
          });
          if (res.status === 401) {
            showLogin();
            return;
          }
          if (!res.ok) throw new Error("更新失败");
          song.allowDownload = nextVal;
          renderSongs();
          showToast(nextVal ? `已开放「${song.title}」下载权限` : `已关闭「${song.title}」下载权限`);
        } catch {
          dlToggle.checked = !nextVal;
          showToast("修改下载权限失败，请重试");
        } finally {
          dlToggle.disabled = false;
        }
      });

      // Edit song
      card.querySelector(".edit-btn").addEventListener("click", () => {
        openEditModal(song);
      });

      // Single share link
      card.querySelector(".single-share-btn").addEventListener("click", async () => {
        const url = buildShareUrl([song.id]);
        shareResultTitle.textContent = `单首交付链接：${song.title}${song.version ? ` (${song.version})` : ""}`;
        shareUrlInput.value = url;
        shareResultBox.classList.remove("hidden");
        const copied = await copyText(url);
        showToast(copied ? "已复制该首分享链接" : "已生成分享链接，请手动复制");
      });

      // Delete song
      card.querySelector(".delete-btn").addEventListener("click", async () => {
        const label = `${song.title}${song.version ? ` (${song.version})` : ""} [${song.id}]`;
        if (!window.confirm(`确认删除歌曲「${label}」及其音频与歌词文件吗？此操作不可撤销。`)) {
          return;
        }
        try {
          const res = await fetch(`/api/admin/songs/${encodeURIComponent(song.id)}`, {
            method: "DELETE",
          });
          if (res.status === 401) {
            showLogin();
            return;
          }
          if (!res.ok) throw new Error("删除失败");
          selectedIds.delete(song.id);
          allSongs = allSongs.filter((s) => s.id !== song.id);
          renderSongs();
          showToast(`已删除「${song.title}」`);
        } catch {
          showToast("删除失败，请重试");
        }
      });

      adminSongList.appendChild(card);
    });
  }

  async function fetchAdminSongs() {
    try {
      const res = await fetch("/api/admin/songs", { cache: "no-store" });
      if (res.status === 401) {
        showLogin();
        return;
      }
      const data = await res.json();
      allSongs = Array.isArray(data.songs) ? data.songs : [];
      // Remove stale selections
      const validIds = new Set(allSongs.map((s) => s.id));
      for (const id of [...selectedIds]) {
        if (!validIds.has(id)) selectedIds.delete(id);
      }
      renderSongs();
    } catch {
      adminSongList.innerHTML = '<p class="empty-tip">加载曲库失败，请刷新重试</p>';
    }
  }

  function showLogin() {
    closeEditModal();
    closeEditVideoModal();
    closeIntakeModal();
    loginView.classList.remove("hidden");
    dashboardView.classList.add("hidden");
  }

  // ---------------- Section Tabs ----------------
  function switchTab(tabName) {
    const isSongs = tabName === "songs";
    const isVideos = tabName === "videos";
    const isIntakes = tabName === "intakes";
    tabSongsBtn.classList.toggle("active", isSongs);
    tabSongsBtn.setAttribute("aria-selected", String(isSongs));
    tabVideosBtn.classList.toggle("active", isVideos);
    tabVideosBtn.setAttribute("aria-selected", String(isVideos));
    tabIntakesBtn.classList.toggle("active", isIntakes);
    tabIntakesBtn.setAttribute("aria-selected", String(isIntakes));
    songsTabPane.classList.toggle("hidden", !isSongs);
    videosTabPane.classList.toggle("hidden", !isVideos);
    intakesTabPane.classList.toggle("hidden", !isIntakes);
  }

  tabSongsBtn.addEventListener("click", () => switchTab("songs"));
  tabVideosBtn.addEventListener("click", () => switchTab("videos"));
  tabIntakesBtn.addEventListener("click", () => switchTab("intakes"));

  // ---------------- Customer Intakes Management ----------------
  function closeIntakeModal() {
    activeIntakeDetail = null;
    if (intakeModalBackdrop) intakeModalBackdrop.classList.add("hidden");
    document.body.classList.remove("modal-open");
  }

  function renderIntakePhotoGroup(title, files) {
    if (!files || !files.length) return "";
    const cards = files
      .map((f) => {
        const cap = f.note ? `${f.note} · ${f.origName}` : f.origName || f.filename;
        return `
          <div class="intake-photo-card">
            <a href="${escapeHtml(f.url)}" target="_blank" rel="noopener" title="点击查看原图">
              <img src="${escapeHtml(f.url)}" alt="${escapeHtml(cap)}" loading="lazy" />
            </a>
            <div class="intake-photo-cap">${escapeHtml(cap)}</div>
          </div>
        `;
      })
      .join("");
    return `
      <div class="edit-section">
        <h3 class="edit-section-title">${escapeHtml(title)}（${files.length} 张，点击查看大图）</h3>
        <div class="intake-gallery">${cards}</div>
      </div>
    `;
  }

  async function openIntakeModal(intakeId) {
    intakeModalBackdrop.classList.remove("hidden");
    document.body.classList.add("modal-open");
    intakeModalIdBadge.textContent = intakeId;
    intakeModalBody.innerHTML = '<p class="empty-tip">正在加载采风详情…</p>';

    try {
      const res = await fetch(`/api/admin/intakes/${encodeURIComponent(intakeId)}`, { cache: "no-store" });
      if (res.status === 401) {
        showLogin();
        return;
      }
      const data = await res.json();
      if (!res.ok || !data.intake) {
        intakeModalBody.innerHTML = `<p class="error-text">${escapeHtml(data.error || "加载失败")}</p>`;
        return;
      }
      const it = data.intake;
      activeIntakeDetail = it;
      intakeModalTitle.textContent = `${it.customerNickname || "客户"} · ${it.scene || "采风单"}`;
      intakeDetailStatus.value = it.status === "uploading" ? "pending" : it.status || "pending";
      intakeDetailNote.value = it.adminNote || "";
      downloadIntakeZipBtn.href = it.bundleDownloadUrl || `/api/admin/intakes/${encodeURIComponent(it.id)}/download`;

      const moods = (it.moods || []).join("、") || "未指定";
      const genres = (it.genres || []).join("、") || "未指定";
      const files = it.files || {};

      let html = `
        <div class="edit-section">
          <h3 class="edit-section-title">一、订单与档期</h3>
          <div class="intake-kv-grid">
            <div class="intake-kv-item"><span class="intake-kv-label">所选套餐</span><span class="intake-kv-val">${escapeHtml(it.packageLabel)}${it.addFrame ? "（+¥79 加配相框）" : ""}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">提交时间</span><span class="intake-kv-val">${escapeHtml(formatDate(it.createdAt))}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">下单昵称</span><span class="intake-kv-val">${escapeHtml(it.customerNickname)}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">联系方式 / 平台账号</span><span class="intake-kv-val">${escapeHtml(it.contactInfo)}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">期望使用日期</span><span class="intake-kv-val">${escapeHtml(it.expectedDate || "未指定")}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">隐私与展示授权</span><span class="intake-kv-val">${it.allowShowcase ? "允许打码/匿名作为样片展示" : "严格保密，不公开展示"}</span></div>
          </div>
        </div>

        <div class="edit-section">
          <h3 class="edit-section-title">二、故事采风与人物档案</h3>
          <div class="intake-kv-grid">
            <div class="intake-kv-item"><span class="intake-kv-label">送礼场景</span><span class="intake-kv-val">${escapeHtml(it.scene)}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">称呼 / 昵称</span><span class="intake-kv-val">${escapeHtml(it.recipientName)}${it.pronunciationNote ? `（拼音：${escapeHtml(it.pronunciationNote)}）` : ""}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">叙述视角</span><span class="intake-kv-val">${escapeHtml(it.perspective || "未指定")}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">时间 / 数字锚点</span><span class="intake-kv-val">${escapeHtml(it.timeAnchor || "无")}</span></div>
            <div class="intake-kv-item intake-kv-full"><span class="intake-kv-label">难忘的具体瞬间 / 共同回忆</span><span class="intake-kv-val">${escapeHtml(it.storyMoments)}</span></div>
            <div class="intake-kv-item intake-kv-full"><span class="intake-kv-label">TA 的特点 / 小习惯 / 专属暗号</span><span class="intake-kv-val">${escapeHtml(it.traitsOrQuotes || "无")}</span></div>
            <div class="intake-kv-item intake-kv-full"><span class="intake-kv-label">副歌核心金句（最想对 TA 说的话）</span><span class="intake-kv-val">${escapeHtml(it.coreMessage)}</span></div>
            <div class="intake-kv-item intake-kv-full"><span class="intake-kv-label">忌讳点 / 不能出现的内容</span><span class="intake-kv-val">${escapeHtml(it.avoidNote || "无")}</span></div>
          </div>
        </div>

        <div class="edit-section">
          <h3 class="edit-section-title">三、音乐风格偏好</h3>
          <div class="intake-kv-grid">
            <div class="intake-kv-item"><span class="intake-kv-label">情绪氛围</span><span class="intake-kv-val">${escapeHtml(moods)}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">曲风偏好</span><span class="intake-kv-val">${escapeHtml(genres)}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">节奏快慢</span><span class="intake-kv-val">${escapeHtml(it.tempo || "未指定")}</span></div>
            <div class="intake-kv-item"><span class="intake-kv-label">主唱声线 / 语言</span><span class="intake-kv-val">${escapeHtml(it.vocalType || "未指定")} · ${escapeHtml(it.language || "纯中文")}</span></div>
          </div>
        </div>
      `;

      if ((files.song_cover && files.song_cover.length) || it.needsSongCover) {
        html += renderIntakePhotoGroup("歌曲播放页封面照", files.song_cover);
      }

      if (it.needsPhotoMv) {
        html += `
          <div class="edit-section">
            <h3 class="edit-section-title">四、照片 MV 参数</h3>
            <div class="intake-kv-grid">
              <div class="intake-kv-item"><span class="intake-kv-label">画幅比例</span><span class="intake-kv-val">${escapeHtml(it.aspectRatio || "9:16")}</span></div>
              <div class="intake-kv-item"><span class="intake-kv-label">排序 / 高潮备注</span><span class="intake-kv-val">${escapeHtml(it.mvPhotoNote || "无")}</span></div>
            </div>
          </div>
        `;
        html += renderIntakePhotoGroup("照片 MV 素材", files.mv_photo);
      }

      if (it.needsAiMv) {
        html += `
          <div class="edit-section">
            <h3 class="edit-section-title">四、AI 风格化 MV 参数</h3>
            <div class="intake-kv-grid">
              <div class="intake-kv-item"><span class="intake-kv-label">画幅比例</span><span class="intake-kv-val">${escapeHtml(it.aspectRatio || "9:16")}</span></div>
              <div class="intake-kv-item"><span class="intake-kv-label">选定画风</span><span class="intake-kv-val">${escapeHtml(it.aiStyle || "未指定")}</span></div>
              <div class="intake-kv-item intake-kv-full"><span class="intake-kv-label">剧情 / 服装补充</span><span class="intake-kv-val">${escapeHtml(it.aiExtraNote || "无")}</span></div>
            </div>
          </div>
        `;
        html += renderIntakePhotoGroup("人物全身正面照", files.character_photo);
      }

      if (it.needsFrame) {
        html += `
          <div class="edit-section">
            <h3 class="edit-section-title">五、8寸会唱歌音乐相框收货信息</h3>
            <div class="intake-kv-grid">
              <div class="intake-kv-item"><span class="intake-kv-label">收货人</span><span class="intake-kv-val">${escapeHtml(it.shippingName)}</span></div>
              <div class="intake-kv-item"><span class="intake-kv-label">收货手机号</span><span class="intake-kv-val">${escapeHtml(it.shippingPhone)}</span></div>
              <div class="intake-kv-item intake-kv-full"><span class="intake-kv-label">详细收货地址</span><span class="intake-kv-val">${escapeHtml(it.shippingAddress)}</span></div>
            </div>
          </div>
        `;
        html += renderIntakePhotoGroup("8寸相框封面照", files.frame_cover);
      }

      intakeModalBody.innerHTML = html;
    } catch {
      intakeModalBody.innerHTML = '<p class="error-text">加载采风详情出错，请重试</p>';
    }
  }

  function renderIntakes() {
    const q = (intakeSearchInput.value || "").trim().toLowerCase();
    const stFilter = intakeStatusFilter.value || "";
    const filtered = allIntakes.filter((it) => {
      if (stFilter && it.status !== stFilter) return false;
      if (!q) return true;
      const hay = `${it.id} ${it.customerNickname} ${it.contactInfo} ${it.recipientName} ${it.scene} ${it.packageLabel}`.toLowerCase();
      return hay.includes(q);
    });

    intakeTotalBadge.textContent = String(allIntakes.length);
    tabIntakesCount.textContent = String(allIntakes.length);

    if (!filtered.length) {
      adminIntakeList.innerHTML = `<p class="empty-tip">${allIntakes.length ? "没有匹配的采风单" : "暂无客户提交的采风单，点击上方“复制采风表链接”发给客户填写"}</p>`;
      return;
    }

    adminIntakeList.innerHTML = "";
    filtered.forEach((it) => {
      const card = document.createElement("div");
      card.className = "intake-card";
      const fc = it.fileCounts || {};
      const fileTags = [];
      if (fc.song_cover) fileTags.push(`播放封面 ${fc.song_cover}张`);
      if (fc.mv_photo) fileTags.push(`照片MV ${fc.mv_photo}张`);
      if (fc.character_photo) fileTags.push(`人物照 ${fc.character_photo}张`);
      if (fc.frame_cover) fileTags.push(`相框封面 ${fc.frame_cover}张`);
      const fileStr = fileTags.length ? fileTags.join(" · ") : "纯文本采风";

      card.innerHTML = `
        <div class="intake-main">
          <div class="intake-title-row">
            <span class="intake-badge status-${escapeHtml(it.status)}">${escapeHtml(it.statusLabel || it.status)}</span>
            <span class="intake-title">${escapeHtml(it.customerNickname)} · 唱给「${escapeHtml(it.recipientName)}」</span>
            <span class="song-id-pill">${escapeHtml(it.id)}</span>
          </div>
          <div class="intake-meta">
            <div>套餐：${escapeHtml(it.packageLabel)}${it.addFrame ? " + 加配8寸相框" : ""}${it.aiStyle ? `（${escapeHtml(it.aiStyle)}）` : ""}</div>
            <div>场景：${escapeHtml(it.scene)} ｜ 联系：${escapeHtml(it.contactInfo)} ｜ 期望日期：${escapeHtml(it.expectedDate || "未指定")}</div>
            <div>素材：${escapeHtml(fileStr)} ｜ 提交：${escapeHtml(formatDate(it.createdAt))}${it.adminNote ? ` ｜ 备注：${escapeHtml(it.adminNote)}` : ""}</div>
          </div>
          <div class="intake-preview-quote">“${escapeHtml(it.coreMessage)}”</div>
        </div>
        <div class="intake-actions">
          <button type="button" class="btn-primary btn-sm intake-view-btn">查看详情 / 素材</button>
          <button type="button" class="btn-ghost btn-sm intake-copy-btn">复制简报</button>
          <a class="btn-ghost btn-sm" href="${escapeHtml(it.bundleDownloadUrl)}" download>下载 ZIP</a>
          <button type="button" class="btn-danger btn-sm intake-del-btn">删除</button>
        </div>
      `;

      card.querySelector(".intake-view-btn").addEventListener("click", () => openIntakeModal(it.id));
      card.querySelector(".intake-copy-btn").addEventListener("click", async () => {
        try {
          const res = await fetch(`/api/admin/intakes/${encodeURIComponent(it.id)}`, { cache: "no-store" });
          if (res.status === 401) return showLogin();
          const d = await res.json();
          if (res.ok && d.intake && d.intake.markdownBrief) {
            const ok = await copyText(d.intake.markdownBrief);
            showToast(ok ? `已复制「${it.id}」Markdown 采风简报` : "复制失败");
          }
        } catch {
          showToast("获取简报失败");
        }
      });
      card.querySelector(".intake-del-btn").addEventListener("click", async () => {
        if (!window.confirm(`确定彻底删除采风单「${it.id}（${it.customerNickname}）」及其所有上传照片吗？此操作不可恢复。`)) {
          return;
        }
        try {
          const res = await fetch(`/api/admin/intakes/${encodeURIComponent(it.id)}`, { method: "DELETE" });
          if (res.status === 401) return showLogin();
          if (!res.ok) throw new Error();
          allIntakes = allIntakes.filter((x) => x.id !== it.id);
          renderIntakes();
          showToast(`已删除采风单 ${it.id}`);
        } catch {
          showToast("删除失败，请重试");
        }
      });

      adminIntakeList.appendChild(card);
    });
  }

  async function fetchAdminIntakes() {
    try {
      const res = await fetch("/api/admin/intakes", { cache: "no-store" });
      if (res.status === 401) {
        showLogin();
        return;
      }
      if (!res.ok) {
        adminIntakeList.innerHTML = `<p class="empty-tip">加载采风单失败（HTTP ${res.status}）</p>`;
        return;
      }
      const data = await res.json();
      allIntakes = Array.isArray(data.intakes) ? data.intakes : [];
      renderIntakes();
    } catch {
      adminIntakeList.innerHTML = '<p class="empty-tip">加载采风单失败，请刷新重试</p>';
    }
  }

  intakeSearchInput.addEventListener("input", renderIntakes);
  intakeStatusFilter.addEventListener("change", renderIntakes);
  refreshIntakesBtn.addEventListener("click", fetchAdminIntakes);
  copyIntakeUrlBtn.addEventListener("click", async () => {
    const url = `${window.location.origin}/intake`;
    const ok = await copyText(url);
    showToast(ok ? `已复制采风表链接：${url}` : url);
  });
  closeIntakeModalBtn.addEventListener("click", closeIntakeModal);
  intakeModalBackdrop.addEventListener("click", (e) => {
    if (e.target === intakeModalBackdrop) closeIntakeModal();
  });
  copyIntakeBriefBtn.addEventListener("click", async () => {
    if (!activeIntakeDetail || !activeIntakeDetail.markdownBrief) return;
    const ok = await copyText(activeIntakeDetail.markdownBrief);
    showToast(ok ? "已复制 Markdown 采风简报" : "复制失败");
  });
  saveIntakeMetaBtn.addEventListener("click", async () => {
    if (!activeIntakeDetail) return;
    saveIntakeMetaBtn.disabled = true;
    try {
      const res = await fetch(`/api/admin/intakes/${encodeURIComponent(activeIntakeDetail.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status: intakeDetailStatus.value,
          adminNote: intakeDetailNote.value.trim(),
        }),
      });
      if (res.status === 401) return showLogin();
      const data = await res.json();
      if (!res.ok) {
        showToast(data.error || "保存失败");
        return;
      }
      activeIntakeDetail = data.intake;
      showToast("已更新采风单状态与备注");
      await fetchAdminIntakes();
    } catch {
      showToast("保存失败，请检查网络");
    } finally {
      saveIntakeMetaBtn.disabled = false;
    }
  });

  // ---------------- MV Video Management ----------------
  function getFilteredSortedVideos() {
    const q = mvSearchInput.value.trim().toLowerCase();
    let list = allVideos.filter((v) => {
      if (!q) return true;
      const hay = `${v.title} ${v.version} ${v.subtitle} ${v.id}`.toLowerCase();
      return hay.includes(q);
    });
    list.sort((a, b) => {
      const ta = String(a.createdAt || "");
      const tb = String(b.createdAt || "");
      return mvSortDesc ? tb.localeCompare(ta) : ta.localeCompare(tb);
    });
    return list;
  }

  function updateVideoBatchBar(visibleVideos) {
    const count = selectedVideoIds.size;
    mvSelectedCountText.textContent = `已选 ${count} 个`;
    mvClearSelectBtn.disabled = count === 0;
    mvGenerateShareBtn.disabled = count === 0;

    if (visibleVideos.length > 0 && visibleVideos.every((v) => selectedVideoIds.has(v.id))) {
      mvSelectAllCheckbox.checked = true;
      mvSelectAllCheckbox.indeterminate = false;
    } else if (visibleVideos.some((v) => selectedVideoIds.has(v.id))) {
      mvSelectAllCheckbox.checked = false;
      mvSelectAllCheckbox.indeterminate = true;
    } else {
      mvSelectAllCheckbox.checked = false;
      mvSelectAllCheckbox.indeterminate = false;
    }
  }

  function renderVideos() {
    const visible = getFilteredSortedVideos();
    mvTotalBadge.textContent = String(allVideos.length);
    tabVideosCount.textContent = String(allVideos.length);
    updateVideoBatchBar(visible);

    if (!visible.length) {
      adminVideoList.innerHTML = `<p class="empty-tip">${allVideos.length ? "没有匹配的 MV 视频" : "暂无 MV 视频，请从左侧上传"}</p>`;
      return;
    }

    adminVideoList.innerHTML = "";
    visible.forEach((video) => {
      const isSelected = selectedVideoIds.has(video.id);
      const card = document.createElement("div");
      card.className = `song-card${isSelected ? " selected" : ""}`;

      const verHtml = video.version ? `<span class="version-pill">${escapeHtml(video.version)}</span>` : "";
      const subHtml = video.subtitle ? `<span>${escapeHtml(video.subtitle)}</span>` : "";
      const sizeHtml = video.fileSize ? `<span>${escapeHtml(formatFileSize(video.fileSize))}</span>` : "";
      const thumbHtml = video.coverFile
        ? `<img class="song-thumb" src="/api/videos/cover/${encodeURIComponent(video.id)}?t=${resourceVersion}" alt="${escapeHtml(video.title)} 封面" loading="lazy" />`
        : `<div class="song-thumb song-thumb-default song-thumb-mv" title="使用视频默认首帧">MV</div>`;

      card.innerHTML = `
        <div class="song-left">
          <input class="song-check" type="checkbox" ${isSelected ? "checked" : ""} aria-label="选择 ${escapeHtml(video.title)}" />
          ${thumbHtml}
          <div class="song-info">
            <div class="song-title-line">
              <span class="song-name">${escapeHtml(video.title)}</span>
              ${verHtml}
            </div>
            <div class="song-meta">
              ${subHtml}
              ${sizeHtml}
              <span class="song-id">ID: ${escapeHtml(video.id)}</span>
              <span>${escapeHtml(formatDate(video.createdAt))}</span>
            </div>
          </div>
        </div>
        <div class="song-right">
          <label class="switch-wrap ${video.allowDownload ? "on" : ""}">
            <input class="dl-toggle" type="checkbox" ${video.allowDownload ? "checked" : ""} />
            <span>${video.allowDownload ? "允许下载" : "仅观看"}</span>
          </label>
          <button class="btn-accent-soft btn-sm edit-btn" type="button">编辑</button>
          <a class="btn-ghost btn-sm" href="/mv?id=${encodeURIComponent(video.id)}" target="_blank" rel="noopener">预览</a>
          <button class="btn-ghost btn-sm single-share-btn" type="button">分享</button>
          <button class="btn-danger delete-btn" type="button">删除</button>
        </div>
      `;

      // Select checkbox
      const chk = card.querySelector(".song-check");
      chk.addEventListener("change", () => {
        if (chk.checked) {
          selectedVideoIds.add(video.id);
        } else {
          selectedVideoIds.delete(video.id);
        }
        card.classList.toggle("selected", chk.checked);
        updateVideoBatchBar(getFilteredSortedVideos());
      });

      // Toggle download permission
      const dlToggle = card.querySelector(".dl-toggle");
      dlToggle.addEventListener("change", async () => {
        const nextVal = dlToggle.checked;
        dlToggle.disabled = true;
        try {
          const res = await fetch(`/api/admin/videos/${encodeURIComponent(video.id)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ allowDownload: nextVal }),
          });
          if (res.status === 401) {
            showLogin();
            return;
          }
          if (!res.ok) throw new Error("更新失败");
          video.allowDownload = nextVal;
          renderVideos();
          showToast(nextVal ? `已开放「${video.title}」下载权限` : `已关闭「${video.title}」下载权限`);
        } catch {
          dlToggle.checked = !nextVal;
          showToast("修改下载权限失败，请重试");
        } finally {
          dlToggle.disabled = false;
        }
      });

      // Edit MV
      card.querySelector(".edit-btn").addEventListener("click", () => {
        openEditVideoModal(video);
      });

      // Single MV share link
      card.querySelector(".single-share-btn").addEventListener("click", async () => {
        const url = buildVideoShareUrl([video.id]);
        mvShareResultTitle.textContent = `单个 MV 交付链接：${video.title}${video.version ? ` (${video.version})` : ""}`;
        mvShareUrlInput.value = url;
        mvShareResultBox.classList.remove("hidden");
        const copied = await copyText(url);
        showToast(copied ? "已复制该 MV 分享链接" : "已生成分享链接，请手动复制");
      });

      // Delete MV
      card.querySelector(".delete-btn").addEventListener("click", async () => {
        const label = `${video.title}${video.version ? ` (${video.version})` : ""} [${video.id}]`;
        if (!window.confirm(`确认删除 MV 视频「${label}」及其视频和封面文件吗？此操作不可撤销。`)) {
          return;
        }
        try {
          const res = await fetch(`/api/admin/videos/${encodeURIComponent(video.id)}`, {
            method: "DELETE",
          });
          if (res.status === 401) {
            showLogin();
            return;
          }
          if (!res.ok) throw new Error("删除失败");
          selectedVideoIds.delete(video.id);
          allVideos = allVideos.filter((v) => v.id !== video.id);
          renderVideos();
          showToast(`已删除 MV「${video.title}」`);
        } catch {
          showToast("删除失败，请重试");
        }
      });

      adminVideoList.appendChild(card);
    });
  }

  async function fetchAdminVideos() {
    try {
      const res = await fetch("/api/admin/videos", { cache: "no-store" });
      if (res.status === 401) {
        showLogin();
        return;
      }
      if (!res.ok) {
        const hint = res.status === 404 ? "后端服务尚未重启到最新版本" : `HTTP ${res.status}`;
        adminVideoList.innerHTML = `<p class="empty-tip">加载 MV 列表失败（${escapeHtml(hint)}）</p>`;
        return;
      }
      const data = await res.json();
      allVideos = Array.isArray(data.videos) ? data.videos : [];
      const validIds = new Set(allVideos.map((v) => v.id));
      for (const id of [...selectedVideoIds]) {
        if (!validIds.has(id)) selectedVideoIds.delete(id);
      }
      renderVideos();
    } catch {
      adminVideoList.innerHTML = '<p class="empty-tip">加载 MV 列表失败，请刷新重试</p>';
    }
  }

  function formatUploadHttpError(result) {
    if (result.data && result.data.error) return result.data.error;
    if (result.status === 413) {
      return "上传失败（HTTP 413 请求体过大）：视频超出限制，请检查视频大小或 Nginx 的 client_max_body_size 配置";
    }
    if (result.status === 404) {
      return "上传失败（HTTP 404）：后端服务尚未重启到最新版本，请重启 server.py 后重试";
    }
    if (result.status === 502 || result.status === 504) {
      return `上传失败（HTTP ${result.status}）：网关超时或后端无响应，请稍后重试`;
    }
    return `上传失败（HTTP ${result.status || "未知错误"}）`;
  }

  // Upload MV Form (chunked upload so large videos pass default 1 MB Nginx limits)
  mvUploadForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    mvUploadError.textContent = "";
    mvUploadError.classList.add("hidden");

    const titleVal = document.getElementById("mvUpTitle").value.trim();
    if (!titleVal) {
      mvUploadError.textContent = "请填写 MV 标题";
      mvUploadError.classList.remove("hidden");
      return;
    }

    const videoInput = document.getElementById("mvUpVideo");
    const coverInput = document.getElementById("mvUpCover");
    const pickedVideo = videoInput && videoInput.files && videoInput.files[0];
    const pickedCover = coverInput && coverInput.files && coverInput.files[0];

    if (!pickedVideo) {
      mvUploadError.textContent = "请选择要上传的视频文件";
      mvUploadError.classList.remove("hidden");
      return;
    }
    if (pickedVideo.size > 500 * 1024 * 1024) {
      mvUploadError.textContent = `视频文件过大（${formatFileSize(pickedVideo.size)}），单次上传上限为 500 MB`;
      mvUploadError.classList.remove("hidden");
      return;
    }

    mvUploadSubmitBtn.disabled = true;
    mvUploadSubmitBtn.textContent = "正在分片上传…";
    mvUploadProgressWrap.classList.remove("hidden");
    mvUploadProgressFill.style.width = "0%";
    mvUploadProgressText.textContent = "0%";

    const totalBytes = pickedVideo.size + (pickedCover ? pickedCover.size : 0);
    let completedBase = 0;
    const updateProgress = (currentFileBytes) => {
      const done = Math.min(totalBytes, completedBase + currentFileBytes);
      const pct = totalBytes > 0 ? Math.min(100, Math.round((done / totalBytes) * 100)) : 100;
      mvUploadProgressFill.style.width = `${pct}%`;
      mvUploadProgressText.textContent = pct >= 100 ? "保存中…" : `${pct}%`;
    };

    let videoUploadId = "";
    let coverUploadId = "";
    try {
      const vUp = await uploadFileInChunks(pickedVideo, "video", updateProgress);
      if (vUp.unauthorized) {
        showLogin();
        return;
      }
      videoUploadId = vUp.uploadId;
      completedBase += pickedVideo.size;

      if (pickedCover) {
        const cUp = await uploadFileInChunks(pickedCover, "cover", updateProgress);
        if (cUp.unauthorized) {
          await abortChunkUpload(videoUploadId);
          showLogin();
          return;
        }
        coverUploadId = cUp.uploadId;
        completedBase += pickedCover.size;
      }

      mvUploadProgressFill.style.width = "100%";
      mvUploadProgressText.textContent = "保存中…";

      const res = await fetch("/api/admin/videos", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: titleVal,
          version: document.getElementById("mvUpVersion").value.trim(),
          id: document.getElementById("mvUpId").value.trim(),
          subtitle: document.getElementById("mvUpSubtitle").value.trim(),
          allowDownload: document.getElementById("mvUpAllowDownload").checked,
          videoUploadId,
          coverUploadId,
        }),
      });
      if (res.status === 401) {
        showLogin();
        return;
      }
      let data = {};
      try {
        data = await res.json();
      } catch {
        data = {};
      }
      if (!res.ok) {
        const msg = formatUploadHttpError({ status: res.status, data });
        mvUploadError.textContent = msg;
        mvUploadError.classList.remove("hidden");
        showToast(msg);
        return;
      }
      videoUploadId = "";
      coverUploadId = "";
      mvUploadForm.reset();
      resourceVersion = Date.now();
      showToast(`已成功上传 MV「${data.video.title}」`);
      await fetchAdminVideos();
    } catch (err) {
      await abortChunkUpload(videoUploadId);
      await abortChunkUpload(coverUploadId);
      const msg = (err && err.message) ? err.message : "上传出错，请检查视频文件或网络后重试";
      mvUploadError.textContent = msg;
      mvUploadError.classList.remove("hidden");
      showToast(msg);
    } finally {
      mvUploadSubmitBtn.disabled = false;
      mvUploadSubmitBtn.textContent = "上传并加入 MV 列表";
      mvUploadProgressWrap.classList.add("hidden");
      mvUploadProgressFill.style.width = "0%";
    }
  });

  // MV Search, Sort, Batch Select & Share
  mvSearchInput.addEventListener("input", renderVideos);
  mvSortOrderBtn.addEventListener("click", () => {
    mvSortDesc = !mvSortDesc;
    mvSortOrderBtn.textContent = mvSortDesc ? "最新优先 ↓" : "最早优先 ↑";
    renderVideos();
  });

  mvSelectAllCheckbox.addEventListener("change", () => {
    const visible = getFilteredSortedVideos();
    if (mvSelectAllCheckbox.checked) {
      visible.forEach((v) => selectedVideoIds.add(v.id));
    } else {
      visible.forEach((v) => selectedVideoIds.delete(v.id));
    }
    renderVideos();
  });

  mvClearSelectBtn.addEventListener("click", () => {
    selectedVideoIds.clear();
    renderVideos();
  });

  mvGenerateShareBtn.addEventListener("click", async () => {
    const orderedIds = getFilteredSortedVideos()
      .map((v) => v.id)
      .filter((id) => selectedVideoIds.has(id));
    if (!orderedIds.length) return;
    const url = buildVideoShareUrl(orderedIds);
    mvShareResultTitle.textContent = `已为 ${orderedIds.length} 个 MV 生成交付链接`;
    mvShareUrlInput.value = url;
    mvShareResultBox.classList.remove("hidden");
    const copied = await copyText(url);
    showToast(copied ? `已复制 ${orderedIds.length} 个 MV 的分享链接` : "已生成分享链接，请点击复制");
  });

  mvCopyShareUrlBtn.addEventListener("click", async () => {
    const ok = await copyText(mvShareUrlInput.value);
    showToast(ok ? "已复制到剪贴板" : "请手动全选复制");
  });

  mvCloseShareBoxBtn.addEventListener("click", () => {
    mvShareResultBox.classList.add("hidden");
  });

  // ---------------- Edit MV Modal ----------------
  function renderVideoCoverEditorState() {
    if (!editingVideo) return;
    const picked = editVideoCoverFile.files && editVideoCoverFile.files[0];

    if (picked) {
      if (videoCoverObjectUrl) URL.revokeObjectURL(videoCoverObjectUrl);
      videoCoverObjectUrl = URL.createObjectURL(picked);
      editVideoCoverPreview.src = videoCoverObjectUrl;
      editVideoCoverPreview.classList.remove("hidden");
      editVideoCoverPlaceholder.classList.add("hidden");
      editVideoCoverStatus.textContent = `待替换新封面：${picked.name} (${formatFileSize(picked.size)})`;
      clearNewVideoCoverBtn.textContent = "取消新封面";
      clearNewVideoCoverBtn.classList.remove("hidden");
      removeVideoCoverBtn.classList.add("hidden");
      return;
    }

    if (videoCoverObjectUrl) {
      URL.revokeObjectURL(videoCoverObjectUrl);
      videoCoverObjectUrl = null;
    }

    if (removeVideoCoverFlag) {
      editVideoCoverPreview.removeAttribute("src");
      editVideoCoverPreview.classList.add("hidden");
      editVideoCoverPlaceholder.textContent = "视频首帧";
      editVideoCoverPlaceholder.classList.remove("hidden");
      editVideoCoverStatus.textContent = "保存后将移除自定义封面，恢复视频默认首帧";
      clearNewVideoCoverBtn.textContent = "撤销移除";
      clearNewVideoCoverBtn.classList.remove("hidden");
      removeVideoCoverBtn.classList.add("hidden");
      return;
    }

    if (editingVideo.coverFile) {
      editVideoCoverPreview.src = `/api/videos/cover/${encodeURIComponent(editingVideo.id)}?t=${Date.now()}`;
      editVideoCoverPreview.classList.remove("hidden");
      editVideoCoverPlaceholder.classList.add("hidden");
      editVideoCoverStatus.textContent = `当前自定义封面：${editingVideo.coverFile}`;
      clearNewVideoCoverBtn.classList.add("hidden");
      removeVideoCoverBtn.classList.remove("hidden");
    } else {
      editVideoCoverPreview.removeAttribute("src");
      editVideoCoverPreview.classList.add("hidden");
      editVideoCoverPlaceholder.textContent = "视频首帧";
      editVideoCoverPlaceholder.classList.remove("hidden");
      editVideoCoverStatus.textContent = "当前未设置自定义封面（前台默认显示视频首帧）";
      clearNewVideoCoverBtn.classList.add("hidden");
      removeVideoCoverBtn.classList.add("hidden");
    }
  }

  function renderVideoFileEditorState() {
    if (!editingVideo) return;
    const picked = editVideoFile.files && editVideoFile.files[0];
    editVideoPreview.pause();

    if (picked) {
      if (videoFileObjectUrl) URL.revokeObjectURL(videoFileObjectUrl);
      videoFileObjectUrl = URL.createObjectURL(picked);
      editVideoPreview.src = videoFileObjectUrl;
      editVideoPreview.load();
      editNewVideoHint.textContent = `待替换新视频：${picked.name} (${formatFileSize(picked.size)})`;
      editNewVideoHint.classList.remove("hidden");
      clearNewVideoBtn.classList.remove("hidden");
    } else {
      if (videoFileObjectUrl) {
        URL.revokeObjectURL(videoFileObjectUrl);
        videoFileObjectUrl = null;
      }
      editVideoPreview.src = `/api/videos/stream/${encodeURIComponent(editingVideo.id)}?t=${Date.now()}`;
      editVideoPreview.load();
      editNewVideoHint.textContent = "";
      editNewVideoHint.classList.add("hidden");
      clearNewVideoBtn.classList.add("hidden");
    }
    const sizeText = editingVideo.fileSize ? ` (${formatFileSize(editingVideo.fileSize)})` : "";
    editVideoFileStatus.textContent = `当前视频文件：${editingVideo.videoFile || "无"}${sizeText}`;
  }

  function openEditVideoModal(video) {
    editingVideo = { ...video };
    removeVideoCoverFlag = false;
    revokeVideoPreviewUrls();

    editVideoFormError.textContent = "";
    editVideoFormError.classList.add("hidden");
    editVideoIdBadge.textContent = `ID: ${video.id}`;
    editVideoTitle.value = video.title || "";
    editVideoVersion.value = video.version || "";
    editVideoDownloadName.value = video.downloadName || "";
    editVideoSubtitle.value = video.subtitle || "";
    editVideoAllowDownload.checked = Boolean(video.allowDownload);

    editVideoCoverFile.value = "";
    editVideoFile.value = "";
    mvEditProgressWrap.classList.add("hidden");
    mvEditProgressFill.style.width = "0%";
    saveEditVideoBtn.disabled = false;
    saveEditVideoBtn.textContent = "保存修改";

    renderVideoCoverEditorState();
    renderVideoFileEditorState();

    editVideoModalBackdrop.classList.remove("hidden");
    document.body.classList.add("modal-open");
  }

  function closeEditVideoModal() {
    editingVideo = null;
    removeVideoCoverFlag = false;
    editVideoPreview.pause();
    editVideoPreview.removeAttribute("src");
    editVideoPreview.load();
    revokeVideoPreviewUrls();
    editVideoModalBackdrop.classList.add("hidden");
    if (editModalBackdrop.classList.contains("hidden")) {
      document.body.classList.remove("modal-open");
    }
  }

  closeEditVideoModalBtn.addEventListener("click", closeEditVideoModal);
  cancelEditVideoBtn.addEventListener("click", closeEditVideoModal);
  editVideoModalBackdrop.addEventListener("click", (e) => {
    if (e.target === editVideoModalBackdrop) {
      closeEditVideoModal();
    }
  });

  editVideoCoverFile.addEventListener("change", () => {
    removeVideoCoverFlag = false;
    renderVideoCoverEditorState();
  });

  clearNewVideoCoverBtn.addEventListener("click", () => {
    editVideoCoverFile.value = "";
    removeVideoCoverFlag = false;
    renderVideoCoverEditorState();
  });

  removeVideoCoverBtn.addEventListener("click", () => {
    editVideoCoverFile.value = "";
    removeVideoCoverFlag = true;
    renderVideoCoverEditorState();
  });

  editVideoFile.addEventListener("change", () => {
    renderVideoFileEditorState();
  });

  clearNewVideoBtn.addEventListener("click", () => {
    editVideoFile.value = "";
    renderVideoFileEditorState();
  });

  editVideoForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!editingVideo) return;

    const titleVal = editVideoTitle.value.trim();
    if (!titleVal) {
      editVideoFormError.textContent = "请填写 MV 标题";
      editVideoFormError.classList.remove("hidden");
      editVideoTitle.focus();
      return;
    }

    const videoPicked = editVideoFile.files && editVideoFile.files[0];
    const coverPicked = editVideoCoverFile.files && editVideoCoverFile.files[0];
    if (videoPicked && videoPicked.size > 500 * 1024 * 1024) {
      editVideoFormError.textContent = `视频文件过大（${formatFileSize(videoPicked.size)}），上限为 500 MB`;
      editVideoFormError.classList.remove("hidden");
      return;
    }

    editVideoFormError.classList.add("hidden");
    saveEditVideoBtn.disabled = true;
    saveEditVideoBtn.textContent = videoPicked || coverPicked ? "正在分片上传…" : "正在保存…";

    const totalBytes = (videoPicked ? videoPicked.size : 0) + (coverPicked ? coverPicked.size : 0);
    let completedBase = 0;
    const updateProgress = (currentFileBytes) => {
      if (totalBytes <= 0) return;
      const done = Math.min(totalBytes, completedBase + currentFileBytes);
      const pct = Math.min(100, Math.round((done / totalBytes) * 100));
      mvEditProgressFill.style.width = `${pct}%`;
      mvEditProgressText.textContent = pct >= 100 ? "保存中…" : `${pct}%`;
    };

    if (totalBytes > 0) {
      mvEditProgressWrap.classList.remove("hidden");
      mvEditProgressFill.style.width = "0%";
      mvEditProgressText.textContent = "0%";
    }

    let videoUploadId = "";
    let coverUploadId = "";
    try {
      if (videoPicked) {
        const vUp = await uploadFileInChunks(videoPicked, "video", updateProgress);
        if (vUp.unauthorized) {
          showLogin();
          return;
        }
        videoUploadId = vUp.uploadId;
        completedBase += videoPicked.size;
      }

      if (coverPicked) {
        const cUp = await uploadFileInChunks(coverPicked, "cover", updateProgress);
        if (cUp.unauthorized) {
          await abortChunkUpload(videoUploadId);
          showLogin();
          return;
        }
        coverUploadId = cUp.uploadId;
        completedBase += coverPicked.size;
      }

      const payload = {
        title: titleVal,
        version: editVideoVersion.value.trim(),
        subtitle: editVideoSubtitle.value.trim(),
        downloadName: editVideoDownloadName.value.trim(),
        allowDownload: editVideoAllowDownload.checked,
      };
      if (videoUploadId) {
        payload.videoUploadId = videoUploadId;
      }
      if (coverUploadId) {
        payload.coverUploadId = coverUploadId;
      } else if (removeVideoCoverFlag) {
        payload.removeCover = true;
      }

      const res = await fetch(`/api/admin/videos/${encodeURIComponent(editingVideo.id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.status === 401) {
        showLogin();
        return;
      }
      let data = {};
      try {
        data = await res.json();
      } catch {
        data = {};
      }
      if (!res.ok) {
        editVideoFormError.textContent = formatUploadHttpError({ status: res.status, data });
        editVideoFormError.classList.remove("hidden");
        return;
      }

      videoUploadId = "";
      coverUploadId = "";
      resourceVersion = Date.now();
      const updatedTitle = (data && data.video && data.video.title) || titleVal;
      closeEditVideoModal();
      showToast(`已保存 MV「${updatedTitle}」的修改`);
      await fetchAdminVideos();
    } catch (err) {
      await abortChunkUpload(videoUploadId);
      await abortChunkUpload(coverUploadId);
      editVideoFormError.textContent = (err && err.message) || "保存出错，请检查网络或文件大小后重试";
      editVideoFormError.classList.remove("hidden");
    } finally {
      mvEditProgressWrap.classList.add("hidden");
      mvEditProgressFill.style.width = "0%";
      if (!editVideoModalBackdrop.classList.contains("hidden")) {
        saveEditVideoBtn.disabled = false;
        saveEditVideoBtn.textContent = "保存修改";
      }
    }
  });

  // ---------------- Edit Song Modal ----------------
  function renderCoverEditorState() {
    if (!editingSong) return;
    const picked = editCoverFile.files && editCoverFile.files[0];

    if (picked) {
      if (coverObjectUrl) URL.revokeObjectURL(coverObjectUrl);
      coverObjectUrl = URL.createObjectURL(picked);
      editCoverPreview.src = coverObjectUrl;
      editCoverPreview.classList.remove("hidden");
      editCoverPlaceholder.classList.add("hidden");
      editCoverStatus.textContent = `待替换新封面：${picked.name} (${formatFileSize(picked.size)})`;
      clearNewCoverBtn.textContent = "取消新封面";
      clearNewCoverBtn.classList.remove("hidden");
      removeCoverBtn.classList.add("hidden");
      return;
    }

    if (coverObjectUrl) {
      URL.revokeObjectURL(coverObjectUrl);
      coverObjectUrl = null;
    }

    if (removeCoverFlag) {
      editCoverPreview.removeAttribute("src");
      editCoverPreview.classList.add("hidden");
      editCoverPlaceholder.textContent = "将恢复随机";
      editCoverPlaceholder.classList.remove("hidden");
      editCoverStatus.textContent = "保存后将移除自定义封面，恢复前台随机默认封面";
      clearNewCoverBtn.textContent = "撤销移除";
      clearNewCoverBtn.classList.remove("hidden");
      removeCoverBtn.classList.add("hidden");
      return;
    }

    if (editingSong.coverFile) {
      editCoverPreview.src = `/api/cover/${encodeURIComponent(editingSong.id)}?t=${Date.now()}`;
      editCoverPreview.classList.remove("hidden");
      editCoverPlaceholder.classList.add("hidden");
      editCoverStatus.textContent = `当前自定义封面：${editingSong.coverFile}`;
      clearNewCoverBtn.classList.add("hidden");
      removeCoverBtn.classList.remove("hidden");
    } else {
      editCoverPreview.removeAttribute("src");
      editCoverPreview.classList.add("hidden");
      editCoverPlaceholder.textContent = "随机默认";
      editCoverPlaceholder.classList.remove("hidden");
      editCoverStatus.textContent = "当前未设置自定义封面（前台将从 covers/ 图库随机选取）";
      clearNewCoverBtn.classList.add("hidden");
      removeCoverBtn.classList.add("hidden");
    }
  }

  function renderAudioEditorState() {
    if (!editingSong) return;
    const picked = editAudioFile.files && editAudioFile.files[0];
    editAudioPreview.pause();

    if (picked) {
      if (audioObjectUrl) URL.revokeObjectURL(audioObjectUrl);
      audioObjectUrl = URL.createObjectURL(picked);
      editAudioPreview.src = audioObjectUrl;
      editAudioPreview.load();
      editNewAudioHint.textContent = `待替换新音频：${picked.name} (${formatFileSize(picked.size)})`;
      editNewAudioHint.classList.remove("hidden");
      clearNewAudioBtn.classList.remove("hidden");
    } else {
      if (audioObjectUrl) {
        URL.revokeObjectURL(audioObjectUrl);
        audioObjectUrl = null;
      }
      editAudioPreview.src = `/api/stream/${encodeURIComponent(editingSong.id)}?t=${Date.now()}`;
      editAudioPreview.load();
      editNewAudioHint.textContent = "";
      editNewAudioHint.classList.add("hidden");
      clearNewAudioBtn.classList.add("hidden");
    }
    editAudioStatus.textContent = `当前音频文件：${editingSong.audioFile || "无"}`;
  }

  async function openEditModal(song) {
    const seq = ++editOpenSeq;
    editingSong = { ...song };
    removeCoverFlag = false;
    originalLyricsText = "";
    lyricsReady = false;
    revokePreviewUrls();

    editFormError.textContent = "";
    editFormError.classList.add("hidden");
    editSongIdBadge.textContent = `ID: ${song.id}`;
    editTitle.value = song.title || "";
    editVersion.value = song.version || "";
    editDownloadName.value = song.downloadName || "";
    editSubtitle.value = song.subtitle || "";
    editAllowDownload.checked = Boolean(song.allowDownload);

    editCoverFile.value = "";
    editAudioFile.value = "";
    editLyricsFile.value = "";
    editNewLyricsHint.textContent = "";
    editNewLyricsHint.classList.add("hidden");
    clearNewLyricsBtn.classList.add("hidden");

    renderCoverEditorState();
    renderAudioEditorState();

    editLyricsStatus.textContent = song.lyricsFile ? `当前歌词文件：${song.lyricsFile}` : "当前暂无歌词文件";
    editLyricsText.value = "";
    editLyricsText.placeholder = "正在加载当前歌词…";
    editLyricsText.disabled = true;
    saveEditBtn.disabled = true;
    saveEditBtn.textContent = "加载中…";

    editModalBackdrop.classList.remove("hidden");
    document.body.classList.add("modal-open");

    try {
      const res = await fetch(`/api/admin/songs/${encodeURIComponent(song.id)}`, { cache: "no-store" });
      if (seq !== editOpenSeq) return;
      if (res.status === 401) {
        showLogin();
        return;
      }
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || "加载歌曲详情失败");
      }
      if (data.song) {
        editingSong = { ...data.song };
        editTitle.value = editingSong.title || "";
        editVersion.value = editingSong.version || "";
        editDownloadName.value = editingSong.downloadName || "";
        editSubtitle.value = editingSong.subtitle || "";
        editAllowDownload.checked = Boolean(editingSong.allowDownload);
        editLyricsStatus.textContent = editingSong.lyricsFile
          ? `当前歌词文件：${editingSong.lyricsFile}`
          : "当前暂无歌词文件";
        renderCoverEditorState();
      }
      originalLyricsText = typeof data.lyricsText === "string" ? data.lyricsText : "";
      lyricsReady = true;
      editLyricsText.value = originalLyricsText;
      editLyricsText.placeholder = "在此直接修改或粘贴歌词正文…";
      editLyricsText.disabled = false;
      saveEditBtn.disabled = false;
      saveEditBtn.textContent = "保存修改";
    } catch (err) {
      if (seq !== editOpenSeq) return;
      editLyricsText.placeholder = "加载歌词失败，您仍可重新输入或上传新歌词";
      editLyricsText.disabled = false;
      saveEditBtn.disabled = false;
      saveEditBtn.textContent = "保存修改";
      editFormError.textContent = err.message || "加载歌曲详情失败";
      editFormError.classList.remove("hidden");
    }
  }

  function closeEditModal() {
    editOpenSeq++;
    editingSong = null;
    removeCoverFlag = false;
    editAudioPreview.pause();
    editAudioPreview.removeAttribute("src");
    editAudioPreview.load();
    revokePreviewUrls();
    editModalBackdrop.classList.add("hidden");
    document.body.classList.remove("modal-open");
  }

  closeEditModalBtn.addEventListener("click", closeEditModal);
  cancelEditBtn.addEventListener("click", closeEditModal);
  editModalBackdrop.addEventListener("click", (e) => {
    if (e.target === editModalBackdrop) {
      closeEditModal();
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!editModalBackdrop.classList.contains("hidden")) {
        closeEditModal();
      }
      if (!editVideoModalBackdrop.classList.contains("hidden")) {
        closeEditVideoModal();
      }
    }
  });

  editCoverFile.addEventListener("change", () => {
    removeCoverFlag = false;
    renderCoverEditorState();
  });

  clearNewCoverBtn.addEventListener("click", () => {
    editCoverFile.value = "";
    removeCoverFlag = false;
    renderCoverEditorState();
  });

  removeCoverBtn.addEventListener("click", () => {
    editCoverFile.value = "";
    removeCoverFlag = true;
    renderCoverEditorState();
  });

  editAudioFile.addEventListener("change", () => {
    renderAudioEditorState();
  });

  clearNewAudioBtn.addEventListener("click", () => {
    editAudioFile.value = "";
    renderAudioEditorState();
  });

  editLyricsFile.addEventListener("change", async () => {
    const picked = editLyricsFile.files && editLyricsFile.files[0];
    if (!picked) {
      editNewLyricsHint.textContent = "";
      editNewLyricsHint.classList.add("hidden");
      clearNewLyricsBtn.classList.add("hidden");
      return;
    }
    editNewLyricsHint.textContent = `已选择歌词文件：${picked.name}（保存时将使用该文件替换）`;
    editNewLyricsHint.classList.remove("hidden");
    clearNewLyricsBtn.classList.remove("hidden");
    try {
      const content = await picked.text();
      editLyricsText.value = content;
    } catch {
      // ignore local preview read error
    }
  });

  editLyricsText.addEventListener("input", () => {
    lyricsReady = true;
    if (editLyricsFile.files && editLyricsFile.files.length > 0) {
      editLyricsFile.value = "";
      editNewLyricsHint.textContent = "已切换为保存下方文本框中编辑后的歌词";
      editNewLyricsHint.classList.remove("hidden");
      clearNewLyricsBtn.classList.add("hidden");
    }
  });

  clearNewLyricsBtn.addEventListener("click", () => {
    editLyricsFile.value = "";
    editNewLyricsHint.textContent = "";
    editNewLyricsHint.classList.add("hidden");
    clearNewLyricsBtn.classList.add("hidden");
    editLyricsText.value = originalLyricsText;
  });

  clearLyricsBtn.addEventListener("click", () => {
    lyricsReady = true;
    editLyricsFile.value = "";
    editNewLyricsHint.textContent = "";
    editNewLyricsHint.classList.add("hidden");
    clearNewLyricsBtn.classList.add("hidden");
    editLyricsText.value = "";
    editLyricsText.focus();
    showToast("已清空歌词，点击“保存修改”后生效");
  });

  editForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!editingSong) return;

    const titleVal = editTitle.value.trim();
    if (!titleVal) {
      editFormError.textContent = "请填写歌名";
      editFormError.classList.remove("hidden");
      editTitle.focus();
      return;
    }

    editFormError.classList.add("hidden");
    saveEditBtn.disabled = true;
    saveEditBtn.textContent = "正在保存…";

    try {
      const fd = new FormData();
      fd.set("title", titleVal);
      fd.set("version", editVersion.value.trim());
      fd.set("subtitle", editSubtitle.value.trim());
      fd.set("downloadName", editDownloadName.value.trim());
      fd.set("allowDownload", editAllowDownload.checked ? "true" : "false");

      const coverPicked = editCoverFile.files && editCoverFile.files[0];
      if (coverPicked) {
        fd.set("coverFile", coverPicked);
      } else if (removeCoverFlag) {
        fd.set("removeCover", "true");
      }

      const audioPicked = editAudioFile.files && editAudioFile.files[0];
      if (audioPicked) {
        fd.set("audioFile", audioPicked);
      }

      const lyricsPicked = editLyricsFile.files && editLyricsFile.files[0];
      if (lyricsPicked) {
        fd.set("lyricsFile", lyricsPicked);
      } else if (lyricsReady) {
        fd.set("lyricsText", editLyricsText.value);
      }

      const res = await fetch(`/api/admin/songs/${encodeURIComponent(editingSong.id)}`, {
        method: "PATCH",
        body: fd,
      });
      if (res.status === 401) {
        showLogin();
        return;
      }
      const data = await res.json();
      if (!res.ok) {
        editFormError.textContent = data.error || "保存失败";
        editFormError.classList.remove("hidden");
        return;
      }

      resourceVersion = Date.now();
      const updatedTitle = (data.song && data.song.title) || titleVal;
      closeEditModal();
      showToast(`已保存「${updatedTitle}」的修改`);
      await fetchAdminSongs();
    } catch {
      editFormError.textContent = "保存出错，请检查网络或文件大小后重试";
      editFormError.classList.remove("hidden");
    } finally {
      if (!editModalBackdrop.classList.contains("hidden")) {
        saveEditBtn.disabled = false;
        saveEditBtn.textContent = "保存修改";
      }
    }
  });

  function showDashboard(username) {
    currentUserTag.textContent = `管理员：${username}`;
    loginView.classList.add("hidden");
    dashboardView.classList.remove("hidden");
    fetchAdminSongs();
    fetchAdminVideos();
    fetchAdminIntakes();
  }

  // Login submit
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    loginError.classList.add("hidden");
    loginSubmitBtn.disabled = true;
    try {
      const res = await fetch("/api/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: loginUsername.value.trim(),
          password: loginPassword.value,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        loginError.textContent = data.error || "登录失败";
        loginError.classList.remove("hidden");
        return;
      }
      loginPassword.value = "";
      showDashboard(data.username || loginUsername.value.trim());
    } catch {
      loginError.textContent = "网络错误，无法连接服务器";
      loginError.classList.remove("hidden");
    } finally {
      loginSubmitBtn.disabled = false;
    }
  });

  // Logout
  logoutBtn.addEventListener("click", async () => {
    await fetch("/api/admin/logout", { method: "POST" }).catch(() => {});
    selectedIds.clear();
    selectedVideoIds.clear();
    shareResultBox.classList.add("hidden");
    mvShareResultBox.classList.add("hidden");
    showLogin();
    showToast("已退出登录");
  });

  // Upload form
  uploadForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    uploadSubmitBtn.disabled = true;
    uploadSubmitBtn.textContent = "正在上传…";
    try {
      const fd = new FormData(uploadForm);
      fd.set("allowDownload", document.getElementById("upAllowDownload").checked ? "true" : "false");
      const res = await fetch("/api/admin/songs", {
        method: "POST",
        body: fd,
      });
      if (res.status === 401) {
        showLogin();
        return;
      }
      const data = await res.json();
      if (!res.ok) {
        showToast(data.error || "上传失败");
        return;
      }
      uploadForm.reset();
      resourceVersion = Date.now();
      showToast(`已成功上传「${data.song.title}」`);
      await fetchAdminSongs();
    } catch {
      showToast("上传出错，请检查文件后重试");
    } finally {
      uploadSubmitBtn.disabled = false;
      uploadSubmitBtn.textContent = "上传并加入曲库";
    }
  });

  // Search & Sort
  searchInput.addEventListener("input", renderSongs);
  sortOrderBtn.addEventListener("click", () => {
    sortDesc = !sortDesc;
    sortOrderBtn.textContent = sortDesc ? "最新优先 ↓" : "最早优先 ↑";
    renderSongs();
  });

  // Select All / Clear / Generate Share Link
  selectAllCheckbox.addEventListener("change", () => {
    const visible = getFilteredSortedSongs();
    if (selectAllCheckbox.checked) {
      visible.forEach((s) => selectedIds.add(s.id));
    } else {
      visible.forEach((s) => selectedIds.delete(s.id));
    }
    renderSongs();
  });

  clearSelectBtn.addEventListener("click", () => {
    selectedIds.clear();
    renderSongs();
  });

  generateShareBtn.addEventListener("click", async () => {
    // Preserve current visual order of selected songs
    const orderedIds = getFilteredSortedSongs()
      .map((s) => s.id)
      .filter((id) => selectedIds.has(id));
    if (!orderedIds.length) return;
    const url = buildShareUrl(orderedIds);
    shareResultTitle.textContent = `已为 ${orderedIds.length} 首歌曲生成交付链接`;
    shareUrlInput.value = url;
    shareResultBox.classList.remove("hidden");
    const copied = await copyText(url);
    showToast(copied ? `已复制 ${orderedIds.length} 首歌曲的分享链接` : "已生成分享链接，请点击复制");
  });

  copyShareUrlBtn.addEventListener("click", async () => {
    const ok = await copyText(shareUrlInput.value);
    showToast(ok ? "已复制到剪贴板" : "请手动全选复制");
  });

  closeShareBoxBtn.addEventListener("click", () => {
    shareResultBox.classList.add("hidden");
  });

  // Initial session check
  async function init() {
    try {
      const res = await fetch("/api/admin/me", { cache: "no-store" });
      const data = await res.json();
      if (data.authenticated) {
        showDashboard(data.username || "admin");
      } else {
        showLogin();
      }
    } catch {
      showLogin();
    }
  }

  init();
})();

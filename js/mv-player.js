(function () {
  const videoEl = document.getElementById("videoEl");
  const emptyState = document.getElementById("emptyState");
  const emptyMessage = document.getElementById("emptyMessage");

  const videoTitleEl = document.getElementById("videoTitle");
  const videoVersionEl = document.getElementById("videoVersion");
  const videoSubtitleEl = document.getElementById("videoSubtitle");
  const downloadBtn = document.getElementById("downloadBtn");
  const previewOnlyBadge = document.getElementById("previewOnlyBadge");
  const statusDot = document.getElementById("statusDot");
  const videoStatusTag = document.getElementById("videoStatusTag");
  const videoSizeTag = document.getElementById("videoSizeTag");
  const videoIdTag = document.getElementById("videoIdTag");

  const loopBtn = document.getElementById("loopBtn");
  const loopIconAll = document.getElementById("loopIconAll");
  const loopIconOne = document.getElementById("loopIconOne");
  const prevBtn = document.getElementById("prevBtn");
  const nextBtn = document.getElementById("nextBtn");
  const indexIndicator = document.getElementById("indexIndicator");

  const playlistBtn = document.getElementById("playlistBtn");
  const playlistCount = document.getElementById("playlistCount");
  const drawerBackdrop = document.getElementById("drawerBackdrop");
  const playlistDrawer = document.getElementById("playlistDrawer");
  const closeDrawerBtn = document.getElementById("closeDrawerBtn");
  const playlistItemsEl = document.getElementById("playlistItems");
  const toastEl = document.getElementById("toast");

  let playlist = [];
  let currentIndex = 0;
  let loopSingle = false;
  let toastTimer = null;

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2200);
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatFileSize(bytes) {
    if (!Number.isFinite(bytes) || bytes <= 0) return "";
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function setPlayingUI(playing) {
    statusDot.classList.toggle("playing", playing);
    videoStatusTag.textContent = playing ? "正在播放 MV" : "MV 视频交付";
  }

  function renderPlaylistDrawer() {
    playlistItemsEl.innerHTML = "";
    playlist.forEach((video, idx) => {
      const li = document.createElement("li");
      li.className = `playlist-item${idx === currentIndex ? " active" : ""}`;
      const versionHtml = video.version ? `<span class="version-pill">${escapeHtml(video.version)}</span>` : "";
      const permClass = video.allowDownload ? "can-download" : "preview-only";
      const permText = video.allowDownload ? "可下载" : "仅观看";
      const subParts = [];
      if (video.subtitle) subParts.push(escapeHtml(video.subtitle));
      subParts.push(`ID: ${escapeHtml(video.id)}`);

      li.innerHTML = `
        <div class="item-main">
          <div class="item-title-row">
            <span class="item-title">${escapeHtml(video.title)}</span>
            ${versionHtml}
          </div>
          <div class="item-sub">${subParts.join(" · ")}</div>
        </div>
        <span class="item-perm ${permClass}">${permText}</span>
      `;
      li.addEventListener("click", () => {
        loadVideo(idx, true);
        closeDrawer();
      });
      playlistItemsEl.appendChild(li);
    });

    const multi = playlist.length > 1;
    prevBtn.disabled = !multi;
    nextBtn.disabled = !multi;
    playlistCount.textContent = String(playlist.length);
    playlistCount.classList.toggle("hidden", !multi);
    indexIndicator.textContent = playlist.length ? `${currentIndex + 1} / ${playlist.length}` : "0 / 0";
  }

  function loadVideo(index, autoplay = false) {
    if (!playlist.length) return;
    currentIndex = (index + playlist.length) % playlist.length;
    const video = playlist[currentIndex];

    videoTitleEl.textContent = video.title;
    if (video.version) {
      videoVersionEl.textContent = video.version;
      videoVersionEl.classList.remove("hidden");
    } else {
      videoVersionEl.classList.add("hidden");
    }
    videoSubtitleEl.textContent = video.subtitle || "";
    videoIdTag.textContent = `ID: ${video.id}`;
    document.title = video.version ? `${video.title} (${video.version}) · MV` : `${video.title} · MV`;

    const sizeLabel = formatFileSize(video.fileSize);
    if (sizeLabel) {
      videoSizeTag.textContent = sizeLabel;
      videoSizeTag.classList.remove("hidden");
    } else {
      videoSizeTag.classList.add("hidden");
    }

    // Server-controlled download permission UI
    if (video.allowDownload && video.downloadUrl) {
      downloadBtn.href = video.downloadUrl;
      downloadBtn.classList.remove("hidden");
      previewOnlyBadge.classList.add("hidden");
      videoEl.removeAttribute("controlsList");
      videoEl.oncontextmenu = null;
    } else {
      downloadBtn.removeAttribute("href");
      downloadBtn.classList.add("hidden");
      previewOnlyBadge.classList.remove("hidden");
      videoEl.setAttribute("controlsList", "nodownload");
      videoEl.oncontextmenu = (e) => e.preventDefault();
    }

    emptyState.classList.add("hidden");
    videoEl.classList.remove("hidden");

    const cacheBust = Date.now();
    if (video.hasCover && video.coverUrl) {
      videoEl.poster = `${video.coverUrl}?t=${cacheBust}`;
    } else {
      videoEl.removeAttribute("poster");
    }
    videoEl.src = `${video.streamUrl}?t=${cacheBust}`;
    videoEl.load();

    setPlayingUI(false);
    renderPlaylistDrawer();

    if (autoplay) {
      videoEl.play().catch(() => {
        showToast("点击视频播放按钮开始观看");
      });
    }
  }

  function openDrawer() {
    drawerBackdrop.classList.remove("hidden");
    playlistDrawer.classList.add("open");
    playlistDrawer.setAttribute("aria-hidden", "false");
  }

  function closeDrawer() {
    drawerBackdrop.classList.add("hidden");
    playlistDrawer.classList.remove("open");
    playlistDrawer.setAttribute("aria-hidden", "true");
  }

  prevBtn.addEventListener("click", () => loadVideo(currentIndex - 1, true));
  nextBtn.addEventListener("click", () => loadVideo(currentIndex + 1, true));

  loopBtn.addEventListener("click", () => {
    loopSingle = !loopSingle;
    videoEl.loop = loopSingle;
    loopIconAll.classList.toggle("hidden", loopSingle);
    loopIconOne.classList.toggle("hidden", !loopSingle);
    loopBtn.classList.toggle("active", loopSingle);
    showToast(loopSingle ? "已切换为单个循环" : "已切换为列表循环");
  });

  playlistBtn.addEventListener("click", openDrawer);
  closeDrawerBtn.addEventListener("click", closeDrawer);
  drawerBackdrop.addEventListener("click", closeDrawer);

  videoEl.addEventListener("play", () => setPlayingUI(true));
  videoEl.addEventListener("pause", () => setPlayingUI(false));
  videoEl.addEventListener("ended", () => {
    if (loopSingle) return;
    if (playlist.length > 1) {
      loadVideo(currentIndex + 1, true);
    } else {
      setPlayingUI(false);
    }
  });
  videoEl.addEventListener("error", () => {
    if (playlist.length) {
      showToast("视频加载失败，请刷新重试");
    }
  });

  async function init() {
    try {
      const apiUrl = `/api/videos${window.location.search || ""}`;
      const res = await fetch(apiUrl, { cache: "no-store" });
      if (!res.ok) throw new Error("Failed to fetch videos");
      const data = await res.json();
      playlist = Array.isArray(data.videos) ? data.videos : [];

      if (!playlist.length) {
        videoTitleEl.textContent = "未找到视频";
        videoSubtitleEl.textContent = "请检查链接参数或后台 MV 配置";
        videoStatusTag.textContent = "暂无内容";
        videoEl.classList.add("hidden");
        emptyMessage.textContent = "暂无可观看的 MV 视频";
        emptyState.classList.remove("hidden");
        renderPlaylistDrawer();
        return;
      }

      loadVideo(0, false);
    } catch {
      videoTitleEl.textContent = "加载失败";
      videoSubtitleEl.textContent = "无法连接到视频服务，请稍后重试";
      videoStatusTag.textContent = "连接异常";
      videoEl.classList.add("hidden");
      emptyMessage.textContent = "无法连接到 MV 视频服务";
      emptyState.classList.remove("hidden");
    }
  }

  init();
})();

(function () {
  const audio = document.getElementById("audioEl");
  const songTitleEl = document.getElementById("songTitle");
  const songVersionEl = document.getElementById("songVersion");
  const songSubtitleEl = document.getElementById("songSubtitle");
  const downloadBtn = document.getElementById("downloadBtn");
  const previewOnlyBadge = document.getElementById("previewOnlyBadge");
  const vinylDot = document.getElementById("vinylDot");
  const vinylFloatWrap = document.getElementById("vinylFloatWrap");
  const vinylDisc = document.getElementById("vinylDisc");
  const coverImg = document.getElementById("coverImg");
  const lyricsModeTag = document.getElementById("lyricsModeTag");
  const songIdTag = document.getElementById("songIdTag");

  const lyricsContainer = document.getElementById("lyricsContainer");
  const lyricsList = document.getElementById("lyricsList");

  const currentTimeEl = document.getElementById("currentTime");
  const totalTimeEl = document.getElementById("totalTime");
  const progressSlider = document.getElementById("progressSlider");
  const progressFill = document.getElementById("progressFill");

  const playPauseBtn = document.getElementById("playPauseBtn");
  const playIcon = document.getElementById("playIcon");
  const pauseIcon = document.getElementById("pauseIcon");
  const prevBtn = document.getElementById("prevBtn");
  const nextBtn = document.getElementById("nextBtn");
  const loopBtn = document.getElementById("loopBtn");
  const loopIconAll = document.getElementById("loopIconAll");
  const loopIconOne = document.getElementById("loopIconOne");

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
  let isSeeking = false;
  let parsedLyrics = { synced: false, items: [] };
  let lyricDomNodes = [];
  let activeLyricIndex = -1;
  let userScrollingUntil = 0;
  let toastTimer = null;

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2200);
  }

  function formatTime(sec) {
    if (!Number.isFinite(sec) || sec < 0) return "00:00";
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }

  function setPlayingUI(playing) {
    playIcon.classList.toggle("hidden", playing);
    pauseIcon.classList.toggle("hidden", !playing);
    vinylDot.classList.toggle("playing", playing);
    if (vinylDisc) vinylDisc.classList.toggle("playing", playing);
    if (vinylFloatWrap) vinylFloatWrap.classList.toggle("playing", playing);
  }

  function updateProgressUI(current, duration) {
    currentTimeEl.textContent = formatTime(current);
    totalTimeEl.textContent = formatTime(duration);
    const ratio = duration > 0 ? Math.min(1, Math.max(0, current / duration)) : 0;
    if (!isSeeking) {
      progressSlider.value = String(Math.round(ratio * 1000));
    }
    progressFill.style.width = `${(ratio * 100).toFixed(2)}%`;
  }

  function scrollToLyricNode(node, smooth) {
    if (!node) return;
    const containerHeight = lyricsContainer.clientHeight;
    const targetTop = node.offsetTop - containerHeight / 2 + node.offsetHeight / 2;
    lyricsContainer.scrollTo({
      top: Math.max(0, targetTop),
      behavior: smooth ? "smooth" : "auto",
    });
  }

  function setActiveLyric(index, smooth = true) {
    if (index === activeLyricIndex) return;
    if (activeLyricIndex >= 0 && lyricDomNodes[activeLyricIndex]) {
      lyricDomNodes[activeLyricIndex].classList.remove("active");
    }
    activeLyricIndex = index;
    if (activeLyricIndex >= 0 && lyricDomNodes[activeLyricIndex]) {
      const node = lyricDomNodes[activeLyricIndex];
      node.classList.add("active");
      if (Date.now() > userScrollingUntil) {
        scrollToLyricNode(node, smooth);
      }
    }
  }

  function renderLyrics(rawText) {
    parsedLyrics = window.LrcParser.parseLyrics(rawText);
    lyricsList.innerHTML = "";
    lyricDomNodes = [];
    activeLyricIndex = -1;

    if (!parsedLyrics.items.length) {
      lyricsList.innerHTML = '<p class="lyric-empty">暂无歌词</p>';
      lyricsModeTag.textContent = "纯享试听";
      return;
    }

    lyricsModeTag.textContent = parsedLyrics.synced ? "时间轴同步歌词" : "滚动歌词";

    parsedLyrics.items.forEach((item) => {
      if (item.type === "section") {
        const tag = document.createElement("div");
        tag.className = "lyric-section-tag";
        tag.textContent = item.text;
        lyricsList.appendChild(tag);
        return;
      }

      const p = document.createElement("p");
      p.className = "lyric-line";
      p.textContent = item.text;

      if (parsedLyrics.synced && item.time !== null) {
        p.classList.add("clickable");
        p.addEventListener("click", () => {
          audio.currentTime = item.time;
          userScrollingUntil = 0;
          if (audio.paused) {
            audio.play().catch(() => {});
          }
        });
      }

      lyricsList.appendChild(p);
      lyricDomNodes.push(p);
    });

    lyricsContainer.scrollTo({ top: 0, behavior: "auto" });
  }

  function syncLyricsToTime(currentTime, duration) {
    if (!lyricDomNodes.length) return;

    if (parsedLyrics.synced) {
      const lyricItems = parsedLyrics.items.filter((it) => it.type === "lyric");
      let idx = -1;
      for (let i = 0; i < lyricItems.length; i++) {
        if (currentTime >= lyricItems[i].time - 0.15) {
          idx = i;
        } else {
          break;
        }
      }
      setActiveLyric(idx, true);
    } else if (duration > 0) {
      // Smooth proportional scroll for plain-text lyrics (with gentle intro/outro margin)
      const introPad = Math.min(8, duration * 0.05);
      const outroPad = Math.min(6, duration * 0.04);
      const effectiveDur = Math.max(1, duration - introPad - outroPad);
      const progress = Math.min(1, Math.max(0, (currentTime - introPad) / effectiveDur));
      const idx = Math.min(lyricDomNodes.length - 1, Math.floor(progress * lyricDomNodes.length));
      if (currentTime >= introPad * 0.5) {
        setActiveLyric(idx, true);
      }
    }
  }

  function renderPlaylistDrawer() {
    playlistItemsEl.innerHTML = "";
    playlist.forEach((song, idx) => {
      const li = document.createElement("li");
      li.className = `playlist-item${idx === currentIndex ? " active" : ""}`;
      const versionHtml = song.version ? `<span class="version-pill">${escapeHtml(song.version)}</span>` : "";
      const permClass = song.allowDownload ? "can-download" : "preview-only";
      const permText = song.allowDownload ? "可下载" : "仅试听";

      li.innerHTML = `
        <div class="item-main">
          <div class="item-title-row">
            <span class="item-title">${escapeHtml(song.title)}</span>
            ${versionHtml}
          </div>
          <div class="item-sub">${escapeHtml(song.subtitle || "")} · ID: ${escapeHtml(song.id)}</div>
        </div>
        <span class="item-perm ${permClass}">${permText}</span>
      `;
      li.addEventListener("click", () => {
        loadSong(idx, true);
        closeDrawer();
      });
      playlistItemsEl.appendChild(li);
    });

    const multi = playlist.length > 1;
    prevBtn.disabled = !multi;
    nextBtn.disabled = !multi;
    playlistCount.textContent = String(playlist.length);
    playlistCount.classList.toggle("hidden", !multi);
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function loadSong(index, autoplay = false) {
    if (!playlist.length) return;
    currentIndex = (index + playlist.length) % playlist.length;
    const song = playlist[currentIndex];

    songTitleEl.textContent = song.title;
    if (song.version) {
      songVersionEl.textContent = song.version;
      songVersionEl.classList.remove("hidden");
    } else {
      songVersionEl.classList.add("hidden");
    }
    songSubtitleEl.textContent = song.subtitle || "";
    songIdTag.textContent = `ID: ${song.id}`;
    document.title = song.version ? `${song.title} (${song.version})` : song.title;

    // Server-controlled download permission UI
    if (song.allowDownload && song.downloadUrl) {
      downloadBtn.href = song.downloadUrl;
      downloadBtn.classList.remove("hidden");
      previewOnlyBadge.classList.add("hidden");
    } else {
      downloadBtn.removeAttribute("href");
      downloadBtn.classList.add("hidden");
      previewOnlyBadge.classList.remove("hidden");
    }

    const cacheBust = Date.now();
    audio.src = `${song.streamUrl}?t=${cacheBust}`;
    audio.load();
    if (coverImg && song.coverUrl) {
      coverImg.src = `${song.coverUrl}?t=${cacheBust}`;
    }
    updateProgressUI(0, 0);
    setPlayingUI(false);
    renderPlaylistDrawer();

    // Load lyrics
    lyricsList.innerHTML = '<p class="lyric-empty">正在加载歌词…</p>';
    try {
      const res = await fetch(`${song.lyricsUrl}?t=${cacheBust}`, { cache: "no-store" });
      const text = res.ok ? await res.text() : "";
      renderLyrics(text);
    } catch {
      renderLyrics("");
    }

    if (autoplay) {
      audio.play().catch(() => {
        showToast("点击播放按钮开始试听");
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

  // User manual scroll pauses auto-center briefly
  const pauseAutoScroll = () => {
    userScrollingUntil = Date.now() + 3500;
  };
  lyricsContainer.addEventListener("wheel", pauseAutoScroll, { passive: true });
  lyricsContainer.addEventListener("touchstart", pauseAutoScroll, { passive: true });
  lyricsContainer.addEventListener("touchmove", pauseAutoScroll, { passive: true });

  // Controls
  const togglePlayPause = () => {
    if (!playlist.length) return;
    if (audio.paused) {
      audio.play().catch(() => showToast("音频加载失败，请重试"));
    } else {
      audio.pause();
    }
  };
  playPauseBtn.addEventListener("click", togglePlayPause);
  if (vinylDisc) vinylDisc.addEventListener("click", togglePlayPause);

  prevBtn.addEventListener("click", () => loadSong(currentIndex - 1, true));
  nextBtn.addEventListener("click", () => loadSong(currentIndex + 1, true));

  loopBtn.addEventListener("click", () => {
    loopSingle = !loopSingle;
    audio.loop = loopSingle;
    loopIconAll.classList.toggle("hidden", loopSingle);
    loopIconOne.classList.toggle("hidden", !loopSingle);
    loopBtn.classList.toggle("active", loopSingle);
    showToast(loopSingle ? "已切换为单曲循环" : "已切换为列表循环");
  });

  playlistBtn.addEventListener("click", openDrawer);
  closeDrawerBtn.addEventListener("click", closeDrawer);
  drawerBackdrop.addEventListener("click", closeDrawer);

  // Progress slider
  progressSlider.addEventListener("input", () => {
    isSeeking = true;
    const ratio = Number(progressSlider.value) / 1000;
    progressFill.style.width = `${(ratio * 100).toFixed(2)}%`;
    if (Number.isFinite(audio.duration)) {
      currentTimeEl.textContent = formatTime(ratio * audio.duration);
    }
  });

  progressSlider.addEventListener("change", () => {
    const ratio = Number(progressSlider.value) / 1000;
    if (Number.isFinite(audio.duration)) {
      audio.currentTime = ratio * audio.duration;
      userScrollingUntil = 0;
    }
    isSeeking = false;
  });

  // Audio events
  audio.addEventListener("play", () => setPlayingUI(true));
  audio.addEventListener("pause", () => setPlayingUI(false));
  audio.addEventListener("loadedmetadata", () => updateProgressUI(audio.currentTime, audio.duration));
  audio.addEventListener("timeupdate", () => {
    updateProgressUI(audio.currentTime, audio.duration);
    syncLyricsToTime(audio.currentTime, audio.duration);
  });
  audio.addEventListener("ended", () => {
    if (loopSingle) return;
    if (playlist.length > 1) {
      loadSong(currentIndex + 1, true);
    } else {
      setPlayingUI(false);
    }
  });

  // Bootstrap from /api/songs (preserving ?id= or ?ids= delivery params)
  async function init() {
    try {
      const apiUrl = `/api/songs${window.location.search || ""}`;
      const res = await fetch(apiUrl, { cache: "no-store" });
      if (!res.ok) throw new Error("Failed to fetch songs");
      const data = await res.json();
      playlist = Array.isArray(data.songs) ? data.songs : [];

      if (!playlist.length) {
        songTitleEl.textContent = "未找到歌曲";
        songSubtitleEl.textContent = "请检查链接参数或后台歌曲配置";
        lyricsList.innerHTML = '<p class="lyric-empty">暂无可试听的曲目</p>';
        return;
      }

      loadSong(0, false);
    } catch (err) {
      songTitleEl.textContent = "加载失败";
      songSubtitleEl.textContent = "请确认已通过 python3 server.py 启动服务";
      lyricsList.innerHTML = '<p class="lyric-empty">无法连接到歌曲服务</p>';
    }
  }

  init();
})();

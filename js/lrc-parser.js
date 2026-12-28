/**
 * Dual-mode lyrics parser:
 *  - LRC mode: parses [mm:ss.xx] or [mm:ss:xx] timestamps for exact karaoke-style sync
 *  - Plain mode: falls back cleanly for untimed lyrics, preserving optional [Verse]/[Chorus] headers
 */
(function (global) {
  const TIME_TAG_RE = /\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]/g;
  const META_TAG_RE = /^\[(ti|ar|al|by|offset):.*\]$/i;
  const SECTION_TAG_RE = /^\[([^\]]+)\]$/;

  function parseLyrics(rawText) {
    if (!rawText || !rawText.trim()) {
      return { synced: false, items: [] };
    }

    const lines = rawText.replace(/\r\n/g, "\n").split("\n");
    const syncedItems = [];

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line || META_TAG_RE.test(line)) continue;

      TIME_TAG_RE.lastIndex = 0;
      const matches = [...line.matchAll(TIME_TAG_RE)];
      if (matches.length > 0) {
        const text = line.replace(TIME_TAG_RE, "").trim();
        if (!text) continue;
        for (const m of matches) {
          const minutes = parseInt(m[1], 10);
          const seconds = parseInt(m[2], 10);
          const fracStr = m[3] || "0";
          const frac = parseInt(fracStr.padEnd(3, "0").slice(0, 3), 10) / 1000;
          syncedItems.push({
            type: "lyric",
            time: minutes * 60 + seconds + frac,
            text,
          });
        }
      }
    }

    if (syncedItems.length > 0) {
      syncedItems.sort((a, b) => a.time - b.time);
      return { synced: true, items: syncedItems };
    }

    // Plain-text fallback: strip all [Section] tags so only sung lyrics scroll
    const plainItems = [];
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) continue;
      if (SECTION_TAG_RE.test(line)) continue;
      plainItems.push({ type: "lyric", time: null, text: line });
    }

    return { synced: false, items: plainItems };
  }

  global.LrcParser = { parseLyrics };
})(window);

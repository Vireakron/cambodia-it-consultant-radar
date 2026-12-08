(() => {
  const PORTAL_COLORS = {
    "BongThom": "#6366f1",
    "ReliefWeb": "#0ea5e9",
    "CCC Cambodia": "#10b981",
    "JobNet": "#f59e0b",
    "UNDP": "#3b82f6",
    "UNGM": "#8b5cf6",
    "World Bank": "#06b6d4",
    "Other": "#64748b",
  };

  const state = {
    data: null,
    tab: "all",
    portalFilter: "all",
    keywordFilter: "all",
    search: "",
    sort: "newest",
    selectedScanPortals: new Set(),
    editingNoteUrl: null,
    pollTimer: null,
    wasScanning: false,
  };

  const els = {
    scanBtn: document.getElementById("scanBtn"),
    scanBtnIcon: document.getElementById("scanBtnIcon"),
    scanBtnLabel: document.getElementById("scanBtnLabel"),
    dryRunToggle: document.getElementById("dryRunToggle"),
    exportDropdown: document.getElementById("exportDropdown"),
    exportMenuBtn: document.getElementById("exportMenuBtn"),
    exportMenu: document.getElementById("exportMenu"),
    openToolsBtn: document.getElementById("openToolsBtn"),
    themeToggleBtn: document.getElementById("themeToggleBtn"),

    statTotal: document.getElementById("statTotal"),
    statUnread: document.getElementById("statUnread"),
    statBookmarked: document.getElementById("statBookmarked"),
    statSeenDb: document.getElementById("statSeenDb"),
    statLastScanMeta: document.getElementById("statLastScanMeta"),
    statDbCard: document.getElementById("statDbCard"),

    scanBanner: document.getElementById("scanBanner"),
    scanPulseDot: document.getElementById("scanPulseDot"),
    scanBannerHeading: document.getElementById("scanBannerHeading"),
    scanBannerSummary: document.getElementById("scanBannerSummary"),
    scanProgressGrid: document.getElementById("scanProgressGrid"),
    closeScanBannerBtn: document.getElementById("closeScanBannerBtn"),

    dryRunPanel: document.getElementById("dryRunPanel"),
    dryRunTitle: document.getElementById("dryRunTitle"),
    dryRunList: document.getElementById("dryRunList"),
    clearDryRunBtn: document.getElementById("clearDryRunBtn"),

    portalChips: document.getElementById("portalChips"),
    filterAllPortalsBtn: document.getElementById("filterAllPortalsBtn"),
    selectAllScanPortalsBtn: document.getElementById("selectAllScanPortalsBtn"),

    tabCountAll: document.getElementById("tabCountAll"),
    tabCountUnread: document.getElementById("tabCountUnread"),
    tabCountBookmarked: document.getElementById("tabCountBookmarked"),
    tabCountDismissed: document.getElementById("tabCountDismissed"),
    searchInput: document.getElementById("searchInput"),
    keywordFilter: document.getElementById("keywordFilter"),
    sortSelect: document.getElementById("sortSelect"),
    markAllReadBtn: document.getElementById("markAllReadBtn"),
    activeFilters: document.getElementById("activeFilters"),
    opportunityList: document.getElementById("opportunityList"),

    drawerBackdrop: document.getElementById("drawerBackdrop"),
    toolsDrawer: document.getElementById("toolsDrawer"),
    closeDrawerBtn: document.getElementById("closeDrawerBtn"),
    testTitleInput: document.getElementById("testTitleInput"),
    runTestTitleBtn: document.getElementById("runTestTitleBtn"),
    testTitleResult: document.getElementById("testTitleResult"),
    filterCategoriesList: document.getElementById("filterCategoriesList"),
    directKeywordsCloud: document.getElementById("directKeywordsCloud"),
    shortAcronymsCloud: document.getElementById("shortAcronymsCloud"),
    exclusionsCloud: document.getElementById("exclusionsCloud"),

    telegramEnvBadge: document.getElementById("telegramEnvBadge"),
    telegramScope: document.getElementById("telegramScope"),
    telegramTokenInput: document.getElementById("telegramTokenInput"),
    telegramChatInput: document.getElementById("telegramChatInput"),
    autoTelegramOnScan: document.getElementById("autoTelegramOnScan"),
    sendTelegramBtn: document.getElementById("sendTelegramBtn"),
    telegramFeedback: document.getElementById("telegramFeedback"),

    scanHistoryList: document.getElementById("scanHistoryList"),
    resetSeenBtn: document.getElementById("resetSeenBtn"),
    toastContainer: document.getElementById("toastContainer"),
  };

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type = "info") {
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    els.toastContainer.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.2s ease";
      setTimeout(() => el.remove(), 220);
    }, 3200);
  }

  const APP_BASE = (window.APP_BASE || "").replace(/\/+$/, "");

  async function api(path, options = {}) {
    const res = await fetch(`${APP_BASE}${path}`, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  function initTheme() {
    const saved = localStorage.getItem("radar_theme") || "dark";
    document.documentElement.setAttribute("data-theme", saved);
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("radar_theme", next);
  }

  async function loadState() {
    try {
      const data = await api("/api/state");
      state.data = data;
      if (state.selectedScanPortals.size === 0 && data.portals) {
        data.portals.forEach((p) => state.selectedScanPortals.add(p.id));
      }
      renderAll();
      if (data.scan && data.scan.running) {
        startPollingScan();
      }
    } catch (err) {
      showToast(`Failed to load dashboard state: ${err.message}`, "error");
    }
  }

  function renderAll() {
    if (!state.data) return;
    renderStats();
    renderPortals();
    renderKeywordFilterOptions();
    renderOpportunities();
    renderScanBanner(state.data.scan);
    renderDryRunPanel(state.data.scan);
    renderToolsDrawer();
  }

  function renderStats() {
    const { stats, history } = state.data;
    els.statTotal.textContent = stats.total;
    els.statUnread.textContent = stats.unread;
    els.statBookmarked.textContent = stats.bookmarked;
    els.statSeenDb.textContent = stats.seen_urls_count;

    els.tabCountAll.textContent = stats.total;
    els.tabCountUnread.textContent = stats.unread;
    els.tabCountBookmarked.textContent = stats.bookmarked;
    els.tabCountDismissed.textContent = stats.dismissed;

    els.markAllReadBtn.classList.toggle("hidden", stats.unread === 0);

    if (history && history.length > 0) {
      const last = history[0];
      els.statLastScanMeta.textContent = `Last scan: ${last.ran_at} (${last.mode})`;
    } else {
      els.statLastScanMeta.textContent = "Ready to run live portal scan";
    }
  }

  function renderPortals() {
    const { portals, stats } = state.data;
    els.portalChips.innerHTML = portals
      .map((p) => {
        const count = stats.by_portal[p.name] || 0;
        const checked = state.selectedScanPortals.has(p.id) ? "checked" : "";
        const active = state.portalFilter === p.name ? "active-filter" : "";
        const color = PORTAL_COLORS[p.name] || PORTAL_COLORS.Other;
        return `
          <div class="portal-chip ${active}" title="${escapeHtml(p.description)}">
            <input type="checkbox" class="portal-scan-checkbox" data-portal-id="${escapeHtml(p.id)}" ${checked} aria-label="Include ${escapeHtml(p.name)} in scan" />
            <button type="button" class="portal-chip-btn" data-filter-portal="${escapeHtml(p.name)}">
              <span class="portal-dot" style="background:${color}"></span>
              <span>${escapeHtml(p.name)}</span>
              <span class="portal-count">${count}</span>
            </button>
          </div>
        `;
      })
      .join("");
  }

  function renderKeywordFilterOptions() {
    const opps = state.data.opportunities || [];
    const counts = new Map();
    opps.forEach((o) => {
      if (o.dismissed) return;
      (o.matched_keywords || []).forEach((kw) => {
        counts.set(kw, (counts.get(kw) || 0) + 1);
      });
    });

    const sorted = Array.from(counts.entries()).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    const current = state.keywordFilter;
    const options = [`<option value="all">All Keywords (${sorted.length})</option>`];
    sorted.forEach(([kw, count]) => {
      options.push(`<option value="${escapeHtml(kw)}" ${current === kw ? "selected" : ""}>${escapeHtml(kw)} (${count})</option>`);
    });
    els.keywordFilter.innerHTML = options.join("");
  }

  function getFilteredOpportunities() {
    const opps = state.data?.opportunities || [];
    const q = state.search.trim().toLowerCase();

    let list = opps.filter((o) => {
      if (state.tab === "dismissed") {
        if (!o.dismissed) return false;
      } else {
        if (o.dismissed) return false;
        if (state.tab === "unread" && !o.is_new) return false;
        if (state.tab === "bookmarked" && !o.bookmarked) return false;
      }

      if (state.portalFilter !== "all" && o.source !== state.portalFilter) {
        return false;
      }

      if (state.keywordFilter !== "all" && !(o.matched_keywords || []).includes(state.keywordFilter)) {
        return false;
      }

      if (q) {
        const hay = `${o.title} ${o.source} ${(o.matched_keywords || []).join(" ")} ${o.url} ${o.notes}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }

      return true;
    });

    list.sort((a, b) => {
      if (state.sort === "portal") {
        return a.source.localeCompare(b.source) || a.title.localeCompare(b.title);
      }
      if (state.sort === "title") {
        return a.title.localeCompare(b.title);
      }
      if (state.sort === "last_seen") {
        return (b.last_seen || "").localeCompare(a.last_seen || "");
      }
      // newest / unread first
      return Number(b.is_new) - Number(a.is_new) || (b.last_seen || "").localeCompare(a.last_seen || "");
    });

    return list;
  }

  function renderActiveFilterPills() {
    const pills = [];
    if (state.portalFilter !== "all") {
      pills.push(`
        <span class="filter-pill">
          Portal: <strong>${escapeHtml(state.portalFilter)}</strong>
          <button type="button" data-clear="portal" aria-label="Clear portal filter">×</button>
        </span>
      `);
    }
    if (state.keywordFilter !== "all") {
      pills.push(`
        <span class="filter-pill">
          Keyword: <strong>${escapeHtml(state.keywordFilter)}</strong>
          <button type="button" data-clear="keyword" aria-label="Clear keyword filter">×</button>
        </span>
      `);
    }
    if (state.search.trim()) {
      pills.push(`
        <span class="filter-pill">
          Search: <strong>${escapeHtml(state.search.trim())}</strong>
          <button type="button" data-clear="search" aria-label="Clear search">×</button>
        </span>
      `);
    }

    if (pills.length === 0) {
      els.activeFilters.classList.add("hidden");
      els.activeFilters.innerHTML = "";
    } else {
      els.activeFilters.classList.remove("hidden");
      els.activeFilters.innerHTML = `<span>Active filters:</span>${pills.join("")}<button class="btn-text" data-clear="all">Clear all</button>`;
    }
  }

  function renderOpportunities() {
    renderActiveFilterPills();
    const list = getFilteredOpportunities();

    if (list.length === 0) {
      els.opportunityList.innerHTML = `
        <div class="empty-state">
          <h3>No matching opportunities in this view</h3>
          <p>Try clearing your filters, switching tabs, or clicking <strong>Scan Portals</strong> to fetch fresh listings.</p>
          <button class="btn btn-primary btn-sm" id="emptyScanBtn">Scan Portals Now</button>
        </div>
      `;
      const btn = document.getElementById("emptyScanBtn");
      if (btn) btn.addEventListener("click", triggerScan);
      return;
    }

    els.opportunityList.innerHTML = list
      .map((o) => {
        const portalColor = PORTAL_COLORS[o.source] || PORTAL_COLORS.Other;
        const cardClasses = ["opp-card"];
        if (o.is_new) cardClasses.push("is-new");
        if (o.bookmarked) cardClasses.push("is-bookmarked");

        const statusBadge = o.is_new
          ? `<span class="badge badge-new">NEW</span>`
          : `<span class="badge badge-seen">SEEN</span>`;

        const kwHtml = (o.matched_keywords || [])
          .map((kw) => `<button type="button" class="kw-chip" data-kw="${escapeHtml(kw)}">${escapeHtml(kw)}</button>`)
          .join("");

        const isEditingNote = state.editingNoteUrl === o.url;
        const noteBlock = isEditingNote
          ? `
            <div class="note-editor">
              <textarea class="note-textarea" data-url="${escapeHtml(o.url)}" placeholder="Add bid deadline, contact, or proposal notes...">${escapeHtml(o.notes)}</textarea>
              <button type="button" class="btn btn-primary btn-sm save-note-btn" data-url="${escapeHtml(o.url)}">Save</button>
              <button type="button" class="btn btn-ghost btn-sm cancel-note-btn">Cancel</button>
            </div>
          `
          : o.notes
            ? `<div class="note-preview">${escapeHtml(o.notes)}</div>`
            : "";

        return `
          <article class="${cardClasses.join(" ")}" data-url="${escapeHtml(o.url)}">
            <div class="opp-top">
              <div class="opp-badges">
                <span class="badge badge-portal" style="background:${portalColor}">${escapeHtml(o.source)}</span>
                ${statusBadge}
                ${o.bookmarked ? `<span class="badge badge-warn">★ Shortlisted</span>` : ""}
              </div>
              <span class="opp-time" title="First seen: ${escapeHtml(o.first_seen)}">Seen ${escapeHtml(o.last_seen)}</span>
            </div>

            <div class="opp-title-row">
              <a class="opp-title" href="${escapeHtml(o.url)}" target="_blank" rel="noopener noreferrer">
                <span>${escapeHtml(o.title)}</span>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" stroke-linecap="round"/>
                  <polyline points="15 3 21 3 21 9" stroke-linecap="round" stroke-linejoin="round"/>
                  <line x1="10" y1="14" x2="21" y2="3" stroke-linecap="round"/>
                </svg>
              </a>
            </div>

            ${noteBlock}

            <div class="opp-bottom">
              <div class="kw-list">${kwHtml || `<span class="hint-text">Archived URL match</span>`}</div>
              <div class="opp-actions">
                <button type="button" class="action-btn ${o.bookmarked ? "starred" : ""}" data-act="bookmark" data-url="${escapeHtml(o.url)}">
                  ${o.bookmarked ? "★ Saved" : "☆ Save"}
                </button>
                <button type="button" class="action-btn" data-act="toggle-read" data-url="${escapeHtml(o.url)}">
                  ${o.is_new ? "Mark Read" : "Mark New"}
                </button>
                <button type="button" class="action-btn" data-act="note" data-url="${escapeHtml(o.url)}">
                  ${o.notes ? "Edit Note" : "Note"}
                </button>
                <button type="button" class="action-btn" data-act="copy" data-url="${escapeHtml(o.url)}">Copy Link</button>
                <button type="button" class="action-btn" data-act="dismiss" data-url="${escapeHtml(o.url)}">
                  ${o.dismissed ? "Restore" : "Dismiss"}
                </button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderScanBanner(scan) {
    if (!scan) return;
    const isScanning = Boolean(scan.running);
    els.scanBtn.disabled = isScanning;
    els.scanBtnIcon.classList.toggle("spin", isScanning);
    els.scanBtnLabel.textContent = isScanning ? "Scanning..." : "Scan Portals";

    const hasActivity = isScanning || scan.finished_at;
    if (!hasActivity) {
      els.scanBanner.classList.add("hidden");
      return;
    }

    els.scanBanner.classList.remove("hidden");
    els.closeScanBannerBtn.classList.toggle("hidden", isScanning);
    els.scanPulseDot.className = `pulse-dot ${isScanning ? "" : scan.error ? "error" : "done"}`;

    if (isScanning) {
      els.scanBannerHeading.textContent = scan.dry_run ? "Running Dry-Run Scan..." : "Scanning Cambodian & UN Portals...";
      els.scanBannerSummary.textContent = `Started at ${scan.started_at}`;
    } else if (scan.error) {
      els.scanBannerHeading.textContent = "Scan completed with errors";
      els.scanBannerSummary.textContent = scan.error;
    } else {
      const modeTag = scan.dry_run ? "Dry-run" : "Live scan";
      let summary = `Scanned ${scan.total_scanned} listings · ${scan.total_matches} matches (${scan.new_matches} new)`;
      if (scan.telegram_status) summary += ` · ${scan.telegram_status}`;
      els.scanBannerHeading.textContent = `${modeTag} complete`;
      els.scanBannerSummary.textContent = summary;
    }

    const items = Object.values(scan.portal_progress || {});
    els.scanProgressGrid.innerHTML = items
      .filter((p) => p.status !== "skipped")
      .map((p) => {
        const icon =
          p.status === "running"
            ? "⏳"
            : p.status === "done"
              ? "✓"
              : p.status === "error"
                ? "⚠"
                : "•";
        const detail =
          p.status === "running"
            ? "Fetching..."
            : p.status === "done"
              ? `${p.fetched} scanned · ${p.matched} match`
              : p.status === "error"
                ? escapeHtml(p.error || "Failed")
                : "Queued";
        return `
          <div class="scan-portal-item status-${escapeHtml(p.status)}">
            <div class="scan-portal-top">
              <span>${escapeHtml(p.name)}</span>
              <span>${icon}</span>
            </div>
            <div class="scan-portal-counts">${detail}</div>
          </div>
        `;
      })
      .join("");
  }

  function renderDryRunPanel(scan) {
    if (!scan || scan.running || !scan.dry_run || !scan.finished_at) {
      return;
    }
    const items = scan.dry_run_results || [];
    els.dryRunPanel.classList.remove("hidden");
    els.dryRunTitle.textContent = `${items.length} active match(es) previewed (${scan.new_matches} would be NEW)`;
    if (items.length === 0) {
      els.dryRunList.innerHTML = `<p class="muted-text">No matching IT or consultancy opportunities were found in this dry run.</p>`;
      return;
    }
    els.dryRunList.innerHTML = items
      .map((item) => {
        const color = PORTAL_COLORS[item.source] || PORTAL_COLORS.Other;
        return `
          <div class="dryrun-row">
            <div>
              <span class="badge badge-portal" style="background:${color}">${escapeHtml(item.source)}</span>
              <span class="badge ${item.is_new ? "badge-new" : "badge-seen"}">${item.is_new ? "NEW" : "SEEN"}</span>
              <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>
            </div>
            <span class="hint-text">${escapeHtml((item.matched_keywords || []).join(", "))}</span>
          </div>
        `;
      })
      .join("");
  }

  function renderToolsDrawer() {
    const { filters, telegram, history } = state.data;
    els.filterCategoriesList.innerHTML = filters.categories.map((c) => `<li>${escapeHtml(c)}</li>`).join("");
    els.directKeywordsCloud.innerHTML = filters.direct_keywords.map((k) => `<span>${escapeHtml(k)}</span>`).join("");
    els.shortAcronymsCloud.innerHTML = filters.short_acronyms.map((k) => `<span>\\b${escapeHtml(k)}\\b</span>`).join("");
    els.exclusionsCloud.innerHTML = filters.exclusions.map((k) => `<span>${escapeHtml(k)}</span>`).join("");

    if (telegram.configured) {
      els.telegramEnvBadge.className = "env-status ok";
      els.telegramEnvBadge.textContent = "✓ TELEGRAM_BOT_TOKEN & TELEGRAM_CHAT_ID detected in environment";
    } else {
      els.telegramEnvBadge.className = "env-status missing";
      els.telegramEnvBadge.textContent = "⚠ Environment variables not set (enter credentials below to test)";
    }

    if (!history || history.length === 0) {
      els.scanHistoryList.innerHTML = `<p class="muted-text">No scans recorded yet. Click "Scan Portals" to run your first scan from the UI.</p>`;
    } else {
      els.scanHistoryList.innerHTML = history
        .map((h) => `
          <div class="history-item">
            <div class="history-top">
              <span>${escapeHtml(h.ran_at)}</span>
              <span class="badge ${h.mode === "dry-run" ? "badge-warn" : "badge-new"}">${escapeHtml(h.mode.toUpperCase())}</span>
            </div>
            <div class="muted-text">
              Scanned <strong>${h.total_scanned}</strong> listings · <strong>${h.total_matches}</strong> matched · <strong>${h.new_matches}</strong> new
            </div>
          </div>
        `)
        .join("");
    }
  }

  async function triggerScan() {
    const portals = Array.from(state.selectedScanPortals);
    if (portals.length === 0) {
      showToast("Select at least one portal checkbox to scan.", "error");
      return;
    }

    const dryRun = els.dryRunToggle.checked;
    const sendTelegram = els.autoTelegramOnScan.checked && !dryRun;
    els.dryRunPanel.classList.add("hidden");

    try {
      const res = await api("/api/scan", {
        method: "POST",
        body: JSON.stringify({
          portals,
          dry_run: dryRun,
          send_telegram: sendTelegram,
          bot_token: els.telegramTokenInput.value.trim() || undefined,
          chat_id: els.telegramChatInput.value.trim() || undefined,
        }),
      });
      state.wasScanning = true;
      if (state.data) state.data.scan = res.scan;
      renderScanBanner(res.scan);
      startPollingScan();
      showToast(dryRun ? "Started dry-run scan..." : "Started live scan across selected portals...", "info");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function startPollingScan() {
    if (state.pollTimer) clearInterval(state.pollTimer);
    state.pollTimer = setInterval(async () => {
      try {
        const scan = await api("/api/scan/status");
        if (state.data) state.data.scan = scan;
        renderScanBanner(scan);
        if (!scan.running) {
          clearInterval(state.pollTimer);
          state.pollTimer = null;
          await loadState();
          if (state.wasScanning) {
            state.wasScanning = false;
            if (scan.error) {
              showToast(`Scan error: ${scan.error}`, "error");
            } else {
              showToast(
                scan.dry_run
                  ? `Dry run finished: ${scan.total_matches} matches previewed.`
                  : `Scan complete: ${scan.new_matches} new match(es) found.`,
                "success"
              );
            }
          }
        }
      } catch (err) {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
      }
    }, 650);
  }

  async function updateOpportunity(payload, toastMessage) {
    try {
      await api("/api/opportunities/update", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      await loadState();
      if (toastMessage) showToast(toastMessage, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function openDrawer(tab = "tester") {
    els.drawerBackdrop.classList.remove("hidden");
    els.toolsDrawer.classList.remove("hidden");
    switchDrawerTab(tab);
  }

  function closeDrawer() {
    els.drawerBackdrop.classList.add("hidden");
    els.toolsDrawer.classList.add("hidden");
  }

  function switchDrawerTab(tabName) {
    document.querySelectorAll(".drawer-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.drawerTab === tabName);
    });
    document.querySelectorAll(".drawer-panel").forEach((p) => {
      p.classList.toggle("hidden", p.id !== `panel-${tabName}`);
    });
  }

  async function runTitleTest() {
    const title = els.testTitleInput.value.trim();
    if (!title) {
      els.testTitleResult.classList.add("hidden");
      return;
    }
    try {
      const res = await api("/api/test-keyword", {
        method: "POST",
        body: JSON.stringify({ title }),
      });
      els.testTitleResult.classList.remove("hidden");
      if (res.matched) {
        els.testTitleResult.className = "test-result match";
        els.testTitleResult.innerHTML = `<strong>✓ MATCHED</strong><br/>Triggered keywords: <code>${escapeHtml(res.keywords.join(", "))}</code>`;
      } else if (res.excluded_by && res.excluded_by.length > 0) {
        els.testTitleResult.className = "test-result no-match";
        els.testTitleResult.innerHTML = `<strong>✕ EXCLUDED</strong><br/>Blocked by non-IT exclusion: <code>${escapeHtml(res.excluded_by.join(", "))}</code>`;
      } else {
        els.testTitleResult.className = "test-result no-match";
        els.testTitleResult.innerHTML = `<strong>✕ NO MATCH</strong><br/>Does not match any active IT, freelance web, or ICT consultancy rules.`;
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function sendTelegramManual() {
    els.sendTelegramBtn.disabled = true;
    els.telegramFeedback.classList.add("hidden");
    try {
      const res = await api("/api/telegram/send", {
        method: "POST",
        body: JSON.stringify({
          scope: els.telegramScope.value,
          bot_token: els.telegramTokenInput.value.trim() || undefined,
          chat_id: els.telegramChatInput.value.trim() || undefined,
        }),
      });
      els.telegramFeedback.classList.remove("hidden");
      els.telegramFeedback.textContent = res.message || "Dispatched.";
      showToast(res.message || "Telegram alert sent.", "success");
    } catch (err) {
      els.telegramFeedback.classList.remove("hidden");
      els.telegramFeedback.textContent = `Error: ${err.message}`;
      showToast(err.message, "error");
    } finally {
      els.sendTelegramBtn.disabled = false;
    }
  }

  function exportCurrent(format) {
    const params = new URLSearchParams({
      format,
      scope: state.tab,
    });
    if (state.portalFilter !== "all") params.set("portal", state.portalFilter);
    if (state.search.trim()) params.set("q", state.search.trim());
    window.location.href = `${APP_BASE}/api/export?${params.toString()}`;
    els.exportDropdown.classList.remove("open");
  }

  function setTab(tab) {
    state.tab = tab;
    document.querySelectorAll(".tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.tab === tab);
    });
    renderOpportunities();
  }

  // Event Listeners
  function bindEvents() {
    els.scanBtn.addEventListener("click", triggerScan);
    els.themeToggleBtn.addEventListener("click", toggleTheme);
    els.openToolsBtn.addEventListener("click", () => openDrawer("tester"));
    els.statDbCard.addEventListener("click", () => openDrawer("history"));
    els.closeDrawerBtn.addEventListener("click", closeDrawer);
    els.drawerBackdrop.addEventListener("click", closeDrawer);
    els.closeScanBannerBtn.addEventListener("click", () => els.scanBanner.classList.add("hidden"));
    els.clearDryRunBtn.addEventListener("click", () => els.dryRunPanel.classList.add("hidden"));

    // Export dropdown
    els.exportMenuBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      els.exportDropdown.classList.toggle("open");
    });
    els.exportMenu.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-export]");
      if (btn) exportCurrent(btn.dataset.export);
    });
    document.addEventListener("click", () => els.exportDropdown.classList.remove("open"));

    // KPI jumps
    document.querySelectorAll("[data-jump-tab]").forEach((card) => {
      card.addEventListener("click", () => setTab(card.dataset.jumpTab));
    });

    // Tabs
    document.querySelectorAll(".tab").forEach((tabBtn) => {
      tabBtn.addEventListener("click", () => setTab(tabBtn.dataset.tab));
    });

    // Portal chips
    els.portalChips.addEventListener("change", (e) => {
      const cb = e.target.closest(".portal-scan-checkbox");
      if (!cb) return;
      const pid = cb.dataset.portalId;
      if (cb.checked) state.selectedScanPortals.add(pid);
      else state.selectedScanPortals.delete(pid);
    });

    els.portalChips.addEventListener("click", (e) => {
      const btn = e.target.closest(".portal-chip-btn");
      if (!btn) return;
      const pname = btn.dataset.filterPortal;
      state.portalFilter = state.portalFilter === pname ? "all" : pname;
      renderPortals();
      renderOpportunities();
    });

    els.filterAllPortalsBtn.addEventListener("click", () => {
      state.portalFilter = "all";
      renderPortals();
      renderOpportunities();
    });

    els.selectAllScanPortalsBtn.addEventListener("click", () => {
      if (!state.data) return;
      state.data.portals.forEach((p) => state.selectedScanPortals.add(p.id));
      renderPortals();
    });

    // Search, filter, sort
    els.searchInput.addEventListener("input", (e) => {
      state.search = e.target.value;
      renderOpportunities();
    });

    els.keywordFilter.addEventListener("change", (e) => {
      state.keywordFilter = e.target.value;
      renderOpportunities();
    });

    els.sortSelect.addEventListener("change", (e) => {
      state.sort = e.target.value;
      renderOpportunities();
    });

    els.markAllReadBtn.addEventListener("click", () => {
      updateOpportunity({ action: "mark_all_read" }, "Marked all opportunities as read.");
    });

    els.activeFilters.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-clear]");
      if (!btn) return;
      const kind = btn.dataset.clear;
      if (kind === "portal" || kind === "all") state.portalFilter = "all";
      if (kind === "keyword" || kind === "all") {
        state.keywordFilter = "all";
        els.keywordFilter.value = "all";
      }
      if (kind === "search" || kind === "all") {
        state.search = "";
        els.searchInput.value = "";
      }
      renderPortals();
      renderOpportunities();
    });

    // Opportunity card actions
    els.opportunityList.addEventListener("click", async (e) => {
      const kwChip = e.target.closest(".kw-chip");
      if (kwChip) {
        const kw = kwChip.dataset.kw;
        state.keywordFilter = state.keywordFilter === kw ? "all" : kw;
        els.keywordFilter.value = state.keywordFilter;
        renderOpportunities();
        return;
      }

      const saveNoteBtn = e.target.closest(".save-note-btn");
      if (saveNoteBtn) {
        const url = saveNoteBtn.dataset.url;
        const textarea = saveNoteBtn.closest(".note-editor").querySelector(".note-textarea");
        state.editingNoteUrl = null;
        await updateOpportunity({ url, notes: textarea.value.trim() }, "Saved note.");
        return;
      }

      if (e.target.closest(".cancel-note-btn")) {
        state.editingNoteUrl = null;
        renderOpportunities();
        return;
      }

      const actBtn = e.target.closest(".action-btn");
      if (!actBtn) return;
      const act = actBtn.dataset.act;
      const url = actBtn.dataset.url;
      const opp = (state.data?.opportunities || []).find((o) => o.url === url);
      if (!opp) return;

      if (act === "bookmark") {
        await updateOpportunity({ url, bookmarked: !opp.bookmarked }, opp.bookmarked ? "Removed from shortlist." : "Added to shortlist.");
      } else if (act === "toggle-read") {
        await updateOpportunity({ url, is_new: !opp.is_new });
      } else if (act === "note") {
        state.editingNoteUrl = state.editingNoteUrl === url ? null : url;
        renderOpportunities();
      } else if (act === "copy") {
        try {
          await navigator.clipboard.writeText(url);
          showToast("Link copied to clipboard.", "success");
        } catch {
          showToast("Could not copy automatically.", "error");
        }
      } else if (act === "dismiss") {
        await updateOpportunity({ url, dismissed: !opp.dismissed }, opp.dismissed ? "Opportunity restored." : "Opportunity dismissed.");
      }
    });

    // Drawer tabs & actions
    document.querySelectorAll(".drawer-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchDrawerTab(btn.dataset.drawerTab));
    });

    els.runTestTitleBtn.addEventListener("click", runTitleTest);
    els.testTitleInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") runTitleTest();
    });

    els.sendTelegramBtn.addEventListener("click", sendTelegramManual);

    els.resetSeenBtn.addEventListener("click", async () => {
      const ok = window.confirm("Clear all URLs from seen_jobs in jobs.db? The next scan will treat all active portal listings as NEW.");
      if (!ok) return;
      try {
        const res = await api("/api/history/reset", {
          method: "POST",
          body: JSON.stringify({ mark_unread: false }),
        });
        await loadState();
        showToast(`Cleared ${res.cleared_seen_urls} seen URL(s) from jobs.db.`, "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    // Keyboard shortcuts
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
        e.preventDefault();
        els.searchInput.focus();
      } else if (e.key === "Escape") {
        closeDrawer();
      }
    });
  }

  initTheme();
  bindEvents();
  loadState();
})();


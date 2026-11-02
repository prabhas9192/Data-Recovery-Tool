// Modern Storage & File Explorer Controller (Zero Emojis, Pure SVG Icons)

const state = {
  mode: "live", // "live" | "carve"
  currentPath: "",
  history: [],
  historyIndex: -1,
  viewLayout: "grid", // "grid" | "list"
  sort: "name_asc",
  categoryFilter: "all",
  searchQuery: "",
  selectedItem: null,
  inspectorVisible: true,
  currentDirectoryData: null,
  carvedData: null,
  activeTargetDisk: "",
  scanInterval: null,
};

// SVG Icon Definitions (Clean Lucide-style)
const ICONS = {
  folder: `<svg class="w-10 h-10 text-amber-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"></path></svg>`,
  fileText: `<svg class="w-10 h-10 text-blue-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line></svg>`,
  image: `<svg class="w-10 h-10 text-emerald-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><circle cx="8.5" cy="8.5" r="1.5"></circle><polyline points="21 15 16 10 5 21"></polyline></svg>`,
  audio: `<svg class="w-10 h-10 text-cyan-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path d="M9 18V5l12-2v13"></path><circle cx="6" cy="18" r="3"></circle><circle cx="18" cy="16" r="3"></circle></svg>`,
  video: `<svg class="w-10 h-10 text-purple-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><rect x="2" y="4" width="20" height="16" rx="2.18" ry="2.18"></rect><line x1="7" y1="4" x2="7" y2="20"></line><line x1="17" y1="4" x2="17" y2="20"></line><line x1="2" y1="12" x2="22" y2="12"></line><line x1="2" y1="7" x2="7" y2="7"></line><line x1="2" y1="17" x2="7" y2="17"></line><line x1="17" y1="17" x2="22" y2="17"></line><line x1="17" y1="7" x2="22" y2="7"></line></svg>`,
  database: `<svg class="w-10 h-10 text-pink-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="9" ry="3"></ellipse><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"></path><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"></path></svg>`,
  archive: `<svg class="w-10 h-10 text-amber-500" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><polyline points="21 8 21 21 3 21 3 8"></polyline><rect x="1" y="3" width="22" height="5"></rect><line x1="10" y1="12" x2="14" y2="12"></line></svg>`,
  code: `<svg class="w-10 h-10 text-rose-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><polyline points="16 18 22 12 16 6"></polyline><polyline points="8 6 2 12 8 18"></polyline></svg>`,
  hardDrive: `<svg class="w-4 h-4 text-zinc-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><line x1="22" y1="12" x2="2" y2="12"></line><path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"></path><line x1="6" y1="16" x2="6.01" y2="16"></line><line x1="10" y1="16" x2="10.01" y2="16"></line></svg>`,
};

// Helper: Format Bytes
function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return (bytes / Math.pow(1024, i)).toFixed(2) + " " + units[i];
}

// Get Icon & Kind based on extension or MIME
function getFileKindInfo(ext, mime = "") {
  ext = (ext || "").toLowerCase().replace(".", "");
  if (["jpg", "jpeg", "png", "gif", "webp", "bmp", "svg"].includes(ext)) {
    return { kind: "Image", icon: ICONS.image, category: "images", isImage: true };
  }
  if (["mp4", "mkv", "avi", "mov", "webm"].includes(ext)) {
    return { kind: "Video", icon: ICONS.video, category: "media" };
  }
  if (["mp3", "wav", "flac", "ogg", "m4a", "aac"].includes(ext)) {
    return { kind: "Audio", icon: ICONS.audio, category: "media" };
  }
  if (["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "md"].includes(ext)) {
    return { kind: "Document", icon: ICONS.fileText, category: "docs" };
  }
  if (["sqlite", "db", "sql", "sqlite3"].includes(ext)) {
    return { kind: "Database", icon: ICONS.database, category: "databases" };
  }
  if (["zip", "7z", "tar", "gz", "rar", "bz2"].includes(ext)) {
    return { kind: "Archive", icon: ICONS.archive, category: "archives" };
  }
  if (["py", "js", "ts", "html", "css", "json", "c", "cpp", "rs", "go", "sh"].includes(ext)) {
    return { kind: "Code / Script", icon: ICONS.code, category: "code" };
  }
  return { kind: ext ? `${ext.toUpperCase()} File` : "Binary File", icon: ICONS.fileText, category: "other" };
}

// --- Navigation & Directory Loading ---

async function navigateTo(targetPath, addToHistory = true) {
  state.mode = "live";
  updateModeButtons();

  const container = document.getElementById("files-view-container");
  document.getElementById("folder-stats-text").textContent = "Loading directory...";

  try {
    const [sortField, sortOrder] = state.sort.split("_");
    const res = await fetch(
      `/api/fs/browse?path=${encodeURIComponent(targetPath || "")}&sort=${sortField}&order=${sortOrder}`
    );
    const data = await res.json();

    if (data.error) {
      alert(data.error);
      return;
    }

    state.currentPath = data.current_path;
    state.currentDirectoryData = data;
    state.activeTargetDisk = data.current_path;

    if (addToHistory) {
      if (state.historyIndex < state.history.length - 1) {
        state.history = state.history.slice(0, state.historyIndex + 1);
      }
      state.history.push(data.current_path);
      state.historyIndex = state.history.length - 1;
    }
    updateHistoryButtons();

    // Render Breadcrumbs
    renderBreadcrumbs(data.breadcrumbs);

    // Update Storage Footer Bar
    if (data.disk_usage && data.disk_usage.free_formatted) {
      document.getElementById("sidebar-storage-text").textContent = `${data.disk_usage.free_formatted} Free`;
      document.getElementById("sidebar-storage-bar").style.width = `${data.disk_usage.percent}%`;
    }

    // Render Items
    renderCurrentItems();

  } catch (err) {
    document.getElementById("folder-stats-text").textContent = `Error loading directory: ${err.message}`;
  }
}

function updateHistoryButtons() {
  document.getElementById("btn-nav-back").disabled = state.historyIndex <= 0;
  document.getElementById("btn-nav-forward").disabled = state.historyIndex >= state.history.length - 1;
  document.getElementById("btn-nav-up").disabled = !state.currentDirectoryData || !state.currentDirectoryData.parent_path;
}

function renderBreadcrumbs(crumbs = []) {
  const container = document.getElementById("breadcrumb-container");
  container.innerHTML = crumbs
    .map((c, idx) => {
      const isLast = idx === crumbs.length - 1;
      return `
      <span class="breadcrumb-item ${isLast ? "active" : ""}" onclick="navigateTo('${c.path}')">${c.name}</span>
      ${!isLast ? '<span class="breadcrumb-separator">/</span>' : ""}
    `;
    })
    .join("");
}

// --- Sidebar Drives & Quick Access ---

async function loadSidebar() {
  // 1. Quick Access Locations
  try {
    const res = await fetch("/api/fs/quick_access");
    const data = await res.json();
    const qaContainer = document.getElementById("sidebar-quick-access");
    if (data.locations) {
      qaContainer.innerHTML = data.locations
        .map((loc) => {
          return `
          <button class="nav-item truncate" onclick="navigateTo('${loc.path}')">
            <svg class="w-4 h-4 mr-2.5 text-zinc-400 flex-shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"></path>
            </svg>
            <span class="truncate">${loc.name}</span>
          </button>
        `;
        })
        .join("");
    }
  } catch (err) {}

  // 2. Drives and Volumes
  try {
    const res = await fetch("/api/devices");
    const data = await res.json();
    const drivesContainer = document.getElementById("sidebar-drives-list");
    let html = "";

    // Primary system disk
    if (data.devices) {
      data.devices
        .filter((d) => d.mountpoint && d.mountpoint !== "Unmounted" && d.mountpoint !== "[SWAP]")
        .forEach((d) => {
          html += `
            <div class="drive-card" onclick="navigateTo('${d.mountpoint}')">
              <div class="flex items-center space-x-2">
                ${ICONS.hardDrive}
                <div class="truncate text-xs font-semibold text-zinc-200">${d.label || d.name}</div>
              </div>
              <div class="text-[11px] text-zinc-400 font-mono mt-1">${d.size_formatted} &bull; ${d.fstype}</div>
            </div>
          `;
        });
    }

    // Disk images (e.g. demo_disk.img)
    if (data.images) {
      data.images.forEach((img) => {
        html += `
          <div class="drive-card" onclick="selectCarveTarget('${img.path}')">
            <div class="flex items-center space-x-2">
              <svg class="w-4 h-4 text-emerald-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="10"></circle>
                <circle cx="12" cy="12" r="3"></circle>
              </svg>
              <div class="truncate text-xs font-semibold text-zinc-200">${img.name}</div>
            </div>
            <div class="text-[11px] text-emerald-400 font-mono mt-0.5">Raw Disk Image (${img.size_formatted})</div>
          </div>
        `;
      });
    }

    drivesContainer.innerHTML = html || '<div class="text-xs text-zinc-500 px-2 py-1">No secondary drives</div>';
  } catch (err) {}
}

window.selectCarveTarget = function (imgPath) {
  state.activeTargetDisk = imgPath;
  openScannerModal(imgPath);
};

// --- Item Rendering (Grid & List Views) ---

function renderCurrentItems() {
  const gridContainer = document.getElementById("grid-container");
  const tbodyList = document.getElementById("tbody-file-list");
  const search = state.searchQuery.toLowerCase();
  const filter = state.categoryFilter;

  if (state.mode === "live") {
    if (!state.currentDirectoryData) return;
    const folders = state.currentDirectoryData.folders || [];
    const files = state.currentDirectoryData.files || [];

    // Filter folders and files
    const filteredFolders = folders.filter((f) => f.name.toLowerCase().includes(search));
    const filteredFiles = files.filter((f) => {
      if (search && !f.name.toLowerCase().includes(search)) return false;
      if (filter === "all") return true;
      const kindInfo = getFileKindInfo(f.extension);
      if (filter === "images") return kindInfo.category === "images";
      if (filter === "docs") return kindInfo.category === "docs";
      if (filter === "media") return kindInfo.category === "media";
      if (filter === "code") return kindInfo.category === "code";
      if (filter === "archives") return kindInfo.category === "archives";
      return true;
    });

    const totalCount = filteredFolders.length + filteredFiles.length;
    document.getElementById("folder-stats-text").textContent = `${totalCount} item${totalCount !== 1 ? "s" : ""}`;

    // 1. Render Grid View
    let gridHtml = "";

    // Folders
    filteredFolders.forEach((folder) => {
      gridHtml += `
        <div class="file-grid-item" onclick="selectItem(event, ${JSON.stringify(folder).replace(/"/g, '&quot;')})" ondblclick="navigateTo('${folder.path}')">
          <div class="file-grid-thumbnail">${ICONS.folder}</div>
          <div class="text-xs font-semibold text-zinc-200 truncate" title="${folder.name}">${folder.name}</div>
          <div class="text-[11px] text-zinc-500 mt-0.5">Folder</div>
        </div>
      `;
    });

    // Files
    filteredFiles.forEach((file) => {
      const kindInfo = getFileKindInfo(file.extension);
      let thumbContent = kindInfo.icon;
      if (kindInfo.isImage) {
        thumbContent = `<img src="/api/fs/file?path=${encodeURIComponent(file.path)}" loading="lazy" class="rounded">`;
      }

      gridHtml += `
        <div class="file-grid-item" onclick="selectItem(event, ${JSON.stringify(file).replace(/"/g, '&quot;')})" data-path="${file.path}">
          <div class="file-grid-thumbnail">${thumbContent}</div>
          <div class="text-xs font-semibold text-zinc-200 truncate" title="${file.name}">${file.name}</div>
          <div class="flex items-center justify-between text-[11px] text-zinc-400 font-mono mt-1">
            <span>${file.size_formatted}</span>
            <span class="text-zinc-500 uppercase">${file.extension || ""}</span>
          </div>
        </div>
      `;
    });

    gridContainer.innerHTML = gridHtml || '<div class="col-span-full py-12 text-center text-zinc-500 text-xs">This folder is empty.</div>';

    // 2. Render List View
    let listHtml = "";
    filteredFolders.forEach((folder) => {
      listHtml += `
        <tr onclick="selectItem(event, ${JSON.stringify(folder).replace(/"/g, '&quot;')})" ondblclick="navigateTo('${folder.path}')" class="cursor-pointer">
          <td><input type="checkbox" class="rounded bg-zinc-800"></td>
          <td class="font-medium text-zinc-200 flex items-center space-x-2">
            <svg class="w-4 h-4 text-amber-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"></path></svg>
            <span class="truncate">${folder.name}</span>
          </td>
          <td class="text-zinc-400">Folder</td>
          <td class="font-mono text-zinc-500">--</td>
          <td class="font-mono text-zinc-400 text-xs">${folder.modified}</td>
          <td class="text-right">
            <button onclick="navigateTo('${folder.path}')" class="btn btn-secondary text-xs py-0.5 px-2">Open</button>
          </td>
        </tr>
      `;
    });

    filteredFiles.forEach((file) => {
      const kindInfo = getFileKindInfo(file.extension);
      listHtml += `
        <tr onclick="selectItem(event, ${JSON.stringify(file).replace(/"/g, '&quot;')})" class="cursor-pointer">
          <td><input type="checkbox" class="rounded bg-zinc-800"></td>
          <td class="font-medium text-zinc-200 flex items-center space-x-2">
            <svg class="w-4 h-4 text-zinc-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"></path></svg>
            <span class="truncate">${file.name}</span>
          </td>
          <td class="text-zinc-400">${kindInfo.kind}</td>
          <td class="font-mono text-zinc-300">${file.size_formatted}</td>
          <td class="font-mono text-zinc-400 text-xs">${file.modified}</td>
          <td class="text-right">
            <button onclick="inspectFileHex('${file.path}')" class="btn btn-secondary text-xs py-0.5 px-2">Hex</button>
          </td>
        </tr>
      `;
    });

    tbodyList.innerHTML = listHtml;
  } else {
    // Carve Mode: Display recovered / carved artifacts
    renderCarvedItems();
  }
}

// --- Carved Artifacts View ---

async function loadCarvedMode() {
  state.mode = "carve";
  updateModeButtons();
  document.getElementById("folder-stats-text").textContent = "Loading carved artifacts...";

  try {
    const res = await fetch("/api/scan/results?limit=500");
    const data = await res.json();
    state.carvedData = data.files || [];
    renderCarvedItems();
  } catch (err) {
    document.getElementById("folder-stats-text").textContent = "No scan active. Start a scan to discover files.";
  }
}

function renderCarvedItems() {
  const gridContainer = document.getElementById("grid-container");
  const tbodyList = document.getElementById("tbody-file-list");
  const files = state.carvedData || [];
  const search = state.searchQuery.toLowerCase();

  const filtered = files.filter((f) => {
    if (search && !f.name.toLowerCase().includes(search) && !f.signature_name.toLowerCase().includes(search)) return false;
    return true;
  });

  document.getElementById("folder-stats-text").textContent = `${filtered.length} carved file${filtered.length !== 1 ? "s" : ""}`;
  document.getElementById("breadcrumb-container").innerHTML = `<span class="breadcrumb-item active">Carved & Recovered Artifacts (${filtered.length})</span>`;

  // Grid
  let gridHtml = "";
  filtered.forEach((f) => {
    const kindInfo = getFileKindInfo(f.extension);
    let thumb = kindInfo.icon;
    if (kindInfo.isImage) {
      thumb = `<img src="/api/file/preview?id=${f.id}" loading="lazy" class="rounded">`;
    }

    gridHtml += `
      <div class="file-grid-item" onclick="selectItem(event, ${JSON.stringify(f).replace(/"/g, '&quot;')})">
        <div class="file-grid-thumbnail">${thumb}</div>
        <div class="text-xs font-semibold text-zinc-200 truncate" title="${f.name}">${f.name}</div>
        <div class="flex items-center justify-between text-[11px] font-mono mt-1">
          <span class="text-zinc-400">${formatBytes(f.size)}</span>
          <span class="text-emerald-400 font-bold">${Math.round(f.confidence * 100)}%</span>
        </div>
        <div class="text-[10px] text-zinc-500 font-mono mt-0.5 truncate">0x${f.start_offset.toString(16).toUpperCase()}</div>
      </div>
    `;
  });

  gridContainer.innerHTML = gridHtml || '<div class="col-span-full py-12 text-center text-zinc-500 text-xs">No carved files found yet. Run Deep Scan above.</div>';

  // List
  let listHtml = "";
  filtered.forEach((f) => {
    listHtml += `
      <tr onclick="selectItem(event, ${JSON.stringify(f).replace(/"/g, '&quot;')})" class="cursor-pointer">
        <td><input type="checkbox" class="rounded bg-zinc-800"></td>
        <td class="font-medium text-zinc-200 truncate">${f.name}</td>
        <td>${f.signature_name}</td>
        <td class="font-mono text-zinc-300">${formatBytes(f.size)}</td>
        <td class="font-mono text-zinc-400 text-xs">0x${f.start_offset.toString(16).toUpperCase()}</td>
        <td class="text-right">
          <button onclick="recoverSingleFile('${f.id}')" class="btn btn-primary text-xs py-0.5 px-2">Recover</button>
        </td>
      </tr>
    `;
  });
  tbodyList.innerHTML = listHtml;
}

function updateModeButtons() {
  const btnLive = document.getElementById("mode-btn-live");
  const btnCarve = document.getElementById("mode-btn-carve");
  if (state.mode === "live") {
    btnLive.className = "flex-1 py-1 px-2 rounded-md text-xs font-semibold text-zinc-100 bg-zinc-800 shadow-sm flex items-center justify-center space-x-1.5 transition-all";
    btnCarve.className = "flex-1 py-1 px-2 rounded-md text-xs font-medium text-zinc-400 hover:text-zinc-200 flex items-center justify-center space-x-1.5 transition-all";
  } else {
    btnCarve.className = "flex-1 py-1 px-2 rounded-md text-xs font-semibold text-zinc-100 bg-zinc-800 shadow-sm flex items-center justify-center space-x-1.5 transition-all";
    btnLive.className = "flex-1 py-1 px-2 rounded-md text-xs font-medium text-zinc-400 hover:text-zinc-200 flex items-center justify-center space-x-1.5 transition-all";
  }
}

// --- File Inspector & Preview Panel ---

function selectItem(event, item) {
  state.selectedItem = item;

  // Highlight active card
  document.querySelectorAll(".file-grid-item").forEach((el) => el.classList.remove("selected"));
  if (event && event.currentTarget) {
    event.currentTarget.classList.add("selected");
  }

  const previewBox = document.getElementById("inspector-preview-box");
  const nameEl = document.getElementById("insp-name");
  const sizeEl = document.getElementById("insp-size");
  const kindEl = document.getElementById("insp-kind");
  const modEl = document.getElementById("insp-modified");
  const pathEl = document.getElementById("insp-path");
  const carveMeta = document.getElementById("insp-carve-meta");

  nameEl.textContent = item.name;
  pathEl.textContent = item.path || item.source_path || item.name;

  if (item.is_dir) {
    previewBox.innerHTML = ICONS.folder;
    sizeEl.textContent = "Folder";
    kindEl.textContent = "Directory";
    modEl.textContent = item.modified || "--";
    carveMeta.classList.add("hidden");
    document.getElementById("btn-insp-recover").disabled = true;
    return;
  }

  document.getElementById("btn-insp-recover").disabled = false;
  const isCarved = Boolean(item.start_offset !== undefined);

  if (isCarved) {
    sizeEl.textContent = formatBytes(item.size);
    kindEl.textContent = item.signature_name || item.extension;
    modEl.textContent = `Offset 0x${item.start_offset.toString(16).toUpperCase()}`;
    carveMeta.classList.remove("hidden");
    document.getElementById("insp-confidence").textContent = `${Math.round(item.confidence * 100)}% Verified`;

    const kindInfo = getFileKindInfo(item.extension);
    if (kindInfo.isImage) {
      previewBox.innerHTML = `<img src="/api/file/preview?id=${item.id}" class="max-h-full max-w-full rounded object-contain">`;
    } else {
      previewBox.innerHTML = kindInfo.icon;
    }
  } else {
    // Live file
    sizeEl.textContent = item.size_formatted || formatBytes(item.size);
    const kindInfo = getFileKindInfo(item.extension, item.mime_type);
    kindEl.textContent = kindInfo.kind;
    modEl.textContent = item.modified || "--";
    carveMeta.classList.add("hidden");

    if (kindInfo.isImage) {
      previewBox.innerHTML = `<img src="/api/fs/file?path=${encodeURIComponent(item.path)}" class="max-h-full max-w-full rounded object-contain">`;
    } else if (kindInfo.category === "media" && ["mp3", "wav", "ogg"].includes(item.extension)) {
      previewBox.innerHTML = `<audio controls class="w-full"><source src="/api/fs/file?path=${encodeURIComponent(item.path)}"></audio>`;
    } else {
      previewBox.innerHTML = kindInfo.icon;
    }
  }
}

window.inspectFileHex = function (filePath) {
  openHexModal(filePath, 0);
};

window.recoverSingleFile = async function (id) {
  try {
    const res = await fetch("/api/recover", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file_ids: [id], destination: "/home/dell-5520/Recovered_Files" }),
    });
    const data = await res.json();
    if (data.success) {
      alert("File extracted into /home/dell-5520/Recovered_Files");
      loadCarvedMode();
    }
  } catch (err) {
    alert("Recovery failed: " + err.message);
  }
};

// --- Forensic Modals Logic ---

function openScannerModal(targetPath) {
  const modal = document.getElementById("modal-scanner");
  document.getElementById("modal-scan-target").value = targetPath || state.activeTargetDisk || state.currentPath;
  modal.classList.remove("hidden");
}

function openHexModal(targetPath, offset = 0) {
  const modal = document.getElementById("modal-hex");
  modal.classList.remove("hidden");
  loadModalHexView(targetPath, offset);
}

async function loadModalHexView(targetPath, offset = 0) {
  const container = document.getElementById("modal-hex-dump");
  container.innerHTML = '<span class="text-zinc-500">Loading sector dump...</span>';

  try {
    const res = await fetch(`/api/hex?target=${encodeURIComponent(targetPath)}&offset=${offset}&length=512`);
    const data = await res.json();
    if (data.error) {
      container.innerHTML = `<span class="text-red-400">${data.error}</span>`;
      return;
    }

    document.getElementById("modal-hex-offset-input").value = data.offset_hex;
    document.getElementById("modal-hex-sec-num").textContent = data.current_sector;

    container.innerHTML = data.rows
      .map((r) => {
        return `
        <div class="flex hover:bg-zinc-900 py-0.5">
          <div class="w-20 text-zinc-500">${r.offset_hex}</div>
          <div class="w-56 text-zinc-200 tracking-wider">${r.hex_col1}</div>
          <div class="w-56 text-zinc-200 tracking-wider">${r.hex_col2}</div>
          <div class="flex-1 text-emerald-400 font-mono tracking-tight select-text">|${r.ascii}|</div>
        </div>
      `;
      })
      .join("");
  } catch (err) {
    container.innerHTML = `<span class="text-red-400">${err.message}</span>`;
  }
}

// Scanner Modal Controls
async function startModalScan() {
  const target = document.getElementById("modal-scan-target").value;
  const mode = document.getElementById("modal-scan-mode").value;

  try {
    const res = await fetch("/api/scan/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: target, mode: mode }),
    });
    const data = await res.json();
    if (data.success) {
      document.getElementById("modal-btn-start-scan").disabled = true;
      document.getElementById("modal-btn-pause-scan").disabled = false;
      document.getElementById("modal-btn-stop-scan").disabled = false;
      document.getElementById("modal-scan-status-badge").textContent = "SCANNING";
      document.getElementById("modal-scan-status-badge").className = "badge-success badge-zinc";

      if (state.scanInterval) clearInterval(state.scanInterval);
      state.scanInterval = setInterval(pollModalScan, 300);
    }
  } catch (err) {
    alert("Scan error: " + err.message);
  }
}

async function pollModalScan() {
  try {
    const res = await fetch("/api/scan/status");
    const st = await res.json();

    document.getElementById("modal-scan-pct").textContent = `${st.progress_pct.toFixed(1)}%`;
    document.getElementById("modal-scan-bytes").textContent = `${formatBytes(st.bytes_scanned)} / ${formatBytes(st.total_bytes)}`;
    document.getElementById("modal-scan-progress").style.width = `${st.progress_pct}%`;
    document.getElementById("modal-scan-speed").textContent = `${(st.scan_speed_bps / (1024 * 1024)).toFixed(1)} MB/s`;
    document.getElementById("modal-scan-found").textContent = `${st.found_count} files`;
    document.getElementById("modal-scan-eta").textContent = st.eta_seconds > 0 ? `${st.eta_seconds.toFixed(0)}s` : "--";

    if (st.state === "completed" || st.state === "stopped") {
      clearInterval(state.scanInterval);
      document.getElementById("modal-btn-start-scan").disabled = false;
      document.getElementById("modal-btn-pause-scan").disabled = true;
      document.getElementById("modal-btn-stop-scan").disabled = true;
      document.getElementById("modal-scan-status-badge").textContent = st.state.toUpperCase();
      // Auto-switch to carved files view
      loadCarvedMode();
    }
  } catch (err) {}
}

// --- App Initialization & Event Listeners ---

document.addEventListener("DOMContentLoaded", () => {
  // Mode switchers
  document.getElementById("mode-btn-live").addEventListener("click", () => {
    navigateTo(state.currentPath || "~");
  });
  document.getElementById("mode-btn-carve").addEventListener("click", loadCarvedMode);

  // Top navigation buttons
  document.getElementById("btn-nav-back").addEventListener("click", () => {
    if (state.historyIndex > 0) {
      state.historyIndex--;
      navigateTo(state.history[state.historyIndex], false);
    }
  });

  document.getElementById("btn-nav-forward").addEventListener("click", () => {
    if (state.historyIndex < state.history.length - 1) {
      state.historyIndex++;
      navigateTo(state.history[state.historyIndex], false);
    }
  });

  document.getElementById("btn-nav-up").addEventListener("click", () => {
    if (state.currentDirectoryData && state.currentDirectoryData.parent_path) {
      navigateTo(state.currentDirectoryData.parent_path);
    }
  });

  // Search input
  document.getElementById("input-search").addEventListener("input", (e) => {
    state.searchQuery = e.target.value.trim();
    renderCurrentItems();
  });

  // View switchers
  document.getElementById("btn-view-grid").addEventListener("click", () => {
    state.viewLayout = "grid";
    document.getElementById("btn-view-grid").className = "p-1.5 rounded text-zinc-100 bg-zinc-800";
    document.getElementById("btn-view-list").className = "p-1.5 rounded text-zinc-400 hover:text-zinc-200";
    document.getElementById("grid-container").classList.remove("hidden");
    document.getElementById("list-container").classList.add("hidden");
  });

  document.getElementById("btn-view-list").addEventListener("click", () => {
    state.viewLayout = "list";
    document.getElementById("btn-view-list").className = "p-1.5 rounded text-zinc-100 bg-zinc-800";
    document.getElementById("btn-view-grid").className = "p-1.5 rounded text-zinc-400 hover:text-zinc-200";
    document.getElementById("grid-container").classList.add("hidden");
    document.getElementById("list-container").classList.remove("hidden");
  });

  // Sort dropdown
  document.getElementById("select-sort").addEventListener("change", (e) => {
    state.sort = e.target.value;
    navigateTo(state.currentPath);
  });

  // Category filter pills
  document.querySelectorAll(".pill-btn").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".pill-btn").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      state.categoryFilter = pill.getAttribute("data-filter");
      renderCurrentItems();
    });
  });

  // Inspector toggle
  const toggleInsp = () => {
    state.inspectorVisible = !state.inspectorVisible;
    const panel = document.getElementById("inspector-panel");
    const btn = document.getElementById("btn-toggle-inspector");
    if (state.inspectorVisible) {
      panel.classList.remove("hidden");
      btn.classList.add("active");
    } else {
      panel.classList.add("hidden");
      btn.classList.remove("active");
    }
  };
  document.getElementById("btn-toggle-inspector").addEventListener("click", toggleInsp);
  document.getElementById("btn-close-inspector").addEventListener("click", toggleInsp);

  // Quick Action: Scan current drive
  document.getElementById("btn-scan-current-drive").addEventListener("click", () => {
    openScannerModal(state.currentPath);
  });

  // Forensic Sidebar Tools
  document.getElementById("nav-btn-scanner").addEventListener("click", () => openScannerModal());
  document.getElementById("nav-btn-hex").addEventListener("click", () => openHexModal(state.activeTargetDisk || state.currentPath));
  document.getElementById("nav-btn-partitions").addEventListener("click", () => {
    window.open(`/api/partitions?target=${encodeURIComponent(state.activeTargetDisk || state.currentPath)}`, "_blank");
  });
  document.getElementById("nav-btn-imager").addEventListener("click", () => {
    alert(`To clone a drive bit-by-bit, use CLI command:\npython3 run.py --cli image <source> <dest.img>`);
  });
  document.getElementById("nav-btn-reports").addEventListener("click", () => {
    window.open("/api/report?format=html", "_blank");
  });

  // Modal Closers
  document.querySelectorAll(".modal-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.closest(".modal-overlay").classList.add("hidden");
    });
  });

  // Scanner modal events
  document.getElementById("modal-btn-start-scan").addEventListener("click", startModalScan);
  document.getElementById("modal-btn-stop-scan").addEventListener("click", async () => {
    await fetch("/api/scan/stop", { method: "POST" });
    if (state.scanInterval) clearInterval(state.scanInterval);
    document.getElementById("modal-btn-start-scan").disabled = false;
    document.getElementById("modal-btn-pause-scan").disabled = true;
    document.getElementById("modal-btn-stop-scan").disabled = true;
    document.getElementById("modal-scan-status-badge").textContent = "STOPPED";
  });

  // Hex Modal Jump
  document.getElementById("modal-btn-hex-jump").addEventListener("click", () => {
    const val = document.getElementById("modal-hex-offset-input").value.trim();
    const offset = val.startsWith("0x") ? parseInt(val, 16) : parseInt(val, 10);
    if (!isNaN(offset)) loadModalHexView(state.activeTargetDisk || state.currentPath, offset);
  });

  // Refresh drives
  document.getElementById("btn-refresh-sidebar-drives").addEventListener("click", loadSidebar);

  // Initial Load: Start at user's home folder
  loadSidebar();
  navigateTo("~");
});

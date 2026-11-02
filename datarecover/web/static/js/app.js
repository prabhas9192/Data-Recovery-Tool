// Data Recovery Tool - Main Frontend Controller (Zero Emojis, Pure SVG/Clean UI)

const state = {
  activeView: "view-targets",
  currentTarget: "",
  scanPollingInterval: null,
  imagePollingInterval: null,
  activeCategoryFilter: "all",
  searchQuery: "",
  selectedFileIds: new Set(),
  currentHexOffset: 0,
  hexSectorSize: 512,
};

// Helper: Format Bytes
function formatBytes(bytes) {
  if (bytes === 0) return "0 B";
  if (!bytes || bytes < 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return (bytes / Math.pow(1024, i)).toFixed(2) + " " + units[i];
}

// Helper: Toast Notifications
function showNotification(msg, isError = false) {
  console.log(`[Notification] ${msg}`);
}

// Navigation / View Switcher
function switchView(viewId) {
  document.querySelectorAll(".view-panel").forEach((el) => {
    el.classList.add("hidden");
    el.classList.remove("active");
  });

  const targetView = document.getElementById(viewId);
  if (targetView) {
    targetView.classList.remove("hidden");
    targetView.classList.add("active");
    state.activeView = viewId;
  }

  document.querySelectorAll(".nav-item").forEach((btn) => {
    if (btn.getAttribute("data-view") === viewId) {
      btn.classList.add("active");
    } else {
      btn.classList.remove("active");
    }
  });

  // Dynamic header titles
  const titles = {
    "view-targets": ["Storage Targets & Disks", "Discover drives, raw partitions, and disk images"],
    "view-scanner": ["File Carving Engine", "Scan sector-by-sector to recover deleted artifacts"],
    "view-files": ["Carved Files Explorer", "Review, inspect and restore identified files"],
    "view-hex": ["Sector Hex Viewer", "Low-level sector and byte structure inspector"],
    "view-partitions": ["Partitions & Superblocks", "MBR, GPT, and volume geometry analysis"],
    "view-imager": ["Forensic Disk Imager", "Bit-by-bit raw drive cloning with bad sector handling"],
    "view-reports": ["Audit & Recovery Reports", "Cryptographic manifests and session audit trail"],
    "view-settings": ["System Settings", "Configure theme, carve buffers, and defaults"],
  };

  const [title, subtitle] = titles[viewId] || ["Data Recovery", "Forensic Suite"];
  document.getElementById("page-title").textContent = title;
  document.getElementById("page-subtitle").textContent = subtitle;

  // View-specific data refreshing
  if (viewId === "view-hex" && state.currentTarget) {
    loadHexView(state.currentHexOffset);
  } else if (viewId === "view-partitions" && state.currentTarget) {
    loadPartitions();
  } else if (viewId === "view-files") {
    loadCarvedFiles();
  }
}

// Set Active Storage Target
function setActiveTarget(path) {
  state.currentTarget = path;
  document.getElementById("footer-active-target").textContent = path;
  document.getElementById("footer-active-target").title = path;
  document.getElementById("scanner-target-label").textContent = path;
  document.getElementById("input-custom-target").value = path;
  document.getElementById("input-image-source").value = path;
}

// Load Storage Devices & Disk Images
async function loadStorageTargets() {
  const tbodyDev = document.getElementById("tbody-devices");
  const tbodyImg = document.getElementById("tbody-images");

  tbodyDev.innerHTML = '<tr><td colspan="8" class="text-center text-zinc-500 py-6">Scanning block devices...</td></tr>';
  tbodyImg.innerHTML = '<tr><td colspan="5" class="text-center text-zinc-500 py-6">Searching for disk images...</td></tr>';

  try {
    const res = await fetch("/api/devices");
    const data = await res.json();

    // Render Block Devices
    if (!data.devices || data.devices.length === 0) {
      tbodyDev.innerHTML = '<tr><td colspan="8" class="text-center text-zinc-500 py-6">No system block devices found.</td></tr>';
    } else {
      tbodyDev.innerHTML = data.devices
        .map((d) => {
          const isSelected = state.currentTarget === d.path;
          const readBadge = d.readable
            ? '<span class="badge-success badge-zinc">Readable</span>'
            : '<span class="badge-danger badge-zinc">Root Required</span>';
          return `
          <tr class="${isSelected ? "bg-zinc-800/40" : ""}">
            <td class="font-mono font-medium text-zinc-200">${d.path}</td>
            <td>${d.model}</td>
            <td><span class="badge-zinc uppercase text-[10px]">${d.type}</span></td>
            <td class="font-mono text-xs">${d.fstype}</td>
            <td class="font-mono">${d.size_formatted}</td>
            <td class="text-zinc-400 text-xs">${d.mountpoint}</td>
            <td>${readBadge}</td>
            <td class="text-right">
              <button onclick="selectTarget('${d.path}')" class="btn btn-secondary text-xs py-1 px-2.5">
                ${isSelected ? "Selected" : "Select"}
              </button>
            </td>
          </tr>
        `;
        })
        .join("");
    }

    // Render Disk Images
    if (!data.images || data.images.length === 0) {
      tbodyImg.innerHTML = '<tr><td colspan="5" class="text-center text-zinc-500 py-6">No raw disk images found in standard search paths.</td></tr>';
    } else {
      tbodyImg.innerHTML = data.images
        .map((img) => {
          const isSelected = state.currentTarget === img.path;
          return `
          <tr class="${isSelected ? "bg-zinc-800/40" : ""}">
            <td class="font-medium text-zinc-200">${img.name}</td>
            <td class="font-mono text-zinc-400 text-xs">${img.path}</td>
            <td class="font-mono">${img.size_formatted}</td>
            <td><span class="badge-success badge-zinc">Readable</span></td>
            <td class="text-right">
              <button onclick="selectTarget('${img.path}')" class="btn btn-secondary text-xs py-1 px-2.5">
                ${isSelected ? "Selected" : "Select"}
              </button>
            </td>
          </tr>
        `;
        })
        .join("");
    }
  } catch (err) {
    tbodyDev.innerHTML = `<tr><td colspan="8" class="text-center text-red-400 py-6">Failed to load block devices: ${err.message}</td></tr>`;
  }
}

// Global target selector
window.selectTarget = function (path) {
  setActiveTarget(path);
  loadStorageTargets();
};

// Create Synthetic Test Disk Image
async function createDemoImage() {
  const btn = document.getElementById("btn-create-demo");
  btn.disabled = true;
  btn.innerHTML = '<span>Creating Sample...</span>';

  try {
    const res = await fetch("/api/demo/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ size_mb: 8, destination: "samples/demo_disk.img" }),
    });
    const data = await res.json();
    if (data.success) {
      setActiveTarget(data.image_info.image_path);
      await loadStorageTargets();
      switchView("view-scanner");
    }
  } catch (err) {
    alert("Failed to create sample image: " + err.message);
  } finally {
    btn.disabled = false;
    btn.innerHTML = `
      <svg class="w-3.5 h-3.5 text-zinc-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
        <polygon points="5 3 19 12 5 21 5 3"></polygon>
      </svg>
      <span>Create Sample Image</span>
    `;
  }
}

// Scanner Management
async function startScan() {
  if (!state.currentTarget) {
    alert("Please select a target storage device or image first.");
    switchView("view-targets");
    return;
  }

  const mode = document.getElementById("select-scan-mode").value;
  const category = document.getElementById("select-scan-category").value;

  try {
    const res = await fetch("/api/scan/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target: state.currentTarget,
        mode: mode,
        category: category,
      }),
    });
    const data = await res.json();

    if (data.success) {
      document.getElementById("btn-scan-start").disabled = true;
      document.getElementById("btn-scan-pause").disabled = false;
      document.getElementById("btn-scan-stop").disabled = false;
      document.getElementById("scanner-status-pill").className = "badge-success badge-zinc";
      document.getElementById("scanner-status-pill").textContent = "Running";

      if (state.scanPollingInterval) clearInterval(state.scanPollingInterval);
      state.scanPollingInterval = setInterval(pollScanStatus, 300);
    }
  } catch (err) {
    alert("Scan start failed: " + err.message);
  }
}

async function pauseScan() {
  const res = await fetch("/api/scan/pause", { method: "POST" });
  const data = await res.json();
  if (data.success) {
    document.getElementById("scanner-status-pill").textContent = "Paused";
    document.getElementById("btn-scan-pause").textContent = "Resume";
    document.getElementById("btn-scan-pause").onclick = resumeScan;
  }
}

async function resumeScan() {
  const res = await fetch("/api/scan/resume", { method: "POST" });
  const data = await res.json();
  if (data.success) {
    document.getElementById("scanner-status-pill").textContent = "Running";
    document.getElementById("btn-scan-pause").textContent = "Pause";
    document.getElementById("btn-scan-pause").onclick = pauseScan;
  }
}

async function stopScan() {
  await fetch("/api/scan/stop", { method: "POST" });
  if (state.scanPollingInterval) clearInterval(state.scanPollingInterval);
  document.getElementById("btn-scan-start").disabled = false;
  document.getElementById("btn-scan-pause").disabled = true;
  document.getElementById("btn-scan-stop").disabled = true;
  document.getElementById("scanner-status-pill").textContent = "Stopped";
  document.getElementById("scanner-status-pill").className = "badge-zinc";
}

async function pollScanStatus() {
  try {
    const res = await fetch("/api/scan/status");
    const st = await res.json();

    // Update telemetry
    document.getElementById("scan-pct-text").textContent = `${st.progress_pct.toFixed(1)}%`;
    document.getElementById("scan-bytes-text").textContent = `${formatBytes(st.bytes_scanned)} / ${formatBytes(st.total_bytes)}`;
    document.getElementById("scan-progress-bar").style.width = `${st.progress_pct}%`;
    document.getElementById("scan-speed-text").textContent = `${(st.scan_speed_bps / (1024 * 1024)).toFixed(1)} MB/s`;
    document.getElementById("scan-elapsed-text").textContent = `${st.elapsed_seconds.toFixed(1)}s`;
    document.getElementById("scan-eta-text").textContent = st.eta_seconds > 0 ? `${st.eta_seconds.toFixed(0)}s` : "--";

    // Category Counters
    const counts = st.category_counts || {};
    document.getElementById("count-total").textContent = st.found_count;
    document.getElementById("badge-carved-count").textContent = st.found_count;
    document.getElementById("count-images").textContent = counts["Images"] || 0;
    document.getElementById("count-docs").textContent = counts["Documents"] || 0;
    document.getElementById("count-archives").textContent = counts["Archives"] || 0;
    document.getElementById("count-databases").textContent = counts["Databases"] || 0;
    document.getElementById("count-media").textContent = counts["Media"] || 0;

    // Report view stats
    document.getElementById("rep-target").textContent = st.source_path || "None";
    document.getElementById("rep-scanned").textContent = formatBytes(st.bytes_scanned);
    document.getElementById("rep-count").textContent = st.found_count;

    // Check completion
    if (st.state === "completed" || st.state === "stopped" || st.state === "error") {
      clearInterval(state.scanPollingInterval);
      document.getElementById("btn-scan-start").disabled = false;
      document.getElementById("btn-scan-pause").disabled = true;
      document.getElementById("btn-scan-stop").disabled = true;
      document.getElementById("scanner-status-pill").textContent = st.state.toUpperCase();
      if (st.state === "completed") {
        document.getElementById("scanner-status-pill").className = "badge-success badge-zinc";
      }
    }

    // Refresh live stream table snippet
    loadLiveStreamTable();
  } catch (err) {
    console.error("Poll status error:", err);
  }
}

async function loadLiveStreamTable() {
  try {
    const res = await fetch("/api/scan/results?limit=10");
    const data = await res.json();
    const tbody = document.getElementById("tbody-live-stream");

    if (!data.files || data.files.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" class="text-center text-zinc-500 py-6">Scanning for file signatures...</td></tr>';
      return;
    }

    tbody.innerHTML = data.files
      .map((f) => {
        return `
        <tr>
          <td class="font-mono font-medium text-zinc-200">${f.name}</td>
          <td>${f.signature_name}</td>
          <td><span class="badge-zinc text-[10px]">${f.category}</span></td>
          <td class="font-mono">${formatBytes(f.size)}</td>
          <td class="font-mono text-zinc-400">0x${f.start_offset.toString(16).toUpperCase()}</td>
          <td class="font-mono text-emerald-400">${Math.round(f.confidence * 100)}%</td>
        </tr>
      `;
      })
      .join("");
  } catch (err) {}
}

// Carved Files Browser & Recovery
async function loadCarvedFiles() {
  const tbody = document.getElementById("tbody-carved-files");
  tbody.innerHTML = '<tr><td colspan="9" class="text-center text-zinc-500 py-6">Loading carved artifacts...</td></tr>';

  const catParam = state.activeCategoryFilter !== "all" ? `&category=${state.activeCategoryFilter}` : "";
  const searchParam = state.searchQuery ? `&search=${encodeURIComponent(state.searchQuery)}` : "";

  try {
    const res = await fetch(`/api/scan/results?limit=200${catParam}${searchParam}`);
    const data = await res.json();

    if (!data.files || data.files.length === 0) {
      tbody.innerHTML = '<tr><td colspan="9" class="text-center text-zinc-500 py-8">No carved files matching the filter.</td></tr>';
      return;
    }

    tbody.innerHTML = data.files
      .map((f) => {
        const isChecked = state.selectedFileIds.has(f.id) ? "checked" : "";
        const statusBadge =
          f.status === "Recovered"
            ? '<span class="badge-success badge-zinc">Recovered</span>'
            : '<span class="badge-zinc">Carved</span>';

        return `
        <tr>
          <td><input type="checkbox" class="file-chk rounded bg-zinc-800" data-id="${f.id}" ${isChecked} onchange="toggleFileSelect('${f.id}', this.checked)"></td>
          <td class="font-mono font-medium text-zinc-200">${f.name}</td>
          <td>${f.signature_name}</td>
          <td><span class="badge-zinc text-[10px]">${f.category}</span></td>
          <td class="font-mono">${formatBytes(f.size)}</td>
          <td class="font-mono text-zinc-400">0x${f.start_offset.toString(16).toUpperCase()}</td>
          <td class="font-mono text-emerald-400">${Math.round(f.confidence * 100)}%</td>
          <td>${statusBadge}</td>
          <td class="text-right space-x-1.5">
            <button onclick="previewFile('${f.id}')" class="btn btn-secondary text-xs py-1 px-2">Preview</button>
            <button onclick="recoverSingleFile('${f.id}')" class="btn btn-primary text-xs py-1 px-2">Recover</button>
          </td>
        </tr>
      `;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" class="text-center text-red-400 py-6">Error loading files: ${err.message}</td></tr>`;
  }
}

window.toggleFileSelect = function (id, checked) {
  if (checked) {
    state.selectedFileIds.add(id);
  } else {
    state.selectedFileIds.delete(id);
  }
};

window.previewFile = async function (id) {
  const modal = document.getElementById("modal-preview");
  const modalBody = document.getElementById("modal-body");
  const modalTitle = document.getElementById("modal-title");
  const modalSub = document.getElementById("modal-subtitle");

  modalTitle.textContent = "Loading file preview...";
  modalSub.textContent = id;
  modalBody.innerHTML = '<div class="text-zinc-500 font-sans">Reading artifact bytes...</div>';
  modal.classList.remove("hidden");
  modal.classList.add("flex");

  document.getElementById("btn-modal-recover").onclick = () => {
    recoverSingleFile(id);
    modal.classList.add("hidden");
    modal.classList.remove("flex");
  };

  try {
    const res = await fetch(`/api/file/preview?id=${id}`);
    if (!res.ok) throw new Error("Could not fetch preview");

    const contentType = res.headers.get("Content-Type") || "";

    if (contentType.startsWith("image/")) {
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      modalTitle.textContent = "Image Preview";
      modalBody.innerHTML = `<img src="${url}" class="max-h-80 max-w-full rounded border border-zinc-800 object-contain">`;
    } else {
      const text = await res.text();
      modalTitle.textContent = "Raw Text / Header Preview";
      const cleanText = text.replace(/[\x00-\x08\x0E-\x1F]/g, ".");
      modalBody.innerHTML = `<pre class="font-mono text-xs text-zinc-300 w-full overflow-auto whitespace-pre-wrap">${cleanText.substring(0, 4000)}</pre>`;
    }
  } catch (err) {
    modalBody.innerHTML = `<div class="text-zinc-400 font-sans">Binary preview unavailable (${err.message}). Recover file to inspect locally.</div>`;
  }
};

window.recoverSingleFile = async function (id) {
  const dest = document.getElementById("input-recovery-dest").value || "/home/dell-5520/Recovered_Files";
  try {
    const res = await fetch("/api/recover", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file_ids: [id], destination: dest }),
    });
    const data = await res.json();
    if (data.success && data.recovered_count > 0) {
      alert(`File successfully recovered to: ${dest}`);
      loadCarvedFiles();
    }
  } catch (err) {
    alert("Recovery failed: " + err.message);
  }
};

async function recoverSelectedFiles() {
  if (state.selectedFileIds.size === 0) {
    alert("Please select at least one file using the checkboxes.");
    return;
  }

  const dest = document.getElementById("input-recovery-dest").value || "/home/dell-5520/Recovered_Files";
  const ids = Array.from(state.selectedFileIds);

  try {
    const res = await fetch("/api/recover", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ file_ids: ids, destination: dest }),
    });
    const data = await res.json();
    if (data.success) {
      alert(`Successfully recovered ${data.recovered_count} files into ${dest}`);
      state.selectedFileIds.clear();
      document.getElementById("check-select-all").checked = false;
      loadCarvedFiles();
    }
  } catch (err) {
    alert("Batch recovery error: " + err.message);
  }
}

// Sector Hex Viewer
async function loadHexView(offset = 0) {
  if (!state.currentTarget) {
    document.getElementById("hex-rows-container").innerHTML =
      '<div class="text-zinc-500 py-4 text-center font-sans">No target selected. Select a disk or image in Storage Targets.</div>';
    return;
  }

  state.currentHexOffset = offset;
  const container = document.getElementById("hex-rows-container");

  try {
    const res = await fetch(
      `/api/hex?target=${encodeURIComponent(state.currentTarget)}&offset=${offset}&length=512&sector_size=${state.hexSectorSize}`
    );
    const data = await res.json();

    if (data.error) {
      container.innerHTML = `<div class="text-red-400 py-4 font-sans">${data.error}</div>`;
      return;
    }

    document.getElementById("hex-current-offset").textContent = data.offset_hex;
    document.getElementById("input-hex-offset").value = data.offset_hex;
    document.getElementById("hex-current-sector").textContent = data.current_sector;
    document.getElementById("hex-total-sectors").textContent = data.total_sectors;

    container.innerHTML = data.rows
      .map((r) => {
        return `
        <div class="flex hover:bg-zinc-900/60 py-0.5">
          <div class="w-24 text-zinc-500">${r.offset_hex}</div>
          <div class="w-64 text-zinc-200 tracking-wider">${r.hex_col1}</div>
          <div class="w-64 text-zinc-200 tracking-wider">${r.hex_col2}</div>
          <div class="flex-1 text-emerald-400 font-mono tracking-tight select-text">|${r.ascii}|</div>
        </div>
      `;
      })
      .join("");
  } catch (err) {
    container.innerHTML = `<div class="text-red-400 py-4 font-sans">Error reading hex sectors: ${err.message}</div>`;
  }
}

async function searchHexPattern() {
  if (!state.currentTarget) return;
  const pattern = document.getElementById("input-hex-search").value.trim();
  const isHex = document.getElementById("check-search-is-hex").checked;

  if (!pattern) return;

  const card = document.getElementById("hex-search-results-card");
  const matchesContainer = document.getElementById("hex-search-matches");
  matchesContainer.innerHTML = '<span class="text-zinc-500">Searching storage sectors...</span>';
  card.classList.remove("hidden");

  try {
    const res = await fetch("/api/hex/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: state.currentTarget, pattern: pattern, is_hex: isHex }),
    });
    const data = await res.json();

    if (data.error) {
      matchesContainer.innerHTML = `<span class="text-red-400">${data.error}</span>`;
      return;
    }

    if (!data.matches || data.matches.length === 0) {
      matchesContainer.innerHTML = '<span class="text-zinc-500">No pattern occurrences found in target.</span>';
      return;
    }

    matchesContainer.innerHTML = data.matches
      .map((m) => {
        return `
        <button onclick="jumpToOffset(${m.offset})" class="btn btn-secondary text-xs py-1 px-2 font-mono">
          ${m.offset_hex} (Sector ${m.sector})
        </button>
      `;
      })
      .join("");
  } catch (err) {
    matchesContainer.innerHTML = `<span class="text-red-400">${err.message}</span>`;
  }
}

window.jumpToOffset = function (offset) {
  loadHexView(offset);
};

// Partitions & Superblocks Analysis
async function loadPartitions() {
  if (!state.currentTarget) return;

  const mbrSummary = document.getElementById("mbr-summary");
  const gptSummary = document.getElementById("gpt-summary");
  const tbody = document.getElementById("tbody-partition-entries");
  const fsContainer = document.getElementById("fs-details-container");

  tbody.innerHTML = '<tr><td colspan="7" class="text-center text-zinc-500 py-6">Inspecting partition table...</td></tr>';

  try {
    const res = await fetch(`/api/partitions?target=${encodeURIComponent(state.currentTarget)}`);
    const data = await res.json();

    // MBR Summary
    if (data.mbr && data.mbr.valid_signature) {
      mbrSummary.innerHTML = `
        <div class="text-zinc-200 font-mono">Status: Valid MBR Boot Signature (0x55AA)</div>
        <div>Partitions: <span class="text-zinc-200 font-mono">${data.mbr.partition_count}</span></div>
        <div>GPT Protective: <span class="font-mono">${data.mbr.is_gpt_protective ? "Yes" : "No"}</span></div>
      `;
    } else {
      mbrSummary.innerHTML = '<div class="text-zinc-500">No valid MBR boot signature found at sector 0.</div>';
    }

    // GPT Summary
    if (data.gpt) {
      gptSummary.innerHTML = `
        <div class="text-zinc-200 font-mono">Status: Valid GPT Header (EFI PART)</div>
        <div>Partitions: <span class="text-zinc-200 font-mono">${data.gpt.partition_count}</span></div>
        <div>Header Size: <span class="font-mono">${data.gpt.header_size} bytes</span></div>
      `;
    } else {
      gptSummary.innerHTML = '<div class="text-zinc-500">No GUID Partition Table found at sector 1.</div>';
    }

    // Partition Entries Table
    let allParts = [];
    if (data.mbr && data.mbr.partitions) allParts = allParts.concat(data.mbr.partitions);
    if (data.gpt && data.gpt.partitions) allParts = allParts.concat(data.gpt.partitions);

    if (allParts.length === 0) {
      tbody.innerHTML = '<tr><td colspan="7" class="text-center text-zinc-500 py-6">No partitions defined. Storage may be raw unpartitioned space.</td></tr>';
    } else {
      tbody.innerHTML = allParts
        .map((p) => {
          return `
          <tr>
            <td class="font-mono font-medium">${p.index}</td>
            <td>${p.type_name || p.name || "Unknown"}</td>
            <td>${p.bootable ? '<span class="badge-success badge-zinc">Active</span>' : '<span class="text-zinc-500">No</span>'}</td>
            <td class="font-mono text-zinc-400">${p.start_lba}</td>
            <td class="font-mono text-zinc-400">0x${(p.start_offset || p.start_lba * 512).toString(16).toUpperCase()}</td>
            <td class="font-mono">${p.sector_count.toLocaleString()}</td>
            <td class="font-mono text-zinc-200">${formatBytes(p.size_bytes)}</td>
          </tr>
        `;
        })
        .join("");
    }

    // Filesystem Details
    const fs = data.filesystem;
    if (fs && fs.detected) {
      fsContainer.innerHTML = `
        <div class="flex items-center space-x-2">
          <span class="badge-success badge-zinc uppercase">${fs.fstype}</span>
          <span class="font-semibold text-zinc-200">${fs.label}</span>
        </div>
        <div class="grid grid-cols-3 gap-3 pt-2 text-zinc-400 font-mono text-[11px]">
          <div>Cluster Size: <span class="text-zinc-200">${fs.cluster_size || fs.block_size || 512} B</span></div>
          <div>Total Volume Size: <span class="text-zinc-200">${formatBytes(fs.volume_size_bytes || 0)}</span></div>
          <div>Sectors: <span class="text-zinc-200">${(fs.total_sectors || fs.total_blocks || 0).toLocaleString()}</span></div>
        </div>
      `;
    } else {
      fsContainer.innerHTML = '<div class="text-zinc-500">No recognized filesystem superblock found at root offsets.</div>';
    }
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-center text-red-400 py-6">Inspection error: ${err.message}</td></tr>`;
  }
}

// Disk Imager (Cloning)
async function startImaging() {
  const source = document.getElementById("input-image-source").value.trim();
  const dest = document.getElementById("input-image-dest").value.trim();

  if (!source || !dest) {
    alert("Please provide both source path and destination image path.");
    return;
  }

  try {
    const res = await fetch("/api/image/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: source, dest: dest }),
    });
    const data = await res.json();

    if (data.success) {
      document.getElementById("btn-start-imaging").disabled = true;
      document.getElementById("btn-stop-imaging").disabled = false;
      document.getElementById("imager-status-pill").textContent = "Cloning";
      document.getElementById("imager-status-pill").className = "badge-success badge-zinc";

      if (state.imagePollingInterval) clearInterval(state.imagePollingInterval);
      state.imagePollingInterval = setInterval(pollImagerStatus, 300);
    }
  } catch (err) {
    alert("Imaging start failed: " + err.message);
  }
}

async function stopImaging() {
  await fetch("/api/image/stop", { method: "POST" });
  if (state.imagePollingInterval) clearInterval(state.imagePollingInterval);
  document.getElementById("btn-start-imaging").disabled = false;
  document.getElementById("btn-stop-imaging").disabled = true;
  document.getElementById("imager-status-pill").textContent = "Stopped";
  document.getElementById("imager-status-pill").className = "badge-zinc";
}

async function pollImagerStatus() {
  try {
    const res = await fetch("/api/image/status");
    const st = await res.json();

    document.getElementById("imager-pct-text").textContent = `${st.progress_pct.toFixed(1)}%`;
    document.getElementById("imager-bytes-text").textContent = `${formatBytes(st.bytes_written)} / ${formatBytes(st.total_bytes)}`;
    document.getElementById("imager-progress-bar").style.width = `${st.progress_pct}%`;
    document.getElementById("imager-speed-text").textContent = `${(st.speed_bps / (1024 * 1024)).toFixed(1)} MB/s`;
    document.getElementById("imager-elapsed-text").textContent = `${st.elapsed_seconds.toFixed(1)}s`;
    document.getElementById("imager-eta-text").textContent = st.eta_seconds > 0 ? `${st.eta_seconds.toFixed(0)}s` : "--";
    document.getElementById("imager-bad-sectors").textContent = st.bad_sectors_count;

    if (st.sha256) document.getElementById("imager-sha256").textContent = st.sha256;
    if (st.md5) document.getElementById("imager-md5").textContent = st.md5;

    if (st.state === "completed" || st.state === "stopped" || st.state === "error") {
      clearInterval(state.imagePollingInterval);
      document.getElementById("btn-start-imaging").disabled = false;
      document.getElementById("btn-stop-imaging").disabled = true;
      document.getElementById("imager-status-pill").textContent = st.state.toUpperCase();
      if (st.state === "completed") {
        document.getElementById("imager-status-pill").className = "badge-success badge-zinc";
      }
    }
  } catch (err) {}
}

// App Initialization & Event Listeners
document.addEventListener("DOMContentLoaded", () => {
  // Navigation tabs
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const view = btn.getAttribute("data-view");
      switchView(view);
    });
  });

  // Top header quick actions
  document.getElementById("btn-create-demo").addEventListener("click", createDemoImage);
  document.getElementById("btn-quick-start-scan").addEventListener("click", () => {
    switchView("view-scanner");
    startScan();
  });

  // Targets view
  document.getElementById("btn-refresh-devices").addEventListener("click", loadStorageTargets);
  document.getElementById("btn-set-custom-target").addEventListener("click", () => {
    const val = document.getElementById("input-custom-target").value.trim();
    if (val) setActiveTarget(val);
  });

  // Scanner controls
  document.getElementById("btn-scan-start").addEventListener("click", startScan);
  document.getElementById("btn-scan-pause").addEventListener("click", pauseScan);
  document.getElementById("btn-scan-stop").addEventListener("click", stopScan);
  document.getElementById("btn-view-all-carved").addEventListener("click", () => switchView("view-files"));

  // Carved files view
  document.getElementById("input-files-search").addEventListener("input", (e) => {
    state.searchQuery = e.target.value.trim();
    loadCarvedFiles();
  });

  document.querySelectorAll(".pill-btn").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".pill-btn").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      state.activeCategoryFilter = pill.getAttribute("data-cat");
      loadCarvedFiles();
    });
  });

  document.getElementById("check-select-all").addEventListener("change", (e) => {
    const checked = e.target.checked;
    document.querySelectorAll(".file-chk").forEach((chk) => {
      chk.checked = checked;
      const id = chk.getAttribute("data-id");
      toggleFileSelect(id, checked);
    });
  });

  document.getElementById("btn-recover-selected").addEventListener("click", recoverSelectedFiles);

  // Hex viewer controls
  document.getElementById("btn-hex-jump").addEventListener("click", () => {
    const inputVal = document.getElementById("input-hex-offset").value.trim();
    const offset = inputVal.startsWith("0x") ? parseInt(inputVal, 16) : parseInt(inputVal, 10);
    if (!isNaN(offset)) loadHexView(offset);
  });

  document.getElementById("btn-hex-prev-sec").addEventListener("click", () => {
    const nextOffset = Math.max(0, state.currentHexOffset - state.hexSectorSize);
    loadHexView(nextOffset);
  });

  document.getElementById("btn-hex-next-sec").addEventListener("click", () => {
    const nextOffset = state.currentHexOffset + state.hexSectorSize;
    loadHexView(nextOffset);
  });

  document.getElementById("btn-hex-search").addEventListener("click", searchHexPattern);

  // Partitions view
  document.getElementById("btn-inspect-partitions").addEventListener("click", loadPartitions);

  // Imager controls
  document.getElementById("btn-start-imaging").addEventListener("click", startImaging);
  document.getElementById("btn-stop-imaging").addEventListener("click", stopImaging);

  // Modal close
  document.getElementById("btn-close-modal").addEventListener("click", () => {
    document.getElementById("modal-preview").classList.add("hidden");
    document.getElementById("modal-preview").classList.remove("flex");
  });
  document.getElementById("btn-modal-close").addEventListener("click", () => {
    document.getElementById("modal-preview").classList.add("hidden");
    document.getElementById("modal-preview").classList.remove("flex");
  });

  // Settings
  document.getElementById("select-theme").addEventListener("change", (e) => {
    document.documentElement.setAttribute("data-theme", e.target.value);
  });
  document.getElementById("btn-save-settings").addEventListener("click", () => {
    const theme = document.getElementById("select-theme").value;
    const dest = document.getElementById("input-setting-dest").value;
    const secSize = parseInt(document.getElementById("select-sector-size").value);
    state.hexSectorSize = secSize;
    document.getElementById("input-recovery-dest").value = dest;
    document.documentElement.setAttribute("data-theme", theme);
    alert("Settings saved successfully.");
  });

  // Initial loads
  loadStorageTargets();

  // If demo image already exists, auto-select it as default
  fetch("/api/devices").then((r) => r.json()).then((data) => {
    const demo = data.images && data.images.find((i) => i.name.includes("demo"));
    if (demo) {
      setActiveTarget(demo.path);
    }
  });
});

(() => {
  const platformSizes = [
    { name: "Browser & extension", mask: "browser", sizes: [16, 32, 48, 128] },
    { name: "Web app & PWA", mask: "desktop", sizes: [192, 256, 512] },
    { name: "Apple touch icon", mask: "ios", sizes: [180] },
    { name: "Android launcher", mask: "android", sizes: [192, 512] },
    { name: "Desktop app", mask: "desktop", sizes: [256, 512, 1024] },
  ];
  const uniqueSizes = [...new Set(platformSizes.flatMap((platform) => platform.sizes))].sort((a, b) => a - b);
  const form = document.getElementById("icon-form");
  const monogramInput = document.getElementById("monogram");
  const accentInput = document.getElementById("accent");
  const shapeInput = document.getElementById("shape");
  const generateButton = document.getElementById("generate-btn");
  const heroIcon = document.getElementById("hero-icon");
  const previewGrid = document.getElementById("preview-grid");
  const statusPanel = document.getElementById("generation-status");
  const statusLabel = document.getElementById("status-label");
  const statusCount = document.getElementById("status-count");
  const progress = document.getElementById("generation-progress");
  const errorMessage = document.getElementById("studio-error");
  const animatedSvgLink = document.getElementById("download-svg");
  const staticSvgLink = document.getElementById("download-static-svg");
  const icoLink = document.getElementById("download-ico");
  const previewLinks = new Map();
  const pngBlobs = new Map();
  let downloadUrls = [];

  function escapeXml(value) {
    return value.replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&apos;",
    })[character]);
  }

  function readOptions() {
    return {
      monogram: monogramInput.value.trim().slice(0, 3) || "W",
      accent: /^#[0-9a-f]{6}$/i.test(accentInput.value) ? accentInput.value : "#10b981",
      shape: ["squircle", "circle", "square"].includes(shapeInput.value) ? shapeInput.value : "squircle",
    };
  }

  function createSvg(options, animated) {
    const radius = options.shape === "circle" ? "50" : options.shape === "square" ? "8" : "23";
    const orbit = animated
      ? `<style>
          @keyframes wf-orbit { to { transform: rotate(360deg); } }
          .orbit { transform-origin: 50px 50px; animation: wf-orbit 1.7s linear infinite; }
          @media (prefers-reduced-motion: reduce) { .orbit { animation: none; } }
        </style>
        <g class="orbit"><circle cx="50" cy="12" r="4.5" fill="#f8fafc"/></g>`
      : "";
    const fontSize = options.monogram.length === 1 ? 48 : options.monogram.length === 2 ? 38 : 30;
    return `<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 100 100" role="img" aria-label="WriteFlow ${escapeXml(options.monogram)} app icon">
      <defs><linearGradient id="wf-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${options.accent}"/><stop offset="1" stop-color="#0f766e"/></linearGradient></defs>
      <rect width="100" height="100" rx="${radius}" fill="url(#wf-bg)"/>
      <path d="M22 30l8 40 11-25 9 25 10-40M63 70l7-21 8 21" fill="none" stroke="#022c22" stroke-linecap="round" stroke-linejoin="round" stroke-width="5" opacity=".3"/>
      <text x="50" y="61" fill="#f8fafc" font-family="Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',sans-serif" font-size="${fontSize}" font-weight="800" text-anchor="middle" dominant-baseline="central">${escapeXml(options.monogram)}</text>
      ${orbit}
    </svg>`;
  }

  function svgObjectUrl(svg) {
    return URL.createObjectURL(new Blob([svg], { type: "image/svg+xml;charset=utf-8" }));
  }

  function clearDownloadUrls() {
    downloadUrls.forEach((url) => URL.revokeObjectURL(url));
    downloadUrls = [];
  }

  function setDownloadLink(link, url, filename) {
    link.href = url;
    link.download = filename;
    link.removeAttribute("aria-disabled");
    link.removeAttribute("tabindex");
  }

  function disableDownloadLink(link) {
    link.removeAttribute("href");
    link.removeAttribute("download");
    link.setAttribute("aria-disabled", "true");
    link.setAttribute("tabindex", "-1");
  }

  function updateLivePreview() {
    const options = readOptions();
    heroIcon.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(createSvg(options, true))}`;
    heroIcon.alt = `Animated preview of the ${options.monogram} app icon`;
    const staticPreview = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(createSvg(options, false))}`;
    previewLinks.forEach((links) => links.forEach((link) => { link.querySelector("img").src = staticPreview; }));
    if (statusPanel.getAttribute("aria-busy") !== "true") {
      clearDownloadUrls();
      disableDownloadLink(animatedSvgLink);
      disableDownloadLink(staticSvgLink);
      disableDownloadLink(icoLink);
      previewLinks.forEach((links) => links.forEach(disableDownloadLink));
      pngBlobs.clear();
      errorMessage.hidden = true;
      setProgress(0, "Preview updated — generate to refresh downloads.");
    }
  }

  function buildPreviewCards() {
    platformSizes.forEach((platform) => {
      const card = document.createElement("article");
      card.className = "platform-card";
      const heading = document.createElement("div");
      heading.className = "platform-heading";
      const title = document.createElement("h3");
      title.textContent = platform.name;
      const note = document.createElement("span");
      note.textContent = "PNG";
      heading.append(title, note);
      const row = document.createElement("div");
      row.className = "icon-row";

      platform.sizes.forEach((size) => {
        const link = document.createElement("a");
        link.className = "icon-download";
        link.dataset.mask = platform.mask;
        link.setAttribute("aria-disabled", "true");
        link.setAttribute("tabindex", "-1");
        link.setAttribute("aria-label", `Download ${size} by ${size} PNG for ${platform.name}`);

        const image = document.createElement("img");
        image.width = Math.min(size, 64);
        image.height = Math.min(size, 64);
        image.alt = "";
        const sizeLabel = document.createElement("span");
        sizeLabel.className = "size-label";
        sizeLabel.textContent = `${size} × ${size}`;
        link.append(image, sizeLabel);
        row.appendChild(link);
        if (!previewLinks.has(size)) previewLinks.set(size, []);
        previewLinks.get(size).push(link);
      });

      card.append(heading, row);
      previewGrid.appendChild(card);
    });
  }

  function setProgress(value, message) {
    progress.value = value;
    statusCount.textContent = `${Math.round(value)}%`;
    statusLabel.textContent = message;
  }

  function renderPng(svg, size) {
    return new Promise((resolve, reject) => {
      const image = new Image();
      const sourceUrl = svgObjectUrl(svg);
      image.onload = () => {
        URL.revokeObjectURL(sourceUrl);
        const canvas = document.createElement("canvas");
        canvas.width = size;
        canvas.height = size;
        const context = canvas.getContext("2d");
        if (!context) {
          reject(new Error("This browser could not create an icon preview canvas."));
          return;
        }
        context.clearRect(0, 0, size, size);
        context.drawImage(image, 0, 0, size, size);
        canvas.toBlob((blob) => {
          if (!blob) {
            reject(new Error(`Could not export the ${size}px PNG.`));
            return;
          }
          resolve(blob);
        }, "image/png");
      };
      image.onerror = () => {
        URL.revokeObjectURL(sourceUrl);
        reject(new Error("The SVG preview could not be rendered."));
      };
      image.src = sourceUrl;
    });
  }

  async function createWindowsIco() {
    const sizes = [16, 32, 48, 256];
    const images = await Promise.all(sizes.map(async (size) => {
      const blob = pngBlobs.get(size);
      if (!blob) throw new Error(`The ${size}px PNG is not ready for the Windows icon.`);
      return new Uint8Array(await blob.arrayBuffer());
    }));
    const header = new ArrayBuffer(6 + sizes.length * 16);
    const view = new DataView(header);
    view.setUint16(0, 0, true);
    view.setUint16(2, 1, true);
    view.setUint16(4, sizes.length, true);
    let offset = header.byteLength;
    images.forEach((image, index) => {
      const entry = 6 + index * 16;
      const size = sizes[index];
      view.setUint8(entry, size === 256 ? 0 : size);
      view.setUint8(entry + 1, size === 256 ? 0 : size);
      view.setUint8(entry + 2, 0);
      view.setUint8(entry + 3, 0);
      view.setUint16(entry + 4, 1, true);
      view.setUint16(entry + 6, 32, true);
      view.setUint32(entry + 8, image.byteLength, true);
      view.setUint32(entry + 12, offset, true);
      offset += image.byteLength;
    });
    return new Blob([header, ...images], { type: "image/x-icon" });
  }

  async function generateIconSet(event) {
    if (event) event.preventDefault();
    if (statusPanel.getAttribute("aria-busy") === "true") return;
    const options = readOptions();
    const staticSvg = createSvg(options, false);
    const animatedSvg = createSvg(options, true);
    clearDownloadUrls();
    errorMessage.hidden = true;
    generateButton.disabled = true;
    monogramInput.disabled = true;
    accentInput.disabled = true;
    shapeInput.disabled = true;
    statusPanel.setAttribute("aria-busy", "true");
    setProgress(0, "Preparing icon files…");
    setDownloadLink(animatedSvgLink, svgObjectUrl(animatedSvg), "writeflow-animated.svg");
    downloadUrls.push(animatedSvgLink.href);
    setDownloadLink(staticSvgLink, svgObjectUrl(staticSvg), "writeflow-icon.svg");
    downloadUrls.push(staticSvgLink.href);
    disableDownloadLink(icoLink);
    pngBlobs.clear();

    try {
      for (let index = 0; index < uniqueSizes.length; index += 1) {
        const size = uniqueSizes[index];
        const totalSteps = uniqueSizes.length + 1;
        setProgress((index / totalSteps) * 100, `Rendering ${size}px PNG (${index + 1} of ${uniqueSizes.length})…`);
        await new Promise((resolve) => requestAnimationFrame(resolve));
        const blob = await renderPng(staticSvg, size);
        pngBlobs.set(size, blob);
        const url = URL.createObjectURL(blob);
        downloadUrls.push(url);
        previewLinks.get(size).forEach((link) => {
          setDownloadLink(link, url, `writeflow-${size}.png`);
          link.querySelector("img").src = url;
        });
        setProgress(((index + 1) / totalSteps) * 100, `Rendered ${size}px PNG`);
      }
      setProgress((uniqueSizes.length / (uniqueSizes.length + 1)) * 100, "Building Windows icon file…");
      const icoBlob = await createWindowsIco();
      const icoUrl = URL.createObjectURL(icoBlob);
      downloadUrls.push(icoUrl);
      setDownloadLink(icoLink, icoUrl, "writeflow-icon.ico");
      setProgress(100, "Icon set ready — choose a size to download.");
    } catch (error) {
      errorMessage.textContent = error.message || "Icon generation failed. Please try again.";
      errorMessage.hidden = false;
      statusLabel.textContent = "Could not finish generating icons.";
    } finally {
      statusPanel.setAttribute("aria-busy", "false");
      generateButton.disabled = false;
      monogramInput.disabled = false;
      accentInput.disabled = false;
      shapeInput.disabled = false;
    }
  }

  [monogramInput, accentInput, shapeInput].forEach((input) => {
    input.addEventListener("input", updateLivePreview);
    input.addEventListener("change", updateLivePreview);
  });
  form.addEventListener("submit", generateIconSet);
  buildPreviewCards();
  updateLivePreview();
  generateIconSet();
})();

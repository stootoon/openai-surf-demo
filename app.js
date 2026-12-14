const tileUrl = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";

const suitabilityLabels = {
  favourable: "Gentler surf",
  mixed: "Mixed conditions",
  unfavourable: "Challenging surf",
  insufficient_evidence: "Insufficient evidence",
  webcam_only: "Awaiting assessment",
};

const beachList = document.querySelector("#beaches");
const detail = document.querySelector("#detail");
const mapStatus = document.querySelector("#map-status");
const markers = new Map();
const buttons = new Map();
const analysisDate = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Europe/London",
});

function element(tag, content, className) {
  const node = document.createElement(tag);
  node.textContent = content;
  if (className) node.className = className;
  return node;
}

function statusLabel(suitability) {
  return element("span", suitabilityLabels[suitability], `status ${suitability}`);
}

function captureLabel(beach) {
  return beach.mediaType === "still" ? "Still captured" : "Clip captured";
}

function selectBeach(beach, openPopup = true) {
  for (const [id, button] of buttons) {
    button.setAttribute("aria-pressed", String(id === beach.id));
  }

  const date = beach.capturedAt || beach.analysedAt;

  const timestamp = element("p", beach.source === "openai" ? `OpenAI · ${captureLabel(beach)} ` : "Mock data · Sample analysis ", "timestamp");
  if (date) {
    const time = element("time", analysisDate.format(new Date(date)));
    time.dateTime = date;
    timestamp.append(time, " UK time");
  } else {
    timestamp.textContent = "No report from the past 24 hours.";
  }

  detail.replaceChildren(
    statusLabel(beach.suitability),
    element("h3", beach.name),
    element("p", beach.recommendation, "recommendation"),
    timestamp,
  );
  if (beach.explanation) timestamp.before(element("p", beach.explanation));
  if (beach.webcamUrl) {
    const webcam = element("a", "Watch webcam");
    webcam.href = beach.webcamUrl;
    const linkRow = element("p", "");
    linkRow.append(webcam);
    timestamp.before(linkRow);
  }
  if (beach.frame) {
    const image = document.createElement("img");
    image.className = "capture-frame";
    image.src = beach.frame;
    image.alt = `Assessed webcam view at ${beach.name}`;
    image.decoding = "async";
    image.addEventListener("error", () => image.remove());
    detail.querySelector("h3").after(image);
  }
  const otherRatings = ["intermediate", "advanced"]
    .filter((skill) => beach.skillLevels?.[skill])
    .map((skill) => `${skill[0].toUpperCase() + skill.slice(1)}: ${suitabilityLabels[beach.skillLevels[skill]]}`);
  if (otherRatings.length) timestamp.before(element("p", otherRatings.join(" · "), "timestamp"));
  if (openPopup) markers.get(beach.id)?.openPopup();
}

function showMapMessage(message) {
  mapStatus.textContent = message;
  mapStatus.hidden = false;
}

// Place close pins on a pixel grid so their click targets remain distinct.
function spacePins(points, gap) {
  const placed = [];
  const fits = ([x, y]) => placed.every(([px, py]) =>
    Math.abs(x - px) >= gap || Math.abs(y - py) >= gap);

  for (const point of points) {
    let position = point;
    for (let ring = 1; !fits(position); ring++) {
      const offsets = [];
      for (let x = -ring; x <= ring; x++) {
        for (let y = -ring; y <= ring; y++) {
          if (Math.max(Math.abs(x), Math.abs(y)) === ring) offsets.push([x, y]);
        }
      }
      offsets.sort(([ax, ay], [bx, by]) => ax * ax + ay * ay - bx * bx - by * by);
      const free = offsets.map(([x, y]) => [point[0] + x * gap, point[1] + y * gap]).find(fits);
      if (free) position = free;
    }
    placed.push(position);
  }
  return placed;
}

function renderMap(beaches) {
  if (!window.L) {
    document.querySelector("#map").hidden = true;
    showMapMessage("Map unavailable. Choose a beach to see its recommendation.");
    return;
  }

  const map = L.map("map", { scrollWheelZoom: false });
  L.tileLayer(tileUrl, {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
  }).on("tileerror", () => {
    showMapMessage("Some map tiles could not load. Beach markers and details are still available.");
  }).addTo(map);

  const pinSize = 34;
  const pins = L.layerGroup().addTo(map);
  const leaders = L.layerGroup().addTo(map);
  for (const beach of beaches) {
    const icon = L.divIcon({
      className: `beach-marker ${beach.suitability}`,
      iconSize: [pinSize, pinSize],
      iconAnchor: [pinSize / 2, pinSize / 2],
      popupAnchor: [0, -19],
    });
    const marker = L.marker(beach.coordinates, {
      icon,
      title: `${beach.name} · ${suitabilityLabels[beach.suitability]}`,
    });
    const popup = element("div", "");
    const live = beach.source === "openai";
    const date = beach.capturedAt || beach.analysedAt;
    popup.append(
      element("strong", beach.name),
      element("p", live ? `OpenAI · ${beach.recommendation}` : beach.recommendation),
    );
    if (beach.explanation) popup.append(element("p", beach.explanation));
    if (date) popup.append(element("small", `${live ? captureLabel(beach) : "Sample analysis"} · ${analysisDate.format(new Date(date))} UK time`));
    marker.bindPopup(popup).on("click", () => selectBeach(beach));
    markers.set(beach.id, marker);
  }
  const regions = document.querySelector("#region");
  let local = [];
  const positionPins = () => {
    leaders.clearLayers();
    const points = local.map((beach) => {
      const point = map.project(beach.coordinates);
      return [point.x, point.y];
    });
    spacePins(points, pinSize + 6).forEach((position, index) => {
      const beach = local[index];
      const coordinates = position === points[index] ? beach.coordinates : map.unproject(position);
      markers.get(beach.id).setLatLng(coordinates);
      if (position !== points[index]) {
        L.polyline([beach.coordinates, coordinates], {
          interactive: false, color: "#334c59", weight: 2, opacity: 0.8,
        }).addTo(leaders);
      }
    });
  };
  const centerRegion = () => {
    local = beaches.filter((beach) => (beach.region || "Cornwall") === regions.value);
    map.closePopup();
    pins.clearLayers();
    map.fitBounds(local.map((beach) => beach.coordinates), { padding: [60, 60], maxZoom: 11 });
    positionPins();
    local.forEach((beach) => pins.addLayer(markers.get(beach.id)));
  };
  map.on("zoomend", positionPins);
  regions.addEventListener("change", centerRegion);
  centerRegion();
}

// NOAA approximate solar position. Use Fistral's coordinates as the UK daylight reference.
function cornwallIsDark(now = new Date()) {
  const radians = Math.PI / 180;
  const latitude = 50.4186 * radians;
  const longitude = -5.1004;
  const year = now.getUTCFullYear();
  const yearStart = Date.UTC(year, 0, 1);
  const yearLength = Date.UTC(year + 1, 0, 1) - yearStart;
  const angle = 2 * Math.PI * (now.getTime() - yearStart - 43200000) / yearLength;
  const equationOfTime = 229.18 * (0.000075 + 0.001868 * Math.cos(angle)
    - 0.032077 * Math.sin(angle) - 0.014615 * Math.cos(2 * angle)
    - 0.040849 * Math.sin(2 * angle));
  const declination = 0.006918 - 0.399912 * Math.cos(angle) + 0.070257 * Math.sin(angle)
    - 0.006758 * Math.cos(2 * angle) + 0.000907 * Math.sin(2 * angle)
    - 0.002697 * Math.cos(3 * angle) + 0.00148 * Math.sin(3 * angle);
  const utcMinutes = now.getUTCHours() * 60 + now.getUTCMinutes() + now.getUTCSeconds() / 60;
  const hourAngle = ((utcMinutes + equationOfTime + 4 * longitude) / 4 - 180) * radians;
  const cosZenith = Math.sin(latitude) * Math.sin(declination)
    + Math.cos(latitude) * Math.cos(declination) * Math.cos(hourAngle);
  return cosZenith < Math.cos(90.833 * radians);
}

async function loadRecommendations() {
  const response = await fetch("./recommendations.json", { cache: "no-cache" });
  if (!response.ok) throw new Error(`Recommendations returned HTTP ${response.status}`);
  const reports = await response.json();
  const cutoff = Date.now() - 24 * 60 * 60 * 1000;
  const beaches = reports.beaches.flatMap((beach) => {
    if (beach.source === "openai" && Date.parse(beach.capturedAt) >= cutoff) return [beach];
    if (!beach.webcamUrl) return [];
    return [{
      id: beach.id, name: beach.name, region: beach.region, coordinates: beach.coordinates,
      webcamUrl: beach.webcamUrl, suitability: "webcam_only",
      recommendation: beach.source === "pending" ? "First assessment pending" : "Watch the surf",
      explanation: "",
    }];
  });
  const regions = document.querySelector("#region");
  const dataStatus = document.querySelector("#data-status");
  if (!beaches.length) {
    dataStatus.textContent = "No recent reports";
    regions.disabled = true;
    document.querySelector("#map").hidden = true;
    showMapMessage("No webcam reports from the past 24 hours.");
    detail.replaceChildren();
    return;
  }
  const availableRegions = new Set(beaches.map((beach) => beach.region || "Cornwall"));
  for (const region of availableRegions) {
    regions.append(new Option(region, region));
  }
  const defaultRegion = cornwallIsDark() ? "California" : "Cornwall";
  if (availableRegions.has(defaultRegion)) regions.value = defaultRegion;
  regions.addEventListener("change", () => {
    const visible = beaches.filter((beach) => (beach.region || "Cornwall") === regions.value);
    for (const beach of beaches) buttons.get(beach.id).parentElement.hidden = !visible.includes(beach);
    dataStatus.textContent = visible.some((beach) => beach.source === "openai")
      ? "OpenAI surf reports" : "Webcams";
    selectBeach(visible[0], false);
  });

  for (const beach of beaches) {
    const button = element("button", beach.name);
    button.type = "button";
    button.className = "beach-button";
    button.append(statusLabel(beach.suitability));
    button.addEventListener("click", () => selectBeach(beach));
    const item = element("li", "");
    item.append(button);
    beachList.append(item);
    buttons.set(beach.id, button);
  }
  for (const suitability of Object.keys(suitabilityLabels)) {
    if (suitability === "webcam_only" && !beaches.some((beach) => beach.suitability === suitability)) continue;
    const item = element("li", "");
    item.append(statusLabel(suitability));
    document.querySelector("#legend").append(item);
  }
  renderMap(beaches);
  regions.dispatchEvent(new Event("change"));
}

loadRecommendations().catch((error) => {
  console.error(error);
  document.querySelector("#map").hidden = true;
  showMapMessage("Recommendations are unavailable. Try reloading the page.");
  detail.replaceChildren();
});

const tileUrl = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";

const suitabilityLabels = {
  favourable: "Gentler surf",
  mixed: "Mixed conditions",
  unfavourable: "Challenging surf",
  insufficient_evidence: "Insufficient evidence",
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

function selectBeach(beach, openPopup = true) {
  for (const [id, button] of buttons) {
    button.setAttribute("aria-pressed", String(id === beach.id));
  }

  const date = beach.capturedAt || beach.analysedAt;

  const timestamp = element("p", beach.source === "openai" ? "OpenAI · Clip captured " : "Mock data · Sample analysis ", "timestamp");
  if (date) {
    const time = element("time", analysisDate.format(new Date(date)));
    time.dateTime = date;
    timestamp.append(time, " UK time");
  } else {
    timestamp.textContent = "Awaiting first assessment";
  }

  detail.replaceChildren(
    statusLabel(beach.suitability),
    element("h3", beach.name),
    element("p", beach.recommendation, "recommendation"),
    element("p", beach.explanation),
    timestamp,
  );
  if (beach.frame) {
    const image = document.createElement("img");
    image.className = "capture-frame";
    image.src = beach.frame;
    image.alt = `Webcam frame from the assessed clip at ${beach.name}`;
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

  for (const beach of beaches) {
    const icon = L.divIcon({
      className: `beach-marker ${beach.suitability}`,
      iconSize: [34, 34],
      iconAnchor: [17, 17],
      popupAnchor: [0, -19],
    });
    const marker = L.marker(beach.coordinates, {
      icon,
      title: `${beach.name} · ${suitabilityLabels[beach.suitability]}`,
    }).addTo(map);
    const popup = element("div", "");
    const live = beach.source === "openai";
    const date = beach.capturedAt || beach.analysedAt;
    popup.append(
      element("strong", beach.name),
      element("p", beach.source === "pending" ? beach.recommendation : `${live ? "OpenAI" : "Mock recommendation"} · ${beach.recommendation}`),
      element("p", beach.explanation),

    );
    if (date) popup.append(element("small", `${live ? "Clip captured" : "Sample analysis"} · ${analysisDate.format(new Date(date))} UK time`));
    marker.bindPopup(popup).on("click", () => selectBeach(beach));
    markers.set(beach.id, marker);
  }
  const regions = document.querySelector("#region");
  const centerRegion = () => {
    const local = beaches.filter((beach) => (beach.region || "Cornwall") === regions.value);
    map.closePopup();
    map.fitBounds(local.map((beach) => beach.coordinates), { padding: [42, 42], maxZoom: 11 });
  };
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
  const { beaches } = await response.json();
  if (!beaches.length) throw new Error("No beach recommendations available");

  const regions = document.querySelector("#region");
  const availableRegions = new Set(beaches.map((beach) => beach.region || "Cornwall"));
  for (const region of availableRegions) {
    regions.append(new Option(region, region));
  }
  const defaultRegion = cornwallIsDark() ? "California" : "Cornwall";
  if (availableRegions.has(defaultRegion)) regions.value = defaultRegion;
  regions.addEventListener("change", () => {
    const visible = beaches.filter((beach) => (beach.region || "Cornwall") === regions.value);
    for (const beach of beaches) buttons.get(beach.id).parentElement.hidden = !visible.includes(beach);
    const sources = new Set(visible.map((beach) => beach.source || "mock"));
    const labels = [];
    if (sources.has("openai")) labels.push("OpenAI clip analyses");
    if (sources.has("mock")) labels.push("Mock data");
    if (sources.has("pending")) labels.push("Awaiting clips");
    document.querySelector("#data-status").textContent = labels.join(" · ");
    selectBeach(visible.find((beach) => beach.source === "openai") || visible[0], false);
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

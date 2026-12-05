// Enter an approved HTTPS referral URL here when one is available.
const affiliateUrl = "";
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

if (affiliateUrl.startsWith("https://")) {
  const link = document.querySelector("#viso-link");
  link.href = affiliateUrl;
  link.rel = "sponsored";
  document.querySelector("#affiliate-disclosure").hidden = false;
}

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
  const time = element("time", analysisDate.format(new Date(date)));
  time.dateTime = date;
  const timestamp = element("p", beach.source === "viso" ? "Viso.ai · Webcam capture " : "Mock data · Sample analysis ", "timestamp");
  timestamp.append(time, " UK time");

  detail.replaceChildren(
    statusLabel(beach.suitability),
    element("h3", beach.name),
    element("p", beach.recommendation, "recommendation"),
    element("p", beach.explanation),
    timestamp,
  );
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
    const live = beach.source === "viso";
    const date = beach.capturedAt || beach.analysedAt;
    popup.append(
      element("strong", beach.name),
      element("p", `${live ? "Viso.ai" : "Mock recommendation"} · ${beach.recommendation}`),
      element("p", beach.explanation),
      element("small", `${live ? "Webcam capture" : "Sample analysis"} · ${analysisDate.format(new Date(date))} UK time`),
    );
    marker.bindPopup(popup).on("click", () => selectBeach(beach));
    markers.set(beach.id, marker);
  }
  map.fitBounds(beaches.map((beach) => beach.coordinates), { padding: [42, 42], maxZoom: 11 });
}

async function loadRecommendations() {
  const response = await fetch("./recommendations.json", { cache: "no-cache" });
  if (!response.ok) throw new Error(`Recommendations returned HTTP ${response.status}`);
  const { beaches } = await response.json();
  if (!beaches.length) throw new Error("No beach recommendations available");

  const liveCount = beaches.filter((beach) => beach.source === "viso").length;
  if (liveCount) {
    document.querySelector("#data-status").textContent = liveCount === beaches.length
      ? "Latest webcam analyses" : "Webcam analyses and mock data";
  }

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
  selectBeach(beaches[0], false);
}

loadRecommendations().catch((error) => {
  console.error(error);
  document.querySelector("#map").hidden = true;
  showMapMessage("Recommendations are unavailable. Try reloading the page.");
  detail.replaceChildren();
});

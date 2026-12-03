(() => {
  const mapElement = document.querySelector("[data-route-map]");
  const hiddenStops = document.querySelector('input[name="stops_json"]');
  if (!mapElement || !hiddenStops) return;

  const status = document.querySelector("[data-route-map-status]");
  const count = document.querySelector("[data-route-stop-count]");
  const form = mapElement.closest("form");
  const markers = [];
  let stops = [];
  let path;
  const originSelect = form.elements.origin;
  const destinationSelect = form.elements.destination;
  const hasPlaceSelectors =
    originSelect instanceof HTMLSelectElement
    && destinationSelect instanceof HTMLSelectElement;

  if (!window.L) {
    status.textContent = "The map library did not load. Check your connection and reload this page.";
    return;
  }

  const map = L.map(mapElement).setView([0.0236, 37.9062], 6);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  const sync = () => {
    hiddenStops.value = JSON.stringify(stops);
    count.textContent = `${stops.length} stop${stops.length === 1 ? "" : "s"} added`;
    markers.splice(0).forEach((marker) => map.removeLayer(marker));
    if (path) map.removeLayer(path);
    stops.forEach((stop, index) => {
      const popup = document.createElement("span");
      popup.textContent = `${index + 1}. ${stop.name}`;
      markers.push(
        L.marker([stop.latitude, stop.longitude], { title: `${index + 1}. ${stop.name}` })
          .addTo(map)
          .bindPopup(popup),
      );
    });
    if (stops.length > 1) {
      path = L.polyline(stops.map(({ latitude, longitude }) => [latitude, longitude]), {
        color: "#e4533f",
        weight: 4,
      }).addTo(map);
    }
  };

  const selectedStop = (select) => {
    const option = select.selectedOptions[0];
    if (!option?.value) return null;
    const latitude = Number(option.dataset.latitude);
    const longitude = Number(option.dataset.longitude);
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return null;
    return { name: option.value, latitude, longitude };
  };

  const syncSelectedEndpoints = () => {
    const origin = selectedStop(originSelect);
    const destination = selectedStop(destinationSelect);
    if (!origin || !destination) {
      stops = [];
      sync();
      status.textContent = "Choose both endpoints to place them on the map.";
      return;
    }

    const intermediateStops = stops.length > 1 ? stops.slice(1, -1) : [];
    stops = [origin, ...intermediateStops, destination];
    sync();
    map.fitBounds(
      [
        [origin.latitude, origin.longitude],
        [destination.latitude, destination.longitude],
      ],
      { padding: [35, 35], maxZoom: 8 },
    );
    status.textContent = "Origins and destinations are placed from the list. Click the map to add optional stops between them.";
  };

  try {
    const savedStops = JSON.parse(hiddenStops.value || "[]");
    if (Array.isArray(savedStops)) {
      stops = savedStops.filter(
        (stop) =>
          stop &&
          typeof stop.name === "string" &&
          Number.isFinite(stop.latitude) &&
          Number.isFinite(stop.longitude),
      );
    }
  } catch {
    stops = [];
    status.textContent = "Saved stop data could not be read. Add the route stops again.";
  }
  if (hasPlaceSelectors) {
    syncSelectedEndpoints();
    originSelect.addEventListener("change", syncSelectedEndpoints);
    destinationSelect.addEventListener("change", syncSelectedEndpoints);
  }
  sync();

  map.on("click", (event) => {
    if (stops.length >= 30) {
      status.textContent = "A route can contain at most 30 stops.";
      return;
    }
    if (hasPlaceSelectors && stops.length < 2) {
      status.textContent = "Choose an origin and destination before adding route stops.";
      return;
    }
    const origin = originSelect.value.trim();
    const destination = destinationSelect.value.trim();
    let suggested = "";
    if (!hasPlaceSelectors && stops.length === 0) suggested = origin;
    if (!hasPlaceSelectors && stops.length === 1) suggested = destination;
    const enteredName = window.prompt("Name this stop. Add stops in travel order.", suggested);
    if (enteredName === null) return;
    const name = enteredName.trim();
    if (!name) return;
    const newStop = {
      name,
      latitude: Number(event.latlng.lat.toFixed(6)),
      longitude: Number(event.latlng.lng.toFixed(6)),
    };
    if (hasPlaceSelectors) {
      stops.splice(stops.length - 1, 0, newStop);
    } else {
      stops.push(newStop);
    }
    sync();
    status.textContent = "Stops are ordered by the sequence you added them. Drag is not supported; clear and add again to reorder.";
  });

  document.querySelector("[data-clear-route-stops]")?.addEventListener("click", () => {
    stops = [];
    sync();
    status.textContent = "Click the map to add at least two named stops in travel order.";
  });

  form.addEventListener("submit", (event) => {
    const first = stops[0]?.name.trim().toLocaleLowerCase();
    const last = stops.at(-1)?.name.trim().toLocaleLowerCase();
    if (
      stops.length < 2 ||
      first !== form.elements.origin.value.trim().toLocaleLowerCase() ||
      last !== form.elements.destination.value.trim().toLocaleLowerCase()
    ) {
      event.preventDefault();
      status.textContent = "Add at least two stops. The first must match Origin and the last must match Destination.";
      mapElement.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  });
})();

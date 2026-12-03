(() => {
  const mapElement = document.querySelector("[data-live-trip-map]");
  if (!mapElement) return;

  const status = document.querySelector("[data-live-location-status]");
  const tripId = mapElement.dataset.tripId;
  const stops = [...document.querySelectorAll("[data-live-stop-name]")].map((element) => ({
    name: element.dataset.liveStopName,
    latitude: Number(element.dataset.latitude),
    longitude: Number(element.dataset.longitude),
  }));
  if (!window.L) {
    status.textContent = "The map library did not load. The live bus location is unavailable.";
    return;
  }

  const map = L.map(mapElement);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  const points = stops.map(({ latitude, longitude }) => [latitude, longitude]);
  L.polyline(points, { color: "#e4533f", weight: 4 }).addTo(map);
  stops.forEach((stop, index) => {
    const popup = document.createElement("span");
    popup.textContent = `${index + 1}. ${stop.name}`;
    L.circleMarker([stop.latitude, stop.longitude], { radius: 5, color: "#245c45" })
      .addTo(map)
      .bindPopup(popup);
  });
  map.fitBounds(points, { padding: [24, 24] });

  let busMarker;
  let requestPending = false;
  const refresh = async () => {
    if (requestPending) return;
    requestPending = true;
    try {
      const response = await fetch(`/api/trips/${tripId}/location`, { cache: "no-store" });
      if (!response.ok) throw new Error(`Location request failed (${response.status}).`);
      const location = await response.json();
      if (!location.is_sharing || location.stale) {
        busMarker?.remove();
        busMarker = undefined;
        status.textContent = location.stale && location.age_seconds
          ? `Last location is ${Math.floor(location.age_seconds / 60)} minutes old; waiting for a fresh update.`
          : "The operator is not currently sharing this trip's location.";
      } else {
        const point = [location.latitude, location.longitude];
        const popup = document.createElement("span");
        popup.textContent = `Bus location · updated ${location.age_seconds} seconds ago`;
        if (busMarker) busMarker.setLatLng(point).setPopupContent(popup);
        else busMarker = L.circleMarker(point, { radius: 10, color: "#e4533f", fillColor: "#e4533f", fillOpacity: 0.9 }).addTo(map);
        busMarker.bindPopup(popup);
        status.textContent = `Live location updated ${location.age_seconds} seconds ago.`;
      }
    } catch (error) {
      status.textContent = `Could not refresh the live location: ${error.message}`;
    } finally {
      requestPending = false;
    }
  };
  refresh();
  window.setInterval(refresh, 15000);
})();

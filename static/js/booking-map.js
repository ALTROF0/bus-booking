(() => {
  const mapElement = document.querySelector("[data-booking-stop-map]");
  if (!mapElement) return;

  const pickup = document.querySelector("[data-pickup-stop]");
  const dropoff = document.querySelector("[data-dropoff-stop]");
  const status = document.querySelector("[data-booking-map-status]");
  const modeButtons = [...document.querySelectorAll("[data-map-mode]")];
  const stops = [...document.querySelectorAll("[data-route-stop-id]")].map((element, index) => ({
    id: element.dataset.routeStopId,
    name: element.dataset.stopName,
    sequence: index,
    latitude: Number(element.dataset.latitude),
    longitude: Number(element.dataset.longitude),
  }));
  let mode = "pickup";

  if (!window.L) {
    status.textContent = "The map did not load. Use the saved-stop lists below to select your places.";
    return;
  }

  const map = L.map(mapElement);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  const selectStop = (stop) => {
    const target = mode === "pickup" ? pickup : dropoff;
    target.value = stop.id;
    status.textContent = `${mode === "pickup" ? "Pickup" : "Drop-off"}: ${stop.name}`;
    validateOrder();
  };

  stops.forEach((stop) => {
    const popup = document.createElement("span");
    popup.textContent = `${stop.sequence + 1}. ${stop.name}`;
    L.marker([stop.latitude, stop.longitude], { title: popup.textContent })
      .addTo(map)
      .bindPopup(popup)
      .on("click", () => selectStop(stop));
  });
  map.fitBounds(stops.map(({ latitude, longitude }) => [latitude, longitude]), { padding: [24, 24] });

  const validateOrder = () => {
    const pickupIndex = pickup.selectedIndex - 1;
    const dropoffIndex = dropoff.selectedIndex - 1;
    if (pickup.value && dropoff.value && pickupIndex >= dropoffIndex) {
      status.textContent = "Drop-off must be later on the route than pickup.";
      return false;
    }
    return true;
  };

  modeButtons.forEach((button) => {
    button.addEventListener("click", () => {
      mode = button.dataset.mapMode;
      modeButtons.forEach((item) => {
        item.classList.toggle("is-selected", item === button);
        item.classList.toggle("button-soft", item === button);
        item.classList.toggle("button-outline", item !== button);
      });
      status.textContent = `Choose a saved ${mode} stop on the map.`;
    });
  });
  pickup.addEventListener("change", validateOrder);
  dropoff.addEventListener("change", validateOrder);

  mapElement.closest("form").addEventListener("submit", (event) => {
    if (!pickup.value || !dropoff.value || !validateOrder()) {
      event.preventDefault();
      status.textContent = "Choose a pickup stop and a later drop-off stop.";
      mapElement.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  });
})();

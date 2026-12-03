(() => {
  const start = document.querySelector("[data-start-tracking]");
  const stop = document.querySelector("[data-stop-tracking]");
  const tokenInput = document.querySelector("[data-tracking-csrf]");
  const status = document.querySelector("[data-tracking-status]");
  if (!start || !stop || !tokenInput || !status) return;

  const tripId = start.dataset.tripId;
  let watchId;
  let lastSentAt = 0;
  let sending = false;

  const postLocation = async (payload) => {
    const response = await fetch(`/operator/trips/${tripId}/location`, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": tokenInput.value,
      },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || `Location update failed (${response.status}).`);
    return result;
  };

  const onPosition = async (position) => {
    if (sending || Date.now() - lastSentAt < 10000) return;
    sending = true;
    try {
      await postLocation({
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        accuracy: position.coords.accuracy,
      });
      lastSentAt = Date.now();
      status.textContent = "Live GPS is being shared with passengers.";
    } catch (error) {
      status.textContent = error.message;
    } finally {
      sending = false;
    }
  };

  start.addEventListener("click", () => {
    if (!navigator.geolocation) {
      status.textContent = "This device does not provide browser geolocation.";
      return;
    }
    if (watchId !== undefined) return;
    status.textContent = "Requesting this device's location permission…";
    watchId = navigator.geolocation.watchPosition(
      onPosition,
      (error) => {
        status.textContent = error.message || "Location permission or GPS is unavailable.";
        watchId = undefined;
        start.disabled = false;
        stop.disabled = true;
      },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 },
    );
    start.disabled = true;
    stop.disabled = false;
  });

  stop.addEventListener("click", async () => {
    if (watchId !== undefined) navigator.geolocation.clearWatch(watchId);
    watchId = undefined;
    start.disabled = false;
    stop.disabled = true;
    try {
      await postLocation({ is_sharing: false });
      status.textContent = "Live GPS sharing stopped.";
    } catch (error) {
      status.textContent = error.message;
    }
  });
})();

(() => {
  const capacityInput = document.querySelector("#seat-capacity");
  const seatMap = document.querySelector("#new-bus-seat-map");
  const seatCount = document.querySelector("#seat-preview-count");

  const renderSeatPreview = () => {
    if (!capacityInput || !seatMap || !seatCount) return;
    const capacity = Math.max(0, Math.min(100, Number.parseInt(capacityInput.value, 10) || 0));
    seatMap.replaceChildren();
    for (let seatNumber = 1; seatNumber <= capacity; seatNumber += 1) {
      if (seatNumber > 1 && (seatNumber - 1) % 2 === 0) {
        const aisle = document.createElement("span");
        aisle.className = "seat-aisle";
        aisle.setAttribute("aria-hidden", "true");
        seatMap.append(aisle);
      }
      const seat = document.createElement("span");
      seat.className = "seat-preview";
      seat.textContent = String(seatNumber);
      seatMap.append(seat);
    }
    seatCount.textContent = `${capacity} seat${capacity === 1 ? "" : "s"}`;
  };

  capacityInput?.addEventListener("input", renderSeatPreview);
  renderSeatPreview();

  const imageInput = document.querySelector("#vehicle-image-input");
  const imagePreview = document.querySelector("#vehicle-image-preview");
  const imageNote = document.querySelector("#vehicle-image-note");
  const imageError = document.querySelector("#vehicle-image-error");
  const initialPreview = imagePreview?.src;
  const initialAlt = imagePreview?.alt;
  const initialNote = imageNote?.textContent;
  imageInput?.addEventListener("change", () => {
    const file = imageInput.files?.[0];
    if (!file) {
      if (initialPreview && imagePreview) imagePreview.src = initialPreview;
      if (initialAlt && imagePreview) imagePreview.alt = initialAlt;
      if (imageNote) imageNote.textContent = initialNote || "";
      if (imageError) imageError.textContent = "";
      return;
    }
    if (!imagePreview) return;
    const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
    const recognizedType = allowedTypes.includes(file.type)
      || (!file.type && /\.(jpe?g|png|webp)$/i.test(file.name));
    if (!recognizedType || file.size > 5 * 1024 * 1024) {
      imageInput.value = "";
      if (initialPreview) imagePreview.src = initialPreview;
      if (initialAlt) imagePreview.alt = initialAlt;
      if (imageNote) imageNote.textContent = initialNote || "";
      if (imageError) {
        imageError.textContent = !recognizedType
          ? "Choose a JPG, PNG, or WebP image."
          : "Choose an image that is 5 MB or smaller.";
      }
      return;
    }
    if (imageError) imageError.textContent = "";
    const reader = new FileReader();
    reader.addEventListener("load", () => {
      if (typeof reader.result !== "string") return;
      imagePreview.src = reader.result;
      imagePreview.alt = "Selected vehicle image preview; save the form to use this image.";
      if (imageNote) imageNote.textContent = "Selected preview — save the form to attach this photo to the bus.";
    });
    reader.addEventListener("error", () => {
      imageInput.value = "";
      if (initialPreview) imagePreview.src = initialPreview;
      if (initialAlt) imagePreview.alt = initialAlt;
      if (imageNote) imageNote.textContent = initialNote || "";
      if (imageError) imageError.textContent = "The selected image could not be previewed. Choose another file.";
    });
    reader.readAsDataURL(file);
  });
})();

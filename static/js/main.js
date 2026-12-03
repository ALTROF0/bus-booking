document.addEventListener("DOMContentLoaded", () => {
  const backdrop = document.querySelector(".ambient-photo");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (backdrop && !reducedMotion) {
    let frame = 0;
    window.addEventListener("pointermove", (event) => {
      if (frame) window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(() => {
        const x = ((event.clientX / window.innerWidth) - 0.5) * -10;
        const y = ((event.clientY / window.innerHeight) - 0.5) * -10;
        backdrop.style.transform = `translate3d(${x}px, ${y}px, 0) scale(1.03)`;
        frame = 0;
      });
    }, { passive: true });
  }

  const toggle = document.querySelector(".nav-toggle");
  const navigation = document.querySelector("#primary-nav");

  if (toggle && navigation) {
    toggle.addEventListener("click", () => {
      const isOpen = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!isOpen));
      navigation.classList.toggle("is-open", !isOpen);
    });

    navigation.addEventListener("click", (event) => {
      if (event.target instanceof HTMLAnchorElement && window.innerWidth <= 700) {
        toggle.setAttribute("aria-expanded", "false");
        navigation.classList.remove("is-open");
      }
    });
  }

  const sidebarToggle = document.querySelector(".sidebar-toggle");
  const sidebar = document.querySelector("#app-sidebar");
  const sidebarScrim = document.querySelector("[data-sidebar-close]");
  const mobileSidebar = window.matchMedia("(max-width: 700px)");
  const sidebarPreference = "matwana-sidebar-collapsed";
  const accentColors = [
    "#d3ef83",
    "#88e0c2",
    "#8dd5ff",
    "#d6b3ff",
    "#ffb0ca",
    "#ffd27d",
    "#a6e3ff",
  ];
  for (let index = accentColors.length - 1; index > 0; index -= 1) {
    const randomIndex = Math.floor(Math.random() * (index + 1));
    [accentColors[index], accentColors[randomIndex]] = [
      accentColors[randomIndex],
      accentColors[index],
    ];
  }
  document.querySelectorAll(".nav-links > a:not(.button)")
    .forEach((item, index) => {
      item.style.setProperty(
        "--sidebar-accent",
        accentColors[index % accentColors.length],
      );
    });

  if (sidebarToggle && sidebar) {
    sidebar.querySelectorAll(".sidebar-links > a, .sidebar-logout button")
      .forEach((item, index) => {
        item.style.setProperty(
          "--sidebar-accent",
          accentColors[index % accentColors.length],
        );
      });

    const setExpanded = (expanded) => {
      sidebarToggle.setAttribute("aria-expanded", String(expanded));
      sidebarToggle.setAttribute(
        "aria-label",
        expanded ? "Collapse navigation sidebar" : "Expand navigation sidebar",
      );
      sidebarToggle.title = expanded
        ? "Collapse navigation sidebar"
        : "Expand navigation sidebar";
      sidebarToggle.querySelector("span").textContent = expanded ? "‹" : "›";
    };

    if (mobileSidebar.matches) {
      document.body.classList.remove("sidebar-collapsed");
      setExpanded(false);
    } else {
      document.body.classList.toggle(
        "sidebar-collapsed",
        window.localStorage.getItem(sidebarPreference) === "true",
      );
      setExpanded(!document.body.classList.contains("sidebar-collapsed"));
    }

    const closeMobileSidebar = () => {
      document.body.classList.remove("sidebar-open");
      setExpanded(false);
    };

    sidebarToggle.addEventListener("click", () => {
      if (mobileSidebar.matches) {
        const isOpen = document.body.classList.toggle("sidebar-open");
        setExpanded(isOpen);
        return;
      }

      const isCollapsed = document.body.classList.toggle("sidebar-collapsed");
      window.localStorage.setItem(sidebarPreference, String(isCollapsed));
      setExpanded(!isCollapsed);
    });

    sidebarScrim?.addEventListener("click", closeMobileSidebar);
    sidebar.addEventListener("click", (event) => {
      if (
        mobileSidebar.matches
        && event.target instanceof Element
        && event.target.closest("a")
      ) {
        closeMobileSidebar();
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && document.body.classList.contains("sidebar-open")) {
        closeMobileSidebar();
      }
    });
    mobileSidebar.addEventListener("change", (event) => {
      document.body.classList.remove("sidebar-open", "sidebar-collapsed");
      if (event.matches) {
        setExpanded(false);
      } else {
        const isCollapsed = window.localStorage.getItem(sidebarPreference) === "true";
        document.body.classList.toggle("sidebar-collapsed", isCollapsed);
        setExpanded(!isCollapsed);
      }
    });
  }

  const topbarToggle = document.querySelector(".topbar-toggle");
  const topbarPreference = "matwana-topbar-collapsed";
  if (topbarToggle) {
    const setTopbarCollapsed = (collapsed) => {
      document.body.classList.toggle("topbar-collapsed", collapsed);
      topbarToggle.setAttribute("aria-expanded", String(!collapsed));
      topbarToggle.setAttribute(
        "aria-label",
        collapsed ? "Expand top navigation bar" : "Collapse top navigation bar",
      );
      topbarToggle.title = collapsed
        ? "Expand top navigation bar"
        : "Collapse top navigation bar";
      topbarToggle.querySelector("span").textContent = collapsed ? "⌄" : "⌃";
    };

    setTopbarCollapsed(window.localStorage.getItem(topbarPreference) === "true");
    topbarToggle.addEventListener("click", () => {
      const collapsed = !document.body.classList.contains("topbar-collapsed");
      window.localStorage.setItem(topbarPreference, String(collapsed));
      setTopbarCollapsed(collapsed);
    });
  }

  document.querySelectorAll(".flash-close").forEach((button) => {
    button.addEventListener("click", () => button.closest(".flash")?.remove());
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.getAttribute("data-confirm") || "Continue?")) {
        event.preventDefault();
      }
    });
  });
});

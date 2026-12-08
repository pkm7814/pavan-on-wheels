// Menu toggle, journey filters, photo viewer, admin link. No tracking, no cookies.
(function () {
  document.addEventListener("DOMContentLoaded", () => {
    // mobile menu
    const toggle = document.querySelector(".nav-toggle");
    if (toggle) toggle.addEventListener("click", () => {
      const open = document.body.classList.toggle("nav-open");
      toggle.setAttribute("aria-expanded", String(open));
    });

    // header gets a background once you scroll past the hero
    const bar = document.querySelector(".topbar.over-hero");
    if (bar) {
      const onScroll = () => bar.classList.toggle("scrolled", window.scrollY > 40);
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }

    // journey filters (All / India / Abroad)
    document.querySelectorAll(".filters .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const f = chip.dataset.filter;
        document.querySelectorAll(".filters .chip").forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
        document.querySelectorAll(".j-grid .j-card").forEach((card) => {
          card.hidden = !(f === "all" || card.dataset.region === f);
        });
        document.dispatchEvent(new CustomEvent("journey-filter", { detail: f }));
      });
    });

    // admin link (this device only — editing itself needs GitHub sign-in)
    const adminOn = () => { try { return localStorage.getItem("site-admin") === "1"; } catch (e) { return false; } };
    const showAdmin = () => {
      document.querySelectorAll(".admin-link").forEach((a) => { a.hidden = !adminOn(); });
      const st = document.querySelector(".admin-state");
      if (st) st.textContent = adminOn() ? "Admin link is shown on this device." : "Admin link is hidden on this device.";
    };
    document.querySelectorAll("[data-admin-link]").forEach((b) => b.addEventListener("click", () => {
      try { if (b.dataset.adminLink === "on") localStorage.setItem("site-admin", "1"); else localStorage.removeItem("site-admin"); } catch (e) {}
      showAdmin();
    }));
    showAdmin();

    // photo viewer: click to enlarge, ← → or swipe to browse, Esc to close
    const dlg = document.querySelector("dialog.lightbox");
    if (!dlg || typeof dlg.showModal !== "function") return;
    const img = dlg.querySelector("img"), cap = dlg.querySelector("figcaption");
    let items = [], index = 0;
    const show = (i) => {
      index = (i + items.length) % items.length;
      const a = items[index];
      img.src = a.getAttribute("href");
      img.alt = a.querySelector("img").alt;
      cap.textContent = (a.dataset.caption || "") + (items.length > 1 ? `  ·  ${index + 1} / ${items.length}` : "");
      dlg.querySelector(".lb-prev").hidden = dlg.querySelector(".lb-next").hidden = items.length < 2;
    };
    document.querySelectorAll("a.lb-item").forEach((a) => a.addEventListener("click", (e) => {
      e.preventDefault();
      items = Array.from(document.querySelectorAll(`a.lb-item[data-group="${a.dataset.group}"]`));
      show(items.indexOf(a));
      dlg.showModal();
    }));
    dlg.querySelector(".lb-close").addEventListener("click", () => dlg.close());
    dlg.querySelector(".lb-prev").addEventListener("click", () => show(index - 1));
    dlg.querySelector(".lb-next").addEventListener("click", () => show(index + 1));
    dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener("close", () => img.removeAttribute("src"));
    document.addEventListener("keydown", (e) => {
      if (!dlg.open) return;
      if (e.key === "ArrowLeft") show(index - 1);
      if (e.key === "ArrowRight") show(index + 1);
    });
    let x0 = null;
    dlg.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; }, { passive: true });
    dlg.addEventListener("touchend", (e) => {
      if (x0 === null) return;
      const dx = e.changedTouches[0].clientX - x0;
      if (Math.abs(dx) > 50) show(index + (dx < 0 ? 1 : -1));
      x0 = null;
    });
  });
})();

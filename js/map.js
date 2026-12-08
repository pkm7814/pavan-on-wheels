// "Pins on the map": every journey with a lat/lng. Tiles © OpenStreetMap contributors.
(function () {
  document.addEventListener("DOMContentLoaded", () => {
    if (typeof L === "undefined") return;
    const base = (document.querySelector("link[rel=stylesheet][href*='css/style.css']").getAttribute("href") || "").replace(/css\/style\.css(\?.*)?$/, "");
    document.querySelectorAll("[data-map]").forEach((el) => {
      const dataEl = el.nextElementSibling;
      let pts = [];
      try { pts = JSON.parse(dataEl.textContent); } catch (e) { return; }
      if (!pts.length) { el.hidden = true; return; }
      const map = L.map(el, { scrollWheelZoom: false, worldCopyJump: true });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map);
      const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
      const markers = pts.map((p) => {
        const icon = L.divIcon({ className: "pin pin-" + p.r, html: "<span></span>", iconSize: [22, 22], iconAnchor: [11, 11] });
        const m = L.marker([p.lat, p.lng], { icon, title: p.t, keyboard: true }).addTo(map);
        const url = base.replace(/\/$/, "") + p.u;
        m.bindPopup(`<strong>${esc(p.t)}</strong><br><span>${esc(p.a)} · ${esc(p.d)}</span><br><a href="${esc(url)}">Open photos →</a>`);
        m._region = p.r;
        return m;
      });
      const fit = (list) => {
        const b = L.latLngBounds(list.map((m) => m.getLatLng()));
        map.fitBounds(b, { padding: [40, 40], maxZoom: 7 });
      };
      fit(markers);
      document.addEventListener("journey-filter", (e) => {
        const f = e.detail, shown = [];
        markers.forEach((m) => {
          const on = f === "all" || m._region === f;
          if (on) { m.addTo(map); shown.push(m); } else { map.removeLayer(m); }
        });
        if (shown.length) fit(shown);
      });
    });
  });
})();

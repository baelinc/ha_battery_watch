/* Sidebar panel wrapper: shows the house dashboard full-size inside Home Assistant. */
class HouseDashboardPanel extends HTMLElement {
  set hass(h) { this._hass = h; }
  set narrow(n) { this._narrow = n; if (this._btn) this._btn.style.display = n ? "block" : "none"; }
  connectedCallback() {
    if (this._ready) return;
    this._ready = true;
    this.style.cssText = "display:block;position:relative;width:100%;height:100vh;background:#05070d";
    const f = document.createElement("iframe");
    f.src = "/battery_watch/dashboard/index.html";
    f.style.cssText = "border:0;width:100%;height:100%;display:block";
    f.setAttribute("allow", "fullscreen");
    const b = document.createElement("button");
    b.textContent = "\u2630";
    b.setAttribute("aria-label", "Open menu");
    b.style.cssText = "position:absolute;left:6px;top:6px;width:34px;height:34px;border-radius:50%;border:0;" +
      "background:rgba(255,255,255,.12);color:#fff;font-size:16px;opacity:.5;z-index:5;display:" + (this._narrow ? "block" : "none");
    b.onclick = () => this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    this._btn = b;
    this.append(f, b);
  }
}
customElements.define("house-dashboard-panel", HouseDashboardPanel);

/* Frank Energie Insights: invoices card. Lists invoices like the Frank app (featured, upcoming, older by year)
   and opens or downloads the PDF through Home Assistant (signed, short-lived link). */
const NL = new Intl.NumberFormat("nl-NL", { style: "currency", currency: "EUR" });
const DATE = new Intl.DateTimeFormat("nl-NL", { day: "numeric", month: "long", year: "numeric" });

class FrankInvoicesCard extends HTMLElement {
  setConfig(config) {
    if (!config.entity) throw new Error("Set `entity` to the 'Number of invoices' sensor");
    this._config = config;
    this._busy = new Set();
    this._error = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  set hass(hass) {
    this._hass = hass;
    const st = hass.states[this._config.entity];
    const sig = st ? st.last_updated + st.state : "none";
    if (sig !== this._sig) {
      this._sig = sig;
      this._render();
    }
  }

  getCardSize() { return 8; }
  static getStubConfig(hass) {
    const e = Object.keys(hass.states).find((k) => k.startsWith("sensor.") && hass.states[k].attributes.invoices);
    return { entity: e || "sensor.frank_insights_number_of_invoices" };
  }

  _data() {
    const st = this._hass.states[this._config.entity];
    if (!st || !st.attributes.invoices) return null;
    const a = st.attributes;
    const list = a.invoices.map((i) => ({ ...i, credit: typeof i.total === "number" && i.total < 0 }));
    list.sort((x, y) => String(y.date).localeCompare(String(x.date)));
    return { entry: a.entry_id, list, current: a.current_id, upcoming: a.upcoming_id };
  }

  async _open(id, download) {
    const d = this._data();
    const path = id === "ALL"
      ? `/api/frank_energie_insights/invoices_zip/${d.entry}`
      : `/api/frank_energie_insights/invoice/${d.entry}/${id}` + (download ? "?download=1" : "");
    this._busy.add(id + download); this._error = null; this._render();
    try {
      const { path: signed } = await this._hass.callWS({ type: "auth/sign_path", path, expires: 120 });
      if (download) {
        const a = document.createElement("a");
        a.href = signed; a.download = ""; document.body.appendChild(a); a.click(); a.remove();
      } else {
        window.open(signed, "_blank", "noopener");
      }
    } catch (e) {
      this._error = "Openen mislukt: " + (e.message || e);
    } finally {
      setTimeout(() => { this._busy.delete(id + download); this._render(); }, id === "ALL" ? 4000 : 1200);
    }
  }

  _row(i) {
    const date = i.date ? DATE.format(new Date(i.date)) : "";
    const b = (dl, icon, label) => `<button class="ic" data-id="${i.id}" data-dl="${dl}" title="${label}" ${this._busy.has(i.id + dl) ? "disabled" : ""}><ha-icon icon="${icon}"></ha-icon></button>`;
    return `<div class="row">
      <div class="info"><div class="t">${i.period || "Factuur"}</div><div class="s">${date}${i.downloaded ? '<ha-icon class="ok" icon="mdi:check-circle-outline" title="Gedownload"></ha-icon>' : i.cached ? '<ha-icon class="ok cached" icon="mdi:database-check-outline" title="Staat klaar in Home Assistant"></ha-icon>' : ""}${i.credit ? '<span class="chip">Kortingsfactuur</span>' : ""}</div></div>
      <div class="amt ${i.credit ? "neg" : ""}">${NL.format(i.total ?? 0)}</div>
      ${i.downloaded ? b(false, "mdi:file-eye-outline", "Lezen") : b(false, "mdi:eye-outline", "Bekijken") + b(true, "mdi:download", "Downloaden")}
    </div>`;
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const d = this._data();
    const style = `<style>
      ha-card{padding:16px}
      h2{margin:0;font-size:1.15rem;font-weight:500}.hd{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px}.sub{font-size:.78rem;color:var(--secondary-text-color)}
      .pill{border:none;border-radius:20px;padding:8px 14px;cursor:pointer;background:var(--primary-color);color:var(--text-primary-color,#fff);display:inline-flex;align-items:center;gap:6px;font-size:.82rem;white-space:nowrap}.pill[disabled]{opacity:.6;cursor:progress}.pill ha-icon{--mdc-icon-size:18px}
      .ok{--mdc-icon-size:14px;color:var(--success-color,#43a047);margin-left:6px;vertical-align:-2px}.ok.cached{color:var(--secondary-text-color)}
      h3{margin:18px 0 6px;font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;color:var(--secondary-text-color)}
      .feat{background:var(--primary-color);color:var(--text-primary-color,#fff);border-radius:16px;padding:16px;display:flex;align-items:center;gap:12px}
      .feat .big{font-size:1.9rem;font-weight:600;line-height:1.1}.feat .lbl{opacity:.85;font-size:.85rem}.feat .grow{flex:1}
      .feat button.ic{color:#fff;background:rgba(255,255,255,.18)}
      .row{display:flex;align-items:center;gap:8px;padding:10px 0;border-bottom:1px solid var(--divider-color)}
      .row:last-child{border-bottom:none}.info{flex:1;min-width:0}.t{font-weight:500}.s{font-size:.8rem;color:var(--secondary-text-color)}
      .amt{font-variant-numeric:tabular-nums;font-weight:500;min-width:84px;text-align:right}.neg{color:var(--success-color,#43a047)}
      .chip{margin-left:8px;font-size:.68rem;padding:1px 8px;border-radius:10px;background:var(--secondary-background-color);color:var(--secondary-text-color);vertical-align:middle}
      button.ic{border:none;border-radius:50%;width:38px;height:38px;cursor:pointer;background:var(--secondary-background-color);color:var(--primary-text-color);display:inline-flex;align-items:center;justify-content:center}
      button.ic:hover{filter:brightness(.92)}button.ic[disabled]{opacity:.5;cursor:progress}
      .err{margin-top:10px;color:var(--error-color)}.empty{color:var(--secondary-text-color);padding:8px 0}
    </style>`;
    if (!d) { this.shadowRoot.innerHTML = `${style}<ha-card><div class="empty">Geen factuurgegevens (sensor niet gevonden of nog leeg).</div></ha-card>`; return; }
    const byId = Object.fromEntries(d.list.map((i) => [i.id, i]));
    const featured = byId[d.current] || d.list.find((i) => !i.credit) || d.list[0];
    const upcoming = byId[d.upcoming] && byId[d.upcoming] !== featured ? byId[d.upcoming] : null;
    const older = d.list.filter((i) => i !== featured && i !== upcoming);
    const years = {};
    older.forEach((i) => { const y = (i.date || "").slice(0, 4) || "Overig"; (years[y] = years[y] || []).push(i); });
    const fb = (dl, icon, label) => `<button class="ic" data-id="${featured.id}" data-dl="${dl}" title="${label}" ${this._busy.has(featured.id + dl) ? "disabled" : ""}><ha-icon icon="${icon}"></ha-icon></button>`;
    this.shadowRoot.innerHTML = `${style}<ha-card>
      <div class="hd"><div><h2>${this._config.title || "Facturen"}</h2><div class="sub">${d.list.filter((i) => i.cached).length} van ${d.list.length} klaar in Home Assistant · ${d.list.filter((i) => i.downloaded).length} gedownload</div></div>
        <button class="pill" data-id="ALL" data-dl="false" ${this._busy.has("ALLfalse") ? "disabled" : ""}><ha-icon icon="mdi:folder-zip-outline"></ha-icon>Alles downloaden</button></div>
      ${featured ? `<div class="feat"><div class="grow"><div class="lbl">${featured.period || "Huidige factuur"}</div><div class="big">${NL.format(featured.total ?? 0)}</div><div class="lbl">${featured.date ? DATE.format(new Date(featured.date)) : ""}</div></div>${featured.downloaded ? fb(false, "mdi:file-eye-outline", "Lezen") : fb(false, "mdi:eye-outline", "Bekijken") + fb(true, "mdi:download", "Downloaden")}</div>` : ""}
      ${upcoming ? `<h3>Aankomende factuur</h3>${this._row(upcoming)}` : ""}
      ${Object.keys(years).sort().reverse().map((y) => `<h3>${y}</h3>${years[y].map((i) => this._row(i)).join("")}`).join("")}
      ${older.length === 0 && !upcoming ? '<div class="empty">Er zijn nog geen oudere facturen beschikbaar.</div>' : ""}
      ${this._error ? `<div class="err">${this._error}</div>` : ""}
    </ha-card>`;
    this.shadowRoot.querySelectorAll("button[data-id]").forEach((el) =>
      el.addEventListener("click", () => this._open(el.dataset.id, el.dataset.dl === "true")));
  }
}
customElements.define("frank-invoices-card", FrankInvoicesCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: "frank-invoices-card", name: "Frank Energie facturen", description: "Facturen bekijken en downloaden" });

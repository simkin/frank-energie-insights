/* Frank Energie Insights: invoices card. Lists invoices like the Frank app (featured, upcoming, older by year).
   One button per invoice: "Read" when the PDF is already in Home Assistant, "Fetch" when it still has to be
   fetched from Frank (it is then kept in Home Assistant). "All as zip" downloads everything. */
const TEXT = {
  nl: { title: "Facturen", dlAll: "Alles als zip", read: "Lezen", fetch: "Ophalen", credit: "Kortingsfactuur",
        upcoming: "Aankomende factuur", invoice: "Factuur", current: "Huidige factuur",
        none: "Er zijn nog geen oudere facturen beschikbaar.", missing: "Geen factuurgegevens (sensor niet gevonden of nog leeg).",
        ready: "staan in Home Assistant", of: "van", failed: "Openen mislukt: ", other: "Overig", locale: "nl-NL",
        readTip: "PDF openen (staat in Home Assistant)", fetchTip: "PDF ophalen bij Frank en openen", zipTip: "Alle facturen als zip downloaden" },
  en: { title: "Invoices", dlAll: "All as zip", read: "Read", fetch: "Fetch", credit: "Credit invoice",
        upcoming: "Upcoming invoice", invoice: "Invoice", current: "Current invoice",
        none: "No older invoices available yet.", missing: "No invoice data (sensor not found or still empty).",
        ready: "are in Home Assistant", of: "of", failed: "Could not open: ", other: "Other", locale: "en-GB",
        readTip: "Open the PDF (it is in Home Assistant)", fetchTip: "Fetch the PDF from Frank and open it", zipTip: "Download all invoices as a zip" },
};
const MONTHS = { januari: 1, january: 1, februari: 2, february: 2, maart: 3, march: 3, april: 4, mei: 5, may: 5, juni: 6, june: 6,
  juli: 7, july: 7, augustus: 8, august: 8, september: 9, oktober: 10, october: 10, november: 11, december: 12 };

/* The month an invoice is for ("Oktober 2026" -> 2026*12+10); falls back to the invoice date. */
function periodKey(i) {
  const m = String(i.period || "").toLowerCase().match(/([a-zë]+)\s+(\d{4})/);
  if (m && MONTHS[m[1]]) return Number(m[2]) * 12 + MONTHS[m[1]];
  const d = i.date ? new Date(i.date) : null;
  return d && !isNaN(d) ? d.getFullYear() * 12 + d.getMonth() + 1 : 0;
}
/* Newest period first; within a period the regular invoice before its credit invoice; then newest date first. */
function byPeriod(x, y) {
  return (periodKey(y) - periodKey(x)) || ((x.credit ? 1 : 0) - (y.credit ? 1 : 0)) || String(y.date).localeCompare(String(x.date));
}

class FrankInvoicesCard extends HTMLElement {
  setConfig(config) {
    if (!config.entity) throw new Error("Set `entity` to the 'Number of invoices' sensor");
    this._config = config;
    this._busy = new Set();
    this._lang = null;
    this._error = null;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
  }

  set hass(hass) {
    this._hass = hass;
    const st = hass.states[this._config.entity];
    const sig = st ? st.last_updated + st.state : "none";
    if (sig !== this._sig) { this._sig = sig; this._render(); }
  }

  _t() {
    // `language: nl|en` in the card config, otherwise the Home Assistant language
    const l = (this._config.language || (this._hass && this._hass.language) || "en").toLowerCase().startsWith("nl") ? "nl" : "en";
    if (this._lang !== l) {
      this._lang = l; this._tx = TEXT[l];
      this._eur = new Intl.NumberFormat(this._tx.locale, { style: "currency", currency: "EUR" });
      this._date = new Intl.DateTimeFormat(this._tx.locale, { day: "numeric", month: "long", year: "numeric" });
    }
    return this._tx;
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
    list.sort(byPeriod);
    return { entry: a.entry_id, list, current: a.current_id, upcoming: a.upcoming_id };
  }

  async _open(id) {
    const t = this._t();
    const d = this._data();
    const path = id === "ALL" ? `/api/frank_energie_insights/invoices_zip/${d.entry}` : `/api/frank_energie_insights/invoice/${d.entry}/${id}`;
    this._busy.add(id); this._error = null; this._render();
    try {
      const { path: signed } = await this._hass.callWS({ type: "auth/sign_path", path, expires: 120 });
      if (id === "ALL") {
        const a = document.createElement("a");
        a.href = signed; a.download = ""; document.body.appendChild(a); a.click(); a.remove();
      } else {
        window.open(signed, "_blank", "noopener");
      }
    } catch (e) {
      this._error = t.failed + (e.message || e);
    } finally {
      setTimeout(() => { this._busy.delete(id); this._render(); }, id === "ALL" ? 4000 : 1200);
    }
  }

  /* The one button of an invoice: Read (already in Home Assistant) or Fetch (not yet). */
  _action(i, extra = "") {
    const t = this._t();
    const cached = !!i.cached;
    return `<button class="act ${cached ? "read" : "fetch"} ${extra}" data-id="${i.id}" data-action="${cached ? "read" : "fetch"}" title="${cached ? t.readTip : t.fetchTip}" ${this._busy.has(i.id) ? "disabled" : ""}>
      <ha-icon icon="${cached ? "mdi:file-pdf-box" : "mdi:cloud-download-outline"}"></ha-icon><span>${cached ? t.read : t.fetch}</span></button>`;
  }

  _row(i) {
    const t = this._t();
    const date = i.date ? this._date.format(new Date(i.date)) : "";
    return `<div class="row">
      <div class="info"><div class="t">${i.period || t.invoice}</div><div class="s">${date}${i.credit ? `<span class="chip">${t.credit}</span>` : ""}</div></div>
      <div class="amt ${i.credit ? "neg" : ""}">${this._eur.format(i.total ?? 0)}</div>
      ${this._action(i)}
    </div>`;
  }

  _render() {
    if (!this.shadowRoot || !this._hass) return;
    const t = this._t();
    const d = this._data();
    const style = `<style>
      ha-card{padding:16px}
      h2{margin:0;font-size:1.15rem;font-weight:500}.hd{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px}.sub{font-size:.78rem;color:var(--secondary-text-color)}
      h3{margin:18px 0 6px;font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;color:var(--secondary-text-color)}
      .pill,.act{border:none;border-radius:20px;cursor:pointer;display:inline-flex;align-items:center;gap:6px;font-size:.82rem;white-space:nowrap;padding:8px 14px}
      .pill{background:var(--primary-color);color:var(--text-primary-color,#fff)}
      .act ha-icon,.pill ha-icon{--mdc-icon-size:18px}
      .act.read{background:var(--secondary-background-color);color:var(--primary-text-color)}
      .act.fetch{background:transparent;color:var(--primary-color);box-shadow:inset 0 0 0 1.5px var(--primary-color)}
      .pill:hover,.act:hover{filter:brightness(.93)}.pill[disabled],.act[disabled]{opacity:.55;cursor:progress}
      .feat{background:var(--primary-color);color:var(--text-primary-color,#fff);border-radius:16px;padding:16px;display:flex;align-items:center;gap:12px}
      .feat .big{font-size:1.9rem;font-weight:600;line-height:1.1}.feat .lbl{opacity:.85;font-size:.85rem}.feat .grow{flex:1}
      .feat .act{background:rgba(255,255,255,.2);color:#fff;box-shadow:none}
      .row{display:flex;align-items:center;gap:8px;padding:10px 0;border-bottom:1px solid var(--divider-color)}
      .row:last-child{border-bottom:none}.info{flex:1;min-width:0}.t{font-weight:500}.s{font-size:.8rem;color:var(--secondary-text-color)}
      .amt{font-variant-numeric:tabular-nums;font-weight:500;min-width:76px;text-align:right}.neg{color:var(--success-color,#43a047)}
      .chip{margin-left:8px;font-size:.68rem;padding:1px 8px;border-radius:10px;background:var(--secondary-background-color);color:var(--secondary-text-color);vertical-align:middle}
      .err{margin-top:10px;color:var(--error-color)}.empty{color:var(--secondary-text-color);padding:8px 0}
    </style>`;
    if (!d) { this.shadowRoot.innerHTML = `${style}<ha-card><div class="empty">${t.missing}</div></ha-card>`; return; }
    const byId = Object.fromEntries(d.list.map((i) => [i.id, i]));
    const featured = byId[d.current] || d.list.find((i) => !i.credit) || d.list[0];
    const upcoming = byId[d.upcoming] && byId[d.upcoming] !== featured ? byId[d.upcoming] : null;
    const older = d.list.filter((i) => i !== featured && i !== upcoming);
    const years = {};
    older.forEach((i) => { const k = periodKey(i); const y = k ? String(Math.floor((k - 1) / 12)) : t.other; (years[y] = years[y] || []).push(i); });
    this.shadowRoot.innerHTML = `${style}<ha-card>
      <div class="hd"><div><h2>${this._config.title || t.title}</h2><div class="sub">${d.list.filter((i) => i.cached).length} ${t.of} ${d.list.length} ${t.ready}</div></div>
        <button class="pill" data-id="ALL" data-action="zip" title="${t.zipTip}" ${this._busy.has("ALL") ? "disabled" : ""}><ha-icon icon="mdi:folder-zip-outline"></ha-icon><span>${t.dlAll}</span></button></div>
      ${featured ? `<div class="feat"><div class="grow"><div class="lbl">${featured.period || t.current}</div><div class="big">${this._eur.format(featured.total ?? 0)}</div><div class="lbl">${featured.date ? this._date.format(new Date(featured.date)) : ""}</div></div>${this._action(featured)}</div>` : ""}
      ${upcoming ? `<h3>${t.upcoming}</h3>${this._row(upcoming)}` : ""}
      ${Object.keys(years).sort().reverse().map((y) => `<h3>${y}</h3>${years[y].map((i) => this._row(i)).join("")}`).join("")}
      ${older.length === 0 && !upcoming ? `<div class="empty">${t.none}</div>` : ""}
      ${this._error ? `<div class="err">${this._error}</div>` : ""}
    </ha-card>`;
    this.shadowRoot.querySelectorAll("button[data-id]").forEach((el) => el.addEventListener("click", () => this._open(el.dataset.id)));
  }
}
customElements.define("frank-invoices-card", FrankInvoicesCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: "frank-invoices-card", name: "Frank Energie facturen", description: "Facturen lezen, ophalen en als zip downloaden" });

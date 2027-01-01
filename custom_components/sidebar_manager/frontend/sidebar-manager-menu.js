/* Sidebar Manager menu dashboard: strategy, card and editor. No build step.
 *
 * Home Assistant doesn't export the sidebar's rules, so they are copied here
 * from its frontend 20261125.7 (components/ha-sidebar.ts and data/panel.ts).
 * Check them when raising the minimum Home Assistant version.
 */

const STRATEGY = "sidebar-menu";
const STRATEGY_TAG = `ll-strategy-dashboard-${STRATEGY}`;
const CARD_TAG = "sidebar-manager-menu-card";
const EDITOR_TAG = "sidebar-manager-menu-editor";

// ---- copied from the sidebar --------------------------------------------

const FIXED_PANELS = ["profile", "config", "notfound"];
const BUILTIN_SORT = { energy: 1, map: 2, logbook: 3, history: 4 };
const BUILTIN_ICONS = {
  calendar: "mdi:calendar",
  energy: "mdi:lightning-bolt",
  history: "mdi:chart-box",
  logbook: "mdi:format-list-bulleted-type",
  map: "mdi:map",
  "media-browser": "mdi:play-box-multiple",
  todo: "mdi:clipboard-list",
};

// Sidebar settings from before they moved to user data
const legacySetting = (key) => {
  const stored = localStorage.getItem(key);
  if (!stored) return undefined;
  try {
    const value = JSON.parse(stored);
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
};

const legacyDefaultPanel = () => {
  try {
    return JSON.parse(localStorage.getItem("defaultPanel") || "null");
  } catch {
    return null;
  }
};

const defaultPanelPath = (hass) => {
  const path = hass.userData?.default_panel || hass.systemData?.default_panel || legacyDefaultPanel() || "home";
  return path === "lovelace" && !hass.panels.lovelace?.config ? "home" : path;
};

const panelTitle = (hass, panel) => {
  if (panel.url_path === "marketplace") return "Marketplace";
  return hass.localize(`panel.${panel.title}`) || panel.title;
};

const isSidebarItem = (panel) =>
  !!panel.title && panel.show_in_sidebar !== false && !FIXED_PANELS.includes(panel.url_path);

const sidebarSort = (order, language) => {
  const reverse = [...order].reverse();
  const compare = new Intl.Collator(language, { numeric: true }).compare;
  return (a, b) => {
    const indexA = reverse.indexOf(a.url_path);
    const indexB = reverse.indexOf(b.url_path);
    if (indexA !== indexB) return indexA < indexB ? 1 : -1;
    const aLovelace = a.component_name === "lovelace";
    const bLovelace = b.component_name === "lovelace";
    if (aLovelace && bLovelace) return compare(a.title, b.title);
    if (aLovelace) return -1;
    if (bLovelace) return 1;
    const aBuiltIn = a.url_path in BUILTIN_SORT;
    const bBuiltIn = b.url_path in BUILTIN_SORT;
    if (aBuiltIn && bBuiltIn) return BUILTIN_SORT[a.url_path] - BUILTIN_SORT[b.url_path];
    if (aBuiltIn) return -1;
    if (bBuiltIn) return 1;
    return compare(a.title, b.title);
  };
};

// ---- menu ----------------------------------------------------------------

const I18N = {
  en: {
    name: "Sidebar menu",
    description: "A list of sidebar items: your hidden ones, or ones you pick.",
    no_hidden: "There are no hidden items.",
    empty: "This menu is empty.",
    include_hidden: "Include hidden items",
    include_hidden_hint: "Lists the items each viewer has hidden. Turn off to pick the items yourself.",
    items: "Items",
    missing: "/{path} (missing)",
  },
  it: {
    name: "Menu della barra laterale",
    description: "Un elenco di voci della barra laterale: quelle nascoste o quelle scelte.",
    no_hidden: "Non ci sono voci nascoste.",
    empty: "Questo menu è vuoto.",
    include_hidden: "Includi le voci nascoste",
    include_hidden_hint: "Elenca le voci che ogni utente ha nascosto. Disattiva per sceglierle tu.",
    items: "Voci",
    missing: "/{path} (mancante)",
  },
};

const translate = (language, key) =>
  I18N[(language || "en").startsWith("it") ? "it" : "en"][key];

const includeHidden = (config) => config.include_hidden !== false;

const pickedItems = (config) =>
  Array.isArray(config.items) ? config.items.filter((path) => typeof path === "string") : [];

// Items the viewer's sidebar leaves out because they are hidden
const hiddenItems = (hass, sidebar) => {
  const order = sidebar.panelOrder;
  const hidden = sidebar.hiddenPanels;
  const defaultPanel = defaultPanelPath(hass);
  return Object.values(hass.panels)
    .filter(
      (panel) =>
        isSidebarItem(panel) &&
        panel.url_path !== defaultPanel &&
        (hidden.includes(panel.url_path) ||
          (panel.default_visible === false && !order.includes(panel.url_path)))
    )
    .sort(sidebarSort(order, hass.locale.language));
};

// hass.panels already lacks what the viewer can't have: disabled, admin only
const chosenItems = (hass, paths) =>
  [...new Set(paths)]
    .map((path) => hass.panels[path])
    .filter((panel) => panel && isSidebarItem(panel));

const STYLE = `
  :host { display: block; padding: var(--ha-space-2); }
  ha-card {
    max-width: 600px;
    margin: 0 auto;
    background: var(--sidebar-background-color);
    user-select: none;
  }
  ha-list-nav { display: block; padding: var(--ha-space-2) var(--ha-space-1); }
  ha-list-item-button {
    display: block;
    margin-bottom: var(--ha-space-1);
    border-radius: var(--ha-border-radius-sm);
    --ha-row-item-min-height: var(--ha-space-10);
    --ha-row-item-padding-block: 0;
    --ha-row-item-padding-inline: var(--ha-space-3);
    overflow: clip;
  }
  ha-list-item-button::part(headline) { color: var(--sidebar-text-color); }
  ha-icon[slot="start"] {
    width: var(--ha-space-6);
    flex-shrink: 0;
    color: var(--sidebar-icon-color);
  }
  .item-text {
    display: block;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: var(--ha-font-size-m);
    font-weight: var(--ha-font-weight-medium);
  }
  .empty { padding: var(--ha-space-4); text-align: center; color: var(--sidebar-text-color); }
`;

class MenuCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._sidebar = null; // the viewer's sidebar settings, once received
    this._unsub = null; // promise of the unsubscribe function
    this._rendered = null;
  }

  setConfig(config) {
    this._config = config;
    this._rendered = null;
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._update();
  }

  getCardSize() {
    return 6;
  }

  connectedCallback() {
    this._update();
  }

  disconnectedCallback() {
    this._unsubscribe();
  }

  _update() {
    if (!this._hass?.panels) return;
    if (!includeHidden(this._config)) this._unsubscribe();
    else if (this.isConnected && !this._unsub) this._subscribe();
    this._render();
  }

  _subscribe() {
    const subscription = this._hass.connection.subscribeMessage(
      ({ value }) => {
        // Ignore a message that arrives after unsubscribing
        if (this._unsub !== subscription) return;
        this._sidebar = {
          panelOrder: value?.panelOrder ?? legacySetting("sidebarPanelOrder") ?? [],
          hiddenPanels: value?.hiddenPanels ?? legacySetting("sidebarHiddenPanels") ?? [],
        };
        this._render();
      },
      { type: "frontend/subscribe_user_data", key: "sidebar" }
    );
    this._unsub = subscription;
    subscription.catch((err) => console.error("Sidebar menu: can't read the sidebar settings", err));
  }

  _unsubscribe() {
    this._unsub?.then((unsub) => unsub()).catch(() => {});
    this._unsub = null;
    this._sidebar = null;
  }

  _render() {
    const hass = this._hass;
    if (!hass?.panels) return;
    const auto = includeHidden(this._config);
    // Nothing to say until the sidebar settings arrive
    if (auto && !this._sidebar) return;

    // hass changes on every state change, so compare only what is shown
    const inputs = [
      hass.panels,
      hass.localize,
      hass.userData,
      hass.systemData,
      hass.locale.language,
      hass.panelUrl,
      this._sidebar,
    ];
    if (this._rendered && inputs.every((value, n) => value === this._rendered[n])) return;
    this._rendered = inputs;

    const panels = (auto ? hiddenItems(hass, this._sidebar) : chosenItems(hass, pickedItems(this._config)))
      .filter((panel) => panel.url_path !== hass.panelUrl);

    const card = document.createElement("ha-card");
    if (panels.length) {
      const list = document.createElement("ha-list-nav");
      list.append(...panels.map((panel) => this._row(panel)));
      card.append(list);
    } else {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = translate(hass.locale.language, auto ? "no_hidden" : "empty");
      card.append(empty);
    }
    const style = document.createElement("style");
    style.textContent = STYLE;
    this.shadowRoot.replaceChildren(style, card);
  }

  _row(panel) {
    const row = document.createElement("ha-list-item-button");
    row.href = `/${panel.url_path}`;
    const icon = document.createElement("ha-icon");
    icon.slot = "start";
    icon.icon = panel.icon || BUILTIN_ICONS[panel.url_path];
    const text = document.createElement("span");
    text.slot = "headline";
    text.className = "item-text";
    text.textContent = panelTitle(this._hass, panel);
    row.append(icon, text);
    return row;
  }
}

class MenuEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._panels = null; // every panel, including ones disabled for this admin
    this._form = null;
  }

  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._load();
    else if (this._form) this._form.hass = hass;
  }

  async _load() {
    try {
      this._panels = await this._hass.callWS({ type: "sidebar_manager/panels" });
    } catch (err) {
      console.error("Sidebar menu: can't list the panels", err);
      this._panels = this._hass.panels;
    }
    this._render();
  }

  _options() {
    const language = this._hass.locale.language;
    const options = Object.values(this._panels)
      .filter(isSidebarItem)
      .map((panel) => ({ value: panel.url_path, label: panelTitle(this._hass, panel) }))
      .sort((a, b) => a.label.localeCompare(b.label, language));
    // A saved item without a panel keeps an option, so it isn't dropped
    const listed = new Set(options.map((option) => option.value));
    for (const path of pickedItems(this._config)) {
      if (!listed.has(path)) {
        options.push({ value: path, label: translate(language, "missing").replace("{path}", path) });
      }
    }
    return options;
  }

  _render() {
    if (!this._config || !this._panels) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (field) => translate(this._hass.locale.language, field.name);
      this._form.computeHelper = (field) =>
        field.name === "include_hidden"
          ? translate(this._hass.locale.language, "include_hidden_hint")
          : undefined;
      this._form.addEventListener("value-changed", (ev) => this._changed(ev));
      this.shadowRoot.append(this._form);
    }
    const auto = includeHidden(this._config);
    const schema = [{ name: "include_hidden", selector: { boolean: {} } }];
    if (!auto) {
      schema.push({
        name: "items",
        selector: {
          select: { multiple: true, reorder: true, mode: "dropdown", options: this._options() },
        },
      });
    }
    this._form.hass = this._hass;
    this._form.schema = schema;
    this._form.data = { include_hidden: auto, items: pickedItems(this._config) };
  }

  _changed(ev) {
    ev.stopPropagation();
    const { include_hidden, items } = ev.detail.value;
    // Picked items are kept while the toggle is on
    this._config = { ...this._config, include_hidden, items: items ?? pickedItems(this._config) };
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: this._config },
        bubbles: true,
        composed: true,
      })
    );
    this._render();
  }
}

class MenuStrategy extends HTMLElement {
  // The card keeps itself up to date
  static registryDependencies = [];

  static getConfigElement() {
    return document.createElement(EDITOR_TAG);
  }

  static async generate(config) {
    // The settings go in the card, so that it still works after "Take control"
    const card = {
      type: `custom:${CARD_TAG}`,
      include_hidden: includeHidden(config),
      items: pickedItems(config),
    };
    return { views: [{ type: "panel", cards: [card] }] };
  }
}

for (const [tag, element] of [
  [CARD_TAG, MenuCard],
  [EDITOR_TAG, MenuEditor],
  [STRATEGY_TAG, MenuStrategy],
]) {
  if (!customElements.get(tag)) customElements.define(tag, element);
}

window.customStrategies = window.customStrategies || [];
if (!window.customStrategies.some((s) => s.type === STRATEGY && s.strategyType === "dashboard")) {
  const language = document.querySelector("home-assistant")?.hass?.language || navigator.language;
  window.customStrategies.push({
    type: STRATEGY,
    strategyType: "dashboard",
    name: translate(language, "name"),
    description: translate(language, "description"),
  });
}

// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";
import { esc } from "../format.js";
import { t, onLocaleChange } from "../i18n.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const rowsDef = () => [
  [t("help.secMove"), [
    [[t("help.kDrag"), "←↑→↓", "WASD"], t("help.wPan")],
    [[t("help.kScroll"), "+", "–"], t("help.wZoom")],
    [[t("help.kDblClick")], t("help.wZoomSpot")],
    [[t("help.kTwoFingers")], t("help.wTouch")],
    [[t("help.kMinimap")], t("help.wMinimap")],
  ]],
  [t("help.secExplore"), [
    [[t("help.kClickCity")], t("help.wCity")],
    [[t("help.kClickLand")], t("help.wLand")],
    [["/", `${MOD} K`], t("help.wSearch")],
    [["L", "Shift L"], t("help.wLens")],
    [[t("help.kLegend")], t("help.wLegend")],
    [["R"], t("help.wResources")],
  ]],
  [t("help.secPanels"), [
    [["?"], t("help.wHelp")],
    [["Esc"], t("help.wEsc")],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;

  function render() {
    card.innerHTML = `
      <button class="icon-btn help-close" data-close aria-label="${esc(t("help.closeAria"))}">${icon("close", "✕", { size: 13 })}</button>
      <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>${esc(t("help.title"))}</span></h2>
      <div class="help-cols">${rowsDef().map(([title, rows]) => `
        <section><h3>${esc(title)}</h3>${rows.map(([keys, what]) => `
          <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${esc(k)}</kbd>`).join("")}</span><span>${esc(what)}</span></div>`).join("")}
        </section>`).join("")}</div>
      <p class="help-foot">${t("help.foot")}</p>`;
  }
  render();
  onLocaleChange(render);

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}

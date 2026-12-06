// Light or dark theme. The page follows the system setting until the person clicks the
// theme button; then their choice is saved and used on every page.
// Loaded in <head> without defer, so the saved theme applies before the page paints.
(function () {
  "use strict";
  var root = document.documentElement;

  try {
    var saved = localStorage.getItem("theme");
    if (saved === "light" || saved === "dark") {
      root.dataset.theme = saved;
    }
  } catch (e) {
    // Storage is blocked: follow the system setting.
  }

  function systemIsDark() {
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  function toggle() {
    var dark = root.dataset.theme ? root.dataset.theme === "dark" : systemIsDark();
    root.dataset.theme = dark ? "light" : "dark";
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch (e) {
      // Storage is blocked: the choice lasts until the page is left.
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("theme-toggle");
    if (button) {
      button.addEventListener("click", toggle);
    }
  });
})();

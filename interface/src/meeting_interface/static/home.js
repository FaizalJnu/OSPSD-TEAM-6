// The home page's ask box: a suggestion chip fills in the request, and the request is
// cleared once a background job has started.
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var text = document.getElementById("ask-text");
    if (!text) {
      return;
    }

    document.querySelectorAll("[data-suggestion]").forEach(function (chip) {
      chip.addEventListener("click", function () {
        text.value = chip.dataset.suggestion;
        text.focus();
      });
    });

    document.body.addEventListener("htmx:afterSwap", function (event) {
      if (event.target.id === "ask-result" && event.target.querySelector("[data-submitted]")) {
        text.value = "";
      }
    });
  });
})();

// In a box marked data-enter-sends, Enter sends and Shift+Enter adds a line (#275). It
// presses the form's button, which is disabled while a message is being sent, so a second
// Enter never sends it twice. Enter that picks a word in an input method stays with it.
(function () {
  "use strict";

  document.addEventListener("keydown", function (event) {
    var box = event.target;
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) {
      return;
    }
    if (box instanceof HTMLTextAreaElement && box.hasAttribute("data-enter-sends")) {
      event.preventDefault();
      box.form.querySelector('button[type="submit"]').click();
    }
  });
})();

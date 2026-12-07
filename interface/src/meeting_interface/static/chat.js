// The chat's message box: cleared once the agent has the message (#217). The server
// raises chat-message-sent only on success, so after an error the text stays to resend.
(function () {
  "use strict";

  document.addEventListener("chat-message-sent", function () {
    var text = document.querySelector('#chat-form textarea[name="text"]');
    if (text) {
      text.value = "";
      text.focus();
    }
  });
})();

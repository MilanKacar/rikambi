/* Rikambi contact helper.
 *
 * Viber links use https://viber.me/<number>?draft=<message> — a normal web
 * link that opens in any browser and redirects into the Viber app (or Viber
 * web) with the message already written in the input box (prefilled draft).
 *
 * This script only ensures every [data-viber] element gets the right draft
 * link, so the message is always pre-filled.
 */
(function () {
  "use strict";

  var VIBER_NUMBER = "38765030222"; // international, no '+'

  function viberLink(text) {
    return "https://viber.me/" + VIBER_NUMBER + "?draft=" + encodeURIComponent(text);
  }

  function attach(root) {
    (root || document).querySelectorAll("[data-viber]").forEach(function (el) {
      var text = el.getAttribute("data-viber") || "";
      el.setAttribute("href", viberLink(text));
      el.setAttribute("target", "_blank");
      el.setAttribute("rel", "noopener");
    });
  }

  window.RikambiContact = { attach: attach, viberLink: viberLink };
  if (document.readyState !== "loading") attach(document);
  else document.addEventListener("DOMContentLoaded", function () { attach(document); });
})();

/* Rikambi contact helper.
 *
 * Goal: clicking a Viber button should OPEN THE VIBER APP with the message
 * already written in the input box (prefilled), not just copy it.
 *
 * How the deep link works:
 *   viber://chat?number=<intl-no-plus>&text=<urlencoded message>
 * On phones with Viber installed this opens the app on the chat with the text
 * pre-typed. On desktop without the app, the link does nothing, so we fall
 * back to copying the message and showing a short hint.
 */
(function () {
  "use strict";

  var VIBER_NUMBER = "38765030222"; // international, no '+'

  function isMobile() {
    return /Android|iPhone|iPad|iPod|Mobile|Windows Phone/i.test(navigator.userAgent);
  }

  function viberLink(text) {
    return "viber://chat?number=" + VIBER_NUMBER + "&text=" + encodeURIComponent(text);
  }

  function copy(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    // Fallback for older browsers / non-secure contexts
    return new Promise(function (resolve, reject) {
      try {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
        resolve();
      } catch (e) { reject(e); }
    });
  }

  function toast(msg) {
    var el = document.getElementById("rikambi-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "rikambi-toast";
      el.className = "rikambi-toast";
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._t);
    el._t = setTimeout(function () { el.classList.remove("show"); }, 3600);
  }

  // Attach to every element with [data-viber] (its value is the message text).
  function attach(root) {
    (root || document).querySelectorAll("[data-viber]").forEach(function (el) {
      if (el._viberBound) return;
      el._viberBound = true;
      var text = el.getAttribute("data-viber");

      // Always set the correct deep link so even middle-click / no-JS works.
      el.setAttribute("href", viberLink(text));

      el.addEventListener("click", function (ev) {
        // Mobile: let the deep link open the app with prefilled text.
        if (isMobile()) return;

        // Desktop: try to open the app, but prepare a fallback.
        ev.preventDefault();
        var opened = false;
        var onHide = function () { opened = true; };
        document.addEventListener("visibilitychange", onHide, { once: true });
        window.addEventListener("blur", onHide, { once: true });

        window.location.href = viberLink(text);

        setTimeout(function () {
          document.removeEventListener("visibilitychange", onHide);
          if (opened || document.hidden) return; // app took focus → success
          // Viber app not installed here → copy the message so the user can paste it.
          copy(text).then(function () {
            toast("Viber nije otvoren. Poruka je kopirana — otvorite Viber i nalijepite je.");
          }).catch(function () {
            toast("Otvorite Viber i pošaljite poruku na +387 65 030 222.");
          });
        }, 1300);
      });
    });
  }

  window.RikambiContact = { attach: attach, viberLink: viberLink, toast: toast };
  if (document.readyState !== "loading") attach(document);
  else document.addEventListener("DOMContentLoaded", function () { attach(document); });
})();

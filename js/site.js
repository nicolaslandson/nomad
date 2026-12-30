(function () {
  if (window.__nomadaBlogReady) return;
  window.__nomadaBlogReady = true;
  var menuBar = document.getElementById("wsm-menu");
  var openBtn = document.getElementById("mmenu-btn");
  var closeBtn = document.getElementById("mmenu-close-btn");
  var panel = document.getElementById("mobile-menu-panel");
  var overlay = document.getElementById("mobile-menu-overlay");
  var isOpen = false;

  function openMenu() {
    if (!menuBar || !panel || !openBtn) return;
    isOpen = true;
    menuBar.classList.add("menu-open");
    panel.classList.add("panel-open");
    panel.setAttribute("aria-hidden", "false");
    if (overlay) overlay.classList.add("active");
    openBtn.setAttribute("aria-expanded", "true");
    document.body.classList.add("mobile-menu-is-open");
    if (closeBtn) closeBtn.focus();
  }

  function closeMenu() {
    if (!menuBar || !panel || !openBtn) return;
    isOpen = false;
    menuBar.classList.remove("menu-open");
    panel.classList.remove("panel-open");
    panel.setAttribute("aria-hidden", "true");
    if (overlay) overlay.classList.remove("active");
    openBtn.setAttribute("aria-expanded", "false");
    document.body.classList.remove("mobile-menu-is-open");
    openBtn.focus();
  }

  function siteRelativePath() {
    var href = decodeURIComponent(window.location.href).split("#")[0].split("?")[0].replace(/\\/g, "/");
    var marker = "/nomada/";
    var idx = href.toLowerCase().lastIndexOf(marker);
    if (idx === -1) return "";
    return href.slice(idx + marker.length);
  }

  function probeLocalServer(port, done) {
    var script = document.createElement("script");
    script.src = "http://127.0.0.1:" + port + "/js/site.js?probe=1";
    script.onload = function () { done(port); };
    script.onerror = function () { done(null); };
    document.head.appendChild(script);
  }

  function openThroughLocalServer() {
    var rel = siteRelativePath();
    if (!rel) return;
    var ports = ["8877", "8765"];
    function tryPort(index) {
      if (index >= ports.length) {
        document.querySelectorAll(".blog-video--youtube").forEach(function (figure) {
          if (figure.querySelector(".youtube-local-note")) return;
          var note = document.createElement("p");
          note.className = "youtube-local-note";
          note.textContent = "Чтобы смотреть ролик на этой странице, откройте блог через локальный сервер: http://127.0.0.1:8877/";
          figure.appendChild(note);
        });
        return;
      }
      probeLocalServer(ports[index], function (port) {
        if (port) {
          window.location.replace("http://127.0.0.1:" + port + "/" + rel + window.location.search + window.location.hash);
          return;
        }
        tryPort(index + 1);
      });
    }
    tryPort(0);
  }

  if (window.location.protocol === "file:") {
    openThroughLocalServer();
  }

  document.querySelectorAll(".youtube-poster").forEach(function (button) {
    button.addEventListener("click", function () {
      var figure = button.closest(".blog-video--youtube");
      if (!figure) return;
      var videoId = figure.getAttribute("data-youtube");
      if (!videoId) return;
      var iframe = document.createElement("iframe");
      iframe.src = "https://www.youtube.com/embed/" + videoId + "?autoplay=1";
      iframe.title = button.getAttribute("data-title") || "Видео YouTube";
      iframe.referrerPolicy = "strict-origin-when-cross-origin";
      iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
      iframe.allowFullscreen = true;
      button.replaceWith(iframe);
    });
  });

  if (openBtn) {
    openBtn.addEventListener("click", function (e) {
      e.preventDefault();
      if (isOpen) closeMenu();
      else openMenu();
    });
  }
  if (closeBtn) closeBtn.addEventListener("click", closeMenu);
  if (overlay) overlay.addEventListener("click", closeMenu);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && isOpen) closeMenu();
  });

  var searchRoot = document.getElementById("search-app");
  if (!searchRoot) return;

  var input = document.getElementById("search-input");
  var results = document.getElementById("search-results");
  var prefix = searchRoot.getAttribute("data-root") || "";
  var params = new URLSearchParams(window.location.search);
  var initial = params.get("q") || "";
  if (input && initial) input.value = initial;

  function render(items, query) {
    if (!results) return;
    if (!query) {
      results.innerHTML = '<p class="search-empty">Введите запрос, чтобы найти записи.</p>';
      return;
    }
    if (!items.length) {
      results.innerHTML = '<p class="search-empty">Ничего не найдено.</p>';
      return;
    }
    results.innerHTML = items
      .map(function (item) {
        return (
          '<article class="search-hit">' +
          "<h2><a href=\"" + prefix + item.url + "\">" + item.title + "</a></h2>" +
          "<p>" + item.date + " · " + item.category + "</p>" +
          "<p>" + item.excerpt + "</p>" +
          "</article>"
        );
      })
      .join("");
  }

  function runSearch(data) {
    var query = ((input && input.value) || "").trim().toLowerCase();
    if (!query) {
      render([], "");
      return;
    }
    var hits = data.filter(function (item) {
      return (
        (item.title || "").toLowerCase().indexOf(query) !== -1 ||
        (item.excerpt || "").toLowerCase().indexOf(query) !== -1 ||
        (item.category || "").toLowerCase().indexOf(query) !== -1 ||
        (item.text || "").toLowerCase().indexOf(query) !== -1
      );
    });
    render(hits.slice(0, 50), query);
  }

  fetch(prefix + "search.json")
    .then(function (res) { return res.json(); })
    .then(function (data) {
      runSearch(data);
      if (input) {
        input.addEventListener("input", function () { runSearch(data); });
        var ownForm = input.form;
        if (ownForm) {
          ownForm.addEventListener("submit", function (e) {
            e.preventDefault();
            runSearch(data);
          });
        }
      }
    })
    .catch(function () {
      if (results) results.innerHTML = '<p class="search-empty">Поиск временно недоступен.</p>';
    });
})();

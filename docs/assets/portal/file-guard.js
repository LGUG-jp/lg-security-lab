(function () {
  if (window.location && window.location.protocol === "file:") {
    var notice = document.getElementById("portal-file-protocol-notice");
    var home = document.getElementById("view-home");
    var catalog = document.getElementById("view-catalog");
    if (notice) notice.hidden = false;
    if (home) home.hidden = true;
    if (catalog) catalog.hidden = true;
  }
})();

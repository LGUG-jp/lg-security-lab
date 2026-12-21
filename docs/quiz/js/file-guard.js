(function () {
  if (window.location && window.location.protocol === "file:") {
    var notice = document.getElementById("file-protocol-notice");
    var loading = document.getElementById("app-loading");
    if (notice) notice.hidden = false;
    if (loading) loading.hidden = true;
  }
})();

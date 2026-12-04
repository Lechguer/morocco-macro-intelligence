// Sidebar reduite : un clic sur un groupe (Indicateurs, Analyses) rouvre d'abord la sidebar.
document.addEventListener("click", function (e) {
  var s = e.target.closest && e.target.closest(".nav-summary");
  var shell = document.getElementById("shell");
  if (!s || !shell || !shell.classList.contains("collapsed") || window.innerWidth < 900) return;
  e.preventDefault();
  s.parentElement.open = true;
  var b = document.getElementById("sidebar-toggle");
  if (b) b.click();
});

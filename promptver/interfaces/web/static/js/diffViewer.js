// Side-by-side diff viewer
function renderDiff(oldContent, newContent, containerId) {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `<div class="diff-old">${escapeHtml(oldContent)}</div><div class="diff-new">${escapeHtml(newContent)}</div>`;
}
function escapeHtml(s) { return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

// API client: optional repo path for multi-root / correct cwd
const api = {
  repoPath: null,

  setRepo(absPath) {
    this.repoPath = absPath || null;
  },

  _qs(path) {
    if (!this.repoPath || path.includes('repo=')) return path;
    const sep = path.includes('?') ? '&' : '?';
    return path + sep + 'repo=' + encodeURIComponent(this.repoPath);
  },

  async get(path) {
    const r = await fetch('/api' + this._qs(path));
    if (!r.ok) {
      const text = await r.text();
      try {
        const j = JSON.parse(text);
        if (j.detail) throw new Error(typeof j.detail === 'string' ? j.detail : text);
      } catch (e) {
        if (e instanceof Error && e.message !== text) throw e;
      }
      throw new Error(text || r.statusText);
    }
    return r.json();
  },

  async post(path, body) {
    const payload =
      body && typeof body === 'object' && this.repoPath && body.repo == null
        ? { ...body, repo: this.repoPath }
        : body;
    const r = await fetch('/api' + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await r.json().catch(function () {
      return {};
    });
    if (!r.ok) {
      const d = data.detail;
      let msg = r.statusText;
      if (typeof d === 'string') {
        msg = d;
      } else if (Array.isArray(d)) {
        msg = d.map(function (x) { return x.msg || JSON.stringify(x); }).join('; ');
      } else if (d && typeof d === 'object') {
        msg = d.summary || d.message || d.title || JSON.stringify(d);
      }
      const err = new Error(msg);
      err.apiDetail = d && typeof d === 'object' && !Array.isArray(d) ? d : null;
      throw err;
    }
    return data;
  },
};

window.api = api;

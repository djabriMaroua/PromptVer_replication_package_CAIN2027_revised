(function () {
  'use strict';

  const api = window.api;

  const views = {
    overview: { title: 'Overview', sub: 'Repository snapshot and recent versions' },
    diff: { title: 'Diff', sub: 'Working tree or commit A vs commit B — before / after by component' },
    commit: { title: 'Commit', sub: 'Edit prompt fields, then save and commit' },
    rollback: { title: 'Rollback', sub: 'Restore a YAML file from history' },
    history: { title: 'History', sub: 'Prompt version timeline and graph' },
    'commit-history': { title: 'Commit Log', sub: 'All commits with versioning metadata, labels, and operators' },
    merge: { title: 'Merge', sub: 'Prompt merge framework — dependency graph, conflict detection, step-by-step algorithm' },
    consistency: { title: 'Consistency', sub: 'Rule-based checks (pv consistency)' },
    commands: { title: 'CLI reference', sub: 'Terminal commands' },
  };

  let graphNetwork = null;
  /** @type {object | null} Last successful history response for graph rebuilds */
  let lastGraphPayload = null;
  let historyPayload = null;
  let selectedHistoryItem = null;
  /** @type {object | null} Pending commit payload waiting for user agreement */
  var _pendingCommitPayload = null;
  let _autosaveTimer = null;
  let _autosaveSeq = 0;

  function hashHue(str) {
    let h = 201;
    const s = String(str || '');
    for (let i = 0; i < s.length; i++) {
      h = s.charCodeAt(i) + ((h << 5) - h);
    }
    return Math.abs(h) % 360;
  }

  function byId(id) {
    return document.getElementById(id);
  }

  function removeLegacyHistorySidePanel() {
    var legacy = byId('history-detail');
    if (legacy && legacy.parentNode) {
      legacy.parentNode.removeChild(legacy);
    }
  }

  function escapeHtml(s) {
    const div = document.createElement('div');
    div.textContent = s == null ? '' : String(s);
    return div.innerHTML;
  }

  /** Nested-safe global overlay for slow API calls (multiple concurrent ops stack). */
  let _pvLoadingDepth = 0;
  function setGlobalLoading(on, message) {
    const el = byId('pv-global-loader');
    const textEl = el && el.querySelector('.pv-loader-text');
    if (!el) return;
    if (on) {
      _pvLoadingDepth++;
      if (message && textEl) textEl.textContent = message;
      el.classList.remove('hidden');
      el.setAttribute('aria-busy', 'true');
    } else {
      _pvLoadingDepth = Math.max(0, _pvLoadingDepth - 1);
      if (_pvLoadingDepth === 0) {
        el.classList.add('hidden');
        el.setAttribute('aria-busy', 'false');
      }
    }
  }

  /** Mirrors config/operators COMPONENT_DISPLAY_NAMES (for client preview). */
  const DEFAULT_COMPONENT_LABELS = {
    system: 'Role / Persona',
    instruction: 'Directive / Task Instruction',
    context: 'Context / Injected knowledge',
    constraints: 'Constraints / Rules',
    examples: 'Examples / Few-shot',
    output_schema: 'Output Schema / Format',
    hyperparameters: 'Hyperparameters',
    model_snapshot: 'Model Snapshot',
    context_schema: 'Context',
    test_set: 'Test Set',
  };

  /** Web UI display overrides — YAML keys unchanged; does not affect backend labels. */
  const UI_COMPONENT_LABEL_OVERRIDES = {
    context_schema: 'Context',
  };

  function applyUiComponentLabelOverrides(labels) {
    var out = Object.assign({}, labels || {});
    Object.keys(UI_COMPONENT_LABEL_OVERRIDES).forEach(function (k) {
      out[k] = UI_COMPONENT_LABEL_OVERRIDES[k];
    });
    return out;
  }

  const YAML_COMPONENT_ORDER = [
    'system',
    'instruction',
    'context',
    'constraints',
    'examples',
    'output_schema',
    'hyperparameters',
    'model_snapshot',
    'context_schema',
    'test_set',
  ];

  /** Fields edited as plain text; others are parsed as YAML (objects / arrays). */
  const YAML_SCALAR_KEYS = {
    system: true,
    instruction: true,
    context: true,
    constraints: true,
    examples: true,
    output_schema: true,
    model_snapshot: true,
  };

  const DECOMPOSE_COMPONENT_META = {
    R:    { name: 'Role',            desc: 'WHO the model is',                           yaml: 'system' },
    D:    { name: 'Directive',       desc: 'WHAT the model should do — the core task',   yaml: 'instruction' },
    C_tx: { name: 'Constraints',     desc: 'LIMITATIONS on how it does the task',        yaml: 'constraints' },
    E:    { name: 'Examples',        desc: 'Input/output demonstrations (few-shot)',      yaml: 'examples' },
    O:    { name: 'Output Schema',   desc: 'FORMAT requirements for the output',         yaml: 'output_schema' },
    C:    { name: 'Context',         desc: 'Runtime variables, placeholders, retrieved data', yaml: 'context' },
    H:    { name: 'Hyperparameters', desc: 'Temperature, top_p, max_tokens',             yaml: 'hyperparameters' },
    M:    { name: 'Model',           desc: 'Model name if mentioned',                    yaml: 'model_snapshot' },
    T:    { name: 'Test Set',        desc: 'Evaluation examples, validation rubrics',    yaml: 'test_set' },
  };
  var DECOMPOSE_KEY_ORDER = ['R', 'D', 'C_tx', 'E', 'O', 'C', 'H', 'M', 'T'];
  var _decomposeActive = false;

  let _lastComponentLabels = applyUiComponentLabelOverrides(DEFAULT_COMPONENT_LABELS);
  let _syncCommitTimer = null;

  function mergeComponentsFull(components) {
    const out = {};
    YAML_COMPONENT_ORDER.forEach(function (k) {
      out[k] =
        components && components[k] != null && String(components[k]).length ? String(components[k]) : '';
    });
    return out;
  }

  function textareaRowsForKey(k) {
    if (k === 'system' || k === 'instruction' || k === 'examples') return 6;
    if (!YAML_SCALAR_KEYS[k]) return 8;
    return 4;
  }

  function getJsYaml() {
    var g = typeof globalThis !== 'undefined' ? globalThis : window;
    if (g && g.jsyaml && typeof g.jsyaml.dump === 'function') return g.jsyaml;
    return null;
  }

  /** Pretty-print for preview: block style + wrap so cards are not one-line “gray bars”. */
  function _stringifyYamlVal(val) {
    if (val == null) return '';
    if (typeof val === 'string') return val;
    const y = getJsYaml();
    if (y) {
      try {
        return y
          .dump(val, {
            indent: 2,
            lineWidth: 72,
            flowLevel: -1,
            noRefs: true,
          })
          .replace(/\s+$/, '');
      } catch (e) {
        try {
          return y.dump(val, { indent: 2, lineWidth: 72 }).replace(/\s+$/, '');
        } catch (e2) {
          return String(val);
        }
      }
    }
    try {
      return JSON.stringify(val, null, 2);
    } catch (e) {
      return String(val);
    }
  }

  function _pickExamplesFromData(data) {
    if (!data || typeof data !== 'object') return null;
    if (data.examples != null) return data.examples;
    if (data.E != null) return data.E;
    return null;
  }

  /** Build components map from parsed YAML object (best-effort, matches server fields). */
  function componentsFromParsedYaml(data) {
    const out = {};
    if (!data || typeof data !== 'object') return out;
    const pairs = [
      ['system', data.system],
      ['instruction', data.instruction],
      ['context', data.context],
      ['constraints', data.constraints],
      ['examples', _pickExamplesFromData(data)],
      ['output_schema', data.output_schema],
      ['hyperparameters', data.hyperparameters],
      ['model_snapshot', data.model_snapshot],
      ['context_schema', data.context_schema],
      ['test_set', data.test_set],
    ];
    pairs.forEach(function (kv) {
      const key = kv[0];
      const val = kv[1];
      if (val == null) return;
      if (typeof val === 'string' && !val.trim()) return;
      out[key] = _stringifyYamlVal(val);
    });
    return out;
  }

  /** Build prompt object from structured editor textareas. */
  function documentFromEditors() {
    const host = byId('commit-yaml-components');
    if (!host) return {};
    const y = getJsYaml();
    if (!y) throw new Error('YAML library not loaded. Check your network and refresh.');
    const doc = {};
    YAML_COMPONENT_ORDER.forEach(function (k) {
      const ta = host.querySelector('textarea[data-pv-key="' + k + '"]');
      if (!ta) return;
      const raw = ta.value;
      if (!String(raw).trim()) return;
      if (YAML_SCALAR_KEYS[k]) {
        if (k === 'model_snapshot') {
          doc[k] = raw.trim();
        } else {
          doc[k] = raw;
        }
        return;
      }
      try {
        doc[k] = y.load(raw);
      } catch (e) {
        throw new Error('Field “' + k + '”: ' + (e.message || e));
      }
    });
    return doc;
  }

  function syncCommitBodyFromEditorsNow() {
    const hidden = byId('commit-body');
    if (!hidden) return;
    const y = getJsYaml();
    const doc = documentFromEditors();
    hidden.value = y
      .dump(doc, {
        indent: 2,
        lineWidth: 100,
        flowLevel: -1,
        noRefs: true,
      })
      .replace(/\s+$/, '');
  }

  function setAutosaveStatus(message, isError) {
    const el = byId('commit-autosave-status');
    if (!el) return;
    el.textContent = message || '';
    el.style.color = isError ? '#a40e26' : '';
  }

  function schedulePromptAutosave() {
    const sel = byId('commit-file-select');
    const hidden = byId('commit-body');
    const path = sel && sel.value;
    const content = hidden && hidden.value;
    if (!path || content == null) return;
    if (_autosaveTimer) clearTimeout(_autosaveTimer);
    setAutosaveStatus('Auto-saving…', false);
    _autosaveTimer = setTimeout(function () {
      _autosaveTimer = null;
      const seq = ++_autosaveSeq;
      api
        .post('/ui/prompt-save', { path: path, content: content })
        .then(function () {
          if (seq === _autosaveSeq) {
            setAutosaveStatus('Saved to working tree', false);
          }
        })
        .catch(function (e) {
          if (seq === _autosaveSeq) {
            setAutosaveStatus('Auto-save failed', true);
          }
          showResult('commit-result', false, escapeHtml(String(e.message || e)));
        });
    }, 800);
  }

  function scheduleSyncCommitBody() {
    if (_syncCommitTimer) clearTimeout(_syncCommitTimer);
    _syncCommitTimer = setTimeout(function () {
      _syncCommitTimer = null;
      try {
        syncCommitBodyFromEditorsNow();
        schedulePromptAutosave();
        const cr = byId('commit-result');
        if (cr && cr.classList.contains('err')) {
          cr.classList.add('hidden');
        }
      } catch (e) {
        showResult('commit-result', false, escapeHtml(String(e.message || e)));
      }
    }, 350);
  }

  /** Render editable fields; `components` maps key → string content (scalar or YAML text). */
  function renderStructuredEditor(components, labels, parseError, parseWarning) {
    const wrap = byId('commit-yaml-preview');
    const host = byId('commit-yaml-components');
    if (!wrap || !host) return;
    _decomposeActive = false;
    _hideLegacyDecomposePanel();
    _setCommitPanelMeta('Prompt fields', null);
    const L = labels || _lastComponentLabels || DEFAULT_COMPONENT_LABELS;
    const merged = mergeComponentsFull(components || {});
    let banner = '';
    if (parseError) {
      banner =
        '<p class="pv-yaml-preview-msg pv-yaml-preview-msg--err">Parse note: ' +
        escapeHtml(parseError) +
        ' — you can still edit fields below.</p>';
    } else if (parseWarning) {
      banner =
        '<p class="pv-yaml-preview-msg pv-yaml-preview-msg--warn">Parse note: ' +
        escapeHtml(parseWarning) +
        ' — fields below were recovered automatically.</p>';
    }
    wrap.classList.remove('hidden');
    host.innerHTML =
      banner +
      YAML_COMPONENT_ORDER.map(function (k) {
        const title = (L && L[k]) || k;
        const body = merged[k] != null ? String(merged[k]) : '';
        const rows = textareaRowsForKey(k);
        const hint = YAML_SCALAR_KEYS[k]
          ? ''
          : '<p class="pv-yaml-comp-yaml-hint"><span class="pv-yaml-comp-yaml-badge">YAML</span> Maps, lists, or scalars — use valid YAML.</p>';
        const placeholder = YAML_SCALAR_KEYS[k]
          ? 'Optional — leave blank to omit'
          : 'Valid YAML for this value (objects use key: value)';
        return (
          '<article class="pv-yaml-comp-card">' +
          '<header class="pv-yaml-comp-head">' +
          '<span class="pv-yaml-comp-title">' +
          escapeHtml(title) +
          '</span>' +
          '<span class="pv-yaml-comp-key" title="Field key in file">' +
          escapeHtml(k) +
          '</span></header>' +
          hint +
          '<div class="pv-yaml-comp-editor-wrap">' +
          '<textarea class="pv-yaml-comp-edit" data-pv-key="' +
          k +
          '" rows="' +
          rows +
          '" spellcheck="false" autocomplete="off" placeholder="' +
          escapeHtml(placeholder) +
          '">' +
          escapeHtml(body) +
          '</textarea></div></article>'
        );
      }).join('');
  }

  function ensureCommitStructuredEditor() {
    const host = byId('commit-yaml-components');
    const wrap = byId('commit-yaml-preview');
    if (!host || !wrap) return;
    if (host.querySelector('textarea[data-pv-key]')) return;
    renderStructuredEditor(mergeComponentsFull({}), _lastComponentLabels, null);
    try {
      syncCommitBodyFromEditorsNow();
    } catch (e) {
      /* empty doc */
    }
  }

  function showView(name) {
    Object.keys(views).forEach(function (key) {
      const el = byId('view-' + key);
      if (el) el.classList.toggle('hidden', key !== name);
    });
    document.querySelectorAll('.nav-item').forEach(function (btn) {
      btn.classList.toggle('active', btn.getAttribute('data-view') === name);
    });
    const titleEl = byId('view-title');
    const subEl = byId('view-sub');
    if (titleEl && views[name]) titleEl.textContent = views[name].title;
    if (subEl && views[name]) subEl.textContent = views[name].sub || '';
  }

  function renderStats(data) {
    const el = byId('stats-row');
    if (!el) return;
    const promptCount = data.prompt_count ?? 0;
    const nodeCount = data.node_count ?? 0;
    const edgeCount = data.edge_count ?? 0;
    el.innerHTML =
      '<div class="stat-card"><span class="stat-value">' +
      promptCount +
      '</span><span class="stat-label">Prompts</span></div>' +
      '<div class="stat-card"><span class="stat-value">' +
      nodeCount +
      '</span><span class="stat-label">Versions</span></div>' +
      '<div class="stat-card"><span class="stat-value">' +
      edgeCount +
      '</span><span class="stat-label">Edges</span></div>';
  }

  function renderCommitList(containerId, commits, emptyMessage) {
    const el = byId(containerId);
    if (!el) return;
    if (!commits || !commits.length) {
      el.innerHTML = '<p class="muted">' + (emptyMessage || 'No commits yet.') + '</p>';
      return;
    }
    el.innerHTML = commits
      .map(function (c) {
        const sha = (c.commit_sha || '').slice(0, 7);
        const promptId = c.prompt_id || '—';
        const meta = c.metadata ? JSON.stringify(c.metadata) : '';
        return (
          '<div class="commit-item">' +
          '<code class="commit-sha">' +
          escapeHtml(sha) +
          '</code> ' +
          '<span class="commit-prompt">' +
          escapeHtml(promptId) +
          '</span>' +
          (meta ? '<div class="commit-meta">' + escapeHtml(meta) + '</div>' : '') +
          '</div>'
        );
      })
      .join('');
  }

  const COMMANDS = [
    { cmd: 'pv init', desc: 'Initialize .prompt-version.toml and prompts/' },
    { cmd: 'pv ui', desc: 'Open this dashboard in the browser' },
    {
      cmd: 'pvt serve -r /path/to/pv-test-repo --open',
      desc: 'Run the tool from prompt-versioning-tool; point -r at the repo where prompts/tests live',
    },
    { cmd: 'pv diff', desc: 'Semantic diff vs HEAD' },
    { cmd: 'pv commit -m "msg"', desc: 'Commit with validation' },
    { cmd: 'pv rollback prompts/x.yaml', desc: 'Restore file from HEAD~1 or --commit' },
    { cmd: 'pv history', desc: 'Version graph in terminal' },
    { cmd: 'pv consistency', desc: 'Check R/D/C/E/O consistency' },
  ];

  function renderCommands() {
    const el = byId('commands-list');
    if (!el) return;
    el.innerHTML = COMMANDS.map(function (c) {
      return (
        '<div class="command-row"><code class="command-cmd">' +
        escapeHtml(c.cmd) +
        '</code><span class="command-desc">' +
        escapeHtml(c.desc) +
        '</span></div>'
      );
    }).join('');
  }

  function setRepoUi(data) {
    const path = data.repo || null;
    const el = byId('repo-path');
    if (el) el.textContent = path || '—';
    if (path) api.setRepo(path);
    const badge = byId('init-badge');
    if (badge) {
      badge.classList.toggle('hidden', !!(data.initialized));
    }
  }

  function loadRepo() {
    return api
      .get('/ui/repo')
      .then(function (d) {
        setRepoUi(d);
        return d;
      })
      .catch(function () {
        setRepoUi({});
        return {};
      });
  }

  function loadOverview() {
    setGlobalLoading(true, 'Loading overview…');
    Promise.all([api.get('/dashboard/stats'), api.get('/dashboard/commits?limit=10')])
      .then(function (rows) {
        renderStats(rows[0]);
        renderCommitList('overview-commits', rows[1].commits || [], 'No commits yet.');
      })
      .catch(function () {
        renderStats({});
        renderCommitList('overview-commits', [], 'Failed to load.');
      })
      .finally(function () {
        setGlobalLoading(false);
      });
  }

  /**
   * Character-level diff for display (requires global Diff from diff.js).
   * Makes tiny edits (typos, extra spaces) visible in Before/After panes.
   */
  function renderDiffHtmlPair(before, after) {
    const a = before == null ? '' : String(before);
    const b = after == null ? '' : String(after);
    const DiffLib = typeof Diff !== 'undefined' ? Diff : null;
    if (!DiffLib || typeof DiffLib.diffChars !== 'function' || a.length + b.length > 120000) {
      return {
        old: a ? escapeHtml(a) : '',
        new: b ? escapeHtml(b) : '',
        plain: true,
      };
    }
    const parts = DiffLib.diffChars(a, b);
    let oldH = '';
    let newH = '';
    parts.forEach(function (p) {
      const v = escapeHtml(p.value);
      if (p.added) {
        newH += '<span class="diff-ins">' + v + '</span>';
      } else if (p.removed) {
        oldH += '<span class="diff-del">' + v + '</span>';
      } else {
        oldH += v;
        newH += v;
      }
    });
    return {
      old: oldH || '<span class="diff-empty">(empty)</span>',
      new: newH || '<span class="diff-empty">(empty)</span>',
      plain: false,
    };
  }

  function renderOperatorChip(op) {
    const code = op && op.code != null ? String(op.code) : '?';
    const name = op && op.name != null ? String(op.name) : '';
    const desc = op && op.description != null ? String(op.description) : '';
    const title = desc ? ' title="' + escapeHtml(desc).replace(/"/g, '&quot;') + '"' : '';
    return (
      '<span class="op-chip"' +
      title +
      '><code>' +
      escapeHtml(code) +
      '</code>' +
      (name ? '<span class="op-name">' + escapeHtml(name) + '</span>' : '') +
      '</span>'
    );
  }

  function renderDiffComponent(comp) {
    const label = comp.label || comp.component || 'component';
    const before = comp.before != null ? String(comp.before) : '';
    const after = comp.after != null ? String(comp.after) : '';
    const ops = comp.operators || [];
    const opRow =
      ops.length > 0
        ? '<div class="ops-summary" style="padding:0.5rem 1rem">' + ops.map(renderOperatorChip).join('') + '</div>'
        : '';
    const fmt = comp.formatting_only ? ' <span class="muted">(formatting only)</span>' : '';
    const pair = renderDiffHtmlPair(before, after);
    let oldInner = pair.old;
    let newInner = pair.new;
    if (pair.plain) {
      oldInner = before ? pair.old : '<span class="diff-empty">(empty)</span>';
      newInner = after ? pair.new : '<span class="diff-empty">(empty)</span>';
    }
    return (
      '<div class="diff-component">' +
      '<div class="diff-comp-title">' +
      escapeHtml(label) +
      fmt +
      '</div>' +
      opRow +
      '<div class="diff-split">' +
      '<div class="diff-pane-old-wrap">' +
      '<div class="diff-pane-label">Before</div>' +
      '<pre class="diff-pane diff-pane-old">' +
      oldInner +
      '</pre></div>' +
      '<div class="diff-pane-new-wrap">' +
      '<div class="diff-pane-label">After</div>' +
      '<pre class="diff-pane diff-pane-new">' +
      newInner +
      '</pre></div></div></div>'
    );
  }

  function renderDiffFile(item) {
    const path = item.path || '';
    const summary = item.operators_summary || [];
    const components = item.components || [];
    const summaryHtml =
      summary.length > 0
        ? '<div class="ops-summary">' + summary.map(renderOperatorChip).join('') + '</div>'
        : '<span class="muted">No operator tags on this file</span>';

    let body = '';
    if (components.length) {
      body = components.map(renderDiffComponent).join('');
    } else {
      body =
        '<p class="muted" style="padding:1rem">No component-level changes detected (or unchanged vs ref).</p>';
    }

    return (
      '<div class="diff-file-block">' +
      '<div class="diff-file-header">' +
      '<span class="diff-file-path">' +
      escapeHtml(path) +
      '</span>' +
      summaryHtml +
      '</div>' +
      body +
      '</div>'
    );
  }

  function diffMode() {
    var modeEl = byId('diff-mode');
    return (modeEl && modeEl.value) || 'working';
  }

  function selectedOptionText(sel) {
    if (!sel || sel.selectedIndex < 0) return '';
    return sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].textContent : '';
  }

  function renderDiffCompareHeader(data, filePath, mode) {
    var oldRef = data.ref || '';
    var newRef = data.new_ref || '';
    var aSel = byId('diff-commit-a');
    var bSel = byId('diff-commit-b');
    var aLabel = mode === 'commits' ? selectedOptionText(aSel) : oldRef;
    var bLabel = mode === 'commits' ? selectedOptionText(bSel) : 'Working tree';
    var html = '<div class="diff-compare-header">';
    html += '<div><strong>File</strong><code>' + escapeHtml(filePath || data.path || '') + '</code></div>';
    html += '<div><strong>Before</strong><code title="' + escapeHtml(oldRef) + '">' + escapeHtml(aLabel || oldRef) + '</code></div>';
    html += '<div><strong>After</strong><code title="' + escapeHtml(newRef) + '">' + escapeHtml(bLabel || newRef) + '</code></div>';
    if (mode === 'commits') {
      html += '<div class="diff-full-shas"><span>Full A: <code>' + escapeHtml(oldRef) + '</code></span><span>Full B: <code>' + escapeHtml(newRef) + '</code></span></div>';
    }
    html += '</div>';
    return html;
  }

  function setDiffModeUi() {
    var commits = diffMode() === 'commits';
    var refWrap = byId('diff-working-ref-wrap');
    var hint = byId('diff-commit-hint');
    var controls = document.querySelectorAll('.diff-commit-control');
    if (refWrap) refWrap.classList.toggle('hidden', commits);
    if (hint) hint.classList.toggle('hidden', !commits);
    controls.forEach(function (el) {
      el.classList.toggle('hidden', !commits);
    });
    if (commits) return loadDiffCommitOptions();
    return Promise.resolve();
  }

  function loadDiffCommitOptions() {
    var fileSel = byId('diff-file-select');
    var filePath = fileSel && fileSel.value ? String(fileSel.value).trim() : '';
    var aSel = byId('diff-commit-a');
    var bSel = byId('diff-commit-b');
    if (!aSel || !bSel || !filePath) return Promise.resolve();
    var prevA = aSel.value;
    var prevB = bSel.value;
    aSel.innerHTML = '<option value="">Loading commits…</option>';
    bSel.innerHTML = '<option value="">Loading commits…</option>';
    return api.get('/ui/commits?limit=200&path=' + encodeURIComponent(filePath)).then(function (data) {
      var commits = data.commits || [];
      function fill(sel, previous, fallbackIndex) {
        sel.innerHTML = '';
        commits.forEach(function (c) {
          var opt = document.createElement('option');
          opt.value = c.sha;
          opt.textContent = (c.short || String(c.sha || '').slice(0, 7)) + ' — ' + (c.message || '(no message)');
          opt.title = (c.sha || '') + ' — ' + (c.message || '');
          sel.appendChild(opt);
        });
        if (!commits.length) {
          var empty = document.createElement('option');
          empty.value = '';
          empty.textContent = 'No commits found for this file';
          sel.appendChild(empty);
          return;
        }
        if (previous && commits.some(function (c) { return c.sha === previous; })) {
          sel.value = previous;
        } else {
          sel.selectedIndex = Math.min(fallbackIndex, commits.length - 1);
        }
      }
      fill(aSel, prevA, Math.min(1, commits.length - 1));
      fill(bSel, prevB, 0);
    });
  }

  function loadDiff() {
    const mode = diffMode();
    const refEl = byId('diff-ref');
    let ref = (refEl && refEl.value) || 'HEAD';
    let newRef = 'WORKING';
    const fileSel = byId('diff-file-select');
    const filePath = fileSel && fileSel.value ? String(fileSel.value).trim() : '';
    const out = byId('diff-content');
    if (!filePath) {
      if (out) {
        out.innerHTML = '<p class="muted">Select a prompt file above, then click Refresh.</p>';
      }
      return;
    }
    if (mode === 'commits') {
      const aSel = byId('diff-commit-a');
      const bSel = byId('diff-commit-b');
      ref = aSel && aSel.value ? aSel.value : '';
      newRef = bSel && bSel.value ? bSel.value : '';
      if (!ref || !newRef) {
        if (out) out.innerHTML = '<p class="muted">Select commit A and commit B first.</p>';
        return;
      }
      if (ref === newRef) {
        if (out) out.innerHTML = '<p class="muted">Choose two different commits to compare.</p>';
        return;
      }
    }
    if (out) out.innerHTML = '<p class="muted">Loading…</p>';
    setGlobalLoading(true, 'Computing semantic diff…');
    let q = '/ui/diff?ref=' + encodeURIComponent(ref) + '&new_ref=' + encodeURIComponent(newRef) + '&path=' + encodeURIComponent(filePath);
    api
      .get(q)
      .then(function (data) {
        const items = data.items || [];
        if (!items.length) {
          if (out) {
            out.innerHTML =
              '<p class="muted">No changes in <code>' +
              escapeHtml(filePath) +
              '</code> vs <code>' +
              escapeHtml(ref) +
              '</code></p>';
          }
          return;
        }
        if (out) {
          out.innerHTML = renderDiffCompareHeader(data, filePath, mode) + items.map(renderDiffFile).join('');
        }
      })
      .catch(function (e) {
        if (out) out.innerHTML = '<p class="muted">' + escapeHtml(String(e.message || e)) + '</p>';
      })
      .finally(function () {
        setGlobalLoading(false);
      });
  }

  function labelColor(label, hasNote) {
    if (!hasNote) return { bg: '#f6f8fa', border: '#8c959f', text: '#57606a' };
    var l = String(label || '').toLowerCase();
    if (l === 'major') return { bg: '#ffebe9', border: '#d1242f', text: '#82071e' };
    if (l === 'minor') return { bg: '#fff8c5', border: '#bf8700', text: '#7d4e00' };
    if (l === 'patch') return { bg: '#dafbe1', border: '#1f883d', text: '#116329' };
    return { bg: '#f6f8fa', border: '#8c959f', text: '#57606a' };
  }

  function historyBadge(label) {
    var l = String(label || 'unknown').toUpperCase();
    var cls = 'pv-history-badge pv-history-badge--unknown';
    if (l === 'PATCH') cls = 'pv-history-badge pv-history-badge--patch';
    if (l === 'MINOR') cls = 'pv-history-badge pv-history-badge--minor';
    if (l === 'MAJOR') cls = 'pv-history-badge pv-history-badge--major';
    return '<span class="' + cls + '">' + escapeHtml(l || 'UNKNOWN') + '</span>';
  }


  function historyOpsHtml(ops) {
    if (!ops || !ops.length) return '<span class="muted">—</span>';
    return ops.map(function (op) {
      return '<span class="pv-history-op">' + escapeHtml(op) + '</span>';
    }).join('');
  }

  function historyComponentsHtml(components) {
    if (!components || !components.length) return '<span class="muted">—</span>';
    return components.map(function (c) {
      return '<span class="pv-history-component">' + escapeHtml(c) + '</span>';
    }).join('');
  }

  function populateHistoryFilters(data) {
    function fillSelect(id, values, firstLabel) {
      var sel = byId(id);
      if (!sel) return;
      var current = sel.value;
      sel.innerHTML = '<option value="">' + escapeHtml(firstLabel) + '</option>';
      (values || []).forEach(function (v) {
        var opt = document.createElement('option');
        opt.value = v;
        opt.textContent = v;
        sel.appendChild(opt);
      });
      if (current && (values || []).indexOf(current) !== -1) sel.value = current;
    }
    var filters = (data && data.filters) || {};
    fillSelect('history-prompt-filter', filters.prompt_ids || [], 'All prompts');
    fillSelect('history-path-filter', filters.paths || [], 'All paths');
    fillSelect('history-operator-filter', filters.operators || [], 'All');
  }

  function filteredHistoryItems() {
    var items = (historyPayload && historyPayload.items) || [];
    var prompt = (byId('history-prompt-filter') || {}).value || '';
    var path = (byId('history-path-filter') || {}).value || '';
    var label = (byId('history-label-filter') || {}).value || '';
    var op = (byId('history-operator-filter') || {}).value || '';
    var search = ((byId('history-search') || {}).value || '').trim().toLowerCase();
    return items.filter(function (item) {
      if (prompt && item.prompt_id !== prompt) return false;
      if (path && item.path !== path) return false;
      if (label && String(item.label || '').toLowerCase() !== label) return false;
      if (op && (item.operators || []).indexOf(op) === -1) return false;
      if (search) {
        var hay = [item.commit, item.short, item.message].join(' ').toLowerCase();
        if (hay.indexOf(search) === -1) return false;
      }
      return true;
    });
  }

  function renderHistoryTimeline() {
    var list = byId('history-list');
    var empty = byId('history-empty');
    var summary = byId('history-summary');
    if (!list) return;
    var rows = filteredHistoryItems();
    if (!rows.length) {
      list.innerHTML = '';
      renderHistorySummary([]);
      if (empty) {
        empty.classList.remove('hidden');
        var search = ((byId('history-search') || {}).value || '').trim();
        empty.innerHTML = historyPayload && historyPayload.has_notes
          ? 'No versions match the current filters' + (search ? ' or search <code>' + escapeHtml(search) + '</code>' : '') + '. Clear filters to see the timeline.'
          : 'No PromptVer history found. Run <code>pv commit</code> or analyze a prompt to create semantic notes.';
      }
      return;
    }
    if (empty) empty.classList.add('hidden');
    renderHistorySummary(rows);
    list.innerHTML = rows.map(function (item, idx) {
      var date = (item.date || '').slice(0, 16) || '—';
      var prompt = item.prompt_id || 'unknown prompt';
      var path = item.path || '—';
      var opsText = (item.operators || []).join(',') || '—';
      var compsText = (item.changed_components || []).join(', ') || '—';
      var dotCls = 'pv-history-dot--' + String(item.label || 'unknown').toLowerCase();
      return (
        '<article class="pv-history-event" data-history-idx="' + idx + '">' +
          '<div class="pv-history-rail"><span class="pv-history-line"></span><span class="pv-history-dot ' + dotCls + '"></span></div>' +
          '<div class="pv-history-event-main">' +
            '<div class="pv-history-event-top">' +
              '<code class="pv-history-sha">' + escapeHtml(item.short || '') + '</code>' +
              '<span class="pv-history-date">' + escapeHtml(date) + '</span>' +
              '<strong class="pv-history-prompt">' + escapeHtml(prompt) + '</strong>' +
              '<span class="pv-history-path">' + escapeHtml(path) + '</span>' +
            '</div>' +
            '<div class="pv-history-event-meta">' +
              historyBadge(item.label) +
              '<span class="pv-history-inline">·</span>' +
              '<span class="pv-history-inline">' + escapeHtml(opsText) + '</span>' +
              '<span class="pv-history-inline">·</span>' +
              '<span class="pv-history-inline">' + escapeHtml(compsText) + '</span>' +
            '</div>' +
            '<div class="pv-history-event-message">“' + escapeHtml(item.message || '—') + '”</div>' +
            '<div class="pv-history-event-chips">' +
              '<span class="pv-history-chip-label">Operators</span><div class="pv-history-ops">' + historyOpsHtml(item.operators) + '</div>' +
              '<span class="pv-history-chip-label">Changed</span><div class="pv-history-components">' + historyComponentsHtml(item.changed_components) + '</div>' +
            '</div>' +
          '</div>' +
          '<div class="pv-history-event-actions">' +
            '<button type="button" class="btn secondary pv-history-detail-btn">Details</button>' +
            '<button type="button" class="btn secondary pv-history-diff-btn">Diff</button>' +
          '</div>' +
        '</article>'
      );
    }).join('');
    renderHistoryMap(rows);
  }

  function renderHistorySummary(rows) {
    var summary = byId('history-summary');
    if (!summary) return;
    var total = rows.length;
    var prompts = {};
    var labels = { patch: 0, minor: 0, major: 0, unknown: 0 };
    rows.forEach(function (item) {
      if (item.prompt_id) prompts[item.prompt_id] = true;
      var l = String(item.label || 'unknown').toLowerCase();
      labels[labels.hasOwnProperty(l) ? l : 'unknown']++;
    });
    summary.innerHTML =
      '<span class="pv-history-summary-card"><strong>' + total + '</strong><small>Total versions</small></span>' +
      '<span class="pv-history-summary-card"><strong>' + Object.keys(prompts).length + '</strong><small>Prompts</small></span>' +
      '<span class="pv-history-summary-card pv-history-summary-card--patch"><strong>' + labels.patch + '</strong><small>PATCH</small></span>' +
      '<span class="pv-history-summary-card pv-history-summary-card--minor"><strong>' + labels.minor + '</strong><small>MINOR</small></span>' +
      '<span class="pv-history-summary-card pv-history-summary-card--major"><strong>' + labels.major + '</strong><small>MAJOR</small></span>' +
      '<span class="pv-history-summary-card pv-history-summary-card--unknown"><strong>' + labels.unknown + '</strong><small>Unknown</small></span>';
  }

  function renderHistoryMap(rows) {
    var host = byId('history-map');
    if (!host) return;
    if (!rows.length) {
      host.innerHTML = '<p class="muted">No semantic versions match the current filters.</p>';
      return;
    }
    var groups = {};
    rows.slice().reverse().forEach(function (item) {
      var key = item.prompt_id || item.path || 'unknown prompt';
      if (!groups[key]) groups[key] = [];
      groups[key].push(item);
    });
    host.innerHTML = Object.keys(groups).sort().map(function (key) {
      var cards = groups[key].map(function (item, idx) {
        var label = String(item.label || 'unknown').toLowerCase();
        var ops = (item.operators || []).slice(0, 3).join(',') || '—';
        var components = (item.changed_components || []).slice(0, 3).join(', ') || '—';
        var date = (item.date || '').slice(0, 10) || '';
        return (
          '<button type="button" class="pv-history-map-card pv-history-map-card--' + escapeHtml(label) + '" data-history-node-id="' + escapeHtml(item.node_id || '') + '">' +
            '<span class="pv-history-map-step">' + escapeHtml(String(idx + 1)) + '</span>' +
            '<code>' + escapeHtml(item.short || '') + '</code>' +
            '<strong>' + escapeHtml(String(item.label || 'unknown').toUpperCase()) + '</strong>' +
            '<span>' + escapeHtml(ops) + '</span>' +
            '<small>' + escapeHtml(components) + '</small>' +
            '<em>' + escapeHtml(date) + '</em>' +
          '</button>'
        );
      }).join('<span class="pv-history-map-arrow">→</span>');
      return (
        '<section class="pv-history-map-lane">' +
          '<header><strong>' + escapeHtml(key) + '</strong><span>' + groups[key].length + ' versions</span></header>' +
          '<div class="pv-history-map-scroll">' + cards + '</div>' +
        '</section>'
      );
    }).join('');
  }

  function historyGraphDataFromRows(rows) {
    var ids = {};
    var nodes = rows.slice().reverse().map(function (item) {
      ids[item.node_id] = true;
      return item;
    });
    var edges = [];
    nodes.forEach(function (item) {
      (item.parents || []).forEach(function (parent) {
        var parentId = parent + '::' + (item.path || item.prompt_id || 'prompt');
        if (!ids[parentId]) return;
        var edgeLabel = String(item.label || 'unknown').toUpperCase() + ' · ' + ((item.operators || []).slice(0, 3).join(',') || '—');
        edges.push({ from: parentId, to: item.node_id, label: edgeLabel, title: edgeLabel });
      });
    });
    return { nodes: nodes, edges: edges };
  }

  function fullHistoryGraphData() {
    if (!historyPayload) return { nodes: [], edges: [] };
    var prompt = (byId('history-prompt-filter') || {}).value || '';
    var promptIds = ((historyPayload.filters || {}).prompt_ids || []);
    if (!prompt && promptIds.length > 1) {
      return { nodes: [], edges: [], needsPrompt: true, promptCount: promptIds.length };
    }
    var graph = historyPayload.graph || historyPayload;
    var nodes = graph.nodes || [];
    if (prompt) {
      nodes = nodes.filter(function (n) { return n.prompt_id === prompt; });
    }
    var ids = {};
    nodes.forEach(function (n) { ids[n.id || n.node_id] = true; });
    var edges = (graph.edges || []).filter(function (e) {
      var source = e.source || e.from;
      var target = e.target || e.to;
      return ids[source] && ids[target];
    });
    return {
      nodes: nodes,
      edges: edges,
    };
  }

  function buildGraphFromData(data) {
    const container = byId('graph-network');
    if (!container || typeof vis === 'undefined') return;
    if (graphNetwork) {
      graphNetwork.destroy();
      graphNetwork = null;
    }
    const rawNodes = data.nodes || [];
    const rawEdges = data.edges || [];
    if (data.needsPrompt) {
      container.innerHTML =
        '<p class="muted" style="padding:2rem;text-align:center">Select one prompt to view its branch graph. This history contains ' +
        escapeHtml(String(data.promptCount || 'multiple')) +
        ' prompts.</p>';
      return;
    }
    if (!rawNodes.length) {
      container.innerHTML =
        '<p class="muted" style="padding:2rem;text-align:center">No history nodes match the current filters.</p>';
      return;
    }
    var warn = byId('history-graph-warning');
    if (warn) {
      if (rawNodes.length > 80) {
        warn.classList.remove('hidden');
        warn.textContent = 'Large graph: showing ' + rawNodes.length + ' nodes. Filter by prompt id for a clearer view.';
      } else {
        warn.classList.add('hidden');
        warn.textContent = '';
      }
    }

    const nodes = new vis.DataSet(
      rawNodes.map(function (n) {
        const pid = String(n.prompt_id || n.path || '(prompt)');
        const pidShort = pid.length > 28 ? pid.slice(0, 25) + '…' : pid;
        const sha = n.short || n.sha_short || (n.commit || n.id || '').slice(0, 7);
        const ops = (n.operators || []).slice(0, 3).join(',') || '—';
        const label = String(n.label || 'unknown').toUpperCase();
        const c = labelColor(n.label, n.has_note);
        const tip = [
          pid,
          n.commit || n.id || '',
          label + ' · ' + ops,
          n.message || '',
        ].filter(Boolean).join('\n');
        return {
          id: n.node_id || n.id,
          label: pidShort + '\n' + sha + '\n' + label + ' · ' + ops,
          title: tip,
          shape: 'box',
          shapeProperties: { borderRadius: 14 },
          margin: 20,
          borderWidth: 2,
          font: {
            multi: false,
            size: 13,
            color: c.text,
            face: 'Plus Jakarta Sans, system-ui, sans-serif',
            align: 'center',
          },
          color: {
            background: c.bg,
            border: c.border,
            highlight: { background: c.bg, border: '#0969da' },
          },
          widthConstraint: { minimum: 190, maximum: 320 },
          shadow: {
            enabled: true,
            color: 'rgba(31, 35, 40, 0.08)',
            size: 10,
            x: 0,
            y: 2,
          },
        };
      })
    );

    const edges = new vis.DataSet(
      rawEdges.map(function (e, i) {
        const lbl = e.label || e.operator_label || e.operator || '';
        return {
          id: 'e' + i,
          from: e.from || e.source,
          to: e.to || e.target,
          label: rawEdges.length > 45 ? '' : lbl,
          title: e.title || lbl,
          arrows: { to: { enabled: true, scaleFactor: 1.2 } },
          width: 2.5,
          color: { color: '#8c959f', highlight: '#5a9fd4' },
          font: {
            size: 12,
            color: '#57606a',
            strokeWidth: 4,
            strokeColor: '#f6f8fa',
            face: 'Plus Jakarta Sans, system-ui, sans-serif',
            align: 'horizontal',
          },
        };
      })
    );

    const netData = { nodes: nodes, edges: edges };

    const interaction = {
      hover: true,
      tooltipDelay: 60,
      zoomView: true,
      dragView: true,
      navigationButtons: true,
      keyboard: { enabled: true },
    };

    const hierarchicalOpts = {
      layout: {
        hierarchical: {
          enabled: true,
          direction: 'LR',
          sortMethod: 'directed',
          nodeSpacing: 300,
          levelSeparation: 290,
          treeSpacing: 300,
          blockShifting: true,
          edgeMinimization: true,
        },
      },
      physics: false,
      interaction: interaction,
      edges: {
        smooth: { type: 'cubicBezier', forceDirection: 'horizontal', roundness: 0.42 },
      },
    };

    container.innerHTML = '';
    graphNetwork = new vis.Network(container, netData, hierarchicalOpts);
    graphNetwork.on('click', function (params) {
      if (!params.nodes || !params.nodes.length) return;
      var id = params.nodes[0];
      var item = ((historyPayload && historyPayload.items) || []).find(function (x) {
        return x.node_id === id;
      });
      if (item) showHistoryDetails(item);
    });

    function fitAnimated() {
      if (!graphNetwork) return;
      try {
        graphNetwork.fit({
          animation: { duration: 480, easingFunction: 'easeInOutQuad' },
          padding: 100,
        });
      } catch (err) {
        /* ignore */
      }
    }

    setTimeout(fitAnimated, 80);
  }

  function showHistoryDetails(item) {
    openHistoryDetailsPopup(item);
  }

  function buildHistoryDetailsHtml(item) {
    var violations = item.violations || [];
    var components = item.changed_components && item.changed_components.length ? item.changed_components.join(', ') : '—';
    var parents = item.parents && item.parents.length ? item.parents.map(function (p) { return '<code>' + escapeHtml(p.slice(0, 7)) + '</code>'; }).join(', ') : '—';
    var diffUrl = '#';
    if (item.path && item.parents && item.parents.length) {
      diffUrl = '#diff';
    }
    var h = '';
    h += '<dl class="pv-history-detail-grid">';
    h += '<dt>Commit</dt><dd><code>' + escapeHtml(item.commit || '') + '</code></dd>';
    h += '<dt>Parents</dt><dd>' + parents + '</dd>';
    h += '<dt>Date</dt><dd>' + escapeHtml(item.date || '—') + '</dd>';
    h += '<dt>Author</dt><dd>' + escapeHtml(item.author || '—') + '</dd>';
    h += '<dt>Prompt id</dt><dd>' + escapeHtml(item.prompt_id || '—') + '</dd>';
    h += '<dt>Path</dt><dd>' + escapeHtml(item.path || '—') + '</dd>';
    h += '<dt>Short SHA</dt><dd><code>' + escapeHtml(item.short || '—') + '</code></dd>';
    h += '<dt>Has Git note</dt><dd>' + escapeHtml(item.has_note ? 'true' : 'false') + '</dd>';
    h += '<dt>Source blob</dt><dd><code>' + escapeHtml(item.source_blob_sha || '—') + '</code></dd>';
    h += '<dt>Label</dt><dd>' + historyBadge(item.label) + '</dd>';
    h += '<dt>Changed components</dt><dd>' + escapeHtml(components) + '</dd>';
    h += '</dl>';
    h += buildHistoryOperatorDetailsHtml(item);
    if (item.reasoning) {
      h += '<h4>Reasoning</h4><p class="pv-history-reasoning">' + escapeHtml(item.reasoning).replace(/\n/g, '<br>') + '</p>';
    }
    if (violations.length) {
      h += '<h4>Violations</h4><ul class="pv-history-violations">';
      violations.forEach(function (v) {
        h += '<li><strong>' + escapeHtml(v.check_id || v.severity || 'violation') + '</strong> ' + escapeHtml(v.message || '') + '</li>';
      });
      h += '</ul>';
    }
    if (item.path) {
      h += '<button type="button" class="btn secondary" id="history-open-diff">Open semantic diff</button>';
    }
    return h;
  }

  function buildHistoryOperatorDetailsHtml(item) {
    var details = item.operator_details || [];
    var codes = item.operators || [];
    if (!details.length && codes.length) {
      details = codes.map(function (code, i) {
        return {
          code: code,
          name: (item.operator_names || [])[i] || code,
          description: '',
        };
      });
    }
    if (!details.length) {
      return '<h4>Operators</h4><p class="muted">No PromptVer operator was stored for this version.</p>';
    }
    var html = '<h4>Operators</h4><div class="pv-history-operator-list">';
    details.forEach(function (op) {
      html += '<article class="pv-history-operator-detail">';
      html += '<div class="pv-history-operator-title">';
      html += '<span class="pv-history-op">' + escapeHtml(op.code || '?') + '</span>';
      html += '<strong>' + escapeHtml(op.name || op.code || 'Unknown operator') + '</strong>';
      html += '</div>';
      if (op.description) {
        html += '<p>' + escapeHtml(op.description) + '</p>';
      }
      html += '</article>';
    });
    html += '</div>';
    return html;
  }

  function wireHistoryDiffButton(scope, item) {
    var btn = scope && scope.querySelector ? scope.querySelector('#history-open-diff') : byId('history-open-diff');
    if (btn) {
      btn.addEventListener('click', function () {
        var diffBtn = document.querySelector('.nav-item[data-view="diff"]');
        if (diffBtn) diffBtn.click();
        setTimeout(function () {
          var sel = byId('diff-file-select');
          var mode = byId('diff-mode');
          if (mode) mode.value = 'working';
          setDiffModeUi();
          if (sel && item.path) {
            sel.value = item.path;
            loadDiff();
          }
        }, 120);
      });
    }
  }

  function openHistoryDetailsPopup(item) {
    selectedHistoryItem = item;
    var overlay = byId('history-detail-overlay');
    var body = byId('history-detail-modal-body');
    if (!overlay || !body || !item) return;
    body.innerHTML = buildHistoryDetailsHtml(item);
    wireHistoryDiffButton(body, item);
    overlay.classList.remove('hidden');
    overlay.setAttribute('aria-hidden', 'false');
  }

  function closeHistoryDetailsPopup() {
    var overlay = byId('history-detail-overlay');
    if (!overlay) return;
    overlay.classList.add('hidden');
    overlay.setAttribute('aria-hidden', 'true');
  }

  function loadHistory() {
    setGlobalLoading(true, 'Loading PromptVer history…');
    api.get('/ui/history?limit=500')
      .then(function (data) {
        historyPayload = data || { items: [], nodes: [], edges: [] };
        lastGraphPayload = historyPayload;
        populateHistoryFilters(historyPayload);
        renderHistoryTimeline();
      })
      .catch(function (e) {
        var empty = byId('history-empty');
        if (empty) {
          empty.classList.remove('hidden');
          empty.innerHTML = escapeHtml(String(e.message || e));
        }
      })
      .finally(function () {
        setGlobalLoading(false);
      });
  }

  function fillFileSelect(selectId, files, emptyLabel) {
    const sel = byId(selectId);
    if (!sel) return;
    sel.innerHTML = '';
    (files || []).forEach(function (f) {
      const o = document.createElement('option');
      o.value = f;
      o.textContent = f;
      sel.appendChild(o);
    });
    if (!files || !files.length) {
      const o = document.createElement('option');
      o.value = '';
      o.textContent = emptyLabel || 'No prompt files — run pv init';
      sel.appendChild(o);
    }
  }

  function fillCommitFileSelect(files) {
    fillFileSelect('commit-file-select', files, 'No prompt files — run pv init');
  }

  function fillDiffFileSelect(files) {
    fillFileSelect('diff-file-select', files, 'No prompt files — run pv init');
  }

  function refreshCommitFiles() {
    setGlobalLoading(true, 'Loading repository…');
    return api
      .get('/ui/repo')
      .then(function (d) {
        setRepoUi(d);
        const files = d.prompt_files || [];
        fillCommitFileSelect(files);
        fillDiffFileSelect(files);
        return d;
      })
      .finally(function () {
        setGlobalLoading(false);
      });
  }

  /** Load working-tree YAML for the selected prompt into the commit editor. */
  function loadPromptIntoEditor() {
    const sel = byId('commit-file-select');
    const path = sel && sel.value;
    const hidden = byId('commit-body');
    if (!path || !hidden) {
      return Promise.resolve();
    }
    if (_autosaveTimer) {
      clearTimeout(_autosaveTimer);
      _autosaveTimer = null;
    }
    setAutosaveStatus('Auto-save ready', false);
    setGlobalLoading(true, 'Loading prompt file…');
    return api
      .get('/ui/prompt?path=' + encodeURIComponent(path) + '&include_components=true')
      .then(function (d) {
        _lastComponentLabels = applyUiComponentLabelOverrides(
          Object.assign({}, DEFAULT_COMPONENT_LABELS, d.component_labels || {})
        );
        let comps = d.components || {};
        if ((!comps || !Object.keys(comps).length) && d.content) {
          const y = getJsYaml();
          if (y) {
            try {
              comps = componentsFromParsedYaml(y.load(d.content));
            } catch (e) {
              /* use empty comps; parse_error may explain */
            }
          }
        }
        renderStructuredEditor(
          comps,
          _lastComponentLabels,
          d.parse_error || null,
          d.parse_warning || null
        );
        try {
          syncCommitBodyFromEditorsNow();
          var statusMsg = 'Loaded from working tree';
          if (d.cached_decomposition && !d.cached_decomposition_stale) {
            statusMsg += ' — click Decompose to split into R/D/C_tx/E/O/C/H/M/T';
          }
          setAutosaveStatus(statusMsg, false);
        } catch (e) {
          showResult('commit-result', false, escapeHtml(String(e.message || e)));
          return;
        }
        showResult(
          'commit-result',
          true,
          'Loaded <code>' + escapeHtml(d.path || path) + '</code> — edit fields below, then save &amp; commit.'
        );
      })
      .catch(function (e) {
        showResult('commit-result', false, escapeHtml(String(e.message || e)));
      })
      .finally(function () {
        setGlobalLoading(false);
      });
  }

  function _setCommitPanelMeta(title, hint) {
    var titleEl = document.querySelector('#commit-yaml-preview .pv-yaml-preview-title');
    var hintEl = document.querySelector('#commit-yaml-preview .pv-yaml-preview-hint');
    if (titleEl) titleEl.textContent = title || 'Prompt fields';
    if (hintEl) {
      hintEl.textContent =
        hint ||
        'Plain text for instructions and role; structured blocks use YAML. Empty fields are omitted from the file.';
    }
  }

  function _hideLegacyDecomposePanel() {
    var legacy = byId('decompose-result');
    if (legacy) legacy.classList.add('hidden');
  }

  function _buildDecomposeCardsHtml(components, options) {
    var opts = options || {};
    var readonly = !!opts.readonly;
    var html = opts.banner || '';
    DECOMPOSE_KEY_ORDER.forEach(function (key) {
      var val = components[key];
      var meta = DECOMPOSE_COMPONENT_META[key] || { name: key, desc: '' };
      var isNull =
        val == null || String(val).trim().toLowerCase() === 'null' || String(val).trim() === '';
      var content = isNull ? '' : String(val);
      var rows = _decomposeTextareaRows(key);
      html +=
        '<div class="pv-decompose-card">'
        + '<div class="pv-decompose-card-head">'
        + '<span class="pv-decompose-card-key">' + escapeHtml(key) + '</span>'
        + '<span class="pv-decompose-card-name">' + escapeHtml(meta.name) + '</span>'
        + '<span class="pv-decompose-card-desc">' + escapeHtml(meta.desc) + '</span>'
        + '</div>'
        + '<textarea class="pv-decompose-card-edit"'
        + (readonly ? '' : ' data-decompose-key="' + key + '"')
        + ' rows="' + rows + '" spellcheck="false"'
        + (readonly ? ' readonly' : ' autocomplete="off" placeholder="Empty — leave blank to omit"')
        + '>'
        + escapeHtml(content)
        + '</textarea>'
        + '</div>';
    });
    return html;
  }

  function _decomposeTextareaRows(key) {
    if (key === 'M' || key === 'H') return 2;
    if (key === 'E') return 8;
    if (key === 'D' || key === 'O' || key === 'C_tx') return 4;
    return 3;
  }

  function _syncCommitBodyFromDecompose() {
    var y = getJsYaml();
    if (!y) return;
    var doc = {};
    var host = byId('commit-yaml-components');
    if (!host) return;
    DECOMPOSE_KEY_ORDER.forEach(function (key) {
      var ta = host.querySelector('textarea[data-decompose-key="' + key + '"]');
      if (!ta) return;
      var raw = (ta.value || '').trim();
      if (!raw || raw.toLowerCase() === 'null' || raw.toLowerCase() === 'unspecified') return;
      var meta = DECOMPOSE_COMPONENT_META[key];
      var yamlKey = meta ? meta.yaml : key;
      if (yamlKey === 'hyperparameters' || yamlKey === 'test_set' || yamlKey === 'output_schema') {
        try { doc[yamlKey] = y.load(raw); } catch (e) { doc[yamlKey] = raw; }
      } else {
        doc[yamlKey] = raw;
      }
    });
    var hidden = byId('commit-body');
    if (hidden) {
      hidden.value = y.dump(doc, { indent: 2, lineWidth: 100, flowLevel: -1, noRefs: true }).replace(/\s+$/, '');
    }
  }

  function renderDecomposedComponents(components) {
    var wrap = byId('commit-yaml-preview');
    var host = byId('commit-yaml-components');
    if (!wrap || !host) return;

    _hideLegacyDecomposePanel();
    _decomposeActive = true;
    _setCommitPanelMeta(
      'Decomposed components',
      'Parts from LLM decomposition (R, D, C_tx, E, O, C, H, M, T). Edit each part below — YAML is built on commit.'
    );

    wrap.classList.remove('hidden');
    host.innerHTML = _buildDecomposeCardsHtml(components || {}, { readonly: false });
    _syncCommitBodyFromDecompose();
  }

  function decomposePrompt() {
    var sel = byId('commit-file-select');
    var path = sel && sel.value;
    if (!path) {
      showResult('commit-result', false, 'Select a prompt file first.');
      return;
    }

    setGlobalLoading(true, 'Decomposing prompt\u2026');

    api.post('/ui/decompose', { path: path })
      .then(function (data) {
        renderDecomposedComponents(data.components);
        showResult(
          'commit-result',
          true,
          'Decomposition complete — edit the parts below, then save &amp; commit.'
        );
      })
      .catch(function (e) {
        showResult('commit-result', false, 'Decomposition failed: ' + escapeHtml(String(e.message || e)));
      })
      .finally(function () {
        setGlobalLoading(false);
      });
  }

  function showResult(id, ok, html) {
    const el = byId(id);
    if (!el) return;
    el.classList.remove('hidden', 'ok', 'err');
    el.classList.add(ok ? 'ok' : 'err');
    el.innerHTML = html;
  }

  function closeCommitModal() {
    const overlay = byId('commit-modal-overlay');
    if (overlay) {
      overlay.classList.add('hidden');
      overlay.setAttribute('aria-hidden', 'true');
    }
    _pendingCommitPayload = null;
  }

  function violationSevClass(sev) {
    const u = String(sev || '').toUpperCase();
    if (u === 'BLOCK') return 'block';
    if (u === 'WARN' || u === 'WARNING') return 'warn';
    return 'other';
  }

  function scoreLabel(score) {
    const n = Number(score || 0);
    if (n <= 0) return 'patch';
    if (n === 1) return 'minor';
    return 'major';
  }

  function stepTriggeredLabel(step) {
    var map = {
      task: 'Step 1 — Task family changed',
      output_contract: 'Step 2 — Output contract changed',
      constraint_contract: 'Step 3 — Constraint contract changed',
      example_drift: 'Step 4 — Example drift',
      role_contract: 'Step 5 — Role contract changed',
      default: 'Step 7 — Default / safety net',
    };
    var key = String(step || '').trim().toLowerCase();
    return map[key] || (key ? key.replace(/_/g, ' ') : '—');
  }

  function constraintTypeLabel(ct) {
    var key = String(ct || '').trim().toLowerCase();
    if (!key || key === 'none') return '';
    var map = {
      style: 'Style',
      safety: 'Safety',
      decision_rule: 'Decision rule',
      hard_validity: 'Hard validity',
    };
    return map[key] || key.replace(/_/g, ' ');
  }

  function labelSourceLabel(src) {
    var map = {
      structured_context: 'Structured 7-step classifier',
      structured_context_xi_guard: 'Structured classifier + ξ safety guard',
      legacy_max_fallback: 'Fallback (operator audit max)',
      xi_hard_guard: 'ξ consistency hard guard',
      direct_llm: 'Direct LLM semver',
      legacy_max: 'Legacy max (η · μ · ξ · δ)',
    };
    var key = String(src || '').trim();
    return map[key] || key || '—';
  }

  function isStructuredDecisionMode(lb) {
    return lb && String(lb.final_decision_mode || '') === 'structured_context';
  }

  function buildStructuredDecisionSection(lb, opts) {
    opts = opts || {};
    if (!lb || typeof lb !== 'object') return '';
    var mode = String(lb.final_decision_mode || '');
    var finalLabel = String(lb.final_label || scoreLabel(lb.final_score || 0)).toUpperCase();
    var step = String(lb.structured_step_triggered || '').trim();
    var cType = constraintTypeLabel(lb.structured_constraint_type);
    var source = String(lb.final_label_source || lb.escalation_source || '');
    var reasoning = String(lb.structured_reasoning || lb.delta_reasoning || '').trim();
    var conf = lb.structured_confidence;
    var dim = String(lb.structured_dimension || lb.delta_dimension || '').trim();

    var marginTop = opts.marginTop === false ? '' : ' style="margin-top:0.75rem"';
    var h = '<div class="pv-popup-panel pv-popup-panel--structured-decision"' + marginTop + '>';
    h += '<div class="pv-popup-panel-title">Version label decision</div>';
    if (mode === 'structured_context') {
      h +=
        '<p class="pv-popup-section-lead muted" style="margin:0.35rem 0 0.65rem">The final PATCH / MINOR / MAJOR label comes from the <strong>structured 7-step classifier</strong>.</p>';
    } else if (mode) {
      h +=
        '<p class="pv-popup-section-lead muted" style="margin:0.35rem 0 0.65rem">Decision mode: <code>' +
        escapeHtml(mode) +
        '</code></p>';
    }
    h += '<dl class="pv-popup-grid" style="margin-top:0.35rem">';
    h +=
      '<div class="pv-popup-grid-row"><dt>Final label</dt><dd><strong class="pv-label-chip pv-label-chip--' +
      escapeHtml(finalLabel.toLowerCase()) +
      '">' +
      escapeHtml(finalLabel) +
      '</strong></dd></div>';
    if (source) {
      h +=
        '<div class="pv-popup-grid-row"><dt>Source</dt><dd>' +
        escapeHtml(labelSourceLabel(source)) +
        '</dd></div>';
    }
    if (step) {
      h +=
        '<div class="pv-popup-grid-row"><dt>Step triggered</dt><dd>' +
        escapeHtml(stepTriggeredLabel(step)) +
        '</dd></div>';
    }
    if (cType) {
      h +=
        '<div class="pv-popup-grid-row"><dt>Constraint type</dt><dd><code>' +
        escapeHtml(cType) +
        '</code></dd></div>';
    }
    if (dim) {
      h +=
        '<div class="pv-popup-grid-row"><dt>Contract dimension</dt><dd>' +
        escapeHtml(dim.replace(/_/g, ' ')) +
        '</dd></div>';
    }
    if (conf != null && conf !== '' && !isNaN(Number(conf))) {
      h +=
        '<div class="pv-popup-grid-row"><dt>Confidence</dt><dd>' +
        escapeHtml(String(Math.round(Number(conf) * 100))) +
        '%</dd></div>';
    }
    h += '</dl>';
    if (reasoning) {
      h +=
        '<p class="pv-structured-reasoning"><strong>Reasoning:</strong> ' +
        escapeHtml(reasoning).replace(/\n/g, '<br>') +
        '</p>';
    }
    h += '</div>';
    return h;
  }

  function buildLabelBreakdownSection(lb, opts) {
    opts = opts || {};
    if (!lb || typeof lb !== 'object') return '';
    const structuredMode = isStructuredDecisionMode(lb);
    const finalScore = Number(lb.final_score || 0);
    const finalLabel = String(lb.final_label || scoreLabel(finalScore));
    const source = String(lb.escalation_source || lb.final_label_source || '');
    const winnerToken = !structuredMode && source.indexOf('tie:') === 0 ? source.slice(4).split(',') : [source];
    const isWinner = function (k) {
      if (structuredMode) return false;
      return winnerToken.indexOf(k) !== -1;
    };
    const row = function (symbol, key, scoreVal, labelVal, extra) {
      const winner = isWinner(key);
      const badge = winner ? ' <strong style="color:#166534">(determines final)</strong>' : '';
      const auditTag = structuredMode ? ' <span class="muted">(audit)</span>' : '';
      return (
        '<div class="pv-popup-grid-row"><dt>' +
        symbol +
        '</dt><dd><code>' +
        escapeHtml(String(scoreVal)) +
        '</code> → <strong>' +
        escapeHtml(String(labelVal || scoreLabel(scoreVal))) +
        '</strong>' +
        badge +
        auditTag +
        (extra ? ' <span class="muted">' + escapeHtml(extra) + '</span>' : '') +
        '</dd></div>'
      );
    };
    const deltaDim = String(lb.delta_dimension || '').trim();
    let escalationMsg = '';
    if (structuredMode) {
      if (source === 'structured_context_xi_guard') {
        escalationMsg = 'ξ safety guard escalated the structured classifier result to MAJOR.';
      }
    } else if ((source === 'delta' || source === 'xi') && finalScore > Number(lb.eta_score || 0)) {
      escalationMsg =
        '⬆ Escalated from ' +
        scoreLabel(lb.eta_score) +
        ' → ' +
        finalLabel +
        ' by ' +
        source +
        (source === 'delta' && deltaDim ? ' (' + deltaDim + ')' : '');
    }

    const expanded = opts.expanded === true;
    const marginTop = opts.marginTop === false ? '' : ' style="margin-top:0.75rem"';
    let h = expanded
      ? '<div class="pv-popup-panel pv-popup-panel--flat"' + marginTop + '>'
      : '<details class="pv-popup-panel"' + marginTop + '>';
    const auditTitle = structuredMode ? 'Audit signals (η · μ · ξ)' : 'Label breakdown';
    if (expanded) {
      h += '<div class="pv-popup-panel-title">' + auditTitle + '</div>';
    } else {
      h += '<summary class="pv-popup-panel-title" style="cursor:pointer">' + auditTitle + '</summary>';
    }
    if (structuredMode) {
      h +=
        '<p class="muted" style="margin:0.35rem 0 0.5rem;font-size:0.88rem">Operator and consistency scores for transparency — they do not override the structured classifier label.</p>';
    }
    h += '<dl class="pv-popup-grid" style="margin-top:0.5rem">';
    h += row('η', 'eta', lb.eta_score, lb.eta_label);
    h += row('μ', 'mu', lb.mu_score, lb.mu_label);
    h += row('ξ', 'xi', lb.xi_score, lb.xi_label, (lb.xi_violations || []).length ? (lb.xi_violations || []).length + ' violation(s)' : '');
    if (!structuredMode || Number(lb.delta_score || 0) > 0) {
      h += row('δ', 'delta', lb.delta_score, lb.delta_label, deltaDim ? 'dimension: ' + deltaDim : '');
    }
    if (!structuredMode) {
      h += '<div class="pv-popup-grid-row"><dt>Final</dt><dd><code>' + escapeHtml(String(finalScore)) + '</code> → <strong>' + escapeHtml(finalLabel) + '</strong></dd></div>';
    }
    h += '</dl>';
    if (escalationMsg) {
      h += '<p class="pv-modal-facts-hint" style="margin-top:0.5rem">' + escapeHtml(escalationMsg) + '</p>';
    }
    if (!structuredMode && lb.delta_reasoning) {
      h += '<p class="muted" style="margin-top:0.4rem"><strong>δ reasoning:</strong> ' + escapeHtml(String(lb.delta_reasoning)) + '</p>';
    }
    h += expanded ? '</div>' : '</details>';
    return h;
  }

  function buildEditPreviewHtml(editPreview, title) {
    if (!editPreview || !editPreview.length) return '';
    let h = '<div class="pv-preview-section pv-preview-section--edit-effect">';
    h +=
      '<div class="pv-preview-section-title">' +
      escapeHtml(title || 'What changed in the prompt') +
      '</div>';
    h += '<ul class="pv-preview-lines">';
    editPreview.forEach(function (item) {
      if (!item) return;
      if (item.kind === 'operator') {
        h += '<li class="pv-preview-line pv-preview-line--op">';
        h +=
          '<span class="pv-preview-prefix">▸</span> Operator: <code class="pv-preview-op-code">' +
          escapeHtml(item.code || '') +
          '</code>';
        if (item.name) {
          h += ' <span class="pv-preview-op-name">(' + escapeHtml(item.name) + ')</span>';
        }
        h += '</li>';
        return;
      }
      const ch = item.change || 'change';
      const prefix = ch === 'add' ? '+' : ch === 'remove' ? '−' : '~';
      h += '<li class="pv-preview-line">';
      h += '<span class="pv-preview-prefix">' + prefix + '</span> ';
      h += '<strong>' + escapeHtml(item.label || '') + '</strong>';
      if (item.text) {
        h += ': <span class="pv-preview-snippet">"' + escapeHtml(item.text) + '"</span>';
      }
      h += '</li>';
    });
    h += '</ul></div>';
    return h;
  }

  function buildLabelSummaryStrip(ctx) {
    var lb = ctx.label_breakdown;
    var finalL = lb
      ? String(lb.final_label || scoreLabel(lb.final_score || 0)).toUpperCase()
      : String(ctx.label || '').toUpperCase();
    var vb = ctx.version_before != null ? String(ctx.version_before) : '';
    var va = ctx.version_after != null ? String(ctx.version_after) : '';
    if ((!vb || !va) && ctx.files && ctx.files[0]) {
      if (!vb && ctx.files[0].version_before) vb = String(ctx.files[0].version_before);
      if (!va && ctx.files[0].version_after) va = String(ctx.files[0].version_after);
    }
    var esc = '';
    if (lb) {
      if (isStructuredDecisionMode(lb)) {
        var step = String(lb.structured_step_triggered || '').trim();
        if (step && step !== 'default') {
          esc = ' · ' + stepTriggeredLabel(step);
        } else if (lb.final_label_source === 'structured_context_xi_guard') {
          esc = ' · ξ safety guard';
        }
      } else if (lb.escalation_source) {
        var src = String(lb.escalation_source);
        if (src && src.indexOf('tie:') !== 0 && finalL) {
          esc = ' \u2191 escalated by ' + src;
        }
      }
    }
    var h = '<div class="pv-preview-strip" style="margin-top:0.75rem">';
    h +=
      '<div class="pv-preview-strip-row"><span class="pv-preview-strip-k">\u25b6 Label</span> <span class="pv-preview-strip-v"><strong>' +
      escapeHtml(finalL || 'PATCH') +
      '</strong>' +
      escapeHtml(esc) +
      '</span></div>';
    if (vb && va) {
      h +=
        '<p class="pv-preview-version-hint">If you commit this, the version will bump from <strong>v' +
        escapeHtml(vb) +
        '</strong> \u2192 <strong>v' +
        escapeHtml(va) +
        '</strong>.</p>';
    }
    h += '</div>';
    return h;
  }

  function buildCommitSuccessModalBody(p) {
    let h = '<div class="pv-popup-explain" style="border-color:#bbf7d0;background:linear-gradient(180deg,#f0fdf4 0%,#f8fafc 100%)">';
    h += '<div class="pv-popup-explain-title" style="color:#166534">What happened</div>';
    h +=
      '<p>The YAML was written to disk and <strong>git commit</strong> ran with prompt-versioning metadata (label, operators, Git notes).</p>';
    h += '</div>';
    h += '<div class="pv-popup-panel">';
    h += '<div class="pv-popup-panel-title">Recorded in this repository</div>';
    h += '<dl class="pv-popup-grid">';
    if (p.sha) {
      h += '<div class="pv-popup-grid-row"><dt>Commit</dt><dd>' + escapeHtml(p.sha) + '</dd></div>';
    }
    if (p.path) {
      h += '<div class="pv-popup-grid-row"><dt>Prompt file</dt><dd>' + escapeHtml(p.path) + '</dd></div>';
    }
    if (p.version_summary) {
      h += '<div class="pv-popup-grid-row"><dt>Version bump</dt><dd>' + escapeHtml(p.version_summary) + '</dd></div>';
    }
    if (p.agreed === true) {
      h += '<div class="pv-popup-grid-row"><dt>Developer agreed</dt><dd style="color:#166534;font-weight:600">Yes</dd></div>';
    } else if (p.agreed === false) {
      h += '<div class="pv-popup-grid-row"><dt>Developer agreed</dt><dd style="color:#b91c1c;font-weight:600">No</dd></div>';
    }
    h += '</dl></div>';
    h += buildLabelSummaryStrip(p);
    h += buildStructuredDecisionSection(p.label_breakdown, { marginTop: false });
    h +=
      '<p class="pv-modal-facts-hint">Tip: open <strong>History</strong> for the version graph, or run <code>git log</code> in the repo.</p>';
    return h;
  }

  function buildCommitErrorModalBody(d) {
    if (!d || typeof d !== 'object') {
      return '<p class="pv-modal-lead">' + escapeHtml(String(d == null ? 'Unknown error' : d)) + '</p>';
    }
    const blocked = d.blocked_by || '';
    let h = '';

    if (blocked === 'risk') {
      h += '<div class="pv-popup-explain">';
      h += '<div class="pv-popup-explain-title">What this means</div>';
      h +=
        '<p>The <strong>risk model</strong> considers these changes high-impact. Use <strong>Force commit</strong> only if you intentionally bypass that warning.</p>';
      h += '</div>';
      if (d.summary) {
        h += '<p class="pv-modal-lead">' + escapeHtml(d.summary) + '</p>';
      }
    } else if (blocked === 'aborted') {
      h += '<p class="pv-modal-lead">' + escapeHtml(d.summary || d.message || 'The commit flow was cancelled.') + '</p>';
    } else if (blocked === 'git') {
      h += '<div class="pv-popup-explain">';
      h += '<div class="pv-popup-explain-title">Why this can look confusing</div>';
      h +=
        '<p>If you used <strong>Force commit</strong>, the tool still runs consistency (ξ) checks and logs them; ';
      h +=
        'then it tries <code>git commit</code>. A <strong>409</strong> here means Git did not record a commit, ';
      h +=
        'even though the terminal may show <code>[check] … FAILED</code> from the assessment step.</p>';
      h += '</div>';
      if (d.summary) {
        h += '<p class="pv-modal-lead">' + escapeHtml(d.summary) + '</p>';
      } else if (d.message) {
        h += '<p class="pv-modal-lead">' + escapeHtml(d.message) + '</p>';
      }
      h += '<div class="pv-popup-panel">';
      h += '<div class="pv-popup-panel-title">Things to try</div>';
      h += '<ul class="pv-popup-next" style="margin-top:0.35rem">';
      h +=
        '<li>In the repo: <code>git config user.name \"…\"</code> and <code>git config user.email \"…\"</code></li>';
      h += '<li>Delete stale <code>.git/index.lock</code> if a commit was interrupted</li>';
      h += '<li>Read the Python traceback in the <code>pvt serve</code> terminal if Git failed</li>';
      h += '</ul></div>';
    } else {
      if (d.summary) {
        h += '<p class="pv-modal-lead">' + escapeHtml(d.summary) + '</p>';
      } else if (d.message) {
        h += '<p class="pv-modal-lead">' + escapeHtml(d.message) + '</p>';
      }
    }

    if (!h && d.message) {
      h = '<p class="pv-modal-lead">' + escapeHtml(d.message) + '</p>';
    }
    return h || '<p class="pv-modal-lead">Commit could not be completed.</p>';
  }

  function buildPreviewModalBody(p) {
    var files = p.files || [];
    var ep = p.edit_preview || [];
    var h = '';

    h += '<div class="pv-popup-section pv-popup-section--edit-effect">';
    h += '<div class="pv-popup-section-heading">Effect of this edit</div>';
    h +=
      '<p class="pv-popup-section-lead muted">What changed in the file and which <strong>E-operators</strong> apply to this diff. This is your edit, not the full consistency verdict.</p>';

    if (ep.length) {
      h += buildEditPreviewHtml(ep, 'Component changes &amp; operators');
    } else {
      h +=
        '<p class="muted pv-popup-section-fallback">No component-level diff lines were returned; use the file summary below for version and operators.</p>';
    }

    files.forEach(function (f) {
      h += '<div class="pv-popup-panel pv-popup-panel--file-effect">';
      h +=
        '<div class="pv-popup-panel-title">File: <span class="pv-popup-file-path">' +
        escapeHtml(f.path || '') +
        '</span></div>';
      h += '<dl class="pv-popup-grid">';
      if (f.version_before || f.version_after) {
        h += '<div class="pv-popup-grid-row"><dt>Version if committed</dt><dd class="pv-ch-version">';
        if (f.version_before) h += 'v' + escapeHtml(f.version_before);
        if (f.version_before && f.version_after) h += ' → ';
        if (f.version_after) h += 'v' + escapeHtml(f.version_after);
        h += '</dd></div>';
      }
      h += '</dl>';
      if (f.operator_details && f.operator_details.length) {
        h += '<div class="pv-modal-operator-cards" style="margin-top:0.5rem">';
        f.operator_details.forEach(function (o) {
          h += '<div class="pv-operator-card"><div class="pv-operator-card-head">';
          h += '<span class="pv-operator-code">' + escapeHtml(o.code || '') + '</span>';
          h += '<span class="pv-operator-name">' + escapeHtml(o.name || '') + '</span>';
          h += '</div>';
          if (o.description) h += '<p class="pv-operator-desc">' + escapeHtml(o.description) + '</p>';
          h += '</div>';
        });
        h += '</div>';
      }
      h += '</div>';
    });
    h += '</div>';

    h += '<div class="pv-popup-section-divider" role="separator" aria-hidden="true"><span>Label</span></div>';

    h += '<div class="pv-popup-section pv-popup-section--full-assessment">';
    h += '<div class="pv-popup-section-heading">Structured label</div>';
    h +=
      '<p class="pv-popup-section-lead muted">The <strong>7-step classifier</strong> assigns PATCH / MINOR / MAJOR for this commit.</p>';

    files.forEach(function (f) {
      if (!f.diagnostic) return;
      h += '<div class="pv-preview-diag pv-preview-diag--file">';
      h += '<div class="pv-preview-diag-title">Diagnostic — ' + escapeHtml(f.path || 'file') + '</div>';
      h += '<p class="pv-preview-diag-text">' + escapeHtml(f.diagnostic).replace(/\n/g, '<br>') + '</p>';
      h += '</div>';
    });

    h += buildLabelSummaryStrip(p);
    h += buildStructuredDecisionSection(p.label_breakdown, { marginTop: false });

    var viols = p.violations || [];
    if (viols.length) {
      h +=
        '<div class="pv-popup-issues-title" style="margin-top:1rem">Violations <span class="pv-popup-count">' +
        viols.length +
        '</span></div>';
      h += '<ol class="pv-violation-ol">';
      viols.forEach(function (v) {
        var sev = (v.severity || '').toString().toUpperCase();
        var sc = violationSevClass(sev);
        h += '<li><div class="pv-violation-head">';
        h += '<span class="pv-violation-id">[' + escapeHtml(v.check_id || '') + ']</span>';
        h += '<span class="pv-violation-sev pv-violation-sev--' + sc + '">' + escapeHtml(sev) + '</span>';
        h += '</div><p class="pv-violation-text">' + escapeHtml(v.message || '') + '</p></li>';
      });
      h += '</ol>';
    }

    h += '</div>';

    return h;
  }

  function openCommitModal(kind, payload) {
    const overlay = byId('commit-modal-overlay');
    const titleEl = byId('commit-modal-title');
    const subEl = byId('commit-modal-subtitle');
    const badgeEl = byId('commit-modal-badge');
    const bodyEl = byId('commit-modal-body');
    const iconEl = byId('commit-modal-icon');
    const okBtn = byId('commit-modal-ok');
    const confirmActions = byId('commit-modal-confirm-actions');
    if (!overlay || !titleEl || !bodyEl) return;
    overlay.classList.remove('hidden');
    overlay.setAttribute('aria-hidden', 'false');
    overlay.classList.remove('pv-modal-overlay--success', 'pv-modal-overlay--error', 'pv-modal-overlay--preview');
    if (kind === 'success') overlay.classList.add('pv-modal-overlay--success');
    else if (kind === 'preview') overlay.classList.add('pv-modal-overlay--preview');
    else overlay.classList.add('pv-modal-overlay--error');

    if (okBtn) okBtn.classList.toggle('hidden', kind === 'preview');
    if (confirmActions) confirmActions.classList.toggle('hidden', kind !== 'preview');
    if (kind === 'preview') {
      var agBtn = byId('commit-modal-agree');
      var daBtn = byId('commit-modal-disagree');
      var caBtn = byId('commit-modal-commit-anyway');
      var lbl = confirmActions && confirmActions.querySelector('.pv-modal-confirm-label');
      if (agBtn) agBtn.classList.remove('hidden');
      if (daBtn) daBtn.classList.remove('hidden');
      if (caBtn) caBtn.classList.add('hidden');
      if (lbl) { lbl.textContent = 'Do you agree with this analysis?'; lbl.style.color = ''; lbl.style.fontWeight = ''; }
    }

    if (subEl) subEl.textContent = '';
    if (badgeEl) {
      badgeEl.className = 'pv-modal-badge';
      badgeEl.textContent = '';
    }
    if (kind === 'preview') {
      titleEl.textContent = 'Versioning analysis';
      if (subEl) {
        subEl.textContent =
          'Component diff and operators first; then the structured 7-step label decision.';
      }
      if (badgeEl) {
        badgeEl.textContent = 'Review';
        badgeEl.classList.add('pv-modal-badge--preview');
      }
      if (iconEl) iconEl.textContent = '🔍';
      bodyEl.innerHTML = buildPreviewModalBody(payload);
    } else if (kind === 'success') {
      titleEl.textContent = payload.title || 'Commit created';
      if (subEl) {
        subEl.textContent =
          'Your prompt file is on disk and Git has a new commit with versioning metadata.';
      }
      if (badgeEl) {
        badgeEl.textContent = 'Success';
        badgeEl.classList.add('pv-modal-badge--success');
      }
      if (iconEl) iconEl.textContent = '✓';
      bodyEl.innerHTML = buildCommitSuccessModalBody(payload);
    } else {
      const p = payload || {};
      const bb = p.blocked_by || '';
      titleEl.textContent = p.title || 'Commit not created';
      if (iconEl) iconEl.textContent = '⚠';
      if (badgeEl) {
        badgeEl.classList.add('pv-modal-badge--error');
        if (bb === 'risk') {
          badgeEl.textContent = 'High risk';
          badgeEl.classList.remove('pv-modal-badge--error');
          badgeEl.classList.add('pv-modal-badge--warn');
        } else if (bb === 'aborted') {
          badgeEl.textContent = 'Cancelled';
          badgeEl.classList.remove('pv-modal-badge--error');
          badgeEl.classList.add('pv-modal-badge--warn');
        } else if (bb === 'git') {
          badgeEl.textContent = 'Git';
        } else {
          badgeEl.textContent = 'Error';
        }
      }
      if (subEl) {
        if (bb === 'risk') {
          subEl.textContent = 'Commit was blocked until you confirm or use Force commit.';
        } else if (bb === 'aborted') {
          subEl.textContent = 'The versioning step did not complete.';
        } else if (bb === 'git') {
          subEl.textContent =
            'Versioning ran, but Git did not create a commit (see below — especially if you used Force).';
        } else if (p.summary) {
          subEl.textContent = p.summary;
        } else {
          subEl.textContent = 'Something prevented the commit from finishing.';
        }
      }
      bodyEl.innerHTML = buildCommitErrorModalBody(p);
    }
    var focusBtn = (kind === 'preview') ? byId('commit-modal-agree') : okBtn;
    if (focusBtn) {
      setTimeout(function () { focusBtn.focus(); }, 80);
    }
  }

  /* ── Commit History view ── */

  var _chData = [];

  function loadCommitHistory() {
    var tbody = byId('ch-tbody');
    var empty = byId('ch-empty');
    var sumEl = byId('ch-summary');
    if (!tbody) return;
    setGlobalLoading(true, 'Loading commit history…');
    api.get('/ui/commit-history?limit=200')
      .then(function (r) {
        _chData = r.commits || [];
        _chPopulateFileFilter(_chData, r.prompt_files || []);
        _chRender();
      })
      .catch(function () {
        tbody.innerHTML = '';
        if (empty) { empty.classList.remove('hidden'); empty.textContent = 'Failed to load commit history.'; }
        if (sumEl) sumEl.innerHTML = '';
      })
      .finally(function () { setGlobalLoading(false); });
  }

  function _chNormPath(p) {
    return String(p || '').replace(/\\/g, '/').replace(/^\.\//, '');
  }

  function _chPopulateFileFilter(commits, repoFiles) {
    var sel = byId('ch-file-filter');
    if (!sel) return;
    var paths = {};
    commits.forEach(function (c) {
      (c.paths || []).forEach(function (p) {
        var n = _chNormPath(p);
        if (n) paths[n] = true;
      });
      if (c.prompt_file) paths[_chNormPath(c.prompt_file)] = true;
    });
    (repoFiles || []).forEach(function (p) {
      var n = _chNormPath(p);
      if (n) paths[n] = true;
    });
    var prev = _chNormPath(sel.value);
    while (sel.options.length > 1) sel.remove(1);
    Object.keys(paths)
      .sort()
      .forEach(function (path) {
        var opt = document.createElement('option');
        opt.value = path;
        opt.textContent = path;
        sel.appendChild(opt);
      });
    if (prev && paths[prev]) sel.value = prev;
    else sel.value = '';
  }

  function _chCommitMatchesFileFilter(c, fileV) {
    var fv = _chNormPath(fileV);
    if (!fv) return true;
    var list = c.paths;
    if (list && list.length) {
      return list.some(function (p) {
        return _chNormPath(p) === fv;
      });
    }
    if (c.prompt_file && _chNormPath(c.prompt_file) === fv) return true;
    return false;
  }

  function _chFilteredData() {
    var fileV = (byId('ch-file-filter') || {}).value || '';
    var labelV = (byId('ch-label-filter') || {}).value || '';
    return _chData.filter(function (c) {
      if (!_chCommitMatchesFileFilter(c, fileV)) return false;
      if (labelV && (c.label || '').toUpperCase() !== labelV) return false;
      return true;
    });
  }

  function _chRender() {
    var tbody = byId('ch-tbody');
    var empty = byId('ch-empty');
    var sumEl = byId('ch-summary');
    if (!tbody) return;
    var rows = _chFilteredData();
    if (!rows.length) {
      tbody.innerHTML = '';
      if (empty) empty.classList.remove('hidden');
      if (sumEl) sumEl.innerHTML = '';
      return;
    }
    if (empty) empty.classList.add('hidden');

    var nMajor = 0, nMinor = 0, nPatch = 0;
    rows.forEach(function (c) {
      var l = (c.label || '').toUpperCase();
      if (l === 'MAJOR') nMajor++;
      else if (l === 'MINOR') nMinor++;
      else nPatch++;
    });
    if (sumEl) {
      sumEl.innerHTML =
        '<span class="pv-ch-stat"><strong>' + rows.length + '</strong> commits</span>' +
        '<span class="pv-ch-stat"><strong>' + nMajor + '</strong> major</span>' +
        '<span class="pv-ch-stat"><strong>' + nMinor + '</strong> minor</span>' +
        '<span class="pv-ch-stat"><strong>' + nPatch + '</strong> patch</span>';
    }

    var h = '';
    rows.forEach(function (c, idx) {
      var labelCls = _chLabelClass(c.label);
      var ops = (c.operator_details || []).map(function (o) {
        return '<span class="pv-ch-op-tag" title="' + escapeHtml(o.name || '') + '">' + escapeHtml(o.code || '') + '</span>';
      }).join('');
      if (!ops && c.operators && c.operators.length) {
        ops = c.operators.map(function (code) {
          return '<span class="pv-ch-op-tag">' + escapeHtml(code) + '</span>';
        }).join('');
      }
      var ver = '';
      if (c.version_before && c.version_after) {
        ver = '<span class="pv-ch-version">v' + escapeHtml(c.version_before) +
              '<span class="pv-ch-version-arrow"> → </span>v' + escapeHtml(c.version_after) + '</span>';
      } else if (c.version_after) {
        ver = '<span class="pv-ch-version">v' + escapeHtml(c.version_after) + '</span>';
      }
      var dateStr = (c.date || '').substring(0, 16);
      h += '<tr data-ch-idx="' + idx + '">';
      h += '<td><span class="pv-ch-sha">' + escapeHtml(c.sha_short || '') + '</span></td>';
      h += '<td><span class="pv-ch-msg" title="' + escapeHtml(c.subject || '') + '">' + escapeHtml(c.subject || '—') + '</span></td>';
      var fileDis =
        (c.paths && c.paths.length
          ? c.paths.map(function (p) {
              return escapeHtml(p);
            }).join('<span class="pv-ch-path-sep">, </span>')
          : '') ||
        (c.prompt_file ? escapeHtml(c.prompt_file) : '') ||
        escapeHtml(c.prompt_id || '—');
      h += '<td class="pv-ch-file-cell"><span class="pv-ch-paths">' + fileDis + '</span></td>';
      h += '<td>' + (c.label ? '<span class="pv-ch-badge ' + labelCls + '">' + escapeHtml(c.label) + '</span>' : '<span class="pv-ch-badge pv-ch-badge--none">—</span>') + '</td>';
      var vlist = c.consistency_violations || [];
      var nXi = typeof c.violation_count === 'number' ? c.violation_count : vlist.length;
      var xiCell = '<span class="pv-ch-xi-none">—</span>';
      if (nXi > 0) {
        var idTitles = vlist.map(function (v) {
          return (v.check_id || '') + (v.severity ? ' (' + v.severity + ')' : '');
        }).join('; ');
        xiCell =
          '<span class="pv-ch-xi-badge" title="' + escapeHtml(idTitles) + '">' +
          escapeHtml(String(nXi)) +
          '</span>';
      }
      h += '<td class="pv-ch-xi-cell">' + xiCell + '</td>';
      h += '<td><div class="pv-ch-ops">' + (ops || '—') + '</div></td>';
      h += '<td>' + (ver || '—') + '</td>';
      h += '<td><span class="pv-ch-date">' + escapeHtml(dateStr || '—') + '</span></td>';
      h += '</tr>';
    });
    tbody.innerHTML = h;
  }

  function _chLabelClass(label) {
    var l = (label || '').toUpperCase();
    if (l === 'MAJOR') return 'pv-ch-badge--major';
    if (l === 'MINOR') return 'pv-ch-badge--minor';
    if (l === 'PATCH') return 'pv-ch-badge--patch';
    return 'pv-ch-badge--none';
  }

  function _chDispClass(disp) {
    return 'pv-ch-badge--disp-none';
  }

  function _chShowDetail(c) {
    var overlay = byId('ch-detail-overlay');
    var body = byId('ch-detail-body');
    if (!overlay || !body) return;

    var h = '<div class="pv-ch-detail-section">';
    h += '<div class="pv-ch-detail-section-title">Commit</div>';
    h += '<dl class="pv-ch-detail-grid">';
    h += '<dt>SHA</dt><dd><span class="pv-ch-sha">' + escapeHtml(c.sha || '') + '</span></dd>';
    h += '<dt>Message</dt><dd>' + escapeHtml(c.subject || '—') + '</dd>';
    h += '<dt>Author</dt><dd>' + escapeHtml(c.author || '—') + '</dd>';
    h += '<dt>Date</dt><dd>' + escapeHtml(c.date || '—') + '</dd>';
    var pathLine = '—';
    if (c.paths && c.paths.length) {
      pathLine = c.paths.map(function (p) {
        return escapeHtml(p);
      }).join(', ');
    } else if (c.prompt_file) {
      pathLine = escapeHtml(c.prompt_file);
    }
    h += '<dt>File</dt><dd class="pv-ch-detail-paths">' + pathLine + '</dd>';
    h += '<dt>Prompt ID</dt><dd><span class="pv-ch-prompt-id">' + escapeHtml(c.prompt_id || '—') + '</span></dd>';
    h += '</dl></div>';

    h += '<div class="pv-ch-detail-section">';
    h += '<div class="pv-ch-detail-section-title">Versioning</div>';
    h += '<dl class="pv-ch-detail-grid">';
    h += '<dt>Label</dt><dd>' + (c.label ? '<span class="pv-ch-badge ' + _chLabelClass(c.label) + '">' + escapeHtml(c.label) + '</span>' : '—') + '</dd>';
    if (c.version_before || c.version_after) {
      h += '<dt>Version</dt><dd class="pv-ch-version">';
      if (c.version_before) h += 'v' + escapeHtml(c.version_before);
      if (c.version_before && c.version_after) h += ' → ';
      if (c.version_after) h += 'v' + escapeHtml(c.version_after);
      h += '</dd>';
    }
    h += '</dl></div>';

    if ((c.operator_details && c.operator_details.length) || (c.operators && c.operators.length)) {
      h += '<div class="pv-ch-detail-section">';
      h += '<div class="pv-ch-detail-section-title">Operators</div>';
      h += '<div class="pv-modal-operator-cards">';
      (c.operator_details || []).forEach(function (o) {
        h += '<div class="pv-operator-card"><div class="pv-operator-card-head">';
        h += '<span class="pv-operator-code">' + escapeHtml(o.code || '') + '</span>';
        h += '<span class="pv-operator-name">' + escapeHtml(o.name || '') + '</span>';
        h += '</div>';
        if (o.description) h += '<p class="pv-operator-desc">' + escapeHtml(o.description) + '</p>';
        h += '</div>';
      });
      if (!c.operator_details || !c.operator_details.length) {
        (c.operators || []).forEach(function (code) {
          h += '<div class="pv-operator-card"><div class="pv-operator-card-head"><span class="pv-operator-code">' + escapeHtml(code) + '</span></div></div>';
        });
      }
      h += '</div></div>';
    }

    if (c.delta_dimension || c.delta_reasoning) {
      h += '<div class="pv-ch-detail-section">';
      h += '<div class="pv-ch-detail-section-title">Contract delta (δ)</div>';
      h += '<dl class="pv-ch-detail-grid">';
      if (c.delta_dimension) h += '<dt>Dimension</dt><dd>' + escapeHtml(c.delta_dimension) + '</dd>';
      if (c.delta_reasoning) h += '<dt>Reasoning</dt><dd>' + escapeHtml(c.delta_reasoning) + '</dd>';
      h += '</dl></div>';
    }

    if (c.diagnostic) {
      h += '<div class="pv-ch-detail-section">';
      h += '<div class="pv-ch-detail-section-title">Diagnostic</div>';
      h += '<div class="pv-ch-detail-diag">' + escapeHtml(c.diagnostic).replace(/\n/g, '<br>') + '</div>';
      h += '</div>';
    }

    var viol = c.consistency_violations || [];
    if (viol.length) {
      h += '<div class="pv-ch-detail-section">';
      h +=
        '<div class="pv-ch-detail-section-title">Consistency (ξ) — ' +
        viol.length +
        ' violation' +
        (viol.length > 1 ? 's' : '') +
        '</div>';
      h += '<ul class="pv-ch-violation-list">';
      viol.forEach(function (v) {
        var sev = (v.severity || '').toLowerCase();
        var sevCls = sev === 'block' ? 'pv-ch-viol--block' : 'pv-ch-viol--warn';
        h += '<li class="pv-ch-violation-item ' + sevCls + '">';
        h +=
          '<div class="pv-ch-violation-head"><span class="pv-ch-violation-id">' +
          escapeHtml(v.check_id || '—') +
          '</span>';
        if (v.path) {
          h += ' <span class="pv-ch-violation-path">' + escapeHtml(v.path) + '</span>';
        }
        h +=
          ' <span class="pv-ch-violation-sev">' +
          escapeHtml((v.severity || '').toUpperCase()) +
          '</span></div>';
        h += '<div class="pv-ch-violation-msg">' + escapeHtml(v.message || '') + '</div>';
        h += '</li>';
      });
      h += '</ul></div>';
    }

    body.innerHTML = h;
    overlay.classList.remove('hidden');
    overlay.setAttribute('aria-hidden', 'false');
  }

  function _chCloseDetail() {
    var overlay = byId('ch-detail-overlay');
    if (overlay) {
      overlay.classList.add('hidden');
      overlay.setAttribute('aria-hidden', 'true');
    }
  }

  function initCommitHistory() {
    var refreshBtn = byId('ch-refresh');
    if (refreshBtn) refreshBtn.addEventListener('click', loadCommitHistory);

    var fileF = byId('ch-file-filter');
    var labelF = byId('ch-label-filter');
    if (fileF) fileF.addEventListener('change', _chRender);
    if (labelF) labelF.addEventListener('change', _chRender);

    var tbody = byId('ch-tbody');
    if (tbody) {
      tbody.addEventListener('click', function (ev) {
        var tr = ev.target.closest('tr[data-ch-idx]');
        if (!tr) return;
        var idx = parseInt(tr.getAttribute('data-ch-idx'), 10);
        var rows = _chFilteredData();
        if (rows[idx]) _chShowDetail(rows[idx]);
      });
    }

    var closeBtn = byId('ch-detail-close');
    var overlay = byId('ch-detail-overlay');
    if (closeBtn) closeBtn.addEventListener('click', _chCloseDetail);
    if (overlay) {
      overlay.addEventListener('click', function (ev) {
        if (ev.target === overlay) _chCloseDetail();
      });
    }
  }

  function initForms() {
    const loadBtn = byId('commit-load');
    if (loadBtn) {
      loadBtn.addEventListener('click', function () {
        const sel = byId('commit-file-select');
        const path = sel && sel.value;
        if (!path) {
          showResult('commit-result', false, 'Select a prompt file.');
          return;
        }
        loadPromptIntoEditor();
      });
    }
    var decomposeBtn = byId('commit-decompose-btn');
    if (decomposeBtn) {
      decomposeBtn.addEventListener('click', decomposePrompt);
    }
    const commitSel = byId('commit-file-select');
    if (commitSel) {
      commitSel.addEventListener('change', function () {
        _decomposeActive = false;
        _hideLegacyDecomposePanel();
        loadPromptIntoEditor();
      });
    }

    const saveBtn = byId('commit-save-btn');
    if (saveBtn) {
      saveBtn.addEventListener('click', function () {
        const sel = byId('commit-file-select');
        const path = sel && sel.value;
        const msg = (byId('commit-msg') && byId('commit-msg').value.trim()) || '';
        const force = byId('commit-force') && byId('commit-force').checked;
        if (!path) {
          showResult('commit-result', false, 'Select a prompt file.');
          return;
        }
        if (!msg) {
          showResult('commit-result', false, 'Enter a commit message.');
          return;
        }
        try {
          if (_decomposeActive) {
            _syncCommitBodyFromDecompose();
          } else {
            syncCommitBodyFromEditorsNow();
          }
        } catch (e) {
          showResult('commit-result', false, escapeHtml(String(e.message || e)));
          return;
        }
        const body = (byId('commit-body') && byId('commit-body').value) || '';
        var commitPayload = { path: path, content: body, message: msg, force: force };

        setGlobalLoading(true, 'Running versioning analysis…');
        api
          .post('/ui/commit-preview', commitPayload)
          .then(function (preview) {
            setGlobalLoading(false);
            var cr = byId('commit-result');
            if (cr) cr.classList.add('hidden');
            _pendingCommitPayload = commitPayload;
            openCommitModal('preview', preview);
          })
          .catch(function (e) {
            setGlobalLoading(false);
            var cr = byId('commit-result');
            if (cr) cr.classList.add('hidden');
            var detail = e.apiDetail;
            if (detail && typeof detail === 'object') {
              openCommitModal('error', detail);
            } else {
              openCommitModal('error', {
                title: 'Analysis failed',
                summary: String(e.message || e),
                message: String(e.message || e),
              });
            }
          });
      });
    }
    const commitYamlHost = byId('commit-yaml-components');
    if (commitYamlHost) {
      commitYamlHost.addEventListener('input', function () {
        if (_decomposeActive) {
          try {
            _syncCommitBodyFromDecompose();
            schedulePromptAutosave();
            const cr = byId('commit-result');
            if (cr && cr.classList.contains('err')) {
              cr.classList.add('hidden');
            }
          } catch (e) {
            showResult('commit-result', false, escapeHtml(String(e.message || e)));
          }
        } else {
          scheduleSyncCommitBody();
        }
      });
    }

    (function bindCommitModal() {
      const ok = byId('commit-modal-ok');
      const closeBtn = byId('commit-modal-close');
      const overlay = byId('commit-modal-overlay');
      const agreeBtn = byId('commit-modal-agree');
      const disagreeBtn = byId('commit-modal-disagree');
      if (ok) ok.addEventListener('click', closeCommitModal);
      if (closeBtn) closeBtn.addEventListener('click', closeCommitModal);
      if (overlay) {
        overlay.addEventListener('click', function (ev) {
          if (ev.target === overlay) closeCommitModal();
        });
      }
      document.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape' && overlay && !overlay.classList.contains('hidden')) {
          closeCommitModal();
        }
      });

      var _pendingAgreed = null;
      var commitAnywayBtn = byId('commit-modal-commit-anyway');

      function _recordAgreement(agreed) {
        _pendingAgreed = agreed;
        if (agreeBtn) agreeBtn.classList.add('hidden');
        if (disagreeBtn) disagreeBtn.classList.add('hidden');
        var label = document.querySelector('.pv-modal-confirm-label');
        if (label) {
          label.textContent = agreed
            ? 'You agreed with the analysis.'
            : 'You disagreed with the analysis.';
          label.style.color = agreed ? '#166534' : '#b91c1c';
          label.style.fontWeight = '700';
        }
        if (commitAnywayBtn) commitAnywayBtn.classList.remove('hidden');
      }

      function _doCommit() {
        if (!_pendingCommitPayload) return;
        var agreed = _pendingAgreed;
        var payload = Object.assign({}, _pendingCommitPayload, { agreed: agreed });
        _pendingCommitPayload = null;
        _pendingAgreed = null;
        closeCommitModal();
        setGlobalLoading(true, 'Committing…');
        api
          .post('/ui/commit-save', payload)
          .then(function (r) {
            openCommitModal('success', {
              title: 'Commit created',
              summary: 'Your prompt file was saved and the commit completed.',
              sha: r.short || r.sha,
              path: r.path || payload.path,
              version_summary: r.version_summary,
              label: r.label || '',
              label_breakdown: r.label_breakdown || null,
              agreed: agreed,
            });
          })
          .catch(function (e) {
            var detail = e.apiDetail;
            if (detail && typeof detail === 'object') {
              openCommitModal('error', detail);
            } else {
              openCommitModal('error', {
                title: 'Commit failed',
                summary: String(e.message || e),
                message: String(e.message || e),
              });
            }
          })
          .finally(function () {
            setGlobalLoading(false);
          });
      }

      if (agreeBtn) {
        agreeBtn.addEventListener('click', function () { _recordAgreement(true); });
      }
      if (disagreeBtn) {
        disagreeBtn.addEventListener('click', function () { _recordAgreement(false); });
      }
      if (commitAnywayBtn) {
        commitAnywayBtn.addEventListener('click', _doCommit);
      }
    })();

    const fr = byId('form-rollback');
    if (fr) {
      fr.addEventListener('submit', function (ev) {
        ev.preventDefault();
        const file = (byId('rollback-file') && byId('rollback-file').value.trim()) || '';
        const commit = (byId('rollback-commit') && byId('rollback-commit').value.trim()) || null;
        const body = { file: file };
        if (commit) body.commit = commit;
        setGlobalLoading(true, 'Rolling back file…');
        api
          .post('/ui/rollback', body)
          .then(function (r) {
            showResult(
              'rollback-result',
              true,
              'Restored <code>' +
                escapeHtml(r.relative_path) +
                '</code> from <code>' +
                escapeHtml(r.ref_used) +
                '</code> (' +
                escapeHtml((r.commit_sha || '').slice(0, 8)) +
                '…)'
            );
          })
          .catch(function (e) {
            showResult('rollback-result', false, escapeHtml(String(e.message || e)));
          })
          .finally(function () {
            setGlobalLoading(false);
          });
      });
    }
    const fcons = byId('form-consistency');
    if (fcons) {
      fcons.addEventListener('submit', function (ev) {
        ev.preventDefault();
        const file = (byId('consistency-file') && byId('consistency-file').value.trim()) || '';
        setGlobalLoading(true, 'Running consistency checks…');
        api
          .post('/ui/consistency', { file: file })
          .then(function (r) {
            const issues = r.issues || [];
            const failed = issues.filter(function (i) {
              return !i.passed;
            });
            let html =
              '<p><strong>' +
              (r.all_passed ? 'All checks passed' : failed.length + ' issue(s)') +
              '</strong></p><ul>';
            issues.forEach(function (i) {
              html +=
                '<li><strong>' +
                escapeHtml(i.case) +
                '</strong> (' +
                escapeHtml(i.severity) +
                ') — ' +
                escapeHtml(i.message || '') +
                '</li>';
            });
            html += '</ul>';
            showResult('consistency-result', r.all_passed, html);
          })
          .catch(function (e) {
            showResult('consistency-result', false, escapeHtml(String(e.message || e)));
          })
          .finally(function () {
            setGlobalLoading(false);
          });
      });
    }
    const dr = byId('diff-refresh');
    if (dr) dr.addEventListener('click', loadDiff);
    const dm = byId('diff-mode');
    if (dm) dm.addEventListener('change', setDiffModeUi);
    const diffSel = byId('diff-file-select');
    if (diffSel) {
      diffSel.addEventListener('change', function () {
        if (diffMode() === 'commits') {
          loadDiffCommitOptions().then(loadDiff);
        } else {
          loadDiff();
        }
      });
    }
    const dca = byId('diff-commit-a');
    if (dca) dca.addEventListener('change', loadDiff);
    const dcb = byId('diff-commit-b');
    if (dcb) dcb.addEventListener('change', loadDiff);
    const hr = byId('history-refresh');
    if (hr) hr.addEventListener('click', loadHistory);
    ['history-prompt-filter', 'history-path-filter', 'history-label-filter', 'history-operator-filter'].forEach(function (id) {
      var el = byId(id);
      if (el) el.addEventListener('change', function () {
        renderHistoryTimeline();
        var graph = byId('history-tab-graph');
        if (graph && !graph.classList.contains('hidden')) {
          buildGraphFromData(fullHistoryGraphData());
        }
      });
    });
    var hs = byId('history-search');
    if (hs) hs.addEventListener('input', renderHistoryTimeline);
    document.querySelectorAll('[data-history-tab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var tab = btn.getAttribute('data-history-tab');
        document.querySelectorAll('[data-history-tab]').forEach(function (b) { b.classList.toggle('active', b === btn); });
        var timeline = byId('history-tab-timeline');
        var map = byId('history-tab-map');
        var graph = byId('history-tab-graph');
        if (timeline) timeline.classList.toggle('hidden', tab !== 'timeline');
        if (map) map.classList.toggle('hidden', tab !== 'map');
        if (graph) graph.classList.toggle('hidden', tab !== 'graph');
        if (tab === 'map') {
          renderHistoryMap(filteredHistoryItems());
        }
        if (tab === 'graph') {
          buildGraphFromData(fullHistoryGraphData());
        }
      });
    });
    var historyList = byId('history-list');
    if (historyList) {
      historyList.addEventListener('click', function (ev) {
        var row = ev.target.closest('[data-history-idx]');
        if (!row) return;
        var idx = parseInt(row.getAttribute('data-history-idx'), 10);
        var rows = filteredHistoryItems();
        if (!rows[idx]) return;
        if (ev.target.closest('.pv-history-diff-btn')) {
          var diffBtn = document.querySelector('.nav-item[data-view="diff"]');
          if (diffBtn) diffBtn.click();
          setTimeout(function () {
            var sel = byId('diff-file-select');
            var mode = byId('diff-mode');
            if (mode) mode.value = 'working';
            setDiffModeUi();
            if (sel && rows[idx].path) {
              sel.value = rows[idx].path;
              loadDiff();
            }
          }, 120);
          return;
        }
        openHistoryDetailsPopup(rows[idx]);
      });
    }
    var historyMap = byId('history-map');
    if (historyMap) {
      historyMap.addEventListener('click', function (ev) {
        var card = ev.target.closest('[data-history-node-id]');
        if (!card) return;
        var nodeId = card.getAttribute('data-history-node-id');
        var item = ((historyPayload && historyPayload.items) || []).find(function (x) {
          return x.node_id === nodeId;
        });
        if (item) openHistoryDetailsPopup(item);
      });
    }
    var historyDetailClose = byId('history-detail-close');
    var historyDetailOverlay = byId('history-detail-overlay');
    if (historyDetailClose) historyDetailClose.addEventListener('click', closeHistoryDetailsPopup);
    if (historyDetailOverlay) {
      historyDetailOverlay.addEventListener('click', function (ev) {
        if (ev.target === historyDetailOverlay) closeHistoryDetailsPopup();
      });
    }

    const graphFit = byId('graph-fit');
    if (graphFit) {
      graphFit.addEventListener('click', function () {
        if (graphNetwork) {
          graphNetwork.fit({ animation: { duration: 400, easingFunction: 'easeInOutQuad' }, padding: 100 });
        }
      });
    }
  }

  function init() {
    removeLegacyHistorySidePanel();
    try {
      const params = new URLSearchParams(window.location.search);
      const repoParam = params.get('repo');
      if (repoParam) {
        api.setRepo(repoParam);
      }
    } catch (e) {
      /* ignore */
    }

    document.querySelectorAll('.nav-item').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const view = btn.getAttribute('data-view');
        if (!view || !views[view]) return;
        showView(view);
        if (view === 'overview') loadOverview();
        if (view === 'diff') {
          refreshCommitFiles().then(function () {
            setDiffModeUi().then(loadDiff);
          });
        }
        if (view === 'commit') {
          ensureCommitStructuredEditor();
          refreshCommitFiles().then(function () {
            loadPromptIntoEditor();
          });
        }
        if (view === 'history') {
          loadHistory();
        }
        if (view === 'commit-history') {
          loadCommitHistory();
        }
        if (view === 'merge') {
          if (typeof window.initMergePage === 'function' && !window._mergePageInited) {
            window.initMergePage();
            window._mergePageInited = true;
          }
        }
      });
    });

    initCommitHistory();
    initForms();
    renderCommands();

    setGlobalLoading(true, 'Loading dashboard…');
    loadRepo()
      .then(function (d) {
        const initFiles = (d && d.prompt_files) || [];
        fillCommitFileSelect(initFiles);
        fillDiffFileSelect(initFiles);
        setDiffModeUi();
        showView('overview');
        return Promise.all([api.get('/dashboard/stats'), api.get('/dashboard/commits?limit=10')]);
      })
      .then(function (rows) {
        renderStats(rows[0]);
        renderCommitList('overview-commits', rows[1].commits || [], 'No commits yet.');
      })
      .catch(function () {
        renderStats({});
        renderCommitList('overview-commits', [], 'Failed to load.');
      })
      .finally(function () {
        setGlobalLoading(false);
      });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

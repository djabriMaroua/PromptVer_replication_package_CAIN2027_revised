(function () {
  'use strict';

  function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : String(s); return d.innerHTML; }
  function el(id) { return document.getElementById(id); }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  var COMP_KEYS = ['role', 'directive', 'constraints', 'examples', 'outputSchema'];
  var COMP_SHORT = { role: 'R', directive: 'D', constraints: 'C', examples: 'E', outputSchema: 'O' };
  var COMP_NAMES = { role: 'Role', directive: 'Directive', constraints: 'Constraints', examples: 'Examples', outputSchema: 'Output Schema' };

  const EDGES = [
    { from: 'E', to: 'O', id: 'I_EO', validator: 'schema', label: 'Examples must validate against schema' },
    { from: 'D', to: 'Ctx', id: 'I_DCtx', validator: 'llm_nli', label: 'Directive must not be contradicted by constraints' },
    { from: 'R', to: 'D', id: 'I_RD', validator: 'llm_nli', label: 'Role must be compatible with directive' },
    { from: 'Ctx', to: 'O', id: 'I_CtxO', validator: 'reachability', label: 'Schema must be reachable under constraints' }
  ];

  const INCOMPATIBLE_SAME_COMPONENT = new Set([
    // format: "component|opA|opB" with opA, opB sorted alphabetically
    "Ctx|E4|E6", "Ctx|E5|E6",
    "D|E1|E3", "D|E15|E18", "D|E15|E19", "D|E18|E19",
    "D|E2|E15", "D|E2|E18", "D|E2|E19",
    "E|E7|E9", "E|E8|E9", "E|E16|E9",
    "O|E10|E11",
    "R|E12|E13", "R|E12|E14", "R|E13|E14"
  ]);

  const IDEMPOTENT_OPS = new Set(["E4", "E7", "E8", "E16", "E20"]);

  function incompatible(component, opA, opB) {
    const [a, b] = [opA, opB].sort();
    return INCOMPATIBLE_SAME_COMPONENT.has(`${component}|${a}|${b}`);
  }

  var BASE = {
    role: 'You are a helpful customer support agent for TechCorp.',
    directive: "Answer the customer's question based on our knowledge base. Respond in English.",
    constraints: [
      'Keep responses under 150 words.',
      'Always include a reference link from our documentation.',
      'If you don\'t know the answer, say "I\'ll escalate this to a human agent."'
    ],
    examples: [
      { input: 'How do I reset my password?', output: 'Go to Settings > Security > Reset Password. Processing takes 2-3 minutes. [link: /docs/reset]' },
      { input: 'What are your business hours?', output: 'We\'re open Monday-Friday, 9 AM - 5 PM EST. [link: /docs/hours]' }
    ],
    outputSchema: 'plain text'
  };

  var SCENARIOS = [
    {
      id: 1, name: 'Case 1 — No interaction',
      desc: 'Branch A changes Role, Branch B adds a constraint. R and C have no dependency edge.',
      expected: 'AUTO-MERGE',
      a: { label: 'Branch A: Role upgraded', prompt: patch({ role: 'You are a senior technical support specialist for TechCorp.' }) },
      b: { label: 'Branch B: New constraint', prompt: patch({ constraints: BASE.constraints.concat(['Use bullet points when listing multiple items.']) }) }
    },
    {
      id: 2, name: 'Case 2b — Cross-component conflict',
      desc: 'Branch A changes Directive to French, Branch B adds English example. D↔E connected via X4.',
      expected: 'SEMANTIC-CONFLICT',
      a: { label: 'Branch A: Directive → French', prompt: patch({ directive: 'Résumer la question du client en français en utilisant notre base de connaissances.' }) },
      b: { label: 'Branch B: New English example', prompt: patch({ examples: BASE.examples.concat([{ input: 'Do you offer student discounts?', output: 'Yes, students get 20% off with a valid .edu email. [link: /docs/discounts]' }]) }) }
    },
    {
      id: 3, name: 'Case 3 — Same component',
      desc: 'Both branches add contradictory constraints to C_tx.',
      expected: 'STRUCTURAL-CONFLICT',
      a: { label: 'Branch A: Concise constraint', prompt: patch({ constraints: BASE.constraints.concat(['Be concise. Maximum 50 words per response.']) }) },
      b: { label: 'Branch B: Thorough constraint', prompt: patch({ constraints: BASE.constraints.concat(['Be thorough and detailed. Minimum 200 words per response.']) }) }
    },
    {
      id: 4, name: 'Case 4 — Schema cascade',
      desc: 'Branch A changes schema to JSON, Branch B adds plain text example. E↔O connected via X8.',
      expected: 'SEMANTIC-CONFLICT',
      a: { label: 'Branch A: Schema → JSON', prompt: patch({ outputSchema: '{"answer": "<string>", "link": "<url>"}' }) },
      b: { label: 'Branch B: New plain text example', prompt: patch({ examples: BASE.examples.concat([{ input: 'Where is your office?', output: 'Our main office is at 123 Innovation Drive, San Francisco, CA 94105. [link: /docs/location]' }]) }) }
    }
  ];

  function patch(changes) { var p = clone(BASE); for (var k in changes) p[k] = changes[k]; return p; }

  /* ═══ Merge algorithm ═══ */

  function compEqual(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

  function diffTouched(base, branch) {
    var t = {};
    COMP_KEYS.forEach(function (k) { if (!compEqual(base[k], branch[k])) t[COMP_SHORT[k]] = true; });
    return t;
  }

  function shortToKey(s) { for (var k in COMP_SHORT) if (COMP_SHORT[k] === s) return k; return null; }

  function operatorComponentName(componentShort) {
    return componentShort === 'C' ? 'Ctx' : componentShort;
  }

  function touchedComponentKey(component) {
    return component === 'Ctx' ? 'C' : component;
  }

  function touchesComponent(touched, component) {
    return !!(touched && touched[touchedComponentKey(component)]);
  }

  function edgeId(edge) {
    return edge.id || edge.check;
  }

  var _validatorsPromise = null;
  function loadPromptMergeValidators() {
    if (typeof module !== 'undefined' && module.exports && typeof require === 'function') {
      return Promise.resolve(require('./validators.js'));
    }
    if (window.PromptMergeValidators) return Promise.resolve(window.PromptMergeValidators);
    if (_validatorsPromise) return _validatorsPromise;
    _validatorsPromise = new Promise(function (resolve, reject) {
      var script = document.createElement('script');
      script.src = '/static/js/validators.js';
      script.onload = function () { resolve(window.PromptMergeValidators); };
      script.onerror = function () { reject(new Error('Failed to load validators.js')); };
      document.head.appendChild(script);
    });
    return _validatorsPromise;
  }

  function branchPrompt(branch) {
    return branch && branch.prompt ? branch.prompt : branch;
  }

  function providedOperator(branch, opts, side) {
    if (side === 'A') return opts.operatorA || opts.opA || (branch && branch.operator) || null;
    return opts.operatorB || opts.opB || (branch && branch.operator) || null;
  }

  function providedComponent(branch, opts, side) {
    var component = side === 'A'
      ? (opts.componentA || opts.compA || (branch && branch.component))
      : (opts.componentB || opts.compB || (branch && branch.component));
    if (!component) return null;
    return touchedComponentKey(component);
  }

  function stableValueKey(value) {
    return JSON.stringify(value);
  }

  function unionComponentValue(baseValue, branchAValue, branchBValue) {
    if (Array.isArray(baseValue) && Array.isArray(branchAValue) && Array.isArray(branchBValue)) {
      var seen = {};
      var out = [];
      [baseValue, branchAValue, branchBValue].forEach(function (items) {
        items.forEach(function (item) {
          var key = stableValueKey(item);
          if (!seen[key]) {
            seen[key] = true;
            out.push(clone(item));
          }
        });
      });
      return out;
    }
    if (compEqual(branchAValue, branchBValue)) return clone(branchAValue);
    return clone(branchAValue);
  }

  function diffExampleIndices(baseExamples, branchExamples) {
    var out = [];
    var baseRows = baseExamples || [];
    var branchRows = branchExamples || [];
    var minLen = Math.min(baseRows.length, branchRows.length);
    for (var i = 0; i < minLen; i += 1) {
      if (JSON.stringify(baseRows[i]) !== JSON.stringify(branchRows[i])) out.push(i);
    }
    return out;
  }

  var _idempotentSafeOverride = null;
  function isIdempotentSafe(component, opA, opB, branchA, branchB, base) {
    if (_idempotentSafeOverride) return _idempotentSafeOverride(component, opA, opB, branchA, branchB, base);
    if (opA === 'E20' && opB === 'E20') return true;

    if (opA === 'E7' && opB === 'E7' && component === 'E') {
      var baseInputs = new Set((base.examples || []).map(function (e) { return e.input; }));
      var newA = (branchA.examples || []).filter(function (e) { return !baseInputs.has(e.input); });
      var newB = (branchB.examples || []).filter(function (e) { return !baseInputs.has(e.input); });
      for (var i = 0; i < newA.length; i += 1) {
        for (var j = 0; j < newB.length; j += 1) {
          if (newA[i].input === newB[j].input && newA[i].output !== newB[j].output) return false;
        }
      }
      return true;
    }

    if (opA === 'E8' && opB === 'E8' && component === 'E') {
      var tweakedA = diffExampleIndices(base.examples, branchA.examples);
      var tweakedB = diffExampleIndices(base.examples, branchB.examples);
      return tweakedA.every(function (i) { return tweakedB.indexOf(i) < 0; });
    }

    if (opA === 'E16' && opB === 'E16') return false;

    if (opA === 'E4' && opB === 'E4' && component === 'Ctx') {
      var baseSet = new Set(base.constraints || []);
      var textA = (branchA.constraints || []).filter(function (c) { return !baseSet.has(c); }).join(' ').toLowerCase();
      var textB = (branchB.constraints || []).filter(function (c) { return !baseSet.has(c); }).join(' ').toLowerCase();
      var opposites = [
        [/concise|terse|brief|short/, /elaborate|verbose|exhaustive|long|detailed/],
        [/max(?:imum)?\s*\d+|short sentences?|few words/, /min(?:imum)?\s*\d+|long sentences?|many words/],
        [/no json|plain text/, /json|structured/],
        [/no explanation|no reasoning/, /explain|reasoning|step by step/],
        [/in french|en français/, /in english|in spanish|in arabic|in german|in japanese/]
      ];
      for (var k = 0; k < opposites.length; k += 1) {
        var rxA = opposites[k][0];
        var rxB = opposites[k][1];
        if ((rxA.test(textA) && rxB.test(textB)) || (rxB.test(textA) && rxA.test(textB))) return false;
      }
      return true;
    }

    return false;
  }

  function makeResult(caseNum, outcome, branchAMeta, branchBMeta, merged, violations, options, message, extras) {
    var result = {
      caseNum: caseNum,
      outcome: outcome,
      branchA: branchAMeta,
      branchB: branchBMeta,
      merged: merged,
      violations: violations || [],
      resolutionOptions: options || [],
      message: message
    };
    extras = extras || {};
    Object.keys(extras).forEach(function (k) { result[k] = extras[k]; });
    return result;
  }

  function resolutionOptions(caseNum, opA, opB, compA, compB, edge) {
    if (caseNum === 2) return [
      { option: 'accept_branch_A', rationale: 'Keep operator ' + opA + ' on ' + compA },
      { option: 'accept_branch_B', rationale: 'Keep operator ' + opB + ' on ' + compB },
      { option: 'manual_merge', rationale: 'Rewrite component to satisfy both intents' }
    ];
    if (caseNum === 3) return [
      { option: 'auto_compose_then_revalidate', rationale: 'Apply both edits, run probe-set re-validation' },
      { option: 'reject_one_edit', rationale: 'Revert one branch to keep contract stable' }
    ];
    if (caseNum === 4) return [
      { option: 'fix_dependent_component', rationale: 'Update ' + edge.to + ' to satisfy ' + edge.id },
      { option: 'relax_invariant', rationale: 'Modify ' + edge.from + ' to admit the new content on ' + edge.to },
      { option: 'discard_dependent_edit', rationale: 'Remove the edit triggering the violation' }
    ];
    return [];
  }

  function isContractSurface(component) {
    return component === 'D' || component === 'O';
  }

  function detectOperator(baseComponent, branchComponent, componentKey) {
    var component = operatorComponentName(componentKey);
    var baseEmpty = baseComponent == null || baseComponent === '' || (Array.isArray(baseComponent) && baseComponent.length === 0);
    var branchEmpty = branchComponent == null || branchComponent === '' || (Array.isArray(branchComponent) && branchComponent.length === 0);
    if (compEqual(baseComponent, branchComponent)) return 'E20';

    if (component === 'D') {
      if (baseEmpty && !branchEmpty) return 'E1';
      if (!baseEmpty && branchEmpty) return 'E3';
      return 'E2';
    }
    if (component === 'Ctx') {
      if (Array.isArray(baseComponent) && Array.isArray(branchComponent)) {
        if (branchComponent.length > baseComponent.length) return 'E4';
        if (branchComponent.length < baseComponent.length) return 'E6';
      }
      if (baseEmpty && !branchEmpty) return 'E4';
      if (!baseEmpty && branchEmpty) return 'E6';
      return 'E5';
    }
    if (component === 'E') {
      if (Array.isArray(baseComponent) && Array.isArray(branchComponent)) {
        if (branchComponent.length > baseComponent.length) return 'E7';
        if (branchComponent.length < baseComponent.length) return 'E9';
      }
      if (baseEmpty && !branchEmpty) return 'E7';
      if (!baseEmpty && branchEmpty) return 'E9';
      return 'E8';
    }
    if (component === 'O') {
      if (baseEmpty && !branchEmpty) return 'E10';
      if (!baseEmpty && branchEmpty) return 'E11';
      return 'E20';
    }
    if (component === 'R') {
      if (baseEmpty && !branchEmpty) return 'E12';
      if (!baseEmpty && branchEmpty) return 'E13';
      return 'E14';
    }
    return 'E20';
  }

  async function doMerge(base, branchA, branchB, opts) {
    opts = opts || {};
    var branchAPrompt = branchPrompt(branchA);
    var branchBPrompt = branchPrompt(branchB);
    var tA = diffTouched(base, branchAPrompt), tB = diffTouched(base, branchBPrompt);
    var keysA = Object.keys(tA), keysB = Object.keys(tB);
    var overlap = keysA.filter(function (c) { return tB[c]; });
    var compA = providedComponent(branchA, opts, 'A') || overlap[0] || keysA[0] || null;
    var compB = providedComponent(branchB, opts, 'B') || overlap[0] || keysB[0] || null;
    var keyA = compA ? shortToKey(compA) : null;
    var keyB = compB ? shortToKey(compB) : null;
    var opA = providedOperator(branchA, opts, 'A') || (keyA ? detectOperator(base[keyA], branchAPrompt[keyA], compA) : null);
    var opB = providedOperator(branchB, opts, 'B') || (keyB ? detectOperator(base[keyB], branchBPrompt[keyB], compB) : null);
    var branchAMeta = { operator: opA, component: compA ? operatorComponentName(compA) : null };
    var branchBMeta = { operator: opB, component: compB ? operatorComponentName(compB) : null };

    if (overlap.length) {
      var overlapComp = overlap[0];
      var opComponent = operatorComponentName(overlapComp);
      if (opA && opB && incompatible(opComponent, opA, opB)) {
        return makeResult(2, 'STRUCTURAL_CONFLICT', branchAMeta, branchBMeta, null, [],
          resolutionOptions(2, opA, opB, opComponent, opComponent, null),
          'Operator pair ' + opA + '/' + opB + ' is incompatible on ' + opComponent + '.',
          { tA: tA, tB: tB, overlap: overlap, crossEdges: [] });
      }
      if (overlap.length === 1 && opA && opB && opA === opB &&
          isIdempotentSafe(opComponent, opA, opB, branchAPrompt, branchBPrompt, base)) {
        var unionMerged = clone(base);
        var overlapKey = shortToKey(overlapComp);
        unionMerged[overlapKey] = unionComponentValue(base[overlapKey], branchAPrompt[overlapKey], branchBPrompt[overlapKey]);
        return makeResult(1, 'AUTO_MERGE', branchAMeta, branchBMeta, unionMerged, [], [],
          'Both branches applied idempotent operator ' + opA + ' on ' + opComponent + '. Union auto-merged.',
          { tA: tA, tB: tB, overlap: [], crossEdges: [] });
      }
      return makeResult(2, 'STRUCTURAL_CONFLICT', branchAMeta, branchBMeta, null, [],
        resolutionOptions(2, opA, opB, opComponent, opComponent, null),
        'Both branches modified ' + overlap.join(', ') + '. Cannot auto-merge.',
        { tA: tA, tB: tB, overlap: overlap, crossEdges: [] });
    }

    var merged = clone(base);
    COMP_KEYS.forEach(function (k) {
      var s = COMP_SHORT[k];
      if (tA[s]) merged[k] = clone(branchAPrompt[k]);
      else if (tB[s]) merged[k] = clone(branchBPrompt[k]);
    });

    var crossEdges = [];
    EDGES.forEach(function (e) {
      if ((touchesComponent(tA, e.from) && touchesComponent(tB, e.to)) ||
          (touchesComponent(tB, e.from) && touchesComponent(tA, e.to))) crossEdges.push(e);
    });

    var violations = [];
    for (var edgeIndex = 0; edgeIndex < crossEdges.length; edgeIndex += 1) {
      var edge = crossEdges[edgeIndex];
      var id = edgeId(edge);
      var r = await runCheck(edge, merged);
      if (!r.passed) {
        violations.push({
          edge: { from: edge.from, to: edge.to },
          invariantId: id,
          validator: edge.validator,
          reason: r.reason || r.message || 'Invariant failed'
        });
      }
    }

    var edgeDesc = crossEdges.map(function (e) { return e.from + ' and ' + e.to + ' are connected via ' + edgeId(e); }).join('; ');
    if (violations.length > 0) {
      var firstViolationEdge = crossEdges.filter(function (e) { return edgeId(e) === violations[0].invariantId; })[0] || crossEdges[0];
      return makeResult(4, 'TRANSITIVE_SEMANTIC', branchAMeta, branchBMeta, merged, violations,
        resolutionOptions(4, opA, opB, branchAMeta.component, branchBMeta.component, firstViolationEdge),
        edgeDesc + '. Invariant failed: ' + violations[0].reason,
        { tA: tA, tB: tB, overlap: [], crossEdges: crossEdges });
    }

    if (isContractSurface(branchAMeta.component) && isContractSurface(branchBMeta.component)) {
      return makeResult(3, 'DIRECT_SEMANTIC', branchAMeta, branchBMeta, merged, [],
        resolutionOptions(3, opA, opB, branchAMeta.component, branchBMeta.component, null),
        'Both branches modified contract-surface components ' + branchAMeta.component + ' and ' + branchBMeta.component + '; re-validate downstream.',
        { tA: tA, tB: tB, overlap: [], crossEdges: crossEdges });
    }

    var okMsg = crossEdges.length
      ? edgeDesc + '. Checked: all validations passed.'
      : keysA.join(', ') + ' and ' + keysB.join(', ') + ' have no dependency edge. Safe to merge.';
    return makeResult(1, 'AUTO_MERGE', branchAMeta, branchBMeta, merged, [], [],
      okMsg,
      { tA: tA, tB: tB, overlap: [], crossEdges: crossEdges });
  }

  async function runCheck(edge, mergedPrompt) {
    var validators = await loadPromptMergeValidators();
    if (edge.id === 'I_EO') return validators.checkEO(mergedPrompt.examples, mergedPrompt.outputSchema);
    if (edge.id === 'I_CtxO') return validators.checkCtxO(mergedPrompt.constraints, mergedPrompt.outputSchema);
    if (edge.id === 'I_DCtx') return await validators.checkDCtx(mergedPrompt.directive, mergedPrompt.constraints);
    if (edge.id === 'I_RD') return await validators.checkRD(mergedPrompt.role, mergedPrompt.directive);
    return { passed: true, reason: 'unknown edge' };
  }

  /* ═══ Graph visualization ═══ */

  var _mergeGraph = null;
  var NODE_POS = { R: { x: 0, y: -100 }, D: { x: -140, y: 30 }, E: { x: 140, y: 30 }, O: { x: -140, y: 150 }, Ctx: { x: 140, y: 150 } };
  var CLR = { a: '#16a34a', b: '#2563eb', conflict: '#dc2626', gray: '#9ca3af', grayLight: '#6b7280', success: '#16a34a', warn: '#d97706' };

  function renderGraph(container, tA, tB, crossEdges, overlap) {
    if (_mergeGraph) { _mergeGraph.destroy(); _mergeGraph = null; }
    var crossSet = {};
    (crossEdges || []).forEach(function (e) { crossSet[edgeId(e)] = true; });

    var nodes = ['R', 'D', 'E', 'O', 'Ctx'].map(function (id) {
      var inA = touchesComponent(tA, id), inB = touchesComponent(tB, id);
      var isOverlap = overlap && overlap.indexOf(touchedComponentKey(id)) >= 0;
      var color, border, fontColor;
      if (isOverlap) { color = '#fecaca'; border = CLR.conflict; fontColor = CLR.conflict; }
      else if (inA && inB) { color = '#fef3c7'; border = CLR.warn; fontColor = '#92400e'; }
      else if (inA) { color = '#dcfce7'; border = '#16a34a'; fontColor = '#14532d'; }
      else if (inB) { color = '#dbeafe'; border = '#2563eb'; fontColor = '#1e3a8a'; }
      else { color = '#f1f5f9'; border = '#cbd5e1'; fontColor = '#64748b'; }
      return {
        id: id, label: id, x: NODE_POS[id].x, y: NODE_POS[id].y, fixed: true,
        shape: 'box', font: { size: 16, color: fontColor, face: 'JetBrains Mono, monospace', bold: true },
        color: { background: color, border: border, highlight: { background: color, border: '#fff' } },
        borderWidth: 2, margin: { top: 10, bottom: 10, left: 14, right: 14 }
      };
    });

    var edges = EDGES.map(function (e) {
      var id = edgeId(e);
      var isCross = crossSet[id];
      var clr = isCross ? CLR.conflict : '#94a3b8';
      var w = isCross ? 3 : 1.5;
      var dash = isCross ? false : [6, 4];
      var selfRef = (e.from === e.to) ? { size: 30, angle: -Math.PI / 4 } : false;
      return {
        from: e.from, to: e.to, label: id, selfReference: selfRef,
        font: { size: 11, color: isCross ? CLR.conflict : '#64748b', strokeWidth: 2, strokeColor: '#fff', face: 'JetBrains Mono, monospace' },
        color: { color: clr, highlight: clr }, width: w, dashes: dash,
        arrows: { to: { enabled: true, scaleFactor: 0.5 } },
        smooth: (e.from === e.to) ? false : { type: 'curvedCW', roundness: 0.15 },
        title: e.label
      };
    });

    _mergeGraph = new vis.Network(container, { nodes: new vis.DataSet(nodes), edges: new vis.DataSet(edges) }, {
      physics: false, interaction: { hover: true, zoomView: false, dragView: false },
      layout: { randomSeed: 1 },
      edges: { selectionWidth: 0 }
    });
    _mergeGraph.fit({ padding: 30 });
  }

  /* ═══ UI helpers ═══ */

  function compTag(short, cls) {
    return '<span class="mg-tag mg-tag--' + cls + '">' + esc(short) + '</span>';
  }

  function renderCompValue(key, value) {
    if (key === 'constraints') {
      if (!value || !value.length) return '<em class="mg-empty">none</em>';
      return '<ul class="mg-list">' + value.map(function (c) { return '<li>' + esc(c) + '</li>'; }).join('') + '</ul>';
    }
    if (key === 'examples') {
      if (!value || !value.length) return '<em class="mg-empty">none</em>';
      return value.map(function (ex, i) {
        return '<div class="mg-example"><span class="mg-example-label">Example ' + (i + 1) + '</span>' +
          '<div class="mg-example-io"><span class="mg-io-label">In:</span> ' + esc(ex.input) + '</div>' +
          '<div class="mg-example-io"><span class="mg-io-label">Out:</span> ' + esc(ex.output) + '</div></div>';
      }).join('');
    }
    if (value == null) return '<em class="mg-empty">null</em>';
    return '<span>' + esc(String(value)) + '</span>';
  }

  function renderPromptCard(prompt, title, cssClass, touched, diffBase) {
    var h = '<div class="mg-card ' + cssClass + '">';
    h += '<div class="mg-card-head"><h4>' + esc(title) + '</h4>';
    if (touched) {
      h += '<span class="mg-touched">Touched: ' +
        Object.keys(touched).map(function (s) { return compTag(s, cssClass.indexOf('--a') >= 0 ? 'a' : 'b'); }).join(' ') + '</span>';
    }
    h += '</div>';
    COMP_KEYS.forEach(function (k) {
      var short = COMP_SHORT[k];
      var changed = touched && touched[short];
      h += '<div class="mg-comp' + (changed ? ' mg-comp--changed' : '') + '">';
      h += '<div class="mg-comp-label"><span class="mg-comp-short">' + esc(short) + '</span> ' + esc(COMP_NAMES[k]) + '</div>';
      if (changed && diffBase) {
        h += '<div class="mg-comp-diff">';
        h += '<div class="mg-diff-old">' + renderCompValue(k, diffBase[k]) + '</div>';
        h += '<div class="mg-diff-new">' + renderCompValue(k, prompt[k]) + '</div>';
        h += '</div>';
      } else {
        h += '<div class="mg-comp-val">' + renderCompValue(k, prompt[k]) + '</div>';
      }
      h += '</div>';
    });
    h += '</div>';
    return h;
  }

  var _resolvedPrompt = null;
  var _lastMergeResult = null;

  function renderMergedPrompt(merged, tA, tB) {
    _resolvedPrompt = clone(merged);
    var h = '<div class="mg-card mg-card--merged"><div class="mg-card-head"><h4>Merged Prompt</h4></div>';
    COMP_KEYS.forEach(function (k) {
      var short = COMP_SHORT[k];
      var src = tA[short] ? 'a' : (tB[short] ? 'b' : 'base');
      var srcLabel = src === 'a' ? 'Branch A' : (src === 'b' ? 'Branch B' : 'Base');
      h += '<div class="mg-comp mg-comp--src-' + src + '">';
      h += '<div class="mg-comp-label"><span class="mg-comp-short">' + esc(short) + '</span> ' + esc(COMP_NAMES[k]) +
        ' <span class="mg-src-badge mg-src-badge--' + src + '">' + srcLabel + '</span></div>';
      h += '<div class="mg-comp-val">' + renderCompValue(k, merged[k]) + '</div>';
      h += '</div>';
    });
    h += '</div>';
    h += '<button class="mg-resolve-edit-btn" id="mg-resolve-edit-btn">Edit Resolved Prompt</button>';
    return h;
  }

  function buildResolveEditForm(prompt) {
    var h = '<div class="mg-resolve-section">';
    h += '<div class="mg-card mg-card--resolve">';
    h += '<div class="mg-card-head"><h4>Edit Resolved Prompt</h4></div>';
    h += '<div class="mg-edit-form" id="mg-resolve-form">';
    COMP_KEYS.forEach(function (k) {
      h += '<div class="mg-edit-field"><label class="mg-edit-label">' + esc(COMP_SHORT[k]) + ' — ' + esc(COMP_NAMES[k]) + '</label>';
      if (k === 'constraints') {
        h += '<textarea class="mg-edit-ta" data-key="' + k + '" rows="4">' + esc((prompt[k] || []).join('\n')) + '</textarea>';
        h += '<span class="mg-edit-hint">One constraint per line</span>';
      } else if (k === 'examples') {
        (prompt[k] || []).forEach(function (ex, i) {
          h += '<div class="mg-edit-example"><span class="mg-edit-ex-num">Example ' + (i + 1) + '</span>' +
            '<input class="mg-edit-input" data-key="examples" data-idx="' + i + '" data-field="input" value="' + esc(ex.input) + '" placeholder="Input">' +
            '<input class="mg-edit-input" data-key="examples" data-idx="' + i + '" data-field="output" value="' + esc(ex.output) + '" placeholder="Output"></div>';
        });
        h += '<button class="mg-edit-add-ex mg-resolve-add-ex">+ Add example</button>';
      } else {
        var val = prompt[k] == null ? '' : String(prompt[k]);
        h += '<textarea class="mg-edit-ta" data-key="' + k + '" rows="2">' + esc(val) + '</textarea>';
      }
      h += '</div>';
    });
    h += '</div>';
    h += '<div class="mg-edit-actions"><button class="mg-resolve-apply-btn" id="mg-resolve-apply">Apply Changes</button>' +
      '<button class="mg-edit-cancel mg-resolve-cancel-btn" id="mg-resolve-cancel">Cancel</button></div>';
    h += '</div>';

    h += '<div class="mg-commit-section" id="mg-commit-section">';
    h += '<div class="mg-card mg-card--commit">';
    h += '<div class="mg-card-head"><h4>Commit Resolved Merge</h4></div>';
    h += '<div class="mg-commit-field"><label class="mg-edit-label">File path</label>';
    h += '<input class="mg-edit-ta" id="mg-commit-path" value="' + esc(_realFilePath || '') + '" readonly></div>';
    h += '<div class="mg-commit-field"><label class="mg-edit-label">Commit message</label>';
    var defaultMsg = 'Merge resolved: ' + (_realBranchAName || 'A') + ' + ' + (_realBranchBName || 'B');
    h += '<input class="mg-edit-ta" id="mg-commit-msg" value="' + esc(defaultMsg) + '" placeholder="Describe the merge resolution"></div>';
    h += '<div class="mg-commit-field"><label class="mg-commit-force-label"><input type="checkbox" id="mg-commit-force"> Force commit (skip validation blocks)</label></div>';
    h += '<div class="mg-commit-actions">';
    h += '<button class="mg-commit-preview-btn" id="mg-commit-preview-btn">Run Checks</button>';
    h += '<button class="mg-commit-btn" id="mg-commit-btn" disabled>Commit</button>';
    h += '</div>';
    h += '<div id="mg-commit-checks"></div>';
    h += '<div id="mg-commit-result"></div>';
    h += '</div></div>';
    h += '</div>';
    return h;
  }

  function parseResolveForm() {
    var form = document.getElementById('mg-resolve-form');
    if (!form) return _resolvedPrompt;
    var p = {
      role: null,
      directive: '',
      constraints: [],
      examples: [],
      outputSchema: null
    };
    form.querySelectorAll('.mg-edit-ta').forEach(function (ta) {
      var k = ta.getAttribute('data-key');
      if (k === 'constraints') {
        p[k] = ta.value.split('\n').map(function (l) { return l.trim(); }).filter(Boolean);
      } else if (k === 'role' && ta.value.trim() === '') {
        p[k] = null;
      } else if (k === 'outputSchema' && ta.value.trim() === '') {
        p[k] = null;
      } else {
        p[k] = ta.value;
      }
    });
    var exInputs = form.querySelectorAll('.mg-edit-input[data-key="examples"]');
    var exMap = {};
    exInputs.forEach(function (inp) {
      var idx = inp.getAttribute('data-idx');
      var field = inp.getAttribute('data-field');
      if (!exMap[idx]) exMap[idx] = {};
      exMap[idx][field] = inp.value;
    });
    p.examples = Object.keys(exMap).sort().map(function (idx) { return { input: exMap[idx].input || '', output: exMap[idx].output || '' }; });
    return p;
  }

  function showResolveEditForm() {
    var resolveEl = el('merge-resolve');
    if (!resolveEl) return;
    resolveEl.innerHTML = buildResolveEditForm(_resolvedPrompt);
  }

  function applyResolveEdits() {
    _resolvedPrompt = parseResolveForm();
    var mergedEl = el('merge-merged');
    if (mergedEl && _lastMergeResult) {
      mergedEl.innerHTML = renderMergedPrompt(_resolvedPrompt, _lastMergeResult.tA, _lastMergeResult.tB);
    }
    var resolveEl = el('merge-resolve');
    if (resolveEl) resolveEl.innerHTML = '';
  }

  function runMergePreview() {
    var prompt = _resolvedPrompt;
    if (!prompt) return;
    var path = (document.getElementById('mg-commit-path') || {}).value || _realFilePath;
    var msg = (document.getElementById('mg-commit-msg') || {}).value || '';
    var force = (document.getElementById('mg-commit-force') || {}).checked || false;
    if (!path) { showCommitStatus('error', 'No file path.'); return; }
    if (!msg.trim()) { showCommitStatus('error', 'Enter a commit message.'); return; }

    var checksEl = document.getElementById('mg-commit-checks');
    if (checksEl) checksEl.innerHTML = '<p class="mg-muted">Running validation checks…</p>';
    var resultEl = document.getElementById('mg-commit-result');
    if (resultEl) resultEl.innerHTML = '';

    var commitBtn = document.getElementById('mg-commit-btn');
    if (commitBtn) commitBtn.disabled = true;

    apiPost('/merge/resolve-preview', { path: path, prompt: prompt, message: msg.trim(), force: force, preview_only: true })
      .then(function (res) {
        renderPreviewResults(res);
        if (commitBtn) commitBtn.disabled = false;
      })
      .catch(function (e) {
        var detail = e.apiDetail || {};
        if (detail.violations && detail.violations.length) {
          renderBlockResults(detail);
        } else {
          showCommitStatus('error', detail.summary || detail.message || e.message || 'Validation failed');
        }
        if (commitBtn) commitBtn.disabled = false;
      });
  }

  function runMergeCommit() {
    var prompt = _resolvedPrompt;
    if (!prompt) return;
    var path = (document.getElementById('mg-commit-path') || {}).value || _realFilePath;
    var msg = (document.getElementById('mg-commit-msg') || {}).value || '';
    var force = (document.getElementById('mg-commit-force') || {}).checked || false;
    if (!path) { showCommitStatus('error', 'No file path.'); return; }
    if (!msg.trim()) { showCommitStatus('error', 'Enter a commit message.'); return; }

    showCommitStatus('info', 'Committing…');
    var commitBtn = document.getElementById('mg-commit-btn');
    if (commitBtn) commitBtn.disabled = true;

    apiPost('/merge/resolve-commit', { path: path, prompt: prompt, message: msg.trim(), force: force })
      .then(function (res) {
        showCommitStatus('success',
          'Committed! SHA: <code>' + esc(res.short || res.sha) + '</code>' +
          (res.label ? ' — Label: <strong>' + esc(res.label) + '</strong>' : '') +
          (res.version_summary ? '<br><span class="mg-muted">' + esc(res.version_summary) + '</span>' : ''));
        if (commitBtn) commitBtn.disabled = true;
      })
      .catch(function (e) {
        var detail = e.apiDetail || {};
        if (detail.violations && detail.violations.length) {
          renderBlockResults(detail);
        } else {
          showCommitStatus('error', detail.summary || detail.message || e.message || 'Commit failed');
        }
        if (commitBtn) commitBtn.disabled = false;
      });
  }

  function renderPreviewResults(res) {
    var checksEl = document.getElementById('mg-commit-checks');
    if (!checksEl) return;
    var h = '<div class="mg-preview-results">';
    h += '<div class="mg-preview-header">';
    h += '<span class="mg-preview-label-strip">';
    if (res.label) h += '<span class="mg-preview-label">' + esc(res.label) + '</span>';
    h += '</span>';
    h += '</div>';
    if (res.version_summary) h += '<p class="mg-muted" style="margin:0.3rem 0">' + esc(res.version_summary) + '</p>';

    var files = res.files || [];
    files.forEach(function (f) {
      if (f.operator_details && f.operator_details.length) {
        h += '<div class="mg-preview-ops">';
        f.operator_details.forEach(function (op) {
          h += '<div class="mg-preview-op"><span class="mg-preview-op-code">' + esc(op.code || '') + '</span> ' +
            '<span>' + esc(op.label || op.description || '') + '</span></div>';
        });
        h += '</div>';
      }
    });

    var violations = res.violations || [];
    if (violations.length) {
      h += '<div class="mg-preview-violations">';
      h += '<h5 class="mg-fail">Validation Issues</h5>';
      violations.forEach(function (v) {
        var cls = v.severity === 'block' ? 'mg-check--fail' : 'mg-check--pass';
        h += '<div class="mg-check ' + cls + '"><span class="mg-check-id">' + esc(v.check_id || '') + '</span>' +
          '<span class="mg-check-desc">' + esc(v.message || '') + '</span>' +
          '<span class="mg-check-result">' + esc(v.severity || '') + '</span></div>';
      });
      h += '</div>';
    }

    if (res.has_block) {
      h += '<p class="mg-fail" style="margin-top:0.5rem">Some checks block commit. Use "Force commit" to override.</p>';
    } else if (!violations.length) {
      h += '<div class="mg-check mg-check--pass" style="margin-top:0.5rem"><span class="mg-check-result">All checks passed ✓</span></div>';
    }
    h += '</div>';
    checksEl.innerHTML = h;
  }

  function renderBlockResults(detail) {
    var checksEl = document.getElementById('mg-commit-checks');
    if (!checksEl) return;
    var h = '<div class="mg-preview-results mg-preview-results--blocked">';
    h += '<h5 class="mg-fail">' + esc(detail.title || 'Commit Blocked') + '</h5>';
    h += '<p class="mg-muted">' + esc(detail.summary || detail.message || '') + '</p>';
    var violations = detail.violations || [];
    if (violations.length) {
      violations.forEach(function (v) {
        h += '<div class="mg-check mg-check--fail"><span class="mg-check-id">' + esc(v.check_id || '') + '</span>' +
          '<span class="mg-check-desc">' + esc(v.message || '') + '</span>' +
          '<span class="mg-check-result">' + esc(v.severity || '') + '</span></div>';
      });
    }
    var ops = detail.operator_details || [];
    if (ops.length) {
      h += '<div class="mg-preview-ops" style="margin-top:0.5rem">';
      ops.forEach(function (op) {
        h += '<div class="mg-preview-op"><span class="mg-preview-op-code">' + esc(op.code || '') + '</span> ' + esc(op.label || '') + '</div>';
      });
      h += '</div>';
    }
    h += '<p class="mg-fail" style="margin-top:0.5rem">Check "Force commit" and try again to override.</p>';
    h += '</div>';
    checksEl.innerHTML = h;
  }

  function showCommitStatus(type, msg) {
    var resultEl = document.getElementById('mg-commit-result');
    if (!resultEl) return;
    var cls = type === 'success' ? 'mg-commit-status--ok' : (type === 'error' ? 'mg-commit-status--err' : 'mg-commit-status--info');
    resultEl.innerHTML = '<div class="mg-commit-status ' + cls + '">' + msg + '</div>';
  }

  /* ═══ Editing ═══ */

  var _customA = null, _customB = null;

  function buildEditForm(prompt, side) {
    var h = '<div class="mg-edit-form" data-side="' + side + '">';
    COMP_KEYS.forEach(function (k) {
      h += '<div class="mg-edit-field"><label class="mg-edit-label">' + esc(COMP_SHORT[k]) + ' — ' + esc(COMP_NAMES[k]) + '</label>';
      if (k === 'constraints') {
        h += '<textarea class="mg-edit-ta" data-key="' + k + '" rows="4">' + esc((prompt[k] || []).join('\n')) + '</textarea>';
        h += '<span class="mg-edit-hint">One constraint per line</span>';
      } else if (k === 'examples') {
        (prompt[k] || []).forEach(function (ex, i) {
          h += '<div class="mg-edit-example"><span class="mg-edit-ex-num">Example ' + (i + 1) + '</span>' +
            '<input class="mg-edit-input" data-key="examples" data-idx="' + i + '" data-field="input" value="' + esc(ex.input) + '" placeholder="Input">' +
            '<input class="mg-edit-input" data-key="examples" data-idx="' + i + '" data-field="output" value="' + esc(ex.output) + '" placeholder="Output"></div>';
        });
        h += '<button class="mg-edit-add-ex" data-side="' + side + '">+ Add example</button>';
      } else {
        var val = prompt[k] == null ? '' : String(prompt[k]);
        h += '<textarea class="mg-edit-ta" data-key="' + k + '" rows="2">' + esc(val) + '</textarea>';
      }
      h += '</div>';
    });
    h += '<div class="mg-edit-actions"><button class="mg-edit-apply" data-side="' + side + '">Apply changes</button>' +
      '<button class="mg-edit-cancel" data-side="' + side + '">Cancel</button></div></div>';
    return h;
  }

  function parseEditForm(container) {
    var p = clone(_realMode && _realBasePrompt ? _realBasePrompt : BASE);
    container.querySelectorAll('.mg-edit-ta').forEach(function (ta) {
      var k = ta.getAttribute('data-key');
      if (k === 'constraints') {
        p[k] = ta.value.split('\n').map(function (l) { return l.trim(); }).filter(Boolean);
      } else if (k === 'role' && ta.value.trim() === '') {
        p[k] = null;
      } else if (k === 'outputSchema' && ta.value.trim() === '') {
        p[k] = null;
      } else {
        p[k] = ta.value;
      }
    });
    var exInputs = container.querySelectorAll('.mg-edit-input[data-key="examples"]');
    var exMap = {};
    exInputs.forEach(function (inp) {
      var idx = inp.getAttribute('data-idx');
      var field = inp.getAttribute('data-field');
      if (!exMap[idx]) exMap[idx] = {};
      exMap[idx][field] = inp.value;
    });
    p.examples = Object.keys(exMap).sort().map(function (idx) { return { input: exMap[idx].input || '', output: exMap[idx].output || '' }; });
    return p;
  }

  /* ═══ Main render ═══ */

  var _currentScenario = null;
  var _currentBranchA = null;
  var _currentBranchB = null;

  function loadScenario(id) {
    var sc = SCENARIOS.filter(function (s) { return s.id === id; })[0];
    if (!sc) return;
    _currentScenario = sc;
    _currentBranchA = clone(sc.a.prompt);
    _currentBranchB = clone(sc.b.prompt);
    _customA = null;
    _customB = null;
    renderAll();
  }

  function renderAll() {
    var sc = _currentScenario;
    if (!sc) return;
    renderTabs(sc.id);
    var tA = diffTouched(BASE, _currentBranchA);
    var tB = diffTouched(BASE, _currentBranchB);
    el('merge-desc').innerHTML = '<p>' + esc(sc.desc) + '</p><p class="mg-expected">Expected: <strong>' + esc(sc.expected) + '</strong></p>';
    el('merge-base').innerHTML = renderPromptCard(BASE, 'Base Prompt (v1.4.2)', 'mg-card--base', null, null);
    el('merge-branch-a').innerHTML = renderPromptCard(_currentBranchA, sc.a.label, 'mg-card--a', tA, BASE) +
      '<button class="mg-branch-edit-btn" data-side="a">Edit branch</button>';
    el('merge-branch-b').innerHTML = renderPromptCard(_currentBranchB, sc.b.label, 'mg-card--b', tB, BASE) +
      '<button class="mg-branch-edit-btn" data-side="b">Edit branch</button>';
    el('merge-output').classList.add('hidden');
    el('merge-steps').innerHTML = '';
    el('merge-result').innerHTML = '';
    el('merge-merged').innerHTML = '';
  }

  var _realMode = false;

  function renderTabs(activeId) {
    var h = '<button class="mg-tab mg-tab--real' + (_realMode ? ' mg-tab--active' : '') + '" data-scid="real">Real Branches</button>';
    SCENARIOS.forEach(function (sc) {
      h += '<button class="mg-tab' + (!_realMode && sc.id === activeId ? ' mg-tab--active' : '') + '" data-scid="' + sc.id + '">' + esc(sc.name) + '</button>';
    });
    el('merge-tabs').innerHTML = h;
  }

  /* ═══ Step-by-step merge animation ═══ */

  function verdictLabel(outcome) {
    if (outcome === 'AUTO_MERGE') return 'AUTO-MERGE';
    if (outcome === 'STRUCTURAL_CONFLICT') return 'STRUCTURAL CONFLICT';
    if (outcome === 'DIRECT_SEMANTIC') return 'DIRECT SEMANTIC';
    if (outcome === 'TRANSITIVE_SEMANTIC') return 'TRANSITIVE SEMANTIC';
    return String(outcome || 'UNKNOWN');
  }

  function violationForEdge(violations, id) {
    return (violations || []).filter(function (v) { return v.invariantId === id; })[0];
  }

  async function runMergeAnimation() {
    var result = await doMerge(BASE, _currentBranchA, _currentBranchB);
    _lastMergeResult = result;
    var out = el('merge-output');
    var stepsEl = el('merge-steps');
    var resultEl = el('merge-result');
    var mergedEl = el('merge-merged');
    var resolveEl = el('merge-resolve');
    out.classList.remove('hidden');
    stepsEl.innerHTML = '';
    resultEl.innerHTML = '';
    mergedEl.innerHTML = '';
    if (resolveEl) resolveEl.innerHTML = '';

    var tAKeys = Object.keys(result.tA);
    var tBKeys = Object.keys(result.tB);

    var steps = [];

    // Step 1: touched
    steps.push('<div class="mg-step"><div class="mg-step-num">1</div><div class="mg-step-body">' +
      '<h5>Detecting changes</h5>' +
      '<p>Branch A touched: ' + (tAKeys.length ? tAKeys.map(function (s) { return compTag(s, 'a'); }).join(' ') : '<em>none</em>') + '</p>' +
      '<p>Branch B touched: ' + (tBKeys.length ? tBKeys.map(function (s) { return compTag(s, 'b'); }).join(' ') : '<em>none</em>') + '</p>' +
      '</div></div>');

    // Step 2: structural overlap
    var overlapHtml;
    if (result.overlap.length) {
      overlapHtml = '<span class="mg-fail">CONFLICT — both branches modified: ' +
        result.overlap.map(function (s) { return compTag(s, 'conflict'); }).join(' ') + '</span>';
    } else {
      var intersect = tAKeys.length && tBKeys.length
        ? tAKeys.map(function (a) { return a; }).join(', ') + ' ∩ ' + tBKeys.map(function (b) { return b; }).join(', ') + ' = ∅'
        : '∅';
      overlapHtml = '<span class="mg-pass">' + esc(intersect) + ' — No structural conflict ✓</span>';
    }
    steps.push('<div class="mg-step"><div class="mg-step-num">2</div><div class="mg-step-body">' +
      '<h5>Structural overlap?</h5>' + overlapHtml + '</div></div>');

    // Step 3: dependency graph (only if no structural conflict)
    if (!result.overlap.length) {
      var graphHtml = '<div class="mg-step"><div class="mg-step-num">3</div><div class="mg-step-body">' +
        '<h5>Dependency graph analysis</h5>' +
        '<div id="merge-graph-container" class="mg-graph-container"></div>';
      if (result.crossEdges.length) {
        graphHtml += '<p class="mg-cross-edges">Cross-boundary edges: ' +
          result.crossEdges.map(function (e) {
            return '<span class="mg-edge-tag">' + esc(edgeId(e)) + ' (' + esc(e.from) + '↔' + esc(e.to) + ')</span>';
          }).join(' ') + '</p>';
      } else {
        graphHtml += '<p class="mg-pass">Cross-boundary edges: NONE. No connected modified components ✓</p>';
      }
      graphHtml += '</div></div>';
      steps.push(graphHtml);
    }

    // Step 4: validation checks (only if cross edges)
    if (result.crossEdges.length) {
      var checksHtml = '<div class="mg-step"><div class="mg-step-num">4</div><div class="mg-step-body">' +
        '<h5>Running validation checks</h5>';
      result.crossEdges.forEach(function (edge) {
        var id = edgeId(edge);
        var viol = violationForEdge(result.violations, id);
        if (viol) {
          checksHtml += '<div class="mg-check mg-check--fail"><span class="mg-check-id">' + esc(id) + '</span>' +
            '<span class="mg-check-desc">' + esc(edge.from) + '↔' + esc(edge.to) + ': ' + esc(edge.label) + '</span>' +
            '<span class="mg-check-result">✗ FAIL</span><p class="mg-check-msg">' + esc(viol.reason) + '</p></div>';
        } else {
          checksHtml += '<div class="mg-check mg-check--pass"><span class="mg-check-id">' + esc(id) + '</span>' +
            '<span class="mg-check-desc">' + esc(edge.from) + '↔' + esc(edge.to) + ': ' + esc(edge.label) + '</span>' +
            '<span class="mg-check-result">✓ PASS</span></div>';
        }
      });
      checksHtml += '</div></div>';
      steps.push(checksHtml);
    }

    // Animate steps with delay
    var delay = 0;
    steps.forEach(function (html, idx) {
      setTimeout(function () {
        var div = document.createElement('div');
        div.className = 'mg-step-anim';
        div.innerHTML = html;
        stepsEl.appendChild(div);
        setTimeout(function () { div.classList.add('mg-step-anim--visible'); }, 30);

        if (html.indexOf('merge-graph-container') >= 0) {
          setTimeout(function () {
            var gc = el('merge-graph-container');
            if (gc) renderGraph(gc, result.tA, result.tB, result.crossEdges, result.overlap);
          }, 100);
        }
      }, delay);
      delay += 600;
    });

    // Final verdict
    setTimeout(function () {
      var icon, cls, label, caseLabel;
      if (result.outcome === 'AUTO_MERGE') {
        icon = '✅'; cls = 'mg-verdict--success'; label = verdictLabel(result.outcome);
      } else if (result.outcome === 'STRUCTURAL_CONFLICT') {
        icon = '🔴'; cls = 'mg-verdict--conflict'; label = 'STRUCTURAL CONFLICT';
      } else {
        icon = '🟠'; cls = 'mg-verdict--semantic'; label = verdictLabel(result.outcome);
      }
      caseLabel = 'Case ' + result.caseNum;
      resultEl.innerHTML = '<div class="mg-verdict ' + cls + '">' +
        '<span class="mg-verdict-icon">' + icon + '</span>' +
        '<div><h4>' + esc(label) + ' (' + esc(caseLabel) + ')</h4><p>' + esc(result.message) + '</p></div></div>';
      var div = resultEl.firstChild;
      setTimeout(function () { div.classList.add('mg-verdict--visible'); }, 30);

      if (result.merged) {
        setTimeout(function () {
          mergedEl.innerHTML = renderMergedPrompt(result.merged, result.tA, result.tB);
        }, 400);
      } else if (result.outcome === 'STRUCTURAL_CONFLICT') {
        var conflictBase = clone(BASE);
        _resolvedPrompt = conflictBase;
        setTimeout(function () {
          mergedEl.innerHTML = '<div class="mg-card mg-card--merged">' +
            '<div class="mg-card-head"><h4>Resolve Conflict Manually</h4></div>' +
            '<p class="mg-muted" style="margin:0 0 0.5rem">Both branches modified the same component. Edit below to create the resolved version.</p></div>' +
            '<button class="mg-resolve-edit-btn" id="mg-resolve-edit-btn">Edit & Resolve Prompt</button>';
        }, 400);
      }
    }, delay);
  }

  /* ═══ Real branches mode ═══ */

  var _realBranches = [];
  var _realFiles = [];
  var _realBase = null;
  var _realBranchAName = null;
  var _realBranchBName = null;
  var _realFilePath = null;
  var _realBasePrompt = null;
  var _realPromptA = null;
  var _realPromptB = null;

  function apiGet(url) {
    return window.api.get('/ui' + url);
  }
  function apiPost(url, body) {
    return window.api.post('/ui' + url, body || {});
  }

  function emptyMergePrompt() {
    return { role: null, directive: '', constraints: [], examples: [], outputSchema: null };
  }

  function renderMergeFileAvailabilityWarning(file, brA, brB, status, changedA, changedB, allChanged) {
    var existsBase = !!status.exists_base;
    var existsA = !!status.exists_a;
    var existsB = !!status.exists_b;
    var bothChanged = (changedA || []).filter(function (f) { return (changedB || []).indexOf(f) >= 0; });
    var h = '<div class="mg-no-relation">';
    h += '<strong>' + esc(file) + '</strong> cannot be loaded for a two-branch merge because it is not present in every required ref.';
    h += '<ul class="mg-file-status-list">';
    h += '<li>Common ancestor: <strong>' + (existsBase ? 'exists' : 'missing') + '</strong></li>';
    h += '<li>' + esc(brA) + ': <strong>' + (existsA ? 'exists' : 'missing') + '</strong></li>';
    h += '<li>' + esc(brB) + ': <strong>' + (existsB ? 'exists' : 'missing') + '</strong></li>';
    h += '</ul>';
    if (!existsA && existsB && !existsBase) {
      h += '<p>This looks like a file added only on <code>' + esc(brB) + '</code>. There is no semantic prompt conflict with <code>' + esc(brA) + '</code> for this file.</p>';
    } else if (existsA && !existsB && !existsBase) {
      h += '<p>This looks like a file added only on <code>' + esc(brA) + '</code>. There is no semantic prompt conflict with <code>' + esc(brB) + '</code> for this file.</p>';
    } else if (existsBase && (!existsA || !existsB)) {
      h += '<p>This is a delete/modify style case. Resolve the file presence in Git first, or restore the file on the missing branch before semantic merge.</p>';
    } else if (!existsBase) {
      h += '<p>The file does not exist in the common ancestor, so this page cannot build a normal base/A/B comparison for it.</p>';
    }
    h += '</div>';
    if (bothChanged.length) {
      h += '<p class="mg-muted" style="margin-top:0.5rem">Files changed on both branches: ' +
        bothChanged.map(function (f) { return '<code>' + esc(f) + '</code>'; }).join(', ') + '</p>';
    } else if (allChanged && allChanged.length) {
      h += '<p class="mg-muted" style="margin-top:0.5rem">Files with actual changes: ' +
        allChanged.map(function (f) { return '<code>' + esc(f) + '</code>'; }).join(', ') + '</p>';
    }
    return h;
  }

  function loadRealBranches() {
    apiGet('/merge/branches').then(function (d) {
      _realBranches = d.branches || [];
      _realFiles = d.prompt_files || [];
      renderRealMode();
    }).catch(function (e) {
      el('merge-desc').innerHTML = '<p class="mg-fail">Failed to load branches: ' + esc(e.message) + '</p>';
    });
  }

  function renderRealMode() {
    _realMode = true;
    renderTabs(null);
    var brOpts = _realBranches.map(function (b) { return '<option value="' + esc(b) + '">' + esc(b) + '</option>'; }).join('');
    var fileOpts = _realFiles.map(function (f) { return '<option value="' + esc(f) + '">' + esc(f) + '</option>'; }).join('');

    var h = '<div class="mg-real-selectors">';
    h += '<div class="mg-real-row">';
    h += '<label class="mg-real-label">Prompt file<select class="mg-real-sel" id="mg-real-file"><option value="">— select —</option>' + fileOpts + '</select></label>';
    h += '</div>';
    h += '<div class="mg-real-row">';
    h += '<label class="mg-real-label">Branch A<select class="mg-real-sel mg-real-sel--a" id="mg-real-a"><option value="">— select —</option>' + brOpts + '</select></label>';
    h += '<label class="mg-real-label">Branch B<select class="mg-real-sel mg-real-sel--b" id="mg-real-b"><option value="">— select —</option>' + brOpts + '</select></label>';
    h += '</div>';
    h += '<div id="mg-real-base-info"></div>';
    h += '<button class="mg-merge-btn mg-real-load-btn" id="mg-real-load">Load & Compare</button>';
    h += '</div>';

    el('merge-desc').innerHTML = '<p>Select a prompt file and two branches. The common ancestor is detected automatically.</p>';
    el('merge-base').innerHTML = '';
    el('merge-branch-a').innerHTML = '';
    el('merge-branch-b').innerHTML = '';
    el('merge-output').classList.add('hidden');
    el('merge-steps').innerHTML = '';
    el('merge-result').innerHTML = '';
    el('merge-merged').innerHTML = '';

    var selectorHost = el('merge-base');
    selectorHost.innerHTML = h;
  }

  function fetchRealPrompts() {
    var fileEl = document.getElementById('mg-real-file');
    var aEl = document.getElementById('mg-real-a');
    var bEl = document.getElementById('mg-real-b');
    if (!fileEl || !aEl || !bEl) return;
    var file = fileEl.value, brA = aEl.value, brB = bEl.value;
    if (!file || !brA || !brB) {
      el('merge-desc').innerHTML = '<p class="mg-fail">Please select a prompt file and both branches.</p>';
      return;
    }
    if (brA === brB) {
      el('merge-desc').innerHTML = '<p class="mg-fail">Branch A and Branch B must be different.</p>';
      return;
    }
    _realFilePath = file;
    _realBranchAName = brA;
    _realBranchBName = brB;

    el('merge-desc').innerHTML = '<p class="mg-muted">Detecting common ancestor and loading prompts…</p>';
    el('merge-branch-a').innerHTML = '';
    el('merge-branch-b').innerHTML = '';
    el('merge-output').classList.add('hidden');

    apiPost('/merge/merge-base', { branch_a: brA, branch_b: brB }).then(function (mbResult) {
      if (!mbResult.found) {
        el('merge-desc').innerHTML = '<div class="mg-no-relation">Branches <strong>' + esc(brA) + '</strong> and <strong>' + esc(brB) +
          '</strong> have no common ancestor. They are unrelated histories — merge is not possible.</div>';
        var infoEl = document.getElementById('mg-real-base-info');
        if (infoEl) infoEl.innerHTML = '';
        return;
      }
      var baseSha = mbResult.sha;
      _realBase = baseSha;
      var changedA = mbResult.changed_files_a || [];
      var changedB = mbResult.changed_files_b || [];
      var allChanged = mbResult.changed_prompt_files || [];

      var infoEl = document.getElementById('mg-real-base-info');
      if (infoEl) {
        var infoH = '<div class="mg-base-info">Common ancestor: <code>' + esc(mbResult.label) + '</code></div>';
        if (changedA.length || changedB.length) {
          infoH += '<div class="mg-changed-files">';
          infoH += '<span class="mg-cf-label">Files changed:</span> ';
          if (changedA.length) infoH += '<span class="mg-cf-branch mg-cf-branch--a">' + esc(brA) + ': ' + changedA.map(function(f){return '<code>' + esc(f) + '</code>';}).join(', ') + '</span> ';
          if (changedB.length) infoH += '<span class="mg-cf-branch mg-cf-branch--b">' + esc(brB) + ': ' + changedB.map(function(f){return '<code>' + esc(f) + '</code>';}).join(', ') + '</span>';
          infoH += '</div>';
        }
        infoEl.innerHTML = infoH;
      }

      var aChanged = changedA.indexOf(file) >= 0;
      var bChanged = changedB.indexOf(file) >= 0;
      if (!aChanged && !bChanged) {
        el('merge-desc').innerHTML = '<div class="mg-no-relation">Neither branch modified <strong>' + esc(file) +
          '</strong>. Both branches have the same content as the base for this file.</div>' +
          (allChanged.length ? '<p class="mg-muted" style="margin-top:0.5rem">Files with actual changes: ' +
          allChanged.map(function(f){return '<code>' + esc(f) + '</code>';}).join(', ') + '</p>' : '');
        el('merge-branch-a').innerHTML = '';
        el('merge-branch-b').innerHTML = '';
        return;
      }

      return apiPost('/merge/file-status', { base: baseSha, branch_a: brA, branch_b: brB, path: file }).then(function (status) {
        if (!status.exists_a || !status.exists_b) {
          el('merge-desc').innerHTML = renderMergeFileAvailabilityWarning(file, brA, brB, status, changedA, changedB, allChanged);
          el('merge-branch-a').innerHTML = '';
          el('merge-branch-b').innerHTML = '';
          return null;
        }
        var basePromise = status.exists_base
          ? apiPost('/merge/prompt', { branch: baseSha, path: file })
          : Promise.resolve({ prompt: emptyMergePrompt() });
        return Promise.all([
          basePromise,
          apiPost('/merge/prompt', { branch: brA, path: file }),
          apiPost('/merge/prompt', { branch: brB, path: file }),
        ]);
      }).then(function (results) {
        if (!results) return;
        _realBasePrompt = results[0].prompt;
        _realPromptA = results[1].prompt;
        _realPromptB = results[2].prompt;

        _currentBranchA = _realPromptA;
        _currentBranchB = _realPromptB;

        var tA = diffTouched(_realBasePrompt, _realPromptA);
        var tB = diffTouched(_realBasePrompt, _realPromptB);
        var tAKeys = Object.keys(tA);
        var tBKeys = Object.keys(tB);

        el('merge-desc').innerHTML = '<p>Comparing <strong>' + esc(file) + '</strong>: A=<code>' + esc(brA) + '</code>, B=<code>' + esc(brB) +
          '</code>, base=<code>' + esc(mbResult.sha_short) + '</code></p>' +
          '<p class="mg-muted">Branch A touched: ' + (tAKeys.length ? tAKeys.map(function(s){return compTag(s,'a');}).join(' ') : 'none') +
          ' — Branch B touched: ' + (tBKeys.length ? tBKeys.map(function(s){return compTag(s,'b');}).join(' ') : 'none') + '</p>';

        var baseHtml = renderPromptCard(_realBasePrompt, 'Base (ancestor ' + mbResult.sha_short + ')', 'mg-card--base', null, null);
        var selectorsNode = el('merge-base').querySelector('.mg-real-selectors');
        if (selectorsNode) selectorsNode.remove();
        var baseContainer = el('merge-base');
        baseContainer.innerHTML = baseHtml;
        if (selectorsNode) baseContainer.insertBefore(selectorsNode, baseContainer.firstChild);

        el('merge-branch-a').innerHTML = renderPromptCard(_realPromptA, 'Branch A: ' + brA, 'mg-card--a', tA, _realBasePrompt) +
          '<button class="mg-branch-edit-btn" data-side="a">Edit branch</button>';
        el('merge-branch-b').innerHTML = renderPromptCard(_realPromptB, 'Branch B: ' + brB, 'mg-card--b', tB, _realBasePrompt) +
          '<button class="mg-branch-edit-btn" data-side="b">Edit branch</button>';
      });
    }).catch(function (e) {
      el('merge-desc').innerHTML = '<p class="mg-fail">Error: ' + esc(e.message) + '</p>';
    });
  }

  async function runRealMergeAnimation() {
    var baseP = _realMode ? _realBasePrompt : BASE;
    if (!baseP || !_currentBranchA || !_currentBranchB) return;

    var result = await doMerge(baseP, _currentBranchA, _currentBranchB);
    _lastMergeResult = result;
    var out = el('merge-output');
    var stepsEl = el('merge-steps');
    var resultEl = el('merge-result');
    var mergedEl = el('merge-merged');
    var resolveEl = el('merge-resolve');
    out.classList.remove('hidden');
    stepsEl.innerHTML = '';
    resultEl.innerHTML = '';
    mergedEl.innerHTML = '';
    if (resolveEl) resolveEl.innerHTML = '';

    var tAKeys = Object.keys(result.tA);
    var tBKeys = Object.keys(result.tB);
    var steps = [];

    var aLabel = _realMode ? (_realBranchAName || 'Branch A') : 'Branch A';
    var bLabel = _realMode ? (_realBranchBName || 'Branch B') : 'Branch B';

    steps.push('<div class="mg-step"><div class="mg-step-num">1</div><div class="mg-step-body">' +
      '<h5>Detecting changes</h5>' +
      '<p>' + esc(aLabel) + ' touched: ' + (tAKeys.length ? tAKeys.map(function (s) { return compTag(s, 'a'); }).join(' ') : '<em>none</em>') + '</p>' +
      '<p>' + esc(bLabel) + ' touched: ' + (tBKeys.length ? tBKeys.map(function (s) { return compTag(s, 'b'); }).join(' ') : '<em>none</em>') + '</p>' +
      '</div></div>');

    var overlapHtml;
    if (result.overlap.length) {
      overlapHtml = '<span class="mg-fail">CONFLICT — both branches modified: ' +
        result.overlap.map(function (s) { return compTag(s, 'conflict'); }).join(' ') + '</span>';
    } else {
      var intersect = tAKeys.length && tBKeys.length
        ? tAKeys.join(', ') + ' ∩ ' + tBKeys.join(', ') + ' = ∅' : '∅';
      overlapHtml = '<span class="mg-pass">' + esc(intersect) + ' — No structural conflict ✓</span>';
    }
    steps.push('<div class="mg-step"><div class="mg-step-num">2</div><div class="mg-step-body">' +
      '<h5>Structural overlap?</h5>' + overlapHtml + '</div></div>');

    if (!result.overlap.length) {
      var graphHtml = '<div class="mg-step"><div class="mg-step-num">3</div><div class="mg-step-body">' +
        '<h5>Dependency graph analysis</h5>' +
        '<div id="merge-graph-container" class="mg-graph-container"></div>';
      if (result.crossEdges.length) {
        graphHtml += '<p class="mg-cross-edges">Cross-boundary edges: ' +
          result.crossEdges.map(function (e) {
            return '<span class="mg-edge-tag">' + esc(edgeId(e)) + ' (' + esc(e.from) + '↔' + esc(e.to) + ')</span>';
          }).join(' ') + '</p>';
      } else {
        graphHtml += '<p class="mg-pass">Cross-boundary edges: NONE ✓</p>';
      }
      graphHtml += '</div></div>';
      steps.push(graphHtml);
    }

    if (result.crossEdges.length) {
      var checksHtml = '<div class="mg-step"><div class="mg-step-num">4</div><div class="mg-step-body">' +
        '<h5>Running validation checks</h5>';
      result.crossEdges.forEach(function (edge) {
        var id = edgeId(edge);
        var viol = violationForEdge(result.violations, id);
        if (viol) {
          checksHtml += '<div class="mg-check mg-check--fail"><span class="mg-check-id">' + esc(id) + '</span>' +
            '<span class="mg-check-desc">' + esc(edge.from) + '↔' + esc(edge.to) + ': ' + esc(edge.label) + '</span>' +
            '<span class="mg-check-result">✗ FAIL</span><p class="mg-check-msg">' + esc(viol.reason) + '</p></div>';
        } else {
          checksHtml += '<div class="mg-check mg-check--pass"><span class="mg-check-id">' + esc(id) + '</span>' +
            '<span class="mg-check-desc">' + esc(edge.from) + '↔' + esc(edge.to) + ': ' + esc(edge.label) + '</span>' +
            '<span class="mg-check-result">✓ PASS</span></div>';
        }
      });
      checksHtml += '</div></div>';
      steps.push(checksHtml);
    }

    var delay = 0;
    steps.forEach(function (html) {
      setTimeout(function () {
        var div = document.createElement('div');
        div.className = 'mg-step-anim';
        div.innerHTML = html;
        stepsEl.appendChild(div);
        setTimeout(function () { div.classList.add('mg-step-anim--visible'); }, 30);
        if (html.indexOf('merge-graph-container') >= 0) {
          setTimeout(function () {
            var gc = el('merge-graph-container');
            if (gc) renderGraph(gc, result.tA, result.tB, result.crossEdges, result.overlap);
          }, 100);
        }
      }, delay);
      delay += 600;
    });

    setTimeout(function () {
      var icon, cls, label;
      if (result.outcome === 'AUTO_MERGE') { icon = '✅'; cls = 'mg-verdict--success'; label = 'AUTO-MERGE'; }
      else if (result.outcome === 'STRUCTURAL_CONFLICT') { icon = '🔴'; cls = 'mg-verdict--conflict'; label = 'STRUCTURAL CONFLICT'; }
      else { icon = '🟠'; cls = 'mg-verdict--semantic'; label = verdictLabel(result.outcome); }
      resultEl.innerHTML = '<div class="mg-verdict ' + cls + '">' +
        '<span class="mg-verdict-icon">' + icon + '</span>' +
        '<div><h4>' + esc(label) + ' (Case ' + result.caseNum + ')</h4><p>' + esc(result.message) + '</p></div></div>';
      setTimeout(function () { resultEl.firstChild.classList.add('mg-verdict--visible'); }, 30);
      if (result.merged) {
        setTimeout(function () { mergedEl.innerHTML = renderMergedPrompt(result.merged, result.tA, result.tB); }, 400);
      } else if (result.outcome === 'STRUCTURAL_CONFLICT') {
        var conflictBase = _realMode && _realBasePrompt ? clone(_realBasePrompt) : clone(BASE);
        _resolvedPrompt = conflictBase;
        setTimeout(function () {
          mergedEl.innerHTML = '<div class="mg-card mg-card--merged">' +
            '<div class="mg-card-head"><h4>Resolve Conflict Manually</h4></div>' +
            '<p class="mg-muted" style="margin:0 0 0.5rem">Both branches modified the same component. Edit below to create the resolved version.</p></div>' +
            '<button class="mg-resolve-edit-btn" id="mg-resolve-edit-btn">Edit & Resolve Prompt</button>';
        }, 400);
      }
    }, delay);
  }

  /* ═══ Init ═══ */

  if (typeof window !== 'undefined') {
  window.initMergePage = function () {
    el('merge-tabs').addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-scid]');
      if (!btn) return;
      var scid = btn.getAttribute('data-scid');
      if (scid === 'real') {
        loadRealBranches();
        return;
      }
      _realMode = false;
      loadScenario(parseInt(scid, 10));
    });

    el('merge-run-btn').addEventListener('click', function () {
      if (_realMode) runRealMergeAnimation();
      else runMergeAnimation();
    });

    document.addEventListener('click', function (ev) {
      if (ev.target.closest('#mg-real-load')) {
        fetchRealPrompts();
        return;
      }
      if (ev.target.closest('#mg-resolve-edit-btn')) {
        showResolveEditForm();
        return;
      }
      if (ev.target.closest('#mg-resolve-apply')) {
        applyResolveEdits();
        return;
      }
      if (ev.target.closest('#mg-resolve-cancel')) {
        var resolveEl = el('merge-resolve');
        if (resolveEl) resolveEl.innerHTML = '';
        return;
      }
      if (ev.target.closest('.mg-resolve-add-ex')) {
        var fm = ev.target.closest('.mg-edit-form');
        if (fm) {
          var exDiv = document.createElement('div');
          exDiv.className = 'mg-edit-example';
          var idx = fm.querySelectorAll('.mg-edit-example').length;
          exDiv.innerHTML = '<span class="mg-edit-ex-num">Example ' + (idx + 1) + '</span>' +
            '<input class="mg-edit-input" data-key="examples" data-idx="' + idx + '" data-field="input" placeholder="Input">' +
            '<input class="mg-edit-input" data-key="examples" data-idx="' + idx + '" data-field="output" placeholder="Output">';
          ev.target.parentNode.insertBefore(exDiv, ev.target);
        }
        return;
      }
      if (ev.target.closest('#mg-commit-preview-btn')) {
        runMergePreview();
        return;
      }
      if (ev.target.closest('#mg-commit-btn')) {
        runMergeCommit();
        return;
      }
      var editBtn = ev.target.closest('.mg-branch-edit-btn');
      if (editBtn) {
        var side = editBtn.getAttribute('data-side');
        var container = el('merge-branch-' + side);
        var prompt = side === 'a' ? _currentBranchA : _currentBranchB;
        container.innerHTML = buildEditForm(prompt, side);
        return;
      }
      var applyBtn = ev.target.closest('.mg-edit-apply');
      if (applyBtn) {
        var s = applyBtn.getAttribute('data-side');
        var form = applyBtn.closest('.mg-edit-form');
        var parsed = parseEditForm(form);
        if (s === 'a') { _currentBranchA = parsed; _customA = parsed; }
        else { _currentBranchB = parsed; _customB = parsed; }
        if (_realMode && _realBasePrompt) {
          var tA = diffTouched(_realBasePrompt, _currentBranchA);
          var tB = diffTouched(_realBasePrompt, _currentBranchB);
          el('merge-branch-' + s).innerHTML = renderPromptCard(
            s === 'a' ? _currentBranchA : _currentBranchB,
            s === 'a' ? 'Branch A: ' + (_realBranchAName || 'A') : 'Branch B: ' + (_realBranchBName || 'B'),
            s === 'a' ? 'mg-card--a' : 'mg-card--b',
            s === 'a' ? tA : tB,
            _realBasePrompt
          ) + '<button class="mg-branch-edit-btn" data-side="' + s + '">Edit branch</button>';
        } else {
          renderAll();
        }
        return;
      }
      var cancelBtn = ev.target.closest('.mg-edit-cancel');
      if (cancelBtn) {
        if (_realMode && _realBasePrompt) fetchRealPrompts();
        else renderAll();
        return;
      }
      var addExBtn = ev.target.closest('.mg-edit-add-ex');
      if (addExBtn) {
        var fm = addExBtn.closest('.mg-edit-form');
        var exDiv = document.createElement('div');
        exDiv.className = 'mg-edit-example';
        var idx = fm.querySelectorAll('.mg-edit-example').length;
        exDiv.innerHTML = '<span class="mg-edit-ex-num">Example ' + (idx + 1) + '</span>' +
          '<input class="mg-edit-input" data-key="examples" data-idx="' + idx + '" data-field="input" placeholder="Input">' +
          '<input class="mg-edit-input" data-key="examples" data-idx="' + idx + '" data-field="output" placeholder="Output">';
        addExBtn.parentNode.insertBefore(exDiv, addExBtn);
      }
    });

    loadRealBranches();
  };

  window.loadMergeScenario = function (id) { _realMode = false; loadScenario(id); };
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
      doMerge: doMerge,
      detectOperator: detectOperator,
      incompatible: incompatible,
      // Benchmark/test-only hooks for ablation studies; normal UI/runtime paths do not use these.
      __testHooks: {
        incompatibleSameComponent: INCOMPATIBLE_SAME_COMPONENT,
        getIdempotentSafeOverride: function () { return _idempotentSafeOverride; },
        setIdempotentSafeOverride: function (fn) { _idempotentSafeOverride = fn; }
      }
    };
  }
})();

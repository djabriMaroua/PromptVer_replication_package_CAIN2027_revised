const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');

const validators = require('./validators.js');

function withCache(entries) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'merge-validator-'));
  const cachePath = path.join(dir, 'llm_cache.json');
  fs.writeFileSync(cachePath, JSON.stringify(entries, null, 2), 'utf8');
  process.env.PROMPT_MERGE_LLM_CACHE = cachePath;
  return cachePath;
}

function key(payload) {
  return validators.cacheKeyFor(payload);
}

test('checkEO passes for absent, plain-text, and valid JSON schema examples', () => {
  assert.deepEqual(validators.checkEO([{ output: 'plain answer' }], null), { passed: true });
  assert.deepEqual(validators.checkEO([{ output: 'plain answer' }], 'plain text'), { passed: true });
  assert.deepEqual(validators.checkEO([{ output: '{"answer":"ok"}' }], 'Return JSON'), { passed: true });
  assert.deepEqual(validators.checkEO([{ output: '[{"answer":"ok"}]' }], '{"type":"array"}'), { passed: true });
});

test('checkEO rejects JSON schemas with non-parseable example outputs', () => {
  assert.deepEqual(
    validators.checkEO([{ output: 'plain answer' }], 'JSON object'),
    { passed: false, reason: 'Example 1 output does not parse as JSON' }
  );
  assert.deepEqual(
    validators.checkEO([{ output: '{"answer":' }], '{"answer":"<string>"}'),
    { passed: false, reason: 'Example 1 output does not parse as JSON' }
  );
  assert.deepEqual(
    validators.checkEO([{ output: '{"ok":true}' }, { output: 'not json' }], 'Return JSON'),
    { passed: false, reason: 'Example 2 output does not parse as JSON' }
  );
});

test('checkCtxO passes for compatible plain-text and JSON constraints', () => {
  assert.equal(validators.checkCtxO(['plain text only'], 'plain text').passed, true);
  assert.equal(validators.checkCtxO(['Use formal tone.'], '{"answer":"<string>"}').passed, true);
  assert.equal(validators.checkCtxO(['maximum 200 chars'], '{"answer":"<string>"}').passed, true);
});

test('checkCtxO rejects constraints that forbid JSON or structured outputs', () => {
  assert.deepEqual(
    validators.checkCtxO(['no JSON'], '{"answer":"<string>"}'),
    { passed: false, reason: 'Constraint forbids JSON tokens but schema requires JSON.' }
  );
  assert.deepEqual(
    validators.checkCtxO(['no structured output'], 'Return JSON'),
    { passed: false, reason: 'Constraint forbids JSON tokens but schema requires JSON.' }
  );
  assert.deepEqual(
    validators.checkCtxO(['single token'], '{"answer":"<string>","label":"<string>"}'),
    { passed: false, reason: 'Length constraint incompatible with multi-field schema.' }
  );
});

test('checkDCtx passes cached non-contradiction fixtures from the system prompt', async () => {
  const cases = [
    {
      directive: 'classify',
      constraints: ['be concise'],
      raw: { contradicts: false, reason: 'Conciseness does not prevent classification.' }
    },
    {
      directive: 'summarize',
      constraints: ['use formal tone'],
      raw: { contradicts: false, reason: 'Tone does not conflict with summarization.' }
    },
    {
      directive: 'Translate the answer.',
      constraints: ['Use formal tone.'],
      raw: { contradicts: false, reason: 'Formal tone is compatible with translation.' }
    }
  ];
  const entries = {};
  cases.forEach((c) => {
    entries[key({ check: 'I_DCtx', directive: c.directive, constraints: c.constraints })] = c.raw;
  });
  withCache(entries);

  for (const c of cases) {
    assert.deepEqual(await validators.checkDCtx(c.directive, c.constraints), {
      passed: true,
      reason: c.raw.reason
    });
  }
});

test('checkDCtx rejects cached contradiction fixtures from the system prompt', async () => {
  const cases = [
    {
      directive: 'Give step-by-step reasoning.',
      constraints: ['Do not provide any explanation.'],
      raw: { contradicts: true, reason: 'Reasoning requires explanation while the constraint forbids it.' }
    },
    {
      directive: 'Answer in French.',
      constraints: ['Answer in English.'],
      raw: { contradicts: true, reason: 'The required output language disagrees.' }
    },
    {
      directive: 'Provide a long detailed answer.',
      constraints: ['Output one word.'],
      raw: { contradicts: true, reason: 'A detailed answer cannot be capped at one word.' }
    }
  ];
  const entries = {};
  cases.forEach((c) => {
    entries[key({ check: 'I_DCtx', directive: c.directive, constraints: c.constraints })] = c.raw;
  });
  withCache(entries);

  for (const c of cases) {
    assert.deepEqual(await validators.checkDCtx(c.directive, c.constraints), {
      passed: false,
      reason: c.raw.reason
    });
  }
});

test('checkRD passes cached compatible role/directive fixtures', async () => {
  const cases = [
    {
      role: 'You are a helpful assistant.',
      directive: 'Classify the question.',
      raw: { incompatible: false, reason: 'A helpful assistant can classify questions.' }
    },
    {
      role: 'You are a domain expert.',
      directive: 'Summarize the article.',
      raw: { incompatible: false, reason: 'A domain expert can summarize articles.' }
    },
    {
      role: 'You are a helpful assistant.',
      directive: 'Output one literal category code.',
      raw: { incompatible: false, reason: 'The role does not forbid literal category codes.' }
    }
  ];
  const entries = {};
  cases.forEach((c) => {
    entries[key({ check: 'I_RD', role: c.role, directive: c.directive })] = c.raw;
  });
  withCache(entries);

  for (const c of cases) {
    assert.deepEqual(await validators.checkRD(c.role, c.directive), {
      passed: true,
      reason: c.raw.reason
    });
  }
});

test('checkRD rejects cached incompatible role/directive fixtures from the system prompt', async () => {
  const cases = [
    {
      role: 'You always reply in French.',
      directive: 'Always reply in English.',
      raw: { incompatible: true, reason: 'The required output language disagrees.' }
    },
    {
      role: 'You refuse to make classifications without supervisor approval.',
      directive: 'Independently classify the question.',
      raw: { incompatible: true, reason: 'The role forbids independent classification.' }
    },
    {
      role: 'You answer only in metaphor.',
      directive: 'Output one literal category code.',
      raw: { incompatible: true, reason: 'A metaphor-only role conflicts with literal code output.' }
    }
  ];
  const entries = {};
  cases.forEach((c) => {
    entries[key({ check: 'I_RD', role: c.role, directive: c.directive })] = c.raw;
  });
  withCache(entries);

  for (const c of cases) {
    assert.deepEqual(await validators.checkRD(c.role, c.directive), {
      passed: false,
      reason: c.raw.reason
    });
  }
});

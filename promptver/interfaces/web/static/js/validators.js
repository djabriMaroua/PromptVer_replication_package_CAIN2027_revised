(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.PromptMergeValidators = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var DCTX_SYSTEM_PROMPT = 'You are a strict invariant checker for a prompt-versioning system.\n' +
    'You receive a directive (a task instruction) and a list of constraints\n' +
    '(rules, limits, format requirements). Your job is to decide whether\n' +
    'the constraints contradict the directive — that is, whether following\n' +
    'all constraints would prevent the directive from being executed\n' +
    'correctly, or vice versa.\n' +
    'Examples of contradictions:\n' +
    '\n' +
    'Directive demands step-by-step reasoning; constraint forbids explanation.\n' +
    'Directive requires output in French; constraint requires output in English.\n' +
    'Directive demands a long detailed answer; constraint caps output at one word.\n' +
    '\n' +
    'Examples of NON-contradictions:\n' +
    '\n' +
    'Directive says "classify"; constraint says "be concise".\n' +
    'Directive says "summarize"; constraint says "use formal tone".\n' +
    '\n' +
    'Output strictly:\n' +
    '{"contradicts": <boolean>, "reason": "<one short sentence>"}\n' +
    'Be strict: only return contradicts=true if you can name a specific\n' +
    'property of the output that the two requirements disagree about.';

  var RD_SYSTEM_PROMPT = 'You are a strict invariant checker for a prompt-versioning system.\n' +
    'You receive a role (a persona description) and a directive (a task\n' +
    'instruction). Decide whether the role mandates behaviour that the\n' +
    'directive forbids, or whether the persona is unable to carry out\n' +
    'the directive.\n' +
    'Examples of incompatibilities:\n' +
    '\n' +
    'Role: "You always reply in French." Directive: "Always reply in English."\n' +
    'Role: "You refuse to make classifications without supervisor approval."\n' +
    'Directive: "Independently classify the question."\n' +
    'Role: "You answer only in metaphor." Directive: "Output one literal category code."\n' +
    '\n' +
    'Examples of compatible role+directive pairs:\n' +
    '\n' +
    'Role: "You are a helpful assistant." Directive: "Classify the question."\n' +
    'Role: "You are a domain expert." Directive: "Summarize the article."\n' +
    '\n' +
    'Output strictly:\n' +
    '{"incompatible": <boolean>, "reason": "<one short sentence>"}';

  var CACHE_PATH = 'cache/llm_cache.json';

  function declaresJson(outputSchema) {
    var schema = outputSchema == null ? '' : String(outputSchema).trim();
    return /\bjson\b/i.test(schema) || schema.charAt(0) === '{';
  }

  function requiresMultiFieldStructure(outputSchema) {
    var schema = outputSchema == null ? '' : String(outputSchema);
    if (!declaresJson(schema)) return false;
    var quotedKeys = schema.match(/"[^"]+"\s*:/g) || [];
    return quotedKeys.length > 1 || /\b(properties|fields|array|object)\b/i.test(schema);
  }

  function checkEO(examples, outputSchema) {
    if (!declaresJson(outputSchema)) return { passed: true };
    var rows = Array.isArray(examples) ? examples : [];
    for (var i = 0; i < rows.length; i += 1) {
      try {
        JSON.parse(String((rows[i] && rows[i].output) || ''));
      } catch (e) {
        return { passed: false, reason: 'Example ' + (i + 1) + ' output does not parse as JSON' };
      }
    }
    return { passed: true };
  }

  function checkCtxO(constraints, outputSchema) {
    if (!outputSchema) return { passed: true, reason: 'no schema' };

    var constraintText = (constraints || []).join(' ').toLowerCase();
    var schemaText = String(outputSchema).toLowerCase();

    var schemaIsJson = /\bjson\b|\{/.test(schemaText);
    var schemaIsXml = /<\w+>.*<\/\w+>|<\?xml/.test(schemaText);
    var jsonKeyCount = (schemaText.match(/"[a-z_][a-z0-9_]*"\s*:/g) || []).length;
    var xmlTags = (schemaText.match(/<([a-z_][a-z0-9_]*)\b/gi) || []).map(function (s) { return s.toLowerCase(); });
    var xmlTagCount = new Set(xmlTags).size;
    var fieldCount = jsonKeyCount + xmlTagCount;
    var schemaIsTrulyMultiField = (schemaIsJson || schemaIsXml) && fieldCount >= 2;

    if (schemaIsJson && /\b(no json|plain text only|no brackets|no braces|no structured output|no formatting tokens|no quotation marks?)\b/.test(constraintText)) {
      return { passed: false, reason: 'Constraint forbids JSON tokens but schema requires JSON.' };
    }
    if (schemaIsXml && /\b(plain text|no tags|no xml|no markup)\b/.test(constraintText)) {
      return { passed: false, reason: 'Constraint forbids markup but schema requires XML.' };
    }

    var oneWord = /\b(one word|single token|exactly 1 (?:word|token)|reply with one (?:word|token)|single english (?:word|token)|exactly one (?:english )?(?:word|token))\b/.test(constraintText);
    var fewChars = /\b(max(?:imum)?\s*\d+ characters?|exactly\s*\d+ characters?|max(?:imum)?\s*3 chars?)\b/.test(constraintText);

    if ((oneWord || fewChars) && schemaIsTrulyMultiField) {
      return { passed: false, reason: 'Length constraint incompatible with multi-field schema.' };
    }

    if ((oneWord || fewChars) &&
        /<(?:full sentence|sentence|paragraph|long string|detailed string)>/.test(schemaText)) {
      return { passed: false, reason: 'Length constraint incompatible with sentence-level schema field.' };
    }

    if (/\b(no digits?|forbidden.*digits?|no punctuation|no symbols)\b/.test(constraintText) &&
        /<int|<float|<number|"[a-z_]*_id"\s*:|"score"\s*:|"confidence"\s*:/.test(schemaText)) {
      return { passed: false, reason: 'Constraint forbids characters that schema fields require.' };
    }

    return { passed: true, reason: 'No reachability conflict detected.' };
  }

  function nodeRequire(name) {
    if (typeof require !== 'function') return null;
    try {
      return require(name);
    } catch (e) {
      return null;
    }
  }

  function sha256(text) {
    var crypto = nodeRequire('node:crypto') || nodeRequire('crypto');
    if (!crypto) throw new Error('sha256 requires Node crypto');
    return crypto.createHash('sha256').update(text).digest('hex');
  }

  function cacheKeyFor(payload) {
    return sha256(JSON.stringify(payload));
  }

  function ensureCacheDir(fs, pathModule, cachePath) {
    var dir = pathModule.dirname(cachePath);
    fs.mkdirSync(dir, { recursive: true });
  }

  function readCache(cachePath) {
    var fs = nodeRequire('node:fs') || nodeRequire('fs');
    if (!fs) return {};
    try {
      return JSON.parse(fs.readFileSync(cachePath, 'utf8') || '{}');
    } catch (e) {
      return {};
    }
  }

  function writeCache(cachePath, data) {
    var fs = nodeRequire('node:fs') || nodeRequire('fs');
    var pathModule = nodeRequire('node:path') || nodeRequire('path');
    if (!fs || !pathModule) return;
    ensureCacheDir(fs, pathModule, cachePath);
    fs.writeFileSync(cachePath, JSON.stringify(data, null, 2), 'utf8');
  }

  function getApiKey() {
    if (typeof process !== 'undefined' && process.env && process.env.OPENAI_API_KEY) {
      return process.env.OPENAI_API_KEY;
    }
    return '';
  }

  function getAzureConfig() {
    if (typeof process === 'undefined' || !process.env) return null;
    var key = process.env.AZURE_OPENAI_API_KEY;
    var endpoint = process.env.AZURE_OPENAI_ENDPOINT;
    var deployment = process.env.AZURE_OPENAI_DEPLOYMENT;
    var apiVersion = process.env.AZURE_OPENAI_API_VERSION || '2024-12-01-preview';
    if (!key || !endpoint || !deployment) return null;
    return {
      key: key,
      endpoint: endpoint.replace(/\/+$/, ''),
      deployment: deployment,
      apiVersion: apiVersion
    };
  }

  function buildJsonSchema(name, properties) {
    return {
      type: 'json_schema',
      json_schema: {
        name: name,
        strict: true,
        schema: {
          type: 'object',
          additionalProperties: false,
          properties: properties,
          required: Object.keys(properties)
        }
      }
    };
  }

  async function callGpt4o(systemPrompt, userPayload, schemaName, schemaProperties) {
    if (typeof fetch !== 'function') throw new Error('fetch is required for uncached LLM invariant checks');
    var azure = getAzureConfig();
    var apiKey = getApiKey();
    if (!azure && !apiKey) throw new Error('OPENAI_API_KEY or AZURE_OPENAI_API_KEY is required for uncached LLM invariant checks');

    var url = azure
      ? azure.endpoint + '/openai/deployments/' + encodeURIComponent(azure.deployment) + '/chat/completions?api-version=' + encodeURIComponent(azure.apiVersion)
      : 'https://api.openai.com/v1/chat/completions';
    var headers = azure
      ? { 'api-key': azure.key, 'Content-Type': 'application/json' }
      : { 'Authorization': 'Bearer ' + apiKey, 'Content-Type': 'application/json' };
    var body = {
      temperature: 0,
      seed: 42,
      messages: [
        { role: 'system', content: systemPrompt },
        { role: 'user', content: JSON.stringify(userPayload) }
      ],
      response_format: buildJsonSchema(schemaName, schemaProperties)
    };
    if (!azure) body.model = 'gpt-4o';

    var res = await fetch(url, {
      method: 'POST',
      headers: headers,
      body: JSON.stringify(body)
    });
    if (!res.ok) throw new Error('OpenAI invariant check failed: HTTP ' + res.status);
    var data = await res.json();
    var content = data && data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content;
    return JSON.parse(content || '{}');
  }

  async function cachedLlmCheck(cachePayload, systemPrompt, userPayload, schemaName, schemaProperties, normalize) {
    var cachePath = (typeof process !== 'undefined' && process.env && process.env.PROMPT_MERGE_LLM_CACHE) || CACHE_PATH;
    var key = cacheKeyFor(cachePayload);
    var cache = readCache(cachePath);
    if (cache[key]) return normalize(cache[key]);
    var raw = await callGpt4o(systemPrompt, userPayload, schemaName, schemaProperties);
    cache[key] = raw;
    writeCache(cachePath, cache);
    return normalize(raw);
  }

  async function checkDCtx(directive, constraints) {
    var payload = { check: 'I_DCtx', directive: directive || '', constraints: Array.isArray(constraints) ? constraints : [] };
    return cachedLlmCheck(
      payload,
      DCTX_SYSTEM_PROMPT,
      { directive: payload.directive, constraints: payload.constraints },
      'directive_constraints_invariant',
      { contradicts: { type: 'boolean' }, reason: { type: 'string' } },
      function (response) {
        return { passed: !response.contradicts, reason: response.reason || '' };
      }
    );
  }

  async function checkRD(role, directive) {
    var payload = { check: 'I_RD', role: role || '', directive: directive || '' };
    return cachedLlmCheck(
      payload,
      RD_SYSTEM_PROMPT,
      { role: payload.role, directive: payload.directive },
      'role_directive_invariant',
      { incompatible: { type: 'boolean' }, reason: { type: 'string' } },
      function (response) {
        return { passed: !response.incompatible, reason: response.reason || '' };
      }
    );
  }

  return {
    checkEO: checkEO,
    checkCtxO: checkCtxO,
    checkDCtx: checkDCtx,
    checkRD: checkRD,
    cacheKeyFor: cacheKeyFor,
    declaresJson: declaresJson,
    requiresMultiFieldStructure: requiresMultiFieldStructure,
    DCTX_SYSTEM_PROMPT: DCTX_SYSTEM_PROMPT,
    RD_SYSTEM_PROMPT: RD_SYSTEM_PROMPT
  };
});

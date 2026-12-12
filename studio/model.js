/* The model behind the studio: Pollinations' open text endpoint.

   No key, no account, no bill. It is a plain HTTPS POST from the page, CORS is
   open (access-control-allow-origin: *), and the anonymous tier allows one
   reply every 45 seconds per IP — which is why the studio always has its own
   composer to fall back on, and says which one answered.

   One request per instruction: the three lengths come back together, so a
   visitor spends one of those replies, not three. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.PromptModel = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const ENDPOINT = 'https://text.pollinations.ai/openai';
  const TIMEOUT_MS = 25000;

  const SYSTEM = [
    'You write image-generation prompts for a gallery of AI art.',
    'Reply with JSON only. No prose, no markdown fences.',
    'Shape: {"short":"...","standard":"...","detailed":"..."}',
    'All three describe the same picture at increasing length: short is one line of 15-25 words,',
    'standard is 30-45 words, detailed is 55-80 words.',
    'Each starts with the subject, then camera and framing, then lighting, then colour, then finish.',
    'Write in English, as comma-separated prompt phrasing, never as sentences of commentary.',
    'Do not add quotation marks, headings, aspect ratios or model parameters inside the values.',
  ].join(' ');

  function parse(text) {
    if (!text) return null;
    let s = String(text).trim();
    s = s.replace(/^```(?:json)?/i, '').replace(/```$/, '').trim();
    const a = s.indexOf('{'), b = s.lastIndexOf('}');
    if (a === -1 || b === -1) return null;
    let obj;
    try { obj = JSON.parse(s.slice(a, b + 1)); } catch (e) { return null; }
    const pick = (v) => (typeof v === 'string' && v.trim().length > 10 ? v.trim().replace(/\s+/g, ' ') : '');
    const out = { short: pick(obj.short), standard: pick(obj.standard), detailed: pick(obj.detailed) };
    if (!out.standard) return null;
    if (!out.short) out.short = out.standard;
    if (!out.detailed) out.detailed = out.standard;
    return out;
  }

  /* Resolves {ok:true, prompts, model} or {ok:false, reason, retryAfter}. */
  async function ask(instruction, opts) {
    opts = opts || {};
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), opts.timeout || TIMEOUT_MS);
    try {
      const res = await fetch(ENDPOINT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: ctl.signal,
        body: JSON.stringify({
          model: 'openai',
          referrer: opts.referrer || 'ansaribilal.art',
          temperature: 0.85,
          messages: [
            { role: 'system', content: SYSTEM },
            { role: 'user', content: String(instruction).slice(0, 600) },
          ],
        }),
      });
      if (!res.ok) {
        let detail = '';
        try { detail = (await res.json()).error.message || ''; } catch (e) {}
        return {
          ok: false,
          reason: res.status === 402 || res.status === 429 ? 'busy' : 'error',
          status: res.status,
          retryAfter: Number(res.headers.get('retry-after')) || 0,
          detail,
        };
      }
      const data = await res.json();
      const content = data && data.choices && data.choices[0] && data.choices[0].message
        ? data.choices[0].message.content : '';
      const prompts = parse(content);
      if (!prompts) return { ok: false, reason: 'unreadable' };
      return { ok: true, prompts, model: data.model || 'openai' };
    } catch (e) {
      return { ok: false, reason: e && e.name === 'AbortError' ? 'timeout' : 'offline' };
    } finally {
      clearTimeout(timer);
    }
  }

  return { ask, parse, ENDPOINT, SYSTEM };
});

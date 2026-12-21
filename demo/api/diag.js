// CloudPulse SRE demo API.
// Real network diagnostics, load test and log scan, mirroring
// cloudpulse/checks.py, loadtest/harness.py and cloudpulse/logalert.py.
import dns from 'node:dns/promises';
import net from 'node:net';
import tls from 'node:tls';

const MAX_REQUESTS = 100;
const MAX_WORKERS = 10;
const UA = 'cloudpulse-sre-demo/1.0 (+https://github.com/ChethankumarGS/cloudpulse-sre)';

const V4_BLOCKED = [
  /^0\./, /^10\./, /^127\./, /^169\.254\./, /^192\.168\./, /^192\.0\.[02]\./,
  /^172\.(1[6-9]|2\d|3[01])\./, /^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\./,
  /^198\.(18|19)\./, /^22[4-9]\./, /^2[3-5]\d\./,
];

const round = (n) => Math.round(n * 100) / 100;

function v4Blocked(ip) { return V4_BLOCKED.some((r) => r.test(ip)); }

function ipBlocked(addr) {
  if (net.isIPv4(addr)) return v4Blocked(addr);
  const a = String(addr).toLowerCase();
  if (a === '::1' || a === '::') return true;
  if (a.startsWith('fe80') || a.startsWith('fc') || a.startsWith('fd')) return true;
  const m = a.match(/^::ffff:(\d+\.\d+\.\d+\.\d+)$/);
  if (m) return v4Blocked(m[1]);
  return false;
}

// Resolve a hostname and refuse anything private, loopback, link-local or reserved.
async function resolvePublic(host) {
  if (!host || /^(localhost|.*\.local|.*\.internal|metadata)$/i.test(host)) {
    throw new Error('refusing to probe a local or internal name');
  }
  const rows = await dns.lookup(host, { all: true, verbatim: true });
  if (!rows.length) throw new Error('no addresses returned');
  const addrs = [...new Set(rows.map((r) => r.address))].sort();
  if (addrs.some(ipBlocked)) throw new Error('refusing to probe a private or reserved address');
  return addrs;
}

async function resolveGuarded(host) {
  const t0 = performance.now();
  const addrs = await resolvePublic(host);
  return { addrs, ms: round(performance.now() - t0) };
}

function parseTarget(raw) {
  let u;
  try { u = new URL(String(raw)); } catch { throw new Error('target must be a full http or https URL'); }
  if (!/^https?:$/.test(u.protocol)) throw new Error('only http and https targets are allowed');
  const port = u.port ? Number(u.port) : (u.protocol === 'https:' ? 443 : 80);
  if (port !== 80 && port !== 443) throw new Error('only ports 80 and 443 are probed');
  return { url: u, host: u.hostname, port };
}

function checkTcp(host, port, timeout = 3000) {
  return new Promise((resolve) => {
    const t0 = performance.now();
    const sock = net.connect({ host, port });
    let settled = false;
    const finish = (ok, detail) => {
      if (settled) return;
      settled = true;
      sock.destroy();
      resolve({ name: `tcp-${port}`, ok, detail, ms: ok ? round(performance.now() - t0) : null });
    };
    sock.setTimeout(timeout, () => finish(false, `${host}:${port} timed out after ${timeout} ms`));
    sock.once('connect', () => finish(true, `${host}:${port} reachable`));
    sock.once('error', (e) => finish(false, `${host}:${port} ${e.code || e.message}`));
  });
}

function checkTls(host, port = 443, warnDays = 14, timeout = 5000) {
  return new Promise((resolve) => {
    let settled = false;
    const finish = (ok, detail) => {
      if (settled) return;
      settled = true;
      try { sock.destroy(); } catch {}
      resolve({ name: 'tls', ok, detail, ms: null });
    };
    const sock = tls.connect({ host, port, servername: host, timeout }, () => {
      try {
        const cert = sock.getPeerCertificate();
        if (!cert || !cert.valid_to) return finish(false, 'no peer certificate');
        const days = (new Date(cert.valid_to).getTime() - Date.now()) / 86400000;
        finish(days > warnDays, `certificate expires in ${Math.round(days)} days (warn under ${warnDays})`);
      } catch (e) { finish(false, e.message); }
    });
    sock.setTimeout(timeout, () => finish(false, 'tls handshake timed out'));
    sock.once('error', (e) => finish(false, e.code || e.message));
  });
}

async function checkHttp(url, timeout = 5000, maxMs = 500) {
  const t0 = performance.now();
  try {
    const r = await fetch(url, { redirect: 'follow', signal: AbortSignal.timeout(timeout), headers: { 'user-agent': UA } });
    const ms = performance.now() - t0;
    if (r.body) { try { await r.body.cancel(); } catch {} }
    const ok = r.status >= 200 && r.status < 400 && ms <= maxMs;
    return { name: 'http', ok, detail: `status ${r.status}, ${ms.toFixed(1)} ms (limit ${maxMs} ms)`, ms: round(ms) };
  } catch (e) {
    return { name: 'http', ok: false, detail: String(e.cause?.code || e.name || e.message), ms: null };
  }
}

function percentile(sorted, p) {
  if (!sorted.length) return null;
  const k = (sorted.length - 1) * p / 100;
  const lo = Math.floor(k);
  const hi = Math.min(lo + 1, sorted.length - 1);
  return round(sorted[lo] + (sorted[hi] - sorted[lo]) * (k - lo));
}

async function one(url, timeout) {
  const t0 = performance.now();
  try {
    const r = await fetch(url, { redirect: 'follow', signal: AbortSignal.timeout(timeout), headers: { 'user-agent': UA } });
    const ms = performance.now() - t0;
    if (r.body) { try { await r.body.cancel(); } catch {} }
    return { ok: r.status >= 200 && r.status < 400, ms };
  } catch {
    return { ok: false, ms: performance.now() - t0 };
  }
}

async function runLoad(url, requests, workers, timeout = 5000) {
  const t0 = performance.now();
  const results = new Array(requests);
  let next = 0;
  const worker = async () => {
    for (;;) {
      const i = next++;
      if (i >= requests) return;
      results[i] = await one(url, timeout);
    }
  };
  await Promise.all(Array.from({ length: Math.min(workers, requests) }, worker));
  const elapsed = (performance.now() - t0) / 1000;
  const lat = results.filter((r) => r.ok).map((r) => r.ms).sort((a, b) => a - b);
  const errors = results.filter((r) => !r.ok).length;
  return {
    requests, workers, errors,
    error_rate: round(errors / requests),
    rps: round(requests / elapsed),
    p50_ms: percentile(lat, 50),
    p95_ms: percentile(lat, 95),
    p99_ms: percentile(lat, 99),
    elapsed_s: round(elapsed),
  };
}

function evaluate(result, maxP95, maxErrorRate) {
  const breaches = [];
  if (result.error_rate > maxErrorRate) {
    breaches.push(`error rate ${(result.error_rate * 100).toFixed(1)}% over the ${(maxErrorRate * 100).toFixed(1)}% limit`);
  }
  if (maxP95 !== null && (result.p95_ms === null || result.p95_ms > maxP95)) {
    breaches.push(`p95 ${result.p95_ms === null ? 'unmeasured' : result.p95_ms + ' ms'} over the ${maxP95} ms limit`);
  }
  const state = breaches.length ? 'ALARM' : 'OK';
  const sns = {
    TopicArn: 'arn:aws:sns:ap-south-1:000000000000:cloudpulse-alerts',
    Subject: `ALARM: "cloudpulse-loadtest-p95" in ap-south-1`,
    Message: JSON.stringify({
      AlarmName: 'cloudpulse-loadtest-p95',
      NewStateValue: state,
      NewStateReason: breaches.length ? breaches.join('; ') : 'p95 and error rate within limits',
      Metric: { p95_ms: result.p95_ms, error_rate: result.error_rate, requests: result.requests, workers: result.workers },
      Region: 'ap-south-1',
      EvaluatedAt: new Date().toISOString(),
    }, null, 2),
  };
  return { state, breaches, sns };
}

// Same rules as cloudpulse/logalert.py: error volume and slow-request count.
function scanLogs(text, errorThreshold = 5, slowMs = 1000, slowThreshold = 3) {
  const levels = {};
  const errors = new Map();
  let slow = 0;
  let bad = 0;
  for (const raw of String(text).split('\n')) {
    const line = raw.trim();
    if (!line) continue;
    let rec;
    try { rec = JSON.parse(line); } catch { bad++; continue; }
    const level = String(rec.level ?? 'info').toLowerCase();
    levels[level] = (levels[level] || 0) + 1;
    if (level === 'error') {
      const msg = String(rec.msg ?? rec.message ?? 'unknown');
      errors.set(msg, (errors.get(msg) || 0) + 1);
    }
    if (Number(rec.duration_ms || 0) >= slowMs) slow++;
  }
  const totalErrors = levels.error || 0;
  const top = [...errors.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3);
  const alerts = [];
  if (totalErrors > errorThreshold) {
    alerts.push(`${totalErrors} errors (threshold ${errorThreshold}); most common: '${top[0][0]}' x${top[0][1]}`);
  }
  if (slow > slowThreshold) {
    alerts.push(`${slow} requests at or over ${Math.round(slowMs)} ms (threshold ${slowThreshold})`);
  }
  return { levels, unparsable: bad, slow_requests: slow, top_errors: top, alerts, ok: alerts.length === 0 };
}

const hits = new Map();
function rateLimited(ip) {
  const now = Date.now();
  const win = hits.get(ip) || { start: now, n: 0 };
  if (now - win.start > 60000) { win.start = now; win.n = 0; }
  win.n++;
  hits.set(ip, win);
  if (hits.size > 5000) hits.clear();
  return win.n > 40;
}

export default async function handler(req, res) {
  res.setHeader('cache-control', 'no-store');
  const ip = String(req.headers['x-forwarded-for'] || '').split(',')[0].trim() || 'anon';
  if (rateLimited(ip)) return res.status(429).json({ error: 'too many requests, wait a minute' });
  const q = new URL(req.url, `https://${req.headers.host || 'localhost'}`).searchParams;
  const op = q.get('op') || 'diag';
  try {
    if (op === 'diag') {
      const { url, host, port } = parseTarget(q.get('target'));
      let resolved;
      try {
        resolved = await resolveGuarded(host);
      } catch (e) {
        return res.status(400).json({ error: 'target refused: ' + (e.code || e.message) });
      }
      const maxMs = Math.min(Math.max(Number(q.get('max_ms')) || 500, 50), 10000);
      const checks = [
        { name: 'dns', ok: true, detail: resolved.addrs.join(', '), ms: resolved.ms },
        await checkTcp(host, port),
      ];
      if (url.protocol === 'https:') checks.push(await checkTls(host, port));
      checks.push(await checkHttp(url.toString(), 5000, maxMs));
      return res.status(200).json({ target: url.toString(), host, port, checks, ok: checks.every((c) => c.ok) });
    }
    if (op === 'load') {
      const { url, host } = parseTarget(q.get('target'));
      try {
        await resolveGuarded(host);
      } catch (e) {
        return res.status(400).json({ error: 'target refused: ' + (e.code || e.message) });
      }
      const requests = Math.min(Math.max(Number(q.get('requests')) || 40, 1), MAX_REQUESTS);
      const workers = Math.min(Math.max(Number(q.get('workers')) || 5, 1), MAX_WORKERS);
      const maxP95 = q.get('max_p95') ? Number(q.get('max_p95')) : null;
      const maxErrorRate = q.get('max_error_rate') ? Number(q.get('max_error_rate')) : 0.01;
      const result = await runLoad(url.toString(), requests, workers);
      const alarm = evaluate(result, maxP95, maxErrorRate);
      return res.status(200).json({ target: url.toString(), result, alarm });
    }
    if (op === 'logs') {
      let body = req.body;
      if (typeof body === 'string') { try { body = JSON.parse(body); } catch { body = { text: body }; } }
      body = body || {};
      const text = body.text ?? q.get('text') ?? '';
      const scanned = scanLogs(text, Number(body.error_threshold ?? 5), Number(body.slow_ms ?? 1000), Number(body.slow_threshold ?? 3));
      return res.status(200).json(scanned);
    }
    return res.status(400).json({ error: `unknown op: ${op}` });
  } catch (e) {
    return res.status(400).json({ error: e.message });
  }
}

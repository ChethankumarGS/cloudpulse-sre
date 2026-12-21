// The service the demo probes. Same shape as docker/health_server.py.
export default function handler(req, res) {
  res.setHeader('cache-control', 'no-store');
  res.status(200).json({
    status: 'ok',
    service: 'cloudpulse-sre-demo',
    ts: new Date().toISOString(),
    uptime_s: Math.round(process.uptime()),
  });
}

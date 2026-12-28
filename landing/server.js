import http from 'node:http';
import { readFile } from 'node:fs/promises';
import pg from 'pg';

const { DATABASE_URL, PORT = 8080 } = process.env;
if (!DATABASE_URL) {
  console.error('DATABASE_URL is not set');
  process.exit(1);
}

const pool = new pg.Pool({ connectionString: DATABASE_URL });
pool.on('error', (err) => console.error('database error', err.message));

await pool.query(`CREATE TABLE IF NOT EXISTS waitlist (
  email TEXT PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)`);

const files = {
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/style.css': ['style.css', 'text/css; charset=utf-8'],
  '/app.js': ['app.js', 'text/javascript; charset=utf-8'],
};

function send(res, status, body, type = 'application/json') {
  res.writeHead(status, { 'content-type': type, 'x-content-type-options': 'nosniff' });
  res.end(type === 'application/json' ? JSON.stringify(body) : body);
}

async function join(req, res) {
  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 2000) return send(res, 413, { error: 'Request too large.' });
  }
  let email;
  try {
    email = String(JSON.parse(raw).email ?? '').trim().toLowerCase();
  } catch {
    return send(res, 400, { error: 'Invalid request.' });
  }
  if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return send(res, 400, { error: 'Enter a valid email address.' });
  }
  await pool.query('INSERT INTO waitlist (email) VALUES ($1) ON CONFLICT DO NOTHING', [email]);
  send(res, 200, { message: "You're on the list." });
}

http.createServer(async (req, res) => {
  try {
    const path = req.url.split('?')[0];
    if (req.method === 'POST' && path === '/api/waitlist') return await join(req, res);
    if (req.method === 'GET' && path === '/health') {
      await pool.query('SELECT 1');
      return send(res, 200, { ok: true });
    }
    const file = (req.method === 'GET' || req.method === 'HEAD') && files[path];
    if (!file) return send(res, 404, { error: 'Not found.' });
    const [name, type] = file;
    send(res, 200, await readFile(new URL(`./public/${name}`, import.meta.url)), type);
  } catch (err) {
    console.error(err);
    send(res, 500, { error: 'Something went wrong. Try again.' });
  }
}).listen(PORT, '0.0.0.0', () => console.log(`listening on ${PORT}`));

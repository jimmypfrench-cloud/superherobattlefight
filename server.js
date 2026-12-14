'use strict';
// SuperheroBattleFight relay server: serves public/ and relays WebSocket messages between players in a room.
// The server does not simulate the game. One player per room ("host") runs the match and the bots and shares them.
const http = require('http');
const fs = require('fs');
const path = require('path');
const { WebSocketServer } = require('ws');

const PORT = process.env.PORT || 3000;
const PUB = path.join(__dirname, 'public');
const MAX_PLAYERS = 16;      // per room
const JOIN_WINDOW = 90;      // seconds into a match during which newcomers can still drop in
const MAX_CITY = 8000;       // remembered building-damage events per room (replayed to late joiners)
const HOST_TIMEOUT = 5000;   // ms without a snapshot before another player takes over as host
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon' };

const server = http.createServer((req, res) => {
  let url = (req.url || '/').split('?')[0];
  if (url === '/healthz') { res.writeHead(200, { 'Content-Type': 'text/plain' }); return res.end('ok'); }
  try { url = decodeURIComponent(url); } catch (e) { res.writeHead(400); return res.end(); }
  const file = path.normalize(path.join(PUB, url === '/' ? 'index.html' : url));
  if (!file.startsWith(PUB)) { res.writeHead(403); return res.end(); }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404, { 'Content-Type': 'text/plain' }); return res.end('Not found'); }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
    res.end(data);
  });
});

const rooms = new Map();
function getRoom(name) {
  let r = rooms.get(name);
  if (!r) { r = { name, players: new Map(), host: 0, city: [], next: 1, lastSnap: Date.now(), ph: 'lobby', el: 0, closed: false }; rooms.set(name, r); }
  return r;
}
const send = (ws, obj) => { if (ws.readyState === 1) ws.send(JSON.stringify(obj)); };
const sendRaw = (ws, str) => { if (ws.readyState === 1) ws.send(str); };
function broadcast(room, obj, exceptId) {
  const str = JSON.stringify(obj);
  for (const p of room.players.values()) if (p.id !== exceptId) sendRaw(p.ws, str);
}
function relayRaw(room, str, exceptId) { for (const p of room.players.values()) if (p.id !== exceptId) sendRaw(p.ws, str); }

const num = v => typeof v === 'number' && Number.isFinite(v);
const vec = (v, n) => Array.isArray(v) && v.length === n && v.every(num);
function cleanLook(l) {
  const out = { name: 'Hero', suit: [0.1,0.12,0.15], accent: [0.04,0.68,0.64], trim: [0.95,0.5,0.18], skin: [0.62,0.42,0.3], hair: [0.9,0.9,0.94], capeCol: [0.75,0.1,0.1],
    cape: false, armor: 'none', animal: 'none', style: 'short', emblem: 'bar', powers: [] };
  if (!l || typeof l !== 'object') return out;
  if (typeof l.name === 'string') out.name = l.name.replace(/[<>&"'`]/g, '').slice(0, 14) || 'Hero';
  for (const k of ['suit', 'accent', 'trim', 'skin', 'hair', 'capeCol']) if (vec(l[k], 3)) out[k] = l[k].map(v => Math.max(0, Math.min(1.5, v)));
  out.cape = !!l.cape;
  for (const k of ['armor', 'animal', 'style', 'emblem']) if (typeof l[k] === 'string') out[k] = l[k].slice(0, 12);
  if (Array.isArray(l.powers)) out.powers = l.powers.filter(p => typeof p === 'string').slice(0, 6).map(p => p.slice(0, 16));
  return out;
}
function pickHost(room, avoid) {
  const ids = [...room.players.keys()].sort((a, b) => a - b).filter(i => i !== avoid);
  return ids.length ? ids[0] : (room.players.has(avoid) ? avoid : 0);
}

const wss = new WebSocketServer({ server, path: '/ws', maxPayload: 512 * 1024, perMessageDeflate: false });
wss.on('connection', (ws, req) => {
  let q; try { q = new URL(req.url, 'http://x').searchParams; } catch (e) { q = new URLSearchParams(); }
  let name = (q.get('room') || 'auto').toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 24) || 'auto';
  if (name === 'auto') {   // find a match that hasn't really started yet, or open a new one
    const open = [...rooms.values()].find(r => !r.closed && r.players.size < MAX_PLAYERS && (r.ph === 'lobby' || (r.ph === 'play' && r.el < JOIN_WINDOW)));
    name = open ? open.name : 'm' + Math.random().toString(36).slice(2, 7);
  }
  const room = getRoom(name);
  if (room.closed) { send(ws, { t: 'closed' }); ws.close(); return; }                      // each room is one match
  if (room.ph === 'over') { send(ws, { t: 'over' }); ws.close(); return; }                  // the host is deciding what happens next
  if (room.ph === 'play' && room.el >= JOIN_WINDOW) { send(ws, { t: 'started' }); ws.close(); return; }
  if (room.players.size >= MAX_PLAYERS) { send(ws, { t: 'full' }); ws.close(); return; }
  const id = room.next++;
  let joined = false, tokens = 200, refill = Date.now();
  ws.isAlive = true;
  ws.on('pong', () => { ws.isAlive = true; });

  ws.on('message', raw => {
    const now = Date.now();
    tokens = Math.min(200, tokens + (now - refill) * 0.15); refill = now;   // ~150 messages per second
    if (--tokens < 0) return;
    const str = raw.toString();
    let m; try { m = JSON.parse(str); } catch (e) { return; }
    if (!m || typeof m.t !== 'string') return;

    if (m.t === 'join') {
      if (joined) return;
      joined = true;
      const look = cleanLook(m.look);
      room.players.set(id, { id, ws, look });
      if (!room.host) { room.host = id; room.lastSnap = now; }
      send(ws, { t: 'welcome', id, room: room.name, host: room.host, players: [...room.players.values()].filter(p => p.id !== id).map(p => ({ id: p.id, look: p.look })), city: room.city });
      broadcast(room, { t: 'pjoin', id, look }, id);
      return;
    }
    if (!joined) return;
    // ids below 1000 are people; ids from 1000 up are bots, which the host simulates
    const route = to => (num(to) ? (to >= 1000 ? room.players.get(room.host) : room.players.get(to)) : null);
    switch (m.t) {
      case 'st':
        if (vec(m.p, 3) && vec(m.v, 3) && vec(m.q, 13) && num(m.y) && num(m.h))
          broadcast(room, { t: 'st', id, p: m.p, v: m.v, y: m.y, h: m.h, g: m.g ? 1 : 0, bm: num(m.bm) ? m.bm : 0, a: vec(m.a, 3) ? m.a : [0, 0, 1], q: m.q }, id);
        break;
      case 'look': { const p = room.players.get(id); p.look = cleanLook(m.look); broadcast(room, { t: 'look', id, look: p.look }, id); break; }
      case 'bst': if (id === room.host) { room.lastSnap = now; relayRaw(room, str, id); } break;
      case 'br': if (id === room.host) {
        room.lastSnap = now;
        if (typeof m.ph === 'string') { room.ph = m.ph; room.el = num(m.el) ? m.el : 0; }
        relayRaw(room, str, id);
      } break;
      case 'spawn': { if (id !== room.host) break; const to = room.players.get(m.to); if (to && vec(m.p, 3)) send(to.ws, { t: 'spawn', p: m.p }); break; }
      case 'pvp': {
        const to = route(m.to); if (!to || !num(m.n) || to.id === id && m.to < 1000) break;
        const from = id === room.host && num(m.from) && m.from >= 1000 ? m.from : id;
        send(to.ws, { t: 'pvp', to: m.to, n: Math.max(0, Math.min(300, m.n)), p: vec(m.p, 3) ? m.p : [0, 0, 0], from, a: typeof m.a === 'string' ? m.a.slice(0, 22) : '' });
        break; }
      case 'stt': {
        const to = route(m.to); if (!to || !num(m.v) || (m.k !== 'f' && m.k !== 'p')) break;
        const from = id === room.host && num(m.from) && m.from >= 1000 ? m.from : id;
        send(to.ws, { t: 'stt', to: m.to, k: m.k, v: Math.max(0, Math.min(10, m.v)), from });
        break; }
      case 'dead': {
        const vid = id === room.host && num(m.id) && m.id >= 1000 ? m.id : id;
        broadcast(room, { t: 'dead', id: vid, by: num(m.by) ? m.by : 0 }, id);
        break; }
      case 'city':
        if (Array.isArray(m.e) && m.e.length <= 300) {
          for (const e of m.e) if (vec(e, 5)) room.city.push(e);
          if (room.city.length > MAX_CITY) room.city.splice(0, room.city.length - MAX_CITY);
          relayRaw(room, str, id);
        }
        break;
      case 'fxev': if (Array.isArray(m.e) && m.e.length <= 40) relayRaw(room, str, id); break;
      case 'endroom': if (id === room.host) {
        broadcast(room, { t: 'ended' }); room.closed = true;
        setTimeout(() => { for (const p of room.players.values()) { try { p.ws.close(); } catch (e) {} } }, 400);
      } break;
      case 'repair': if (id === room.host) { room.city.length = 0; broadcast(room, { t: 'repair' }); } break;
    }
  });

  ws.on('close', () => {
    if (!joined) return;
    room.players.delete(id);
    if (!room.players.size) { rooms.delete(room.name); return; }
    broadcast(room, { t: 'pleave', id });
    if (room.host === id) { room.host = pickHost(room, id); room.lastSnap = Date.now(); broadcast(room, { t: 'host', id: room.host }); }
  });
  ws.on('error', () => {});
});

// keep connections alive through proxies and drop dead sockets
setInterval(() => {
  for (const ws of wss.clients) { if (!ws.isAlive) { ws.terminate(); continue; } ws.isAlive = false; try { ws.ping(); } catch (e) {} }
}, 25000);
// if the host stops sending (closed laptop, background tab), hand over to someone else
setInterval(() => {
  const now = Date.now();
  for (const room of rooms.values()) {
    if (room.players.size > 1 && now - room.lastSnap > HOST_TIMEOUT) {
      room.host = pickHost(room, room.host); room.lastSnap = now; broadcast(room, { t: 'host', id: room.host });
    }
  }
}, 1000);

server.listen(PORT, () => console.log('SuperheroBattleFight server listening on port ' + PORT));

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
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.webp': 'image/webp' };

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
const POWER_POINTS = 20;
const POWER_COST = { flight:5, wings:3, webswing:3, climb:2, leap:1, rush:2, burst:3, dive:3, heat:3, ice:3, bolt:3, fire:3, push:2, shield:4, blink:2, heal:3,
  strength:3, tough:6, regen:3, repulsor:3, unibeam:4, missiles:4, armor:4, surge:3, emp:4, claws:2, web:2, screech:3, rage:3, pounce:3, pound:3, venom:3, invis:3,
  knife:1, staff:1, sword:2, spear:2, whip:2, katana:3, axe:3, hammer:3 };   // the last eight are melee weapons: only one per hero
const WEAPON_IDS = new Set(['knife', 'staff', 'sword', 'spear', 'whip', 'katana', 'axe', 'hammer']);
// ---- usernames: up to 20 characters, any letters, numbers and symbols; one player per name on the whole server at a time ----
const NAME_MAX = 20;
const usedNames = new Map();   // lower-case key -> socket that holds the name
function tidyName(v) {
  if (typeof v !== 'string') return '';
  const t = v.normalize('NFC').replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202f\u2060-\u2064\ufeff<>]/g, '').replace(/\s+/g, ' ').trim();
  return Array.from(t).slice(0, NAME_MAX).join('').trim();
}
const nameKey = n => n.normalize('NFKC').toLowerCase().replace(/\s+/g, '');
function claimName(n, ws) { const k = nameKey(n), h = usedNames.get(k); if (h && h !== ws) return false; usedNames.set(k, ws); return true; }
function freeName(n, ws) { const k = nameKey(n); if (usedNames.get(k) === ws) usedNames.delete(k); }
function cleanLook(l) {
  const out = { name: 'Hero', suit: [0.1,0.12,0.15], accent: [0.04,0.68,0.64], trim: [0.95,0.5,0.18], skin: [0.62,0.42,0.3], hair: [0.9,0.9,0.94], capeCol: [0.75,0.1,0.1],
    cape: false, capeStyle: 'classic', armor: 'none', animal: 'none', style: 'short', emblem: 'bar', powers: [],
    armorCol: null, animalCol: null, wingCol: null, capeTrim: null, glowCol: null, emblemCol: null, wBlade: null, wGrip: null, wGlow: null };
  if (!l || typeof l !== 'object') return out;
  if (typeof l.name === 'string') out.name = tidyName(l.name) || 'Hero';
  for (const k of ['suit', 'accent', 'trim', 'skin', 'hair', 'capeCol']) if (vec(l[k], 3)) out[k] = l[k].map(v => Math.max(0, Math.min(1.5, v)));
  for (const k of ['armorCol', 'animalCol', 'wingCol', 'capeTrim', 'glowCol', 'emblemCol', 'wBlade', 'wGrip', 'wGlow']) if (vec(l[k], 3)) out[k] = l[k].map(v => Math.max(0, Math.min(1.5, v)));   // optional colours: null = automatic
  out.cape = !!l.cape;
  for (const k of ['armor', 'animal', 'style', 'emblem', 'capeStyle']) if (typeof l[k] === 'string') out[k] = l[k].slice(0, 12);
  if (Array.isArray(l.powers)) {   // power-point budget: the same costs and limit as the client, so nobody can join with more than 20 points
    let left = POWER_POINTS; const seen = new Set();
    let armed = false;
    for (const p of l.powers) { if (typeof p !== 'string' || seen.has(p) || !(p in POWER_COST) || POWER_COST[p] > left || (WEAPON_IDS.has(p) && armed)) continue; if (WEAPON_IDS.has(p)) armed = true; seen.add(p); left -= POWER_COST[p]; out.powers.push(p); }
  }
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
      if (!claimName(look.name, ws)) { joined = false; send(ws, { t: 'nametaken', name: look.name }); return; }   // someone online already has this name: the player can pick another and join again
      ws.heroName = look.name;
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
      case 'look': { const p = room.players.get(id), nl = cleanLook(m.look);
        if (nl.name !== ws.heroName) { if (claimName(nl.name, ws)) { freeName(ws.heroName, ws); ws.heroName = nl.name; } else { nl.name = ws.heroName; send(ws, { t: 'nametaken', name: tidyName(m.look && m.look.name) }); } }
        p.look = nl; broadcast(room, { t: 'look', id, look: p.look }, id); break; }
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
      case 'emo': if (num(m.e) && m.e >= 0 && m.e < 16 && now - (ws.lastEmo || 0) > 600) { ws.lastEmo = now; broadcast(room, { t: 'emo', id, e: m.e | 0 }, id); } break;   // emotes: relayed, at most one every 0.6s
      case 'fxev': if (Array.isArray(m.e) && m.e.length <= 40) relayRaw(room, str, id); break;
      case 'endroom': if (id === room.host) {
        broadcast(room, { t: 'ended' }); room.closed = true;
        setTimeout(() => { for (const p of room.players.values()) { try { p.ws.close(); } catch (e) {} } }, 400);
      } break;
      case 'repair': if (id === room.host) { room.city.length = 0; broadcast(room, { t: 'repair' }); } break;
    }
  });

  ws.on('close', () => {
    if (ws.heroName) freeName(ws.heroName, ws);   // the name is free again as soon as its player leaves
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

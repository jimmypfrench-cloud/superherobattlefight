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
const MAX_CITY = 8000;       // remembered building-damage events per room (replayed to late joiners)
const HOST_TIMEOUT = 5000;   // ms without a snapshot before another player takes over as host
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.webp': 'image/webp' };

const server = http.createServer((req, res) => {
  let url = (req.url || '/').split('?')[0];
  if (url === '/healthz') { res.writeHead(200, { 'Content-Type': 'text/plain' }); return res.end('ok'); }
  if (url === '/api/leaderboard') { res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' }); return res.end(JSON.stringify({ kills: topList('kills'), buildings: topList('bld') })); }
  if (url === '/api/rooms') { res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' }); return res.end(JSON.stringify(roomList())); }
  try { url = decodeURIComponent(url); } catch (e) { res.writeHead(400); return res.end(); }
  // Resolve against the public directory and reject traversal (including sibling-prefix paths).
  const file = path.resolve(PUB, '.' + (url === '/' ? '/index.html' : url));
  const relative = path.relative(PUB, file);
  if (relative.startsWith('..' + path.sep) || relative === '..' || path.isAbsolute(relative)) { res.writeHead(403); return res.end(); }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404, { 'Content-Type': 'text/plain' }); return res.end('Not found'); }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
    res.end(data);
  });
});

// ---- leaderboard: kills and buildings destroyed, per room (this session and this round) and all-time on this server (kept in leaderboard.json when the disk allows it)
const BOARD_FILE = path.join(__dirname, 'leaderboard.json');
const board = new Map();   // name key -> { name, kills, bld }
let boardDirty = false;
try { for (const r of JSON.parse(fs.readFileSync(BOARD_FILE, 'utf8'))) if (r && typeof r.name === 'string') board.set(nameKey(r.name), { name: r.name, kills: r.kills | 0, bld: r.bld | 0 }); } catch (e) {}
function saveBoard() { if (!boardDirty) return; boardDirty = false; try { fs.writeFile(BOARD_FILE, JSON.stringify([...board.values()]), () => {}); } catch (e) {} }
setInterval(saveBoard, 60000);
for (const sig of ['SIGTERM', 'SIGINT']) process.on(sig, () => { try { if (boardDirty) fs.writeFileSync(BOARD_FILE, JSON.stringify([...board.values()])); } catch (e) {} process.exit(0); });
function topList(field) { return [...board.values()].filter(r => r[field] > 0).sort((a, b) => b[field] - a[field]).slice(0, 10).map(r => ({ name: r.name, v: r[field] })); }
function addStat(room, ws, field, n) {   // field: 'k' or 'b'
  const name = ws.heroName; if (!name) return;
  const key = nameKey(name); let r = room.stats.get(key); if (!r) { r = { name, rk: 0, rb: 0, tk: 0, tb: 0 }; room.stats.set(key, r); }
  if (field === 'k') { r.rk += n; r.tk += n; } else { r.rb += n; r.tb += n; }
  let g = board.get(key); if (!g) { g = { name, kills: 0, bld: 0 }; board.set(key, g); } g.name = name; if (field === 'k') g.kills += n; else g.bld += n;
  boardDirty = true; room.sbDirty = true;
}
function sbRows(room) {
  const out = [];
  for (const p of room.players.values()) { const r = room.stats.get(nameKey(p.ws.heroName || '')) || { rk: 0, rb: 0, tk: 0, tb: 0 }; out.push([p.id, p.ws.heroName || 'Hero', r.rk, r.rb, r.tk, r.tb]); }
  return out;
}
const rooms = new Map();
// room settings: a title, the player limit, the power-point budget, chat on/off, public (listed) or private (join by code)
const DEFAULT_CFG = { title: '', max: MAX_PLAYERS, points: 20, chat: true, pub: true };
function cleanCfg(c, base, minMax) {
  const out = Object.assign({}, base);
  if (!c || typeof c !== 'object') return out;
  if (typeof c.title === 'string') out.title = Array.from(tidyName(c.title)).slice(0, 28).join('');
  if (num(c.max)) out.max = Math.max(Math.max(2, minMax || 2), Math.min(MAX_PLAYERS, Math.round(c.max)));
  if (num(c.points)) out.points = Math.max(5, Math.min(40, Math.round(c.points)));
  if (typeof c.chat === 'boolean') out.chat = c.chat;
  if (typeof c.pub === 'boolean') out.pub = c.pub;
  return out;
}
function getRoom(name) {
  let r = rooms.get(name);
  if (!r) { r = { name, players: new Map(), host: 0, city: [], next: 1, lastSnap: Date.now(), ph: 'lobby', el: 0, closed: false, cfg: Object.assign({}, DEFAULT_CFG), cfgSet: false, bans: new Set(), lastBr: null, stats: new Map(), deadSeen: new Set(), sbDirty: false }; rooms.set(name, r); }
  return r;
}
function roomList() {
  const out = [];
  for (const r of rooms.values()) if (r.cfg.pub && !r.closed && r.players.size) out.push({ code: r.name, title: r.cfg.title || r.name, players: r.players.size, max: r.cfg.max, points: r.cfg.points, chat: r.cfg.chat, ph: r.ph, el: Math.round(r.el) });
  return out;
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
function nameKey(n) { return n.normalize('NFKC').toLowerCase().replace(/\s+/g, ''); }
function claimName(n, ws) { const k = nameKey(n), h = usedNames.get(k); if (h && h !== ws) return false; usedNames.set(k, ws); return true; }
function freeName(n, ws) { const k = nameKey(n); if (usedNames.get(k) === ws) usedNames.delete(k); }
function cleanLook(l, points) {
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
    let left = num(points) ? points : POWER_POINTS; const seen = new Set();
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
  let quick = false;
  if (name === 'auto') {   // quick play: a public room with space (a lobby first, then the busiest), or open a new one
    quick = true;
    const open = [...rooms.values()].filter(r => r.cfg.pub && !r.closed && r.players.size && r.players.size < r.cfg.max)
      .sort((a, b) => (a.ph === 'lobby' ? 0 : 1) - (b.ph === 'lobby' ? 0 : 1) || b.players.size - a.players.size)[0];
    name = open ? open.name : 'm' + Math.random().toString(36).slice(2, 7);
  }
  const room = getRoom(name);
  if (room.closed) { send(ws, { t: 'closed' }); ws.close(); return; }                      // the host ended this room
  if (room.players.size >= room.cfg.max) { send(ws, { t: 'full' }); ws.close(); return; }   // joining a round in progress is fine: the newcomer spectates until it ends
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
      const tok = typeof m.tok === 'string' ? m.tok.slice(0, 40) : '';   // a random id each browser makes for itself; a kick bans the id and the hero name, not the network address (schools share one)
      if (tok && room.bans.has('t:' + tok)) { joined = false; send(ws, { t: 'banned' }); ws.close(); return; }
      if (m.cfg && room.cfgSet) { joined = false; send(ws, { t: 'exists' }); ws.close(); return; }   // that room code is already in use
      const look0 = cleanLook(m.look, room.cfgSet ? room.cfg.points : (m.cfg && num(m.cfg.points) ? Math.max(5, Math.min(40, Math.round(m.cfg.points))) : POWER_POINTS));
      if (room.bans.has('n:' + nameKey(look0.name))) { joined = false; send(ws, { t: 'banned' }); ws.close(); return; }
      if (!claimName(look0.name, ws)) { joined = false; send(ws, { t: 'nametaken', name: look0.name }); return; }
      if (!room.cfgSet) {   // the first player sets the room up
        room.cfgSet = true;
        room.cfg = cleanCfg(m.cfg, Object.assign({}, DEFAULT_CFG, { pub: quick }), 2);
        if (!room.cfg.title) room.cfg.title = look0.name + "'s room";
      }
      const look = cleanLook(m.look, room.cfg.points);   // someone online already has this name: the player can pick another and join again
      ws.heroName = look.name; ws.tok = tok;
      room.players.set(id, { id, ws, look });
      if (!room.host) { room.host = id; room.lastSnap = now; }
      send(ws, { t: 'welcome', id, room: room.name, host: room.host, cfg: room.cfg, br: room.lastBr, sb: sbRows(room), players: [...room.players.values()].filter(p => p.id !== id).map(p => ({ id: p.id, look: p.look })), city: room.city });
      broadcast(room, { t: 'pjoin', id, look }, id); room.sbDirty = true;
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
      case 'look': { const p = room.players.get(id), nl = cleanLook(m.look, room.cfg.points);
        if (nl.name !== ws.heroName) { if (claimName(nl.name, ws)) { freeName(ws.heroName, ws); ws.heroName = nl.name; } else { nl.name = ws.heroName; send(ws, { t: 'nametaken', name: tidyName(m.look && m.look.name) }); } }
        p.look = nl; broadcast(room, { t: 'look', id, look: p.look }, id); break; }
      case 'bst': if (id === room.host) { room.lastSnap = now; relayRaw(room, str, id); } break;
      case 'br': if (id === room.host) {
        room.lastSnap = now;
        if (typeof m.ph === 'string') {
          if (m.ph === 'play' && room.ph !== 'play') { for (const r of room.stats.values()) { r.rk = 0; r.rb = 0; } room.deadSeen.clear(); room.sbDirty = true; }   // a new round: the round columns start from zero
          room.ph = m.ph; room.el = num(m.el) ? m.el : 0;
        }
        room.lastBr = m;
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
        if (room.ph === 'play' && !room.deadSeen.has(vid)) { room.deadSeen.add(vid); const k = num(m.by) ? room.players.get(m.by) : null; if (k && k.id !== vid && k.id < 1000) addStat(room, k.ws, 'k', 1); }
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
      case 'bld': if (room.ph === 'play' && num(m.n) && now - (ws.lastBld || 0) > 250) { ws.lastBld = now; addStat(room, ws, 'b', Math.max(1, Math.min(3, Math.round(m.n)))); } break;   // buildings you razed
      case 'cfg': if (id === room.host) {   // the host changes the room's settings at any time
        const old = room.cfg; room.cfg = cleanCfg(m.cfg, old, room.players.size);
        if (!room.cfg.title) room.cfg.title = old.title;
        if (room.cfg.points !== old.points) for (const p of room.players.values()) p.look = cleanLook(p.look, room.cfg.points);
        broadcast(room, { t: 'cfg', cfg: room.cfg });
      } break;
      case 'kick': if (id === room.host && num(m.id) && m.id !== id) {
        const v = room.players.get(m.id); if (!v) break;
        if (v.ws.tok) room.bans.add('t:' + v.ws.tok); room.bans.add('n:' + nameKey(v.ws.heroName || ''));   // a kicked player cannot walk straight back in (the host can clear the list)
        send(v.ws, { t: 'kicked' }); setTimeout(() => { try { v.ws.close(); } catch (e) {} }, 200);
      } break;
      case 'unban': if (id === room.host) room.bans.clear(); break;
      case 'chat': {
        if (!room.cfg.chat || typeof m.s !== 'string' || now - (ws.lastChat || 0) < 700) break;
        const txt = Array.from(m.s.replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202f\u2060-\u2064\ufeff]/g, '').replace(/\s+/g, ' ').trim()).slice(0, 140).join('');
        if (!txt) break; ws.lastChat = now;
        broadcast(room, { t: 'chat', id, name: ws.heroName || 'Hero', s: txt });
        break; }
      case 'repair': if (id === room.host) { room.city.length = 0; broadcast(room, { t: 'repair' }); } break;
    }
  });

  ws.on('close', () => {
    if (ws.heroName) freeName(ws.heroName, ws);   // the name is free again as soon as its player leaves
    if (!joined) return;
    room.players.delete(id); room.sbDirty = true;
    if (!room.players.size) { rooms.delete(room.name); return; }
    broadcast(room, { t: 'pleave', id });
    if (room.host === id) { room.host = pickHost(room, id); room.lastSnap = Date.now(); broadcast(room, { t: 'host', id: room.host }); }
  });
  ws.on('error', () => {});
});

setInterval(() => { for (const room of rooms.values()) if (room.sbDirty) { room.sbDirty = false; broadcast(room, { t: 'sb', rows: sbRows(room) }); } }, 1000);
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

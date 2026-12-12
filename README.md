# SuperheroBattleFight (online battle royale)

Design a hero, pick powers, and fight other players in the city until one hero is left standing. There are no enemies online.
If there aren't enough real players, bots with randomized powers fill the match (10 fighters total). A tiny Node server serves the game and relays messages.

## Run it on your computer
    npm install
    npm start
Open http://localhost:3000 in two browser tabs, pick a hero in each, and click "Play online (battle royale)".

## Deploy on Render
1. Put this folder in a GitHub repo (do not commit `node_modules`).
2. In Render choose **New > Web Service** and pick the repo (or **New > Blueprint** to use `render.yaml`).
3. Settings if asked: Runtime **Node**, Build command `npm install`, Start command `npm start`, Health check path `/healthz`.
4. Open the URL Render gives you. Share `https://YOUR-APP.onrender.com/?room=anything` so friends land in the same room.

Notes
- Free instances sleep when idle, so the first load can take about a minute.
- Run a single instance. Rooms live in the server's memory.
- Up to 16 players per room. The same room code (or none, which means the "main" room) puts you in the same match.

## How a match works
- Lobby: a 12 second countdown. Everyone is safe and the city is repaired. Bots fill the room up to 10 fighters.
- Match: everyone spawns at a different intersection. A purple storm wall closes in on a random safe zone, in stages. Standing outside it hurts, and it hurts more as time passes.
- Your powers hit other fighters (punches, beams, explosions, lightning and so on). Damage to people is toned down so fights last.
- When you are eliminated you spectate (Tab switches player). The last fighter standing wins, then the next lobby starts.
- Players who join in the first 90 seconds of a match drop straight in. Later joiners watch until the next match.
- Health does not regenerate online unless you picked the Regeneration power. Healing Burst still works.
- Building damage is shared by everyone, and the city is repaired between matches.
- Bots are simulated by the host's browser. If the host leaves, another player takes over.

## Files
- `server.js` relays WebSocket messages, serves `public/`, and answers `/healthz`.
- `public/index.html` is the whole game.
- `render.yaml` is the Render blueprint.

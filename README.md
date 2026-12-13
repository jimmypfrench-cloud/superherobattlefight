# SuperheroBattleFight (online battle royale)

Design a hero, pick powers, and fight other players across a big city until one hero is left standing.
Every room is one epic match. Bots with randomized powers fill the room up to 24 fighters.
A small Node server serves the game and relays messages between players.

## Run it on your computer
    npm install
    npm start
Open http://localhost:3000 in two browser tabs, pick a hero in each, and click "Play online (battle royale)".

## Deploy on Render
1. Put this folder in a GitHub repo (do not commit `node_modules`).
2. In Render choose **New > Web Service** and pick the repo (or **New > Blueprint** to use `render.yaml`).
3. Settings if asked: Runtime **Node**, Build command `npm install`, Start command `npm start`, Health check path `/healthz`.
4. Open the URL Render gives you. Share `https://YOUR-APP.onrender.com/?room=anything` so friends land in the same match.

Notes
- Free instances sleep when idle, so the first load can take about a minute.
- Run a single instance. Rooms live in the server's memory.
- Up to 16 players per room.

## How a match works
- **Finding a match:** leave the room code blank and the server puts you in a match that hasn't really started, or opens a new one. Use a room code to play with friends.
- **Lobby:** the host presses ENTER to start (it starts by itself after 60 seconds). Bots fill the room to 24 fighters.
- **The match:** everyone spawns at a different intersection. A purple storm wall closes in on a random safe zone over about 7 minutes. Standing outside it hurts, and more over time.
- **Bots:** some fly, some glide on wings, some run and leap, some swing on webs, some climb walls. Each has 4 random powers (beams, fireballs, lightning, ice, missiles, webs, claws, venom, ground pounds, pounces and more). They hold fire for the first 6 seconds.
- **Eliminations:** a hero who is eliminated is flung away in slow motion and bursts into light. You then spectate (Tab switches player).
- **Joining late:** you can drop in during the first 90 seconds of a match. After that the room is closed to newcomers. When the match ends the room is finished and shows the results screen.
- **Leaving:** press Esc and choose "Leave room" (the results screen has it too).
- **City:** buildings are made of chunks. Hit them to break holes, fly through them to tunnel, and when too many chunks are gone the rest collapses. Everyone sees the same damage, and the city starts each match undamaged.
- Health does not regenerate online unless you picked Regeneration. Healing Burst still works.
- If the host leaves, another player takes over the bots and the match.

## Files
- `server.js` relays WebSocket messages, picks matches, serves `public/`, and answers `/healthz`.
- `public/index.html` is the whole game.
- `render.yaml` is the Render blueprint.

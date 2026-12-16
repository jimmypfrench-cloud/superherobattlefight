# SuperheroBattleFight (online battle royale)

Design a hero, pick powers, and fight other players across a big city until one hero is left standing.
Every match is one epic fight, and the host decides whether to play another. Bots with randomized powers fill the room up to 24 fighters.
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
- **Finding a match:** open the room browser (see Public rooms below), press Quick play, or join a friend's private room with its code.
- **Lobby:** the host presses ENTER to start (it starts by itself after 60 seconds). Bots fill the room to 24 fighters.
- **The match:** everyone spawns at a different intersection. A purple storm wall that reaches the sky closes in on a random safe zone over about 7 minutes. You can't see through it, and standing outside it hurts more and more.
- **Bots:** some fly, some glide on wings, some run and leap, some swing on webs, some climb walls (and climb over tiered towers layer by layer, stepping out around ledges). Each has 5 random powers and picks the right one for the moment: freeze or web you, then follow up with the big hit; shield and heal when hurt; blink in or out by range; dodge sideways under fire. They lead moving targets, favor weak and real players, and hold fire for the first 4 seconds.
- **Eliminations:** a hero who is eliminated is flung away in slow motion and bursts into light. You then spectate (Tab switches player).
- **Joining late:** you can drop in during the first 90 seconds of a match. After that newcomers are turned away until the next match.
- **After the match:** a podium shows 1st, 2nd and 3rd as their real heroes, with fireworks. The host gets **Start another match** and **End room**; everyone else can wait or **Leave room**.
- **Hits:** every attack knocks the target back a little. Whoever you hit flashes, shows the attack name and damage floating over them, and has a health bar next to their name. If you get hit, you see who hit you and with what.
- **Leaving:** press Esc and choose "Leave room" (the results screen has it too).
- **City:** buildings are made of chunks. Hit them to break holes, fly through them to tunnel, and when too many chunks are gone the rest collapses. Everyone sees the same damage, and the city starts each match undamaged.
- Health does not regenerate online unless you picked Regeneration. Healing Burst still works.
- If the host leaves, another player takes over the bots and the match.

## Graphics and effects
- **Blender mesh kit** (`blender/make_sbf_meshes.py`, baked into `public/index.html` as `window.SBF_MESHES`): bevelled armor plates, capsule limbs, a head, a V-taper chest, a cloth cape, shoulder domes, debris shards, a spindle and a ring. Heroes and enemies use them. The game is still one self-contained HTML file; if the mesh block is removed it falls back to plain boxes.
- **Look:** the scene renders in HDR with multisampling and real mip-chain bloom (the same technique as Three.js UnrealBloomPass, built into the game's own WebGL2 renderer), a soft tone-map shoulder, a vignette and film dither. Heroes get a sun glint, sky reflection and cool rim light (armor is metallic). Soft blob shadows sit under fighters.
- **VFX:** every effect has four layers: a hot core flash, velocity-stretched sparks and embers, an expanding shockwave ring, and smoke and debris, plus a short dynamic light, screen flash, bloom kick, FOV kick, damped trauma shake and a 40-50 ms hit-stop on heavy hits (solo play only). Colour ramps white to yellow to orange to red to dark smoke over a particle's life. All glows, streaks, smoke and rings are procedural shader sprites, with no flat circles or cubes.
- **Per-power VFX:** every move has its own signature look. Lightning (Arc Bolt chain, Surge, EMP) is forked, jittered, white-hot cored and flickers with sky strikes and impact crackle. Healing Burst is a big red medical cross with green rings, motes and orbiting crosses. Speed is a cyan/white streak, Sonic Burst white-blue rings and a dome, Meteor Slam lava cracks, Heat Vision twin red eye beams, Unibeam a cyan pulse beam, Repulsor blue slugs, Missiles smoke arcs, Claws white crescents, Web a strand and net, Screech violet sound rings, Rage crimson flames, Pounce an amber ribbon, Ground Pound dust and cracks, Venom toxic green, Ice shards, Fire a spiral comet, Push a pink ring cone, Shield a teal dome, Blink violet pillars. These are visual only: damage, cooldowns, ranges and health are exactly the original numbers. In online games your power effects are relayed to the other players.
- **Easing:** screen flash, bloom, FOV kick and shake decay exponentially (snap in, soft tail), and shockwave rings use an expo-out expansion. These curves and the HUD pop-ins use GSAP (loaded from cdnjs) when it is available, and identical built-in curves when it is not, so the game also runs offline.
- Map, city, enemies, health, cooldowns and movement are exactly as in the original. Two gameplay changes were made on request, below.
- **Power points:** every hero has 20 points to spend on powers, and each power has a cost, so you can take a few strong powers or a bunch of cheap ones. Flight is 5, so Flight plus a few mid-cost powers fits the budget; at most 6 active powers (the Q E R T G V keys). Costs: Super Leap 1; Wall Climb, Super Speed, Telekinesis, Teleport, Claw Frenzy, Web Shot, Venom Spit 2; Wing Flight, Web Swing, Sonic Burst, Meteor Slam, Heat Vision, Freeze Breath, Lightning, Fireball, Healing Burst, Super Strength, Regeneration, Repulsor Blasts, Reactor Surge, Sonic Screech, Beast Rage, Predator Pounce, Gorilla Pound 3; Force Field, Chest Unibeam, Missile Barrage, Power Armor, EMP Pulse 4; Flight 5; Invulnerability 6. The costs live in `POWER_COST` in `public/index.html` and `server.js`, so change both if you retune them. The server trims any hero that joins with more than 20 points, bots are built from the same budget, and heroes saved before this change are trimmed to fit.
- **Melee weapons (no guns):** the powers menu has a Melee weapons group. You can carry one at a time, it costs points like any power, and it replaces your fists on left click / J (light combo) and right click / K (heavy). Each has its own look in your hand, its own swing trail and impact, and its own numbers (light / heavy damage, reach): Combat Knife 1 pt (30 / 72, reach 3.0 / 3.4, fastest), Bo Staff 1 pt (30 / 82, reach 5.2 / 5.8, big knockback), Broadsword 2 pt (42 / 115, 4.4 / 5.2), Spear 2 pt (40 / 105, 6.5 / 7.5, narrow thrust), Chain Whip 2 pt (28 / 78, 7.0 / 8.5, longest reach), Katana 3 pt (38 / 112, 4.4 / 5.0, very fast, heavy is a crossing slash), Battle Axe 3 pt (56 / 150, 4.2 / 5.0, heavy hits everything around you), War Hammer 3 pt (62 / 160, 4.0 / 4.8, heavy slams the ground and stuns nearby foes). Unarmed punches stay 32 / 95. Other players see your weapon and its effects online, and the server keeps heroes to one weapon. Stats live in `WEAPONS` in `public/index.html`.
- **Punches no longer teleport you:** the old punch lunge is gone. Aim assist only turns you toward a foe who is already in reach; you move yourself to close the gap.
- To rebuild the meshes, run `blender/make_sbf_meshes.py` in Blender's Scripting tab. It writes `sbf_meshes.js` to your home folder; paste its contents over the `window.SBF_MESHES = {...}` block near the top of `public/index.html`.

## Hero customisation

- **Colour sliders.** Every colour row (suit, accent, belt and gloves, cape, skin, hair, plus the new gear rows) has a rainbow button that opens hue, saturation and brightness sliders with a live preview. The gear rows (emblem colour, cape trim, armor plates, visor or eyes, animal parts, weapon blade, weapon grip, weapon glow) also have an Auto button that goes back to matching the rest of your look. Colours save with your hero and show to other players online.
- **New Blender-made gear** (see `blender/make_sbf_meshes.py`): horns, ears, feathers, bat and dragon wings, layered pauldrons, a knight helmet, hair spikes, tails, star, shield, lightning and chevron emblems, a cape collar, a tattered cape, and real blade, spearhead, axe head and hammer head shapes.
- **New options:** hair (mohawk, long, ponytail), emblems (star, shield, chevron), cape styles (classic, long, short mantle, tattered), knight plate armor, fox and dragon animals, and a Dragon Knight preset. Iron and mech armor gain gauntlets, greaves and a ringed reactor.
- **Hair.** Each hairstyle is one continuous sculpted mesh (scalp, hairline, bangs and spikes or locks all pulled out of the same surface, so there are no visible seams). The spiky style is a Megumi-inspired mass of heavy black spikes: a fountain from the crown, forward-falling bangs, face-framing locks and spikes sweeping out over the ears and down the back. Short, long, ponytail and mohawk are built the same way (the `hair_*` meshes are generated by `blender/hair_gen.py`, a small numpy script: `python3 hair_gen.py in.js out.js`).
- **Photo to hero.** In the hero menu, press *Photo to hero* and choose a picture of a face. The game reads the skin tone, hair colour, rough hair length (bald, short, spiky or long) and clothing colour with simple image checks, and applies them to your hero. It runs only in your browser: the photo is never uploaded or saved, only the colours are kept. It also handles costume or mask pictures (suit, mask and trim colours, with a new *Hood / mask* head style). It does not identify anyone and it is not exact, so use the eyedroppers or the style buttons to correct anything it gets wrong before pressing Apply.
- If the mesh file is missing the game falls back to simple shapes and still runs.

## Files
- `server.js` relays WebSocket messages, picks matches, serves `public/`, and answers `/healthz`.
- `public/index.html` is the whole game, mesh data included.
- `blender/make_sbf_meshes.py` builds the meshes in Blender; `blender/sbf_meshes.js` is its latest output.
- `render.yaml` is the Render blueprint.

- **Enemy defeats** now use a small, short pop (a few sparks, a tiny ring, a faint puff) instead of a full explosion, with no screen flash or hit-stop, so close-up move effects stay readable. Kamikaze drones still blow up for real.

## Round 2 additions

- **Usernames** - up to 20 characters, letters, numbers, symbols and emoji allowed; one player per name at a time (case-insensitive), on the whole server. A taken name is refused with a message and you can pick another without reconnecting.
- **Emotes** - `Z` opens the emote bar, `Z` then `1-8` (or click) plays Wave, Dance, Flex, Cheer, Taunt, Salute, Laugh, Bow. Other players see them. They are keyframed Bezier animations authored in Blender (`blender/make_emotes.py`, baked to `blender/emotes.js`); moving, jumping, attacking or getting hit cancels one.
- **Target lock** - `V` locks the best target in view (press again to release), `B` cycles to the next target left to right. The camera follows the target; a ring and name/health show on it.
- **Venom** - 8 s of poison that stops regeneration, and hits players with regeneration 50% harder. **Stealth Cloak** (passive, 3 points) hides your name tag and health bar from other players.
- **Health-bar leak fix** - name/health labels of players who left were never removed and labels ignored walls. Labels are now cleaned up each frame and only show with a clear line of sight.
- **Map edge** - the minimap shows the real land, water and playable border, and a red fence appears near the edge in the world.
- **Web swing** - webs stick only to real buildings, bots swing like you do, and letting go gives a flick of speed.
- **Power keys** - the sixth power slot moved from `V` to `X` because `V` is target lock.

## City

The map is the original city layout and look again. The Blender city props (`blender/city_props*.py`) and the extra surface textures were taken out because they made the game lag; the scripts are still in `blender/` if you want to bring them back. The Blender emotes stay.

## Sounds

Recorded sound effects made with Mirelo (20 clips: explosion, punch, ground slam, energy zap, swing, flight launch, hurt, lightning, heal, freeze, fireball, web, enemy defeat) are embedded in the game and also kept as mp3 files in `public/sfx/`. Each sound picks a random variant with a small pitch change. The old built-in synth sounds still play for anything that has no recording or before the clips finish decoding.

## Performance

The city is drawn in chunks: each shape's instances are sorted by 64 m map cell and only chunks inside the camera view are drawn. Other fighters you cannot see are not drawn, fighters beyond 40 m are drawn as a plain body, the pixel ratio is capped at 1.5, MSAA is 2x, the shadow filter uses 5 taps and the shadow map is 2048. The render scale also drops automatically when the frame rate falls. Destruction, collisions and the map layout are unchanged.

## Latest changes
- The map is about 20% smaller (16 x 17 blocks), with the edge fence, minimap, storm size and shadows adjusted to match.
- Name tags and health bars follow the original rules again (shown for anyone within 260 m on screen, Stealth Cloak players excepted).
- Sound clips are embedded in the page (and also kept in `public/sfx/`), so they work however you open the game.

## Public rooms
- **Play online (rooms)** opens the room browser: search by name or code, filter by status (waiting / round in progress), chat on or off, power points, room size, and hide full rooms. **Quick play** drops you into the best public room with space, or opens a new one. Private rooms are joined with their code or an invite link (`/?room=CODE`).
- **Create a room** sets: name, max players (2 to 16), power points (5 to 40), chat on/off, public or private, and an optional code.
- **Pause menu > Room & players**: everyone sees the room info and player list. The host can change every setting at any time (the new point budget trims everyone's powers to fit, and goes back to their own build when they leave), kick players (kicked players are blocked from that room until the host clicks "Let kicked players back in"), and copy an invite link.
- **Join any time.** If a round is already running you spectate (Tab switches player) until it ends, then you are placed into the next one.
- **Chat**: Y or Enter. When chat is off in a room, nobody can send messages.
- `GET /api/rooms` returns the public room list as JSON.

## Leaderboard and the new storm

**Leaderboard.** Hold **L** in a room to see kills and buildings destroyed this round and the totals for everyone who has been in the room. The same table shows on the podium. The room list has a "Top heroes on this server" panel (most kills, most buildings). The server counts kills from the players' `dead` messages and building credit from `bld` messages (rate-limited), and saves the all-time board to `leaderboard.json` every minute. Bots and damage done by other players do not give you building credit.

**Storm.** The whole map is safe at first. The storm then runs in six phases: each phase marks the next safe circle in white (ring, posts and a beam of light), holds for a while, then closes in. The circles are chosen inside the previous one. Damage per second goes up with each phase (3 to 20) and is a bit higher the deeper you are in the storm. Look for the timer at the top, the arrow pointing to safety, the shaded storm and the two rings on the minimap. A flash of lightning and thunder sound near the wall. Bots run for the next circle.

**Fixed.** Name tags, damage numbers, the storm bar and the scoreboard no longer stay frozen on screen when a match ends.

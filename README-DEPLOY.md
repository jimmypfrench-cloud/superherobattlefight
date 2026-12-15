# SuperheroBattleFight — GitHub + Render deployment

This repository is already arranged for a Render **Node.js Web Service**. Keep `package.json`, `server.js`, and `render.yaml` in the repository root. The game page and sound effects belong in `public/`.

## Upload to GitHub

1. Extract this ZIP.
2. Open the extracted `sbf-github-ready` folder.
3. Create a GitHub repository (for example, `superhero-battle-fight`).
4. Upload the **contents of this folder** to the repository root. Do not upload the ZIP itself or put the files inside an extra nested folder.
5. Commit the files to the `main` branch.

Do not upload `node_modules` if you have it locally. `.gitignore` excludes it.

## Deploy on Render (recommended: Blueprint)

1. Sign in at https://dashboard.render.com/.
2. Choose **New → Blueprint**.
3. Connect the GitHub repository you just created.
4. Render reads `render.yaml` from the repository root. Review the service and click **Apply** / **Deploy Blueprint**.
5. Wait for the service to become **Live**, then open its `onrender.com` URL.

The Blueprint configures:

- Runtime: Node
- Build command: `npm install`
- Start command: `npm start`
- Health check: `/healthz`
- Instance plan: Free

If creating a Web Service manually, use those same values. Do **not** choose Static Site: the game uses a WebSocket endpoint at `/ws` for online multiplayer.

## Local test (optional)

Requires Node.js 18 or newer:

```sh
npm install
npm start
```

Then open http://localhost:3000. The health endpoint is http://localhost:3000/healthz.

## Notes

- The game uses WebSockets at `/ws`; Render Web Services support WebSockets.
- Free Render services may spin down when idle, so the first request after inactivity can take longer.
- Match/room state is held in server memory. This is a small single-instance relay; do not scale it to multiple instances without changing the server architecture.
- The browser host simulates the match and bots; the Node server relays multiplayer messages. This is not a server-authoritative multiplayer simulation.

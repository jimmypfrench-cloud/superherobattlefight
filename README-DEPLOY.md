# GitHub + Render deployment

This repository is a Node.js **Web Service** (not a Static Site). It serves the game from `public/` and handles multiplayer WebSockets at `/ws`.

## Upload to GitHub

1. Extract this ZIP.
2. Create a GitHub repository.
3. Upload the *contents* of the extracted folder to the repository root. `package.json`, `server.js`, `render.yaml`, and `public/` should be at the top level.
4. Commit the files. Do not upload `node_modules/` or a local `.env` file.

## Deploy to Render

1. In Render, choose **New → Blueprint** and connect the GitHub repository (or create a **Web Service** from it).
2. The included `render.yaml` configures Node, `npm install`, `npm start`, and `/healthz`.
3. Wait for the deploy to finish, then open the `onrender.com` URL.

## Important hosting notes

- Keep this service to **one instance**. Room state and connected players are held in memory; multiple instances would not share rooms.
- Render's free service may spin down after inactivity, so the first request after a quiet period can take longer.
- The leaderboard is written to `leaderboard.json`. On hosts with ephemeral filesystems (including a typical Render free web service), that file can be lost on restart or redeploy. Use a persistent disk or external database if leaderboard history must survive deploys; a persistent disk may require a paid Render plan.
- Multiplayer requires the Node Web Service and WebSocket support; a Static Site cannot run this server.

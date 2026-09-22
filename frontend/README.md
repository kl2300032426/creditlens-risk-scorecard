# CreditGuard AI – Frontend

React 19 + Vite single-page app for the employee and customer portals.

```bash
npm install
cp .env.example .env      # optional: change the API address
npm run dev               # http://localhost:5173
npm run lint
npm run build
```

The API address comes from `VITE_API_URL` (default `http://127.0.0.1:5000`).
All requests go through `src/api.js`, which adds the login token and handles
expired sessions. `src/RequireRole.jsx` keeps signed-out visitors away from the
dashboards.

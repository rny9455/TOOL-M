# Copilot Instructions for NMS Tool

## Architecture Overview

**Full-stack Network Management System**: React/TypeScript frontend + FastAPI backend + PostgreSQL database with real-time WebSocket updates.

### Key Stack
- **Frontend**: React 18, Redux Toolkit, Vite, wouter (routing), TailwindCSS
- **Backend**: FastAPI (Python), SQLAlchemy async ORM, PostgreSQL
- **Monitoring**: SNMP polling (background), LLDP topology discovery, SSH integration
- **Real-time**: WebSocket push for device updates, alerts, interface stats

### Service Boundaries
- **Frontend** (`client/src/`) — UI, Redux state, API calls, WebSocket listeners
- **Backend** (`backend/app/`) — Routers, models, SNMP engine, WebSocket broadcast
- **Shared** (`shared/schema.ts`) — TypeScript database schema types
- **Server** (`server/`) — Express.js alternative backend (contains legacy code)

---

## Critical Data Flows

### 1. Incremental Device Sync (Primary Pattern)
**Goal**: Reduce bandwidth by 90%+ after initial load.

**Flow**:
1. App startup → `App.tsx` calls `dispatch(fetchDevices())` → full list fetched
2. Redux stores `lastSyncTimestamp` after fetch
3. `useIncrementalSync()` hook polls every 30s → calls `/devices/changes/since/{timestamp}`
4. Backend returns only changed devices + new timestamp
5. Redux merges changes (update existing by ID, add new) via `mergeDeviceChanges` reducer
6. UI updates automatically from Redux state

**Key Files**:
- [backend/app/routers/devices.py](backend/app/routers/devices.py) — `GET /devices/changes/since/{timestamp}`
- [client/src/lib/api.ts](client/src/lib/api.ts) — `getDeviceChanges(timestamp)` function
- [client/src/hooks/useIncrementalSync.ts](client/src/hooks/useIncrementalSync.ts) — Global polling hook
- [client/src/features/devices/devicesSlice.ts](client/src/features/devices/devicesSlice.ts) — Redux state & merge logic

### 2. WebSocket Real-Time Updates
**Goal**: Push live device status, alerts, interface stats to UI without polling.

**Flow**:
1. Backend runs `realtime_push()` in background task (5s intervals)
2. Collects device data from database
3. Broadcasts JSON to all connected WebSocket clients
4. Frontend hook (`useWebSocket.ts`) receives message, dispatches Redux actions
5. UI re-renders from updated Redux state

**Message Format**: `{ type: "DEVICE_UPDATE" | "NEW_ALERT" | "MAC_CHANGE", payload: {...} }`

**Key Files**:
- [backend/app/websocket/real_time.py](backend/app/websocket/real_time.py) — Push logic
- [client/src/hooks/useWebSocket.ts](client/src/hooks/useWebSocket.ts) — Client listener

### 3. SNMP Polling & Device Discovery
**Goal**: Continuously monitor device status, interfaces, and topology.

**Flow**:
1. Backend startup → `run_snmp_loop()` created as background async task
2. Every 5 seconds: polls all devices via SNMP (v2c/v3)
3. Updates database: device status, interface status, interface bandwidth, MAC addresses
4. LLDP discovers neighbor connections → populates `topology_links` table
5. WebSocket broadcasts changes to connected clients

**Polling Interval**: Default 5s (configurable in `backend/app/main.py`)

---

## Project-Specific Patterns & Conventions

### Redux State Structure
```typescript
// store.ts: Three main slices
store = {
  devices: {
    items: Device[],           // All devices
    lastSyncTimestamp: string, // For incremental sync
    loading, filter, search, etc.
  },
  alerts: {
    items: Alert[],
    filter, loading, etc.
  },
  macChanges: {
    logs: { [deviceId]: MacChangeLog[] }  // Grouped by device
  }
}
```

**Pattern**: Always use Redux for shared state (devices, alerts). Use local useState for UI-only state (filtering, sorting, modals).

### API Client Pattern
- All API calls in [client/src/lib/api.ts](client/src/lib/api.ts) using Axios
- Response types strictly typed via `lib/types.ts`
- Error handling silently logs to console (never shows popup for background syncs)
- Base URL: Configured at top of `api.ts`

### Async Thunks (Redux)
**Convention**: Use `createAsyncThunk` for all API calls that update Redux state.

Example from `devicesSlice`:
```typescript
export const fetchDeviceChanges = createAsyncThunk<
  { devices: Device[]; timestamp: string },
  string // lastTimestamp parameter
>("devices/fetchDeviceChanges", async (lastTimestamp) => {
  const result = await getDeviceChanges(lastTimestamp);
  return { devices: result.changed, timestamp: result.timestamp };
});

// In extraReducers:
.addCase(fetchDeviceChanges.fulfilled, (state, action) => {
  // Merge changes: update by ID or add new
  action.payload.devices.forEach((changed) => {
    const idx = state.items.findIndex((d) => d.id === changed.id);
    if (idx !== -1) state.items[idx] = changed;
    else state.items.push(changed);
  });
  state.lastSyncTimestamp = action.payload.timestamp;
})
```

### Component Patterns
- **Page Components** (`pages/*.tsx`) — Use Redux selectors, dispatch, local state for filters
- **Container Components** (`components/`) — Reusable UI, accept data via props
- **Hooks** (`hooks/`) — Business logic (WebSocket, incremental sync, data fetching)

### Error Handling Philosophy
- **API errors**: Log to console, don't block UI
- **Background polling errors**: Silently retry on next cycle (see `useIncrementalSync` hook)
- **User actions** (create/update/delete): Show error toast

---

## Development Commands

### Frontend
```bash
npm install          # Install dependencies
npm run dev         # Start Vite dev server (http://localhost:5173)
npm run build       # Build for production (outputs to dist/public)
npm run type-check  # Check TypeScript
npm run lint        # Run ESLint
```

### Backend
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# App starts at http://localhost:8000
# Docs available at http://localhost:8000/docs
```

### Both (From Root)
```bash
npm run dev:all  # If configured, starts both frontend & backend together
```

---

## Testing & Debugging

### Check Redux State (Browser Console)
```javascript
store.getState().devices
store.getState().devices.lastSyncTimestamp
store.getState().devices.items.length
```

### Monitor Network (DevTools)
- **First load**: `GET /devices` (large ~2MB)
- **Polling**: `GET /devices/changes/since/2025-12-10T15:30:00Z` (small ~10-50KB)
- **WebSocket**: Persistent connection at `ws://localhost:8000/ws`

### Backend Debugging
- Check SNMP logs in terminal where uvicorn runs
- Query database directly: `SELECT * FROM devices WHERE last_seen > NOW() - INTERVAL '5 minutes'`
- Enable FastAPI docs: Visit `http://localhost:8000/docs`

---

## Configuration & Customization

| Setting | Location | Default | Purpose |
|---------|----------|---------|---------|
| Poll interval | `client/src/App.tsx` line `useIncrementalSync(30000)` | 30s | How often to fetch changes |
| SNMP interval | `backend/app/main.py` → `run_snmp_loop()` | 5s | Device polling frequency |
| WebSocket broadcast | `backend/app/websocket/real_time.py` → `realtime_push(interval)` | 1s | Update frequency to clients |
| API base URL | `client/src/lib/api.ts` | `http://localhost:8000/api/v1` | Backend endpoint |

---

## Common Tasks

### Add a New Device Endpoint
1. Create route in [backend/app/routers/devices.py](backend/app/routers/devices.py)
2. Define request/response schemas in [backend/app/schemas.py](backend/app/schemas.py)
3. Add API client function in [client/src/lib/api.ts](client/src/lib/api.ts)
4. Add types to [client/src/lib/types.ts](client/src/lib/types.ts)
5. Create Redux thunk if data syncs globally, or use hook if local

### Modify Redux State
1. **Add field**: Update interface in `devicesSlice.ts` → `initialState`
2. **Create reducer**: Add to `reducers` object (synchronous) or `extraReducers` (async)
3. **Create thunk**: Use `createAsyncThunk` for API calls, handle in `extraReducers`
4. **Update selectors**: Pages import via `useSelector((state: RootState) => state.devices.field)`

### Add Real-Time WebSocket Event
1. Backend: Emit in `realtime_push()` with `{ type: "YOUR_EVENT", payload: {...} }`
2. Frontend: Add case in `useWebSocket.ts` → `ws.onmessage` switch
3. Dispatch Redux action if state update needed

---

## Critical Files Reference

| File | Purpose |
|------|---------|
| [backend/app/main.py](backend/app/main.py) | FastAPI app setup, startup tasks, SNMP + WebSocket init |
| [backend/app/routers/devices.py](backend/app/routers/devices.py) | All `/devices/*` endpoints including incremental sync |
| [client/src/App.tsx](client/src/App.tsx) | App entry point, global hook setup, Redux dispatch |
| [client/src/features/devices/devicesSlice.ts](client/src/features/devices/devicesSlice.ts) | Redux state, thunks, merge logic |
| [client/src/hooks/useIncrementalSync.ts](client/src/hooks/useIncrementalSync.ts) | Global polling hook, 30s interval |
| [client/src/lib/api.ts](client/src/lib/api.ts) | All API client functions, Axios config |
| [client/src/lib/types.ts](client/src/lib/types.ts) | TypeScript interfaces for all domain objects |
| [vite.config.ts](vite.config.ts) | Frontend build & dev server config, aliases |
| [tsconfig.json](tsconfig.json) | TypeScript compilation, path aliases |

---

## Notes for AI Agents

- **State is king**: Before modifying components, understand what's in Redux vs local state
- **Incremental sync is critical**: Don't change polling interval or merge logic without testing bandwidth impact
- **Error handling is silent**: Background syncs don't show errors; check browser console
- **Type safety**: Leverage TypeScript strictly; mismatches between API response & types cause runtime errors
- **Async patterns**: Always use `createAsyncThunk` for Redux-managed data; use hooks for isolated logic
- **Component isolation**: Pages can have their own local state; avoid global Redux for UI-only state (filters, modals)

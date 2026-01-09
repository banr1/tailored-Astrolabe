# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Astrolabe is an interactive 3D dependency graph visualization tool for Lean 4 formalization projects. It parses Lean 4 codebases and renders theorem/lemma/definition dependencies as an explorable 3D force-directed graph with real-time LSP integration.

## Common Commands

### Development
```bash
pnpm run setup         # First-time setup (creates dev stub for Tauri)
pnpm run dev:all       # Launch frontend + backend + Tauri together
pnpm run backend       # Backend only at http://127.0.0.1:8765
pnpm run dev           # Frontend only at http://localhost:3000
```

### Testing
```bash
pnpm run test          # Frontend tests (Vitest, watch mode)
pnpm run test:run      # Frontend tests (single run)
cd backend && pytest  # Backend tests
```

### Building
```bash
./scripts/build-backend.sh  # Build Python backend as standalone binary (PyInstaller)
pnpm run tauri build         # Build Tauri desktop app
```

### Linting
```bash
pnpm run lint          # Next.js linting
```

## Architecture

### Three-Layer Stack

1. **Frontend (Next.js + React)** - `src/`
   - 3D visualization using Three.js via @react-three/fiber
   - State management with Zustand (two stores)
   - Monaco editor for Lean code with LSP diagnostics

2. **Backend (Python FastAPI)** - `backend/astrolabe/`
   - REST API + WebSocket endpoints
   - Parses `.ilean` compilation cache files
   - LSP client for real-time Lean diagnostics
   - File watching for auto-updates

3. **Desktop Shell (Tauri 2)** - `src-tauri/`
   - Cross-platform wrapper (macOS, Windows, Linux)
   - Bundles backend as sidecar binary

### State Management

Two Zustand stores manage different concerns:

- **`src/lib/store.ts`** - UI/project state: loaded project data, selected node, view mode, panel visibility
- **`src/lib/canvasStore.ts`** - Canvas state: visible nodes, custom nodes/edges, 3D positions, search

### Data Flow

1. Backend parses Lean project → stores in `.astrolabe/graph.json`
2. User customizations stored in `.astrolabe/meta.json`
3. Canvas state (visible nodes, positions) in `.astrolabe/canvas.json`
4. Frontend fetches via REST API, receives live updates via WebSocket

### Key Type Definitions

- `src/types/node.ts` - Core types: `Node`, `Edge`, `NodeMeta`, `EdgeMeta`, `ProjectData`
- Node kinds: theorem, lemma, definition, axiom, structure, class, instance, inductive, custom
- Proof statuses: proven, sorry, error, unknown

### 3D Graph Components

Located in `src/components/graph3d/`:
- `ForceGraph3D.tsx` - Main container with physics simulation
- `Node3D.tsx` - Node rendering (geometric shapes by kind)
- `Edge3D.tsx` - Edge rendering (multiple styles: solid, dashed, polyline, spring, wavy)
- `effects/StatusRing.tsx` - Animated rings showing proof status

### Backend Structure

- `server.py` - FastAPI app with all REST/WebSocket endpoints
- `project.py` - Project loading, parsing orchestration
- `parsers/ilean_parser.py` - Parses Lean's `.ilean` compilation cache
- `lsp/client.py` - Lean LSP client for diagnostics
- `watcher.py` - File system watching for live updates

### API Endpoints

Key endpoints (all prefixed with `/api/`):
- `POST /project/load` - Load and parse Lean project
- `GET /project/search` - Search declarations
- `GET/POST /canvas` - Load/save canvas state
- `POST /lsp/start` - Start LSP server
- `WS /ws/watch` - File change notifications
- `WS /ws/status` - LSP diagnostics stream

## Project Data Storage

Each Lean project gets a `.astrolabe/` directory containing:
- `graph.json` - Parsed declaration cache
- `meta.json` - User customizations (colors, notes, custom nodes/edges)
- `canvas.json` - Visible nodes, 3D positions, camera state

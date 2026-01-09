# Astrolabe

**Interactive 3D Dependency Graph Visualization for Lean 4 Formalization Projects**

[![Website](https://img.shields.io/badge/Website-astrolean.io-blue)](https://astrolean.io)
[![YouTube](https://img.shields.io/badge/YouTube-Tutorial%20Series-red)](https://www.youtube.com/watch?v=WJrw47W3OG0&list=PLSsZwlCw9byduhRCHDBPe1gt4WH46aixb)

<p align="center">
  <img src="docs/images/screenshot-1.jpg" width="49%" />
  <img src="docs/images/screenshot-2.jpg" width="49%" />
</p>

Astrolabe transforms your Lean 4 codebase into an explorable 3D universe. It parses theorems, lemmas, definitions, and their dependencies, presenting them as an interactive force-directed graph with real-time proof status tracking via LSP integration.

## Templates

Get started quickly with pre-configured Astrolabe templates:

| Template | Description |
|----------|-------------|
| [Strong PNT](https://github.com/Xinze-Li-Bryan/astrolabe-template-strongpnt) | Strong Prime Number Theorem (25k+ lines, 1.1k theorems) |
| [Sphere Eversion](https://github.com/Xinze-Li-Bryan/astrolabe-template-sphere-eversion) | Proof of sphere eversion existence |
| [Ramanujan-Nagell](https://github.com/Xinze-Li-Bryan/astrolabe-template-ramanujan-nagell) | Ramanujan-Nagell theorem formalization |

## Why Astrolabe?

Lean 4 projects grow into thousands of interconnected theorems. Astrolabe parses your project, visualizes the dependency graph in 3D, and lets you explore it interactively—zoom, filter, trace paths, and understand structure at a glance.

## Features

### 3D Force-Directed Graph
- **Physics-Based Layout** — Nodes naturally organize by their connections
- **Interactive Camera** — Orbit, zoom, pan; auto-focus on selected nodes
- **Geometric Node Shapes** — Theorems (spheres), lemmas (tetrahedrons), definitions (boxes), axioms (icosahedrons)
- **Multiple Edge Styles** — Solid, dashed, dotted, polyline, spring, wavy, zigzag

### Real-Time Proof Status
Live verification status via Lean LSP:
- **Proven** — Cyan glowing ring (verified by Lean)
- **Sorry** — Yellow dashed animated ring (incomplete proof)
- **Error** — Red animated arc (compilation error)
- **Edge Coloring** — Edges inherit colors from connected node statuses

### Lean Integration
- **Auto-Parsing** — Reads `.ilean` compilation cache for fast extraction
- **LSP Diagnostics** — Real-time errors and warnings in the code editor
- **File Watching** — Automatic updates when you edit `.lean` files
- **Sorry Detection** — Scans source for incomplete proofs

### Search & Navigation
- **Fuzzy Search** — Find declarations by name
- **Browse Modes** — Sort by A-Z, popularity, link count, or proof depth
- **Dependency Explorer** — View what a theorem uses and what uses it
- **Quick Add** — One-click to add nodes to the canvas

### Canvas Management
- **Focused Subgraphs** — Display only the nodes you care about
- **Virtual Nodes** — Plan future theorems before implementing them
- **Position Persistence** — Save 3D layouts and camera angles
- **Node Pinning** — Lock nodes in place

### Code & Notes
- **Monaco Editor** — Lean 4 syntax highlighting with LSP diagnostics
- **Markdown Notes** — Per-node documentation with KaTeX math support
- **File Save** — VS Code-style dirty indicator and Ctrl/Cmd+S save

### Desktop Application
- **Cross-Platform** — macOS, Windows, Linux via Tauri
- **Bundled Backend** — Python server packaged as sidecar (no Python required)
- **Auto-Update** — Built-in version checking
- **Recent Projects** — Quick access to project history

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js 14, React 18, TypeScript |
| Styling | Tailwind CSS |
| State | Zustand |
| 3D Rendering | Three.js, @react-three/fiber, @react-three/drei |
| Graph Layout | Graphology, ForceAtlas2 |
| Code Editor | Monaco Editor |
| Math/Markdown | KaTeX, react-markdown, remark-gfm, rehype-katex |
| Desktop | Tauri 2 (Rust) |
| Backend | Python 3.11+, FastAPI, Uvicorn |
| File Watching | watchfiles |

## Installation

### Requirements

- Node.js >= 18
- Python >= 3.11
- Rust (for Tauri)
- Lean 4 / Elan (for the projects you want to visualize)

### Setup

```bash
# Clone repository
git clone https://github.com/Xinze-Li-Bryan/Astrolabe.git
cd Astrolabe

# Install frontend dependencies
pnpm install

# Install backend dependencies
cd backend && pip install -e ".[dev]" && cd ..
```

## Usage

### Development Mode

```bash
# First-time setup (creates dev stub for Tauri sidecar)
pnpm run setup

# Launch frontend + backend + Tauri desktop app together
pnpm run dev:all

# Or run separately:
pnpm run backend   # Terminal 1: Backend at http://127.0.0.1:8765
pnpm run dev       # Terminal 2: Frontend at http://localhost:3000
```

### Building Desktop App

```bash
# 1. Build the Python backend as standalone binary
./scripts/build-backend.sh

# 2. Build the Tauri desktop application
pnpm run tauri build
```

The backend is bundled as a sidecar binary using PyInstaller. This means:
- End users don't need Python installed
- The app starts the backend automatically
- Everything is contained in a single application bundle

### Testing

```bash
pnpm run test           # Frontend tests (Vitest)
cd backend && pytest    # Backend tests
```

## Project Structure

```
astrolabe/
├── src/                        # Frontend (Next.js)
│   ├── app/local/edit/         # Main editor page
│   ├── components/
│   │   ├── graph3d/            # 3D visualization
│   │   │   ├── ForceGraph3D    # Main graph container
│   │   │   ├── Node3D          # Node rendering
│   │   │   ├── Edge3D          # Edge rendering
│   │   │   └── effects/        # StatusRing, FlowPulse
│   │   ├── SearchPanel         # Search & browse
│   │   ├── MonacoLeanEditor    # Code editor
│   │   └── MarkdownRenderer    # Notes with math
│   ├── hooks/                  # useGraphData, useLSP, useFileWatch
│   └── lib/                    # Stores, API client, utilities
│
├── backend/astrolabe/          # Backend (FastAPI)
│   ├── server.py               # API endpoints
│   ├── project.py              # Project management
│   ├── parsers/                # .ilean parsing
│   ├── lsp/                    # Lean LSP client
│   └── models/                 # Data models
│
├── src-tauri/                  # Desktop app (Tauri)
│   ├── src/lib.rs              # Sidecar management
│   └── binaries/               # Packaged backend binary
│
└── scripts/
    ├── setup-dev.sh            # Development environment setup
    └── build-backend.sh        # PyInstaller build script
```

## Data Storage

Astrolabe stores project-specific data in `.astrolabe/` within each Lean project:

| File | Content |
|------|---------|
| `meta.json` | Node/edge customizations, notes, virtual nodes |
| `graph.json` | Parsed declaration cache |
| `canvas.json` | Visible nodes, 3D positions, camera state |

## API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/project/load` | POST | Load and parse Lean project |
| `/api/project/search` | GET | Search declarations |
| `/api/project/node/{id}` | GET | Get node details |
| `/api/project/node/{id}/meta` | PATCH | Update node metadata |
| `/api/canvas` | GET/POST | Load/save canvas state |
| `/api/lsp/start` | POST | Start LSP server |
| `/api/lsp/save` | POST | Save file to disk |
| `/ws/watch` | WebSocket | File change notifications |
| `/ws/status` | WebSocket | LSP diagnostics stream |

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl/Cmd + S` | Save current file |
| `Ctrl/Cmd + F` | Focus search |
| `Escape` | Close panels |
| Mouse drag | Rotate camera |
| Scroll | Zoom |
| Right-click drag | Pan |

## Contributing

Contributions welcome! Please open an issue first to discuss what you'd like to change.

## License

This project is licensed under the Apache License 2.0 - see the [LICENSE](LICENSE) file for details.

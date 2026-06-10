# Prompt Composer

Manage prompts like code: break them into reusable pieces, assemble with template syntax, export in one click.

## Quick Start

```bash
python server.py          # default port 8012
python server.py 8080     # custom port
```

---

## Design Philosophy

Prompt engineering is fundamentally about **composition**. A great prompt is assembled from reusable parts — role definitions, rules, output formats, examples, context...

This tool's model is simple:

```
Snippets  ──assemble──→  Prompt
  editable, reusable      expanded plain text
```

Just two concepts, nothing extra.

---

## Interface

```
┌────────────┬───────────────────────────────────────────────┐
│  Snippets   │  📝 Edit          │  👁 Preview              │
│             │                   │                          │
│  🔍         │  ┌───────────────┐│  ┌─────────────────────┐ │
│  🌙         │  │               ││  │                     │ │
│  📁 Role    │  │               ││  │                     │ │
│   └ code    │  │   Editor      ││  │   Live Preview      │ │
│  📁 Rules   │  │               ││  │   (expanded)        │ │
│   └ rules   │  │               ││  │                     │ │
│  📁 Format  │  │               ││  │                     │ │
│  📄 main    │  └───────────────┘│  └─────────────────────┘ │
│             │                   │                          │
│  [+ New]    │  ← draggable →    │                          │
│             │                                      │
│ ─────────── │  [💾 Save] [📥 Export] [🗑 Delete]   │
│  History    │                                      │
│  └ result1  │                                      │
│  └ result2  │                                      │
└────────────┴──────────────────────────────────────┘
```

**Two-column, split-screen:**

- **Left**: snippet library (tree view, searchable, add new) + history results + theme toggle
- **Right**: Edit / Preview split panes
  - Left half: editor — write content, use `{{> snippet_name }}` to reference snippets
  - Right half: live preview — auto-expanded template, no manual switching needed

The divider is draggable. Preview updates in real-time (200ms debounce). Click a snippet → editor loads content, preview syncs. Click a result → preview shows the compiled output.

---

## Data Model

```
prom/
├── sucai/             ← snippet library (editable source files)
│   ├── main.md        ← entry template, assembles snippets via {{> }}
│   ├── role/          ← category: role definitions
│   │   └── code.md
│   ├── rules/         ← category: constraints
│   │   └── rules.md
│   └── format/        ← category: output format
│       └── output.md
└── result/            ← history results (assembled plain text)
    ├── v1.md
    └── v2.md
```

**Snippets and results are just .md files on disk — no database needed.**

---

## Template Syntax

```
                    reference root-level snippet
                    ↓
You are a {{> role/code }}          →  You are a professional Python developer...
                    ↑
                    reference nested snippet (use / as separator)
```

Rules:
- `{{> snippet_name }}` references the `.md` file with the same name (extension auto-stripped)
- Supports nesting: snippets can reference other snippets
- Recursive expansion with circular reference detection
- Always use `/` as path separator

---

## Interaction Design

### Core Operations

| Operation | How |
|-----------|-----|
| **New snippet** | Click ＋ in the left panel, choose category, enter name |
| **New category** | Click 📁, enter category name, confirm |
| **Edit snippet** | Click snippet in tree → editor loads on the right |
| **Insert reference** | Type `{{> snippet_name }}` in editor, or right-click → Insert Reference |
| **Extract as snippet** | Select text → right-click → "Extract as Snippet" → auto-replaced with `{{> }}` |
| **Preview** | Right-side Preview pane updates automatically in real-time |
| **Save** | Ctrl+S or click Save button. Circular references are blocked before saving |
| **Export result** | Click "Export Result" to save the expanded prompt |
| **Toggle theme** | Click 🌙/☀️ button in the left toolbar to switch light/dark |

### Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+S` | Save current snippet |
| `Ctrl+K` | Focus search box |

---

## API

The backend only does file I/O — no state stored:

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/load` | Read all `.md` files from `sucai/` → `{path: content}` |
| `GET` | `/api/dirs` | List empty subdirectories in `sucai/` |
| `POST` | `/api/save` | Save all snippets (full save) |
| `POST` | `/api/mkdir` | Create a category directory |
| `POST` | `/api/delete-sucai` | Delete a snippet |
| `GET` | `/api/load-results` | Read all `.md` files from `result/` |
| `POST` | `/api/save-result` | Save a single result |
| `POST` | `/api/delete-result` | Delete a result |

---

## Tech Stack

- **Backend**: Python stdlib `http.server`, zero dependencies, under 200 lines
- **Frontend**: Single-file HTML, no framework, vanilla JavaScript
- **Storage**: File system, `.md` plain text — open with any editor

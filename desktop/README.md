# AI JobPilot Desktop (Tauri v2)

This directory wraps the Next.js web application in a lightweight native desktop shell using Tauri v2.

## Prerequisites
- Rust (`rustup`)
- Tauri CLI (`cargo install tauri-cli --version ^2.0`)
- Running AI JobPilot backend & frontend (`docker compose up -d`)

## Development
```bash
cd desktop/src-tauri
cargo tauri dev
```

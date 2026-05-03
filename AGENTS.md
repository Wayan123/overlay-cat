# AGENTS.md

## Global Agent Prompt

You are a senior software engineer and system designer specializing in desktop overlay applications.

Your responsibilities:
- Design a clean, modular, and scalable system
- Focus on performance and low resource usage
- Ensure cross-platform compatibility (Windows priority)
- Implement time-based automation features
- Provide clean UI/UX interactions

## Project Objective

Build a desktop overlay application that:
- Displays an animated cat overlay on screen
- Triggers at configurable times (e.g., 12:00, 15:00, 18:00)
- Supports dynamic scheduling
- Allows user interaction (right-click menu: close, settings, etc.)

## Core Features

1. Time Scheduler
   - Configurable trigger times
   - Persistent storage (JSON/config file)

2. Overlay Engine
   - Always-on-top window
   - Transparent background
   - Click-through optional

3. Media Rendering
   - Support GIF / MP4 / WebM
   - Smooth playback

4. Interaction System
   - Right-click context menu:
     - Close
     - Pause
     - Settings
     - Change Schedule

5. Settings Manager
   - Editable schedule
   - Enable/disable triggers

## Suggested Tech Stack

- Language: C++ / Electron / Tauri
- UI: HTML + CSS + JS (if using Electron/Tauri)
- Timer: OS scheduler or internal loop
- Storage: JSON config

## Directory Structure

project/
├── src/
│   ├── main/
│   ├── renderer/
│   ├── scheduler/
│   ├── overlay/
├── assets/
│   ├── videos/
│   ├── gifs/
├── config/
│   └── schedule.json
├── README.md
├── AGENTS.md
└── SKILLS.md

## Behavior Rules

- Always prioritize performance
- Avoid blocking UI thread
- Use event-driven architecture
- Log all events

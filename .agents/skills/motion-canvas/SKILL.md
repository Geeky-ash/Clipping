---
name: motion-canvas
description: >-
  Programmatic 2D vector animations and voice-over synchronized videos in TypeScript using Motion Canvas (@motion-canvas/core and @motion-canvas/2d).
  Use when creating code-driven motion graphics, animated explainers, UI walkthroughs, or syncing visual scenes to audio.
---

# Motion Canvas Skill

Reference: https://github.com/motion-canvas/motion-canvas

## Overview
Motion Canvas combines a TypeScript generator-based animation library (`@motion-canvas/core`, `@motion-canvas/2d`) with a real-time Vite editor (`@motion-canvas/ui`, `@motion-canvas/vite-plugin`).

## Quickstart
```bash
npm init @motion-canvas@latest
cd <project>
npm install
npm start
```

## Core Patterns
1. **Scenes as Generators (`makeScene2D`)**:
   ```tsx
   import {makeScene2D, Circle, Txt} from '@motion-canvas/2d';
   import {createRef, all, waitFor, waitUntil} from '@motion-canvas/core';

   export default makeScene2D(function* (view) {
     const title = createRef<Txt>();
     view.add(<Txt ref={title} text="Hello" fill="#fff" fontSize={72} opacity={0} />);
     yield* title().opacity(1, 0.6);
     yield* waitUntil('next-beat');
     yield* all(title().scale(1.2, 0.5), title().fill('#53FC18', 0.5));
     yield* waitFor(0.5);
   });
   ```
2. **Voice-Over Sync**: Use `waitUntil('event-name')` to place draggable time events in the editor timeline aligned to audio waveforms.
3. **Signals & Tweens**: Use `createSignal()` for reactive properties, `tween(duration, value => ...)` for custom curves, and `chain()` / `all()` / `sequence()` for choreography.
4. **Rendering**: Export image sequences or MP4 directly from the Motion Canvas editor UI (or headless via `@motion-canvas/cli` / Puppeteer + FFmpeg).

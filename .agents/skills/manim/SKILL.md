---
name: manim
description: >-
  Create precise programmatic math, data, and explainer animations in Python using 3Blue1Brown's ManimGL (manimgl).
  Use when writing animated equations, geometric transformations, graphs, or technical explainer videos.
---

# Manim (3b1b / ManimGL) Skill

Reference: https://github.com/3b1b/manim

## Important Distinction
This repository is **3b1b's ManimGL** (`pip install manimgl`), which uses OpenGL for fast interactive rendering. Do not mix `manimgl` imports (`from manimlib import *`) with Manim Community Edition (`from manim import *`) in the same environment.

## Installation & CLI
```bash
pip install manimgl
# Interactive OpenGL preview
manimgl scene.py SceneName
# Headless render to video file (-w writes MP4, -o opens output, --uhd / --hd)
manimgl scene.py SceneName -w --hd
```
System requirements: Python 3.10+, FFmpeg, OpenGL, and optional LaTeX for `Tex` / `TexText`.

## Core Patterns
```python
from manimlib import *

class DemoScene(Scene):
    def construct(self):
        axes = Axes((-3, 3), (-2, 2))
        graph = axes.get_graph(lambda x: np.sin(x), color=BLUE)
        label = Tex(r"f(x) = \sin(x)").to_corner(UL)
        self.play(ShowCreation(axes), Write(label))
        self.play(ShowCreation(graph), run_time=2)
        self.wait(1)
```

## Best Practices
- Use `VGroup` for grouping vector objects and `.arrange(DOWN, buff=0.4)` for clean layouts.
- Use `TransformMatchingTex` for smooth algebraic rearrangements.
- Use `ValueTracker` + `always_redraw` for continuously parameterized animations.
- For vertical 9:16 Shorts/Reels, configure custom aspect ratio in `custom_config.yml` (`camera_resolutions` / `frame_width`, `frame_height`).

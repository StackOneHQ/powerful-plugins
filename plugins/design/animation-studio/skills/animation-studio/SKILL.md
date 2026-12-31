---
name: animation-studio
description: Create web animations, interactive visuals and short videos with the Web Animations API, Motion, anime.js and Remotion. Use for animation, motion, transitions, scroll effects, hover and micro-interactions, SVG path drawing, idle motion on graphs, and animated explainers or product videos. Picks the lightest library that does the job and routes to specialist agents.
metadata:
  tags: animation, motion, animejs, remotion, waapi, video, 3d, webgl
  optional_skills:
    - remotion-best-practices
---

Route teaching a concept or mechanism in a narrated video to `educational-explainer`. Route explaining a system, process or mechanism through inspection, a worked example, controls or comparisons to `explain-machine`; detailed exploded drawings use its `exploded-machine` Inspect recipe.

Requests such as "make it move", "animate this", "add motion", "floating" and "parallax" belong here too.

> **Design tokens**: use the project's own design tokens or brand guidelines for colour, spacing,
> radius and motion curves. If the project has none, choose a readable neutral treatment. The values
> in this skill are defaults for timing and easing, not a brand.

## Decision Matrix: which library?

| Signal | Library | Why |
|--------|---------|-----|
| Sequenced reveal in a vanilla `<script>` (fade, stagger, typewriter, spring pop) | **Web Animations API** (`element.animate`) | Zero bytes, same easing curves, runs on the compositor. A Motion-based reveal can usually be rewritten in WAAPI at parity; verify it frame by frame |
| React component + hover/scroll/layout | **Motion** (`motion`) | Declarative React API, spring physics. If the component is a hydrated island, hydrate it on visibility rather than on load |
| SVG path draw, morphing, complex timeline | **anime.js** (`animejs`) | Vanilla JS, no React needed, works in plain `<script>` tags |
| Staggered effects without a React island | **WAAPI first, anime.js if you need a timeline object** | A stagger is a delay per element; WAAPI does that with no library |
| Video output (MP4/WebM), social clips | **Remotion** | Rendered video; hand off to the `video-creator` agent |
| Simple fade-in on scroll, basic stagger | **CSS** | If the project already has a CSS reveal system, use it. Otherwise one IntersectionObserver toggling a class is enough. Zero or near-zero JS |
| React enter/exit animations (conditional render) | **Motion** | `AnimatePresence` handles mount/unmount transitions |
| Canvas/WebGL 3D scenes in video | **Remotion + Three.js** | 3D in rendered video, no cost to a live page |
| Data-driven 3D on a live page (points, graphs, constellations) | **Canvas 2D projection, no library** | A hand-written projection can place a few hundred points in 3D with a script of a few KB gzip |
| Interactive explanation of a system, process or mechanism | **`explain-machine` skill** (Inspect, Follow, Operate or Compare; SVG, HTML or Canvas when sufficient) | The learning question determines the representation and model. Use Three.js when volume or viewpoint helps explain the subject |
| Detailed scroll-driven exploded view | **`exploded-machine` skill**, the detailed Inspect recipe | Preserves Technical, Blueprint, Patent, Assembly manual, Graphite, Hologram, Clay and Realistic styles, plus Cutaway and X-ray |

**Default choice when unclear:** WAAPI for vanilla scripts, Motion for React components, anime.js only for SVG path work or a timeline you need to scrub.

### What each choice costs the page

Rough orders of magnitude, tree-shaken and gzipped. They move with every library version and bundler, so treat them as a guide to the ranking, not as figures to quote. In most bundlers, a library imported from a component's script ships with every page that renders the component, not once per site.

| Choice | Roughly what it adds to the page |
|--------|---------------------------------|
| Web Animations API | 0 KB |
| anime.js 4 (`animate`, `createTimeline`) | under 10 KB gzip |
| Motion in a vanilla script (`animate`, `inView`) | around 20 to 25 KB gzip |
| Motion for React on a page that ships no React yet | Motion plus React and ReactDOM, tens of KB gzip more |

Check your own build rather than trusting this table: run the production build, then read the chunk sizes it reports (or the files in its output directory) for the page you touched.

## Workflow

1. **Understand the target**: read the component or page code
2. **Pick the library**: use the decision matrix above
3. **Check existing animations**: don't conflict with a CSS reveal system or existing Motion code
4. **Dispatch to the right agent or skill** (in Codex, the four agents are reached through the
   `animation-studio-specialists` skill; where neither is available, follow the agent's file in
   `${CLAUDE_PLUGIN_ROOT}/agents/` directly):
   - Concept/brainstorming → `animation-ideator`
   - Motion component → `motion-creator`
   - anime.js or vanilla animation → `animejs-creator`
   - Marketing or product video → `video-creator`
   - Narrated educational video → `educational-explainer` skill
   - Interactive system, process or mechanism explanation → `explain-machine` skill
   - Detailed scroll-driven exploded drawing → `exploded-machine` skill (Inspect recipe)
5. **Verify**: check that `prefers-reduced-motion` is respected, on the production build as well as the dev server. Dev servers can differ from production in script loading and hydration timing, so build, then serve the output with a static server or the framework's preview command. When you replace or refactor an existing animation, prove parity frame by frame: capture the old and new versions at the same timestamps and compare them. The `browser-recorder` plugin in the powerful-plugins marketplace can record both runs

When you hand back, say which library you chose and why, the files you changed, and how reduced
motion (and parity, for a replacement) was checked. A few lines is enough.

This skill builds page animations and routes the rest. It does not itself write narrated lessons,
interactive explanations, exploded drawings or Remotion videos; those go to the skills and agents
above.

## Default Animation Language

These defaults suit a professional product. If the project defines motion tokens, use those instead.

### Timing
- UI elements: 200–600ms
- Page transitions: 300–500ms
- Stagger delay: 80–120ms between children
- Video scene transitions: up to 3s
- Never exceed 1s for interactive UI elements

### Easing
- **Motion**: `type: "spring"` with `visualDuration: 0.4, bounce: 0.15` (default)
- **anime.js**: `ease: cubicBezier(.4, 0, .2, 1)` (Material-inspired), with `cubicBezier` imported from `animejs`. v4 dropped the string form `'cubicBezier(...)'`: it warns and falls back to linear
- Avoid `linear` except for continuous loops (progress bars, spinners)
- Avoid aggressive bounce (> 0.3) unless the brand is deliberately playful

### Enter Patterns
- **Fade up** (default): `opacity: 0→1, translateY: 20px→0`
- **Scale in**: `opacity: 0→1, scale: 0.95→1`
- **Slide in**: `translateX: -20px→0, opacity: 0→1`

### Exit Patterns
- Only animate exit when element actually leaves the DOM
- Reverse of enter (fade down, scale out)
- Keep exit faster than enter (0.6× duration)

### Principles
- Always respect `prefers-reduced-motion` (disable transforms, keep opacity)
- Spring physics preferred over easing curves for React (Motion)
- Stagger children in lists and grids, up to about 6 items (see Anti-Patterns)
- No animation above the fold on initial page load unless the user asks for it (it delays the first paint of that content)
- Use CSS for simple cases; don't reach for JS when CSS works

## Motion: Quick Reference

```bash
pnpm add motion   # or the project's own package manager
```

```tsx
import { motion, AnimatePresence } from "motion/react"

// Scroll-triggered (the most common case)
<motion.div
  initial={{ opacity: 0, y: 20 }}
  whileInView={{ opacity: 1, y: 0 }}
  viewport={{ once: true, margin: "-50px" }}
  transition={{ type: "spring", visualDuration: 0.4, bounce: 0.15 }}
/>

// Stagger children via variants
const container = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.1 } },
}
const item = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0 },
}

<motion.ul variants={container} initial="hidden" whileInView="visible" viewport={{ once: true }}>
  {items.map(i => <motion.li key={i} variants={item} />)}
</motion.ul>

// Hover + tap
<motion.button whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }} />
```

**Framework integration**: `motion/react` needs React on the page.
- In a React app (Next.js, Vite, Remix and so on), import it straight into the component.
- In a framework that hydrates components selectively, the animated component is an island: hydrate it when it scrolls into view, not on load. In Astro, for example, that is `<AnimatedSection client:visible />` rather than `client:load`.
- Outside React (plain HTML, Vue, Svelte), use the framework-agnostic `animate` and `inView` exports from `motion`, the framework's own transition system, or the Web Animations API.

## anime.js: Quick Reference

```bash
pnpm add animejs   # or the project's own package manager
```

```js
import { animate, stagger, createTimeline, svg, cubicBezier } from 'animejs'

// Basic animation
animate('.card', {
  translateY: [20, 0],
  opacity: [0, 1],
  duration: 400,
  ease: cubicBezier(.4, 0, .2, 1),
  delay: stagger(100),
})

// SVG path drawing
animate(svg.createDrawable('path'), {
  draw: ['0 0', '0 1'],
  duration: 1500,
  ease: cubicBezier(.4, 0, .2, 1),
})

// Timeline
const tl = createTimeline({ defaults: { duration: 400, ease: cubicBezier(.4, 0, .2, 1) } })
tl.add('.title', { opacity: [0, 1], translateY: [20, 0] })
  .add('.subtitle', { opacity: [0, 1], translateY: [20, 0] }, '-=200')
  .add('.cards', { opacity: [0, 1], translateY: [20, 0], delay: stagger(100) }, '-=200')
```

**Integration**: anime.js runs anywhere a script can: a module script in plain HTML (with a bundler resolving the import), a component's mount hook (`onMounted` in Vue, `onMount` in Svelte), or a `<script>` in an Astro component. The same pattern in plain HTML:
```html
<section class="hero" data-hero>
  <h1>Title</h1>
</section>

<script type="module">
  import { animate } from 'animejs'

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        animate('[data-hero] h1', {
          translateY: [20, 0],
          opacity: [0, 1],
          duration: 400,
        })
        observer.unobserve(entry.target)
      }
    })
  })

  document.querySelectorAll('[data-hero]').forEach(el => observer.observe(el))
</script>
```

## Remotion: Delegation

For video creation, hand off to the `video-creator` agent:
1. It designs the scenes and the choreography
2. If the `remotion-best-practices` skill is installed, load it for composition structure, spring configs and audio
3. Brand colours, logo and messaging come from the project's brand guidelines; ask if there are none

## Before you build: show two to four options

For any visual decision with no obvious answer (how a meter fills, how a toggle is emphasised,
how a graph reads at rest), mock the options as one local HTML page (or an artifact, where the
host offers them) and let the person choose, before implementing one. Skip this when the user has
already said what they want, or asked you to just build it.

Run every option with the same data and content so they compare fairly. Showing options beats
describing them in prose, and both beat building one and defending it. A decision framed this
way usually settles in a single round.

Keep it cheap: one HTML file, the project's real tokens, two to four options, a one-line note on
what each costs to build. The `decision-artifacts` plugin in the powerful-plugins marketplace covers the comparison page
itself.

## Idle motion budget

Ambient motion is near-imperceptible or absent. Still until the visitor interacts is a good
default, and a very slight pulse is the most it should do: nothing ambient may compete with the
content.

- A breathing element moves very little. Treat roughly 10% in size and 15% in opacity as the
  upper end for ambient work, not a target, and give each element its own phase and pace so
  nothing pulses in unison.
- Run one `requestAnimationFrame` loop, gated three ways: only while the element is on screen
  (`IntersectionObserver`), stopped when the tab is hidden (`visibilitychange`), and never
  started under `prefers-reduced-motion`.
- Throttle that loop only when you have measured a reason to. Capping an expensive canvas at
  ~25fps is a real saving, and it is visible on anything that moves quickly, so it suits slow
  ambient motion and not pointer-driven motion. If the cost turns out to be layout or paint
  rather than the canvas, fix that instead of dropping frames.
- Take curves and durations from the project's design system rather than inventing them. If it
  has none, make hover asymmetric: a slightly springy enter and a plainer, calmer exit. Suggested
  starting values: `350ms cubic-bezier(0.34, 1.56, 0.64, 1)` for a hover enter, `300ms ease` for
  the exit, about `80ms` for a press, `120ms ease` for a state change, and
  `cubic-bezier(.4, 0, .2, 1)` for a content reveal. Tune them to the brand.
- Under reduced motion, place the final state immediately. Never just run the animation faster.
  This is the one case that overrides "disable transforms, keep opacity" in Principles above:
  that rule is for a one-shot reveal, where the fade still communicates something. An ambient
  loop has no final state to arrive at, so a pulsing opacity is the same distraction as a
  pulsing size. Stop it entirely.
- `prefers-reduced-motion` is a setting the visitor can change mid-session, so subscribe to it
  (`matchMedia(...).addEventListener('change', ...)`) rather than reading it once at startup.
- Keep a reference to whatever tears the loop down (an `AbortController` works well for the
  observers and listeners). In a component framework, abort it from the unmount hook (`useEffect`
  cleanup, `onUnmounted`, `onDestroy`). Don't rely on a router's navigation events alone: some
  only fire in certain modes. In Astro, for example, `astro:before-swap` and `astro:page-load`
  only fire when View Transitions are enabled.

## Motion must not move the page

Anything that plays, fills or reveals inside a page section must not change that section's
height while it runs. A demo that grows pushes everything below it down, and the defect is
invisible in a screenshot.

Reserve the space (a fixed height or an `aspect-ratio`), scroll the overflow inside a fixed row,
and prove it by sampling the wrapper's height across a full run rather than trusting it.
`contain: size` also stops the growth, but the element then ignores its content when sizing, so
it needs an explicit height or it collapses to zero.

## Canvas and touch

- **Redraw right after a resize.** Setting a canvas's `width` or `height` clears it, so draw in the
  same callback instead of waiting for a loop that may be paused.
- **Follow the pixel density, not only the size.** Browser zoom on a fixed-size canvas, or a move to
  another display, changes `devicePixelRatio` and leaves the CSS size alone, so a default
  `ResizeObserver` doesn't fire and the canvas stays blurry. (One that observes
  `device-pixel-content-box` does, where the browser supports it.) A resolution query reports it, but
  in Safari it misses page zoom, so check on window `resize` too. A query matches one density: arm a
  new one each time.

  ```js
  const events = new AbortController(); // call events.abort() on teardown
  let density = devicePixelRatio, query;
  const check = () => {
    if (devicePixelRatio === density) return;
    density = devicePixelRatio;
    arm(); resize(); draw();
  };
  const arm = () => {
    query?.removeEventListener('change', check);
    query = matchMedia(`(resolution: ${density}dppx)`);
    query.addEventListener('change', check, { signal: events.signal });
  };
  arm();
  addEventListener('resize', check, { signal: events.signal });
  ```

  If `draw` skips what hasn't changed, or stamps cached sprites, reset both here: the canvas is empty
  and its scale is new. Test with real browser zoom, and look at what is drawn, not only at the
  canvas size. DevTools and CDP device emulation can change `devicePixelRatio` without firing the
  query, so a working fix can look broken there.
- **Let the page scroll under a finger.** `touch-action: manipulation` on tap controls stops quick
  taps zooming the page; `pan-y pinch-zoom` on a surface dragged sideways keeps vertical scrolling
  and pinch zoom; `none` only on a small handle.
- **Keep hold of a drag.** Call `setPointerCapture` once the pointer has moved about 5px, so buttons
  inside the surface still get their taps. Until then, drop the press if a move arrives with
  `event.buttons` at 0: the release happened outside. End the drag on `pointercancel` as well as
  `pointerup`.
- **Put controls below the visual**, so a hand on a slider doesn't cover what it changes.

## Explainer figures wait for the reader

A figure that explains a process step by step shows its first step and stays still until the reader
presses play, and lets them pause and go back: they are reading the text beside it. Under
reduced motion, open on the finished figure and let the controls move between steps without
animating. Demo clips, product demos and figures driven by the scroll position are exempt.

Before handing over an interactive figure, check that it still reads under colour-blind, blurred and
low-contrast vision (DevTools Rendering panel, or CDP `Emulation.setEmulatedVisionDeficiency` with
`deuteranopia`, `achromatopsia`, `blurredVision` and `reducedContrast`), and that the accessibility
tree names each control and states the result.

## Anti-Patterns

- **Don't animate everything**: pick 2-3 key elements per section
- **Don't mix Motion and CSS transitions on the same property**: pick one
- **Don't hydrate an animated island on load**: in a partial-hydration framework, hydrate it when it becomes visible (in Astro, `client:visible` rather than `client:load`)
- **Don't fight an existing CSS reveal system**: if CSS handles it, stop
- **Don't use anime.js inside React components**: use Motion for React
- **Don't add Three.js or a WebGL layer to a live page by default**: use Remotion for 3D in videos and Canvas 2D projection for data. In `explain-machine`, use WebGL when real volume, occlusion or viewpoint teaches the mechanism, with a readable non-WebGL fallback. The Clay and Realistic styles of `exploded-machine` retain their 2D Technical fallback
- **Don't import Motion or anime.js into a vanilla `<script>` for fades and staggers**: that is a Web Animations API job, and the library ships on every page that renders the component
- **Don't stagger more than 6 items**: after 6 it feels slow, not smooth

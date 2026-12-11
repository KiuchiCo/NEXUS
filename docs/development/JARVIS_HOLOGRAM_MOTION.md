# J.A.R.V.I.S. Hologram Motion Reference

## Visual target

Use `Interface Reference Images/10-JARVIS-Speaking-Hologram.png` as the still-state reference: a suspended amber, translucent sphere made from dense circuitry, orbit lines, sparks and a bright central node. Keep the sphere as the focal point of the Command Centre. It should read as a layered holographic instrument, not a face or talking-head avatar.

## What the film language supports

The *Iron Man* holograms behave as responsive 3D interfaces. In *Iron Man 2*, JARVIS maps and builds a wireframe, then rotates, manipulates and highlights its parts in response to Tony's spoken and gestural instructions. The film's interaction is tightly cued: visual changes correspond to the actor's instruction or gesture, and attention is directed to the relevant part of the hologram. This is a stronger reference than making the whole sphere spin rapidly all the time. See the interaction analysis in [Livingstone's thesis](https://kar.kent.ac.uk/89684/1/249livingstone2021phdfinal.pdf#page=97).

The original HUD work also treated motion as choreographed design. The Iron Man 2 HUD artwork was animated and mapped onto a sphere to give it curvature, according to the artists' production account at [Maxon](https://www.maxon.net/de/article/the-making-of-iron-man-2).

The film sources do not establish that JARVIS's sphere literally lip-syncs or changes its rotation in proportion to voice loudness. Audio-reactive pulsing is therefore a product interaction inspired by the films, not a claim about a specific on-screen effect.

## Dashboard behavior to build

- **Idle:** keep a low-energy amber shimmer, slow independent drift in a few orbital layers, occasional tiny particle glints, and a steady central core. Motion should be visible but quiet.
- **Listening:** gently brighten the outer scan ring and let a scan sweep pass around the sphere. Do not use speech-output pulsing while the user is talking.
- **Thinking:** gather a few particles toward the core, rotate the fine circuitry slightly faster, then settle when a response is ready.
- **Speaking:** pulse the core and nearby circuit brightness from the actual TTS audio level; let the outer rings respond more subtly. Add a small, non-uniform rotation and occasional data glints. Ease in and out with speech onset and completion. Keep rotation restrained so the sphere remains legible.
- **After speech:** return smoothly to idle; do not freeze on an arbitrary frame.

Use the Fish Audio output stream as the source for speaking state and, when available, a smoothed amplitude envelope. Do not infer that speech is playing merely because text has arrived. Keep the existing reduced-motion preference respected and ensure the static artwork remains understandable without animation.

## Current implementation status

The `Hologram` canvas in `frontend/src/components/Hud.tsx` keeps its existing orbital geometry. Fish Audio playback now publishes its actual audio level; the matching agent hologram makes a small level-reactive rotation and glow only while playback is active. Reduced-motion preferences suppress those changes. The conversation UI offers explicit Read aloud and Stop controls, with a separate opt-in for automatically speaking new replies. The supplied references remain the visual guide.

Research note: the source material supports responsive, command-driven orbital interfaces, but does not establish literal lip-sync or rotation tied to loudness. Audio-reactive movement here is a product interpretation inspired by the visual language, not a claim about a canonical film effect.

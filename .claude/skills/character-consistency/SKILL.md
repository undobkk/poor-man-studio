---
name: character-consistency
description: >-
  Preserve character identity when generating or editing images, storyboard panels,
  named-character scenes, or continuing an image series. Use on image-generation
  requests (including "image gen", "render this", "continue panels", "same character",
  and "fix consistency") to check whether characters need reference locking before
  generating. Uses actual character sheets, sequential visual review, and Jev when
  available. If the requested image contains no recurring or reference-based character,
  hand off immediately to the normal image workflow without character reviews.
---

# Character consistency

Keep the user's characters recognizable across new images while allowing the requested
pose, expression, lighting and action. This skill adds identity control to the available
image-generation workflow; it does not supply a model or browser by itself.

## Trigger and scope

- Apply before generating/editing a reference-based or recurring character, including
  terse follow-ups such as "continue 31,32" in an established storyboard context.
- Resolve the requested panel, cast and action from current files, not conversation memory.
  Only visible characters need attachments; an offscreen eyeline target does not need to
  be inserted into the shot. Do not add the entire cast just because the user says "all".
- If no reference-based character is involved, return to the ordinary generation workflow.
- Follow the user's chosen generation route. In this project, use the installed
  **gpt-image-web-ui** skill unless the user or higher-priority instructions select another
  available route. Read that skill for upload/poll/download and browser rules. Never silently
  replace a browser/subscription workflow with paid API usage. Report the actual route and
  generation count; do not infer billing from a tool name or claim usage numbers not returned.

## 1. Establish reference authority

Inspect the actual images before writing the prompt. Find each visible character's
turnaround, approved hero/model image, relevant detail close-up and scale guidance.
Read only relevant assets; do not load an entire character library.

Default priority: explicit user-selected design > approved turnaround > hero/material
reference > existing generated scene. An earlier scene controls staging and continuity,
not identity when its design is known to be wrong. If references contain conflicting
variants, use the stated canonical variant; ask one focused question only if unresolved.
Do not average incompatible designs.

Build a compact per-character record:
- source paths and variant authority;
- silhouette/anatomy and face/eyes;
- hair, markings, costume construction, props, materials and colors;
- identity features to preserve versus expression/pose changes allowed;
- hidden or uncertain features, without inventing details.

Discover the project's character sheets on disk rather than assuming any characters exist.

## 2. Attach and compose

Attach a turnaround for EVERY visible recurring character on every new generation;
text descriptions do not replace image references. Include hero/detail images when they
add useful evidence. For a continuation, include the preceding corrected scene as the
camera/environment/continuity reference.

Number each attachment and state its role and conflict priority. Check the actual backend's
reference limit. Prioritize all cast turnarounds and the continuity anchor before optional
hero/detail images. If required references exceed the limit, use a backend-supported
reference-sheet arrangement or staged editing that retains all identities; disclose the
arrangement. Never silently omit a character or claim an attachment arrived without evidence.
For a web workflow, verify uploaded thumbnails and images in the sent message. For a tool,
verify the actual reference arguments are accepted; paths mentioned in prose are insufficient.

Use labeled blocks:
Intended use → Scene → Subject → Action → Composition → Light → Style → Mood → Constraints.
Describe the visible cues carrying the mood. Keep the project's style text verbatim where
provided. Preserve an existing board's aspect ratio and time of day; use project defaults
only when those are unspecified. Nighttime staging may use neutral-white character fill;
do not turn an established night into daylight.

Keep anatomy faithful: a hoof is not a hand, a leaf does not gain a face without approval,
and a snail's eye caps do not become generic white cartoon eyeballs. Express actions using
the character's actual anatomy; disclose a necessary adaptation of an existing bad panel.
Keep numerical body proportions OUT of generation prompts. Preserve reference standing
height, leg length and build. Use qualitative relative scale between different characters;
do not force different species to share eye-lines. Numeric measurements belong in QC only.

For edits, state BOTH the exact change and the preserve list. For successive panels, retain
camera, background landmarks, prop locations, character scale and direction, changing only
the action. "Preserve exactly" is an instruction to the generator, not proof it succeeded.

## 3. Inspect and review — one question at a time

Save and inspect each result before another generation. Default to one candidate per shot;
no speculative variations or repeated prompts without a concrete observed defect.

The executing Claude agent may inspect images directly; do NOT launch another Claude just
because this skill says "Claude review". If a different agent is running this workflow and
Claude is available/authorized, use a bounded read-only visual review. Do not fake a Claude
result if authentication or tools fail. Read [review procedure](references/review.md).

For each visible character, ask one narrow question and wait for its answer before asking
the next. Check against the actual authoritative images, not merely the prompt. Inspect
relevant full-resolution regions where needed. Distinguish design differences from expression,
lighting, perspective, compression, low source resolution and occlusion. Hidden is unknown,
not a failure. Confident language from a reviewer is not pixel evidence.

Verify disputed claims yourself against the images. Exclude unsupported claims from decisions,
but retain the raw review and document the disagreement. Never invent a "98% match" or treat
a model's probability/confidence as measured image similarity. Text-only Jev cannot validate
pixels; supply observations and use it only for typed decisions about those observations.

Use Jev when available in this workflow: read the installed **jev-creative** and **typesafe-ai**
skills and current TypeSafe docs before integration; reuse existing clients. Send ONE narrow
question per request, sequentially, even if a general integration guide recommends batching.
Include none/unknown alternatives. If unavailable, report that and finish the authorized image
work using explicit visual review rather than pretending Jev ran.

Measurements: define the view, coordinate origin, alpha/background threshold, crop and whether
height includes hats/flowers. Separate deterministic measurements from estimated landmarks.
An adult head-count script may misread transparency, merged sheets, flowers, or nonhuman
anatomy; reject invalid outputs. Never apply an adult human canon to a childlike sprite or animal.
Silhouette width includes pose and is not an anatomical width measurement.

## 4. Correct, deliver, and update requested artifacts

Correct the highest-impact supported design error with one targeted edit, then inspect the
changed feature and protected strengths. Default to at most one correction per shot; if a
material failure remains, report it and choose a concrete next step rather than looping blindly.
Respect any user-provided iteration/budget limit. This limit is not permission to label a failed
result consistent. More corrections require evidence of benefit and existing task authorization.

Save versioned outputs and exact prompts; retain reference mappings and concise review evidence.
Do not overwrite approved references with generated interpretations. In this project, generated
images and review logs go under output/ unless the user chooses another destination.

When asked to update a storyboard, re-read its current HTML after generation, replace only the
requested panel image sources, retain original images, and verify each new source exists and
resolves. Preserve other agents' changes; do not overwrite the whole board from a stale copy.
If the user asks to "update panel 33 too" and a corrected saved version already exists, link it
without regenerating unless a new edit was requested. Do not claim browser visual verification
when only source-link/file checks were performed.

Return the generated file paths and requested board path, actual generation count/method,
and any material remaining mismatch. Confirm paths on disk immediately before delivering.
A reference-assisted result is not a successful text-only identity test or a guarantee of future
cross-pose consistency.

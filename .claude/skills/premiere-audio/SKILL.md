---
name: premiere-audio
description: Generate SFX, background music (BGM) or voice-over lines with the ElevenLabs API and drop them straight into the user's Adobe Premiere Pro sequence at a given timecode and audio track, via the Premiere Pro MCP. Use whenever the user is editing in Premiere and asks for a sound — "swoosh at 00:00:38:09", "regen bgm more dramatic on A6", "knock knock and a yell at 14:21", "epic drum fill here", "add a voice line", "sfx", "bgm", "music bed", "make it longer, I'll trim it" — or wants any clip, audio or title placed, swapped or checked in a Premiere timeline, even if they don't name ElevenLabs or the MCP.
---

# premiere-audio

Generate audio with ElevenLabs → fit it to the slot with ffmpeg → place it on the user's own Premiere
sequence at the timecode and track they named. ElevenLabs and the Premiere MCP are optional extras after the video
is cut, so check the setup before the first request.

## One-time setup (check, ask the user only for what's missing)

1. **ElevenLabs key**: `python3 .claude/skills/premiere-audio/scripts/el.py voices` lists voices if the
   key works. If not, ask the user to save it without pasting it into chat:
   ```
   ! mkdir -p ~/.config/elevenlabs && read -s "k?key: " && echo "$k" > ~/.config/elevenlabs/key && chmod 600 ~/.config/elevenlabs/key
   ```
   (`$ELEVENLABS_API_KEY` also works.) Never put the key in the repo or a project `.env`.
   **Fallback: Magnific.** ElevenLabs is the default. Use Magnific's audio nodes (e.g. Voiceover) on
   `$MAGNIFIC_PROFILE` only when the user has no ElevenLabs key or ElevenLabs fails (quota, outage).
   Download the result to `output/<project>/audio/`, then continue from step 3 (fit) as usual, and
   say in the report that the take came from Magnific.
2. **Premiere Pro MCP** (https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP): the Premiere tools
   (`import_media`, `add_to_timeline`, …) must be loaded. If they aren't, point the user to the README
   section "Sound in Premiere (optional)". Then run `verify_premiere_connection` (read-only).
3. **Bridge temp dir must match on both sides.** The MCP server writes commands to its
   `PREMIERE_TEMP_DIR` (default `/tmp/premiere-mcp-bridge`); the MCP Bridge panel inside Premiere reads
   from its own Temp Directory setting. If every call times out and command files pile up in the server's
   folder, the two differ: have the user open the panel → CONFIGURATION → set Temp Directory to the
   server's `PREMIERE_TEMP_DIR` → Save Configuration.

## Per request

### 1. Read the slot

- Work **in the user's own sequence** (`get_active_sequence`). Never import a new XML sequence.
- Timecode `HH:MM:SS:FF` → seconds = `H*3600 + M*60 + S + FF/fps` (fps from `get_sequence_settings`;
  `00:00:38:09` at 24 fps = 38.375).
- Track "A6" = audio `trackIndex: 5` (0-based). `list_sequence_tracks` before and after every change.
- Slot length = from the timecode to the next cut or the end the user named. Ask only if it can't be
  read off the timeline.

### 2. Generate 2–4 takes

```bash
EL=.claude/skills/premiere-audio/scripts/el.py
D=output/<project>/audio            # all generated audio goes under output/
python3 $EL sfx "short dramatic cinematic swoosh, deep whoosh, ends clean" $D/sfx/swoosh.mp3 --seconds 1.5 --takes 3
python3 $EL music "ominous orchestral tension bed, low strings, slow pulse, 80 bpm" $D/music/bed.mp3 --ms 10000 --takes 2
python3 $EL tts <voice_id> "[whispers] Not yet... [sighs] not like this." $D/vo/line.mp3 --takes 2
```

- **SFX** (`/v1/sound-generation`, `eleven_text_to_sound_v2`): 0.5–30 s, ~40 credits/s. Write audio
  words: impact, whoosh, braam, riser, one-shot, close mic, "no reverb tail". Ask for a bit longer than the
  slot and trim; when the user says "longer, I'll trim it", generate 5 s+.
- **BGM** (`/v1/music`, `music_v2_5`): instrumental by default (`--vocals` to allow singing). For exact
  section timing write a plan and pass `--plan plan.json`:
  `{"chunks":[{"text":"[Build]","duration_ms":4000,"positive_styles":["..."],"negative_styles":["vocals"]}, ...]}`
  (3000–120000 ms per chunk; the first chunk sets genre and tone).
- **Voice** (`/v1/text-to-speech`, `eleven_v4`; audio tags like `[whispers] [sighs] [laughs] [excited]`
  work, SSML breaks don't — use `...` for pauses). Find voices with `el.py voices <search>`.
- **Check each take before offering it:** `el.py stt take.mp3` for voice lines (did it say the line?) and
  for SFX that must not contain speech; listen-proxy the rest with
  `ffmpeg -i take.mp3 -af volumedetect -f null -` (peak/mean) and duration (`ffprobe`). Pick the best,
  say why in one line, keep the others on disk.

### 3. Fit to the slot (never time-stretch voice)

```bash
ffmpeg -nostdin -y -i take.mp3 -af "atrim=0:<len>,asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.01,afade=t=out:st=<len-0.2>:d=0.2,volume=<dB>dB,alimiter=limit=0.89:level=false" -c:a pcm_s24le fit.wav
```

- 48 kHz 24-bit WAV, exact slot length. Skip silence at the head with `atrim=start=<s>` if the take
  starts late. Layer two takes (e.g. swoosh + sub hit) with `amix=inputs=2:normalize=0` and `adelay`.
- Give every revision a new filename (`-v2`, `-v3`); Premiere caches media by path.

### 4. Place it

1. `import_media` the WAV (optionally into a bin, `binName`).
2. `add_to_timeline` with `sequenceId`, `projectItemId`, `trackIndex`, `time` (seconds),
   `insertMode: "overwrite"`. Need a free track? `add_track trackType:"audio"`.
3. Verify: `list_sequence_tracks` shows the clip at the right start and length on that track. Tell the
   user the file path, the track and the timecode.

## Bridge quirks (Premiere 2025, CEP panel)

- **`replace_clip` — never use.** It drops the whole source clip in and overwrites the next clip on the
  track; undo takes two steps.
- **`trim_clip` reports success and changes nothing.** Trim with ffmpeg instead and re-place.
- **Swapping a clip:** ffmpeg-cut the exact window to its own file, import it, `add_to_timeline` straight
  into the gap at the exact length. A razored-then-moved piece of a fresh import can sit in the slot with
  correct properties and render nothing.
- **`export_frame` can be stale** (it appends `.png` itself). Confirm with `set_playhead_position` plus a
  screenshot of the timeline / Program monitor, not one source alone.
- **Titles:** `add_text_overlay` with a .mogrt places the graphic but can't set its text. Render each
  title as a transparent PNG (Pillow `alpha_composite`, not `paste` with a mask, which greys white text) →
  ffmpeg ProRes 4444 `yuva444p10le` .mov of the exact frame count → import → its own top video track.

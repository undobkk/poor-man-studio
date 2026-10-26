---
name: line-media-download
description: Save photos and videos from a LINE chat to disk by driving the LINE desktop app (LINE.app on this Mac) with computer-use — open the chat, open its Photos & Videos album, select, Save into ./line-media/<chat>/<date>/. Use whenever the user asks to download, save, pull, export or grab media, photos, pictures, images, videos or files from LINE, a LINE chat, or a LINE group — even if they just say "get the pics from the <name> group".
---

# LINE media download (on demand)

LINE's on-disk cache is encrypted (`.eimg` under
`~/Library/Group Containers/VUTU7AKEUR.jp.naver.line.mac/Real/Library/Data/Caches`), so don't
try to read media from disk. The only route is LINE's own **Save** in the desktop app.

## Inputs

- **Chat name**: the user names it every time. Ask if they haven't.
- **What to save**: everything in the album unless the user gives a date range or a count.
- **Destination**: `<project>/line-media/<chat-slug>/<YYYY-MM-DD>/`
  (slug = lowercase, spaces → `-`; date = today). `line-media/` is gitignored.

## Flow

1. `mkdir -p` the destination folder first, so the save panel can go straight to it.
2. Load the computer-use tools (one ToolSearch, query `computer-use`), then `request_access`
   for **LINE** (add **Finder** only if the save panel needs it). LINE gets the `full` tier.
3. `open_application` LINE → screenshot. If it shows a login, PIN or "verify on your phone"
   screen, **stop and ask the user** to do it.
4. Use the sidebar search to find the chat by name, then open it. The chat's full name may be
   longer than what the user typed ("happitat" was **vdo clip happitat**). Use the real name for the slug.
5. **Fast path: save each photo group from the chat itself** (verified 2026-10-07, Thai UI):
   - Zoom the chat window (double-click its title bar). Click an empty area of the message pane,
     then press **PageUp** to scroll. The scroll wheel barely moves it.
   - Go to the top of the range. Under each photo-group message sits
     `บันทึก | บันทึกเป็น... | แชร์ | ส่งไปยัง Keep Memo`. Click **บันทึกเป็น...** (Save as) and a folder
     picker opens. The first time, Cmd+Shift+G to the destination; after that it remembers. Click
     **Open** and the whole group (~10 photos) saves at once.
   - When it's saved, the links change to `เปิดโฟลเดอร์ | …` (Open folder). Then PageDown ×2 to the next group.
   - Videos are their own messages with a play icon and duration. Skip them if the user asked for photos only.
   - A group that was already partly saved writes `name(1).jpg` copies. Afterwards, delete any
     `X(1).jpg` where `X.jpg` exists: same pixels, only 32 bytes of metadata differ.
6. Slow path (single items only): the album is at chat menu ⋮ → **รูป & วิดีโอ** (Photos & Videos). It
   has no multi-select and no right-click menu. Click an item to open the viewer; its download button
   opens a save panel. The full image takes 2–4 s to load, and the save panel up to 3.5 s to appear.
   If you click before then, you hit the previous item. On an item that's already saved, the button
   turns into a folder icon that opens Finder.
7. Save panels remember the last folder, so only the first save needs the Cmd+Shift+G path.
8. Wait for the download with a Monitor until-loop on the folder's file count, which exits once
   the count stops growing between checks. Never use fixed sleeps.
9. `ls` the folder, run `file` on the files (expect JPEG/PNG/HEIC/MP4/MOV), then reply with the
   folder path and **every file's full absolute path, one per line, bare** (see CLAUDE.md).

## Rules

- Take a screenshot after every click, before the next one. LINE's layout shifts.
- **Read-only in LINE**: never send a message, react, forward, delete or leave a chat.
- If a menu label differs from the ones above, follow what's on screen and update this file
  with the real label afterwards.
- Video items may only save once downloaded inside LINE. If the count comes up short, say so
  and list what's missing. Don't report success.

# Story Machine landing media map

The public page is `/story-machine/`. Its media controls are available only to the two allowlisted admin accounts at `/admin`. The admin page follows the same order as the landing page. Landing media records are stored in `landing_media_slots`; files are stored in GCS. The browser-only demo saves uploads in IndexedDB on the same origin.

| Page area | Admin placement | Slot | Recommended media |
| --- | --- | --- | --- |
| Hero atmosphere | Hero atmosphere | `landing_hero_background` | Wide image or quiet loop; keep headline legible |
| Hero side video cards | Hero side videos panel in Video history and Landing sections, Video history → Add to landing section, or Video library upload | `landing_hero_left_1`, `landing_hero_left_2`, `landing_hero_right_1`, `landing_hero_right_2` | 9:16 video (10s auto-loop) or image |
| Hero featured clip | Featured vertical video | `landing_hero_clip` | Real 9:16 video; MP4, MOV or WebM only |
| Moving thumbnail strip | Thumbnail 1 through 6 | `landing_thumbnail_1` through `landing_thumbnail_6` | Six portrait images, 9:16 |
| Product workspace, visual direction | Visual direction swatch | `screening_side` | Square image or quiet loop |
| Product workspace, finished output | Finished short example | `screening_feature` | 9:16 finished video, or a poster image |
| Clip type tabs | Nine named Learn, Story and Engage images | `collection_{learn,story,engage}_{1,2,3}` | 4:3 images |
| Selected films below the thumbnail strip | Clip library → Landing reel | `showcase_clips.landing_visible` | Finished video with optional poster |

The legacy `landing_hero_machine` slot is retained for existing records but is no longer rendered in the hero or offered as an admin placement. The hero now uses the dedicated `landing_hero_clip` video-only slot. The legacy `screening_side` and `screening_feature` slot names are retained so existing uploads keep working. Their visible destinations are now the visual direction swatch and finished output in the product workspace. The six thumbnails remain individually ordered. A missing upload uses the built-in visual. Removing an upload restores that visual without touching other placements.

The curated video reel uses the existing `showcase_clips` controls. Admin can upload a finished clip or assign a completed user job, then mark it **Landing reel**. Uploaded clip posters and the clip type images have separate roles; a static image does not pretend to be a playable video.

The Admin media map at `/admin` now links directly to each upload group in public page order: hero, moving thumbnails, product preview, clip types, and real films. Each upload card shows whether its own slot is using the built-in visual or an uploaded file, a preview of that visual, and a **View on landing** link. Clip type links select the matching public tab before scrolling to it. The render worker controls sit after the media and finished-job controls, so they do not interrupt the landing media workflow.

Migration `0012_editorial_landing_media.sql` adds the new hero illustration and clip type slots. Do not use these controls against a database until the migration is applied through the existing release process. No deployment is part of this change.

## Generated default image

`story-machine/assets/clip-type-contact-sheet.png` was created with the built-in image generation tool. The prompt was:

> Create a rigorously aligned 3 × 3 grid of nine equal, self-contained 4:3 visual scenes for a premium animated-short creation landing page. Row 1: atmospheric planet explainer, ancient stone observatory at dawn, aerial winding river and terrain. Row 2: paper boat crossing a flooded city street, red thread winding through a dark museum, empty stairwell with an impossible shadow. Row 3: geometric missing-shape puzzle, gravity-defying floating ocean above a city, building split between old industrial facade and green architecture. Make these highly polished frame stills from sophisticated motion graphics, with cinematic 3D, layered paper and diagrammatic detail, clear silhouettes, varied camera angles and intentional lighting. Use warm bone, deep ink and slate blue with small acid-lime highlights. No people, characters, text, logos, UI or watermark. No gutters or borders.


## Public-site collage refresh and shared content assets

The public marketing identity is being unified around the purple collage system: torn-paper white panels, black condensed display type, acid-lime accents, hand-drawn annotations, and vertical video examples. The main Story Machine page receives its own final stylesheet; public SEO/product pages, guides, editorial pages and policy pages receive the shared final stylesheet during the frontend build. The creator dashboard styles are not part of this public theme.

The frontend build runs `scripts/prepare-public-media.mjs`. It scans static public HTML for images in `/seo-assets/` and `/clip-types/`, assigns stable `asset_*` slot IDs, writes `/site-media-manifest.json`, adds the media replacement hook, and injects the configured API base. A single uploaded replacement for a shared source image updates every public page using that source. The same manifest and upload interface accepts video files; when a video is assigned to an image placement, the public media hook swaps the image element for a muted, looping, inline video element.

The owner console at `/admin` is now rendered in a separate shell and does not reuse the creator dashboard navigation or layout. Its Public page assets section reads the generated manifest and uses the existing authenticated landing-media API and GCS storage. Existing landing hero, six thumbnail, collection, curated video, completed-job, worker-fleet, and voice-preview controls remain available in the owner console.

Migration `0013_public_media_asset_slots.sql` relaxes the slot constraint to allow validated `asset_*` keys while preserving the existing landing slots. Apply migrations through the normal release process before enabling the new upload slots in production.


## Full public media coverage

The shared public media manifest now scans every public static HTML page generated under `dist`, not only images under the SEO and clip-type folders. It discovers local `img` and `video` sources, responsive image candidates in `srcset`, `picture` and video `source` elements, video poster frames, and inline CSS background images. Relative media paths are normalized against the page URL, so an image in a nested guide resolves to its actual public root path in both the manifest and admin preview.

Each placement receives a stable role-aware `asset_*` slot. Repeated use of the same source image shares one upload slot across pages. Poster, responsive-image and background slots accept images only; image and video content slots can be replaced with either image or video. The public runtime updates the relevant image, video, picture source, video poster or inline background when an admin replacement exists. Built-in assets remain the fallback when no upload exists or the media API is unavailable.

The owner console lists every discovered placement, its role, default media type, pages using it, current preview and upload/restore actions. The static app entry page is intentionally excluded from the scanner so the logged-in creator application is not rewritten. The separate Story Machine page retains its existing dedicated hero, thumbnail, clip-type and showcase media controls.


## Media replacement history and page previews

Public asset placements can now be filtered by exact public page or searched by title, slot and page path. Each placement links directly to the public page in a new tab. The owner console also exposes up to 30 prior revisions per slot, including their preview, title and replacement timestamp. Restoring a prior revision makes it live again and preserves the displaced current upload as another revision.

Migration `0014_landing_media_revisions.sql` creates the revision history table. Existing uploads are not backfilled: history starts recording when a replacement or removal happens after this migration is applied. Old media objects are retained while referenced by history so an administrator can restore them. Apply the migration through the normal release process before using history or deploying the updated API.

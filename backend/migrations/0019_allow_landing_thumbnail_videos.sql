BEGIN;

-- Moving strip cards (landing_thumbnail_1..6) now play auto-looping 9:16 videos
-- placed directly from Admin Video History (or fallback images).
ALTER TABLE landing_media_slots
  DROP CONSTRAINT IF EXISTS landing_thumbnail_image_only;

COMMIT;

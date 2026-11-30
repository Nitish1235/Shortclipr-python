BEGIN;

CREATE TABLE IF NOT EXISTS video_format_prompts (
    format_id text PRIMARY KEY,
    aesthetic_direction text NOT NULL DEFAULT '',
    story_prompt_addon text NOT NULL DEFAULT '',
    coder_prompt_addon text NOT NULL DEFAULT '',
    updated_by text,
    updated_at timestamptz NOT NULL DEFAULT now()
);

COMMIT;

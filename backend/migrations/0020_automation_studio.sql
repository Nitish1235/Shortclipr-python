BEGIN;

-- Five independently configured 2D content channels, scheduler state,
-- generation history, and isolated Instagram / YouTube publishing.

CREATE TABLE IF NOT EXISTS automation_scheduler_state (
    id smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    interval_minutes integer NOT NULL DEFAULT 150 CHECK (interval_minutes BETWEEN 15 AND 1440),
    paused boolean NOT NULL DEFAULT false,
    next_run_at timestamptz NOT NULL DEFAULT now(),
    last_run_at timestamptz,
    last_success_at timestamptz,
    last_error text,
    current_batch smallint NOT NULL DEFAULT 1 CHECK (current_batch BETWEEN 1 AND 3),
    updated_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO automation_scheduler_state (id) VALUES (1)
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS automation_channels (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slot smallint NOT NULL UNIQUE CHECK (slot BETWEEN 1 AND 5),
    name text NOT NULL,
    niche text NOT NULL,
    audience text NOT NULL,
    topics_focus text NOT NULL DEFAULT '',
    topics_avoid text NOT NULL DEFAULT '',
    language text NOT NULL DEFAULT 'en',
    storytelling_personality text NOT NULL DEFAULT '',
    tone text NOT NULL DEFAULT '',
    creative_instructions text NOT NULL DEFAULT '',
    visual_direction text NOT NULL DEFAULT '',
    generation_enabled boolean NOT NULL DEFAULT false,
    instagram_publish_enabled boolean NOT NULL DEFAULT false,
    youtube_publish_enabled boolean NOT NULL DEFAULT false,
    youtube_privacy text NOT NULL DEFAULT 'public' CHECK (youtube_privacy IN ('public','unlisted','private')),
    instagram_share_to_feed boolean NOT NULL DEFAULT true,
    paused boolean NOT NULL DEFAULT false,
    last_generation_at timestamptz,
    last_publish_at timestamptz,
    next_run_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS automation_social_connections (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    channel_id uuid NOT NULL REFERENCES automation_channels(id) ON DELETE CASCADE,
    platform text NOT NULL CHECK (platform IN ('instagram','youtube')),
    status text NOT NULL DEFAULT 'disconnected' CHECK (status IN ('disconnected','pending','connected','expired','revoked','error')),
    external_account_id text,
    display_name text,
    handle text,
    permission_status text NOT NULL DEFAULT 'unknown',
    token_expires_at timestamptz,
    encrypted_refresh_token text,
    encrypted_access_token text,
    last_error text,
    connected_at timestamptz,
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (channel_id, platform)
);
CREATE UNIQUE INDEX IF NOT EXISTS automation_social_account_unique
    ON automation_social_connections (platform, external_account_id)
    WHERE external_account_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS automation_topics (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    channel_id uuid NOT NULL REFERENCES automation_channels(id) ON DELETE CASCADE,
    topic text NOT NULL,
    category text NOT NULL DEFAULT '',
    content_angle text NOT NULL DEFAULT '',
    target_audience text NOT NULL DEFAULT '',
    hook text NOT NULL DEFAULT '',
    story_concept text NOT NULL DEFAULT '',
    proposed_duration integer NOT NULL CHECK (proposed_duration BETWEEN 45 AND 60),
    narrative_direction text NOT NULL DEFAULT '',
    visual_direction text NOT NULL DEFAULT '',
    factual_claims jsonb NOT NULL DEFAULT '[]'::jsonb,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    status text NOT NULL DEFAULT 'selected' CHECK (status IN ('selected','rejected','generating','generated','published','failed')),
    rejection_reason text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS automation_topics_channel_idx ON automation_topics (channel_id, created_at DESC);

CREATE TABLE IF NOT EXISTS automation_videos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    channel_id uuid NOT NULL REFERENCES automation_channels(id) ON DELETE CASCADE,
    topic_id uuid REFERENCES automation_topics(id) ON DELETE SET NULL,
    project_id uuid REFERENCES projects(id) ON DELETE SET NULL,
    batch_index smallint CHECK (batch_index BETWEEN 1 AND 3),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','generating','ready','publishing','published','failed','cancelled')),
    script_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    instagram_metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    youtube_metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    error_message text,
    ready_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS automation_videos_channel_idx ON automation_videos (channel_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS automation_videos_one_active_per_channel
    ON automation_videos (channel_id)
    WHERE status IN ('queued','generating');

CREATE TABLE IF NOT EXISTS automation_generation_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    channel_id uuid NOT NULL REFERENCES automation_channels(id) ON DELETE CASCADE,
    video_id uuid NOT NULL REFERENCES automation_videos(id) ON DELETE CASCADE,
    batch_index smallint NOT NULL CHECK (batch_index BETWEEN 1 AND 3),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','assigned','running','complete','failed','cancelled')),
    worker_slot smallint,
    due_at timestamptz NOT NULL DEFAULT now(),
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS automation_generation_jobs_queue_idx
    ON automation_generation_jobs (status, batch_index, due_at);

CREATE TABLE IF NOT EXISTS automation_publish_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    channel_id uuid NOT NULL REFERENCES automation_channels(id) ON DELETE CASCADE,
    video_id uuid NOT NULL REFERENCES automation_videos(id) ON DELETE CASCADE,
    platform text NOT NULL CHECK (platform IN ('instagram','youtube')),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','published','failed','cancelled')),
    attempts integer NOT NULL DEFAULT 0,
    max_attempts integer NOT NULL DEFAULT 5,
    due_at timestamptz NOT NULL DEFAULT now(),
    idempotency_key text NOT NULL UNIQUE,
    provider_request_id text,
    provider_post_id text,
    publication_url text,
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (video_id, platform)
);
CREATE INDEX IF NOT EXISTS automation_publish_jobs_queue_idx
    ON automation_publish_jobs (status, due_at);

-- Seed example channels only. Admins can rename and retarget every field.
INSERT INTO automation_channels (
    slot, name, niche, audience, topics_focus, topics_avoid, language,
    storytelling_personality, tone, creative_instructions, visual_direction
) VALUES
(1, 'Pulse Atlas', 'Health, fitness, exercise and human body',
 'Curious adults who train, walk, or want to understand their bodies',
 'surprising physiology, recovery, movement myths, everyday body science',
 'unsupported medical claims, diagnosis, miracle cures, extreme diets',
 'en', 'A precise coach who reveals the hidden mechanism', 'calm, vivid, evidence-minded',
 'Lead with a body mystery. Never invent medical advice. Flag claims that need verification.',
 '2D anatomical illustration with clean diagrams, warm studio light, readable labels'),
(2, 'Bright Circuit', 'Fun, entertainment and interesting facts',
 'Short-form viewers who want a delightful surprise in under a minute',
 'odd origins, playful records, everyday objects with secret histories',
 'mean-spirited humor, unverifiable gossip, repetitive listicles',
 'en', 'A witty host who treats trivia like a tiny adventure', 'bright, cheeky, fast',
 'Open on the strangest concrete detail. Keep jokes visual. End on a twist.',
 '2D comic and kinetic illustration, bold shapes, playful camera, no generic gradients'),
(3, 'Field Notes', 'Science, psychology and educational content',
 'Lifelong learners who want one clear idea they can retell',
 'counterintuitive experiments, mind quirks, simple systems with big effects',
 'pseudoscience, clinical diagnosis, textbook chapter summaries',
 'en', 'A patient explainer who stages one experiment on screen', 'clear, curious, grounded',
 'One question, one demonstration, one memorable takeaway. Prefer mechanisms over slogans.',
 '2D educational illustration, labeled processes, high contrast, topic-specific props'),
(4, 'Night Archive', 'Mysteries, stories and discoveries',
 'Viewers who like a compact story with a reveal',
 'unsolved patterns, accidental discoveries, archival oddities, human puzzles',
 'conspiracy bait, graphic harm, invented historical quotes',
 'en', 'A quiet narrator walking through a clue', 'suspenseful, intimate, exact',
 'Start mid-clue. Reveal one verified turn. Do not fabricate sources.',
 '2D noir and storybook illustration, controlled shadows, recurring motif, cinematic 9:16 frames'),
(5, 'Future Bench', 'Technology, innovation and futuristic concepts',
 'Builders and curious professionals tracking what tools change next',
 'hidden infrastructure, prototype ideas, interface futures, unexpected engineering',
 'hype without a mechanism, product ads, recycled gadget lists',
 'en', 'A sharp systems thinker sketching the machine', 'crisp, speculative, concrete',
 'Show the mechanism, the constraint, and the surprising consequence.',
 '2D blueprint and minimal motion graphics, technical linework, luminous accents')
ON CONFLICT (slot) DO NOTHING;

INSERT INTO automation_social_connections (channel_id, platform)
SELECT id, platform FROM automation_channels
CROSS JOIN (VALUES ('instagram'), ('youtube')) AS p(platform)
ON CONFLICT (channel_id, platform) DO NOTHING;

DO $$ DECLARE table_name text; BEGIN
  FOREACH table_name IN ARRAY ARRAY[
    'automation_scheduler_state','automation_channels','automation_social_connections',
    'automation_videos','automation_generation_jobs','automation_publish_jobs'
  ] LOOP
    EXECUTE format('DROP TRIGGER IF EXISTS touch_%I_updated_at ON %I', table_name, table_name);
    EXECUTE format('CREATE TRIGGER touch_%I_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION touch_updated_at()', table_name, table_name);
  END LOOP;
END $$;

COMMIT;

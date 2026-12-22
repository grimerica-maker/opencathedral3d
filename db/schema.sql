CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

DO $$ BEGIN CREATE TYPE rights_class AS ENUM ('public_domain','cc0','cc_by','cc_by_sa','restricted','unknown'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE coverage_class AS ENUM ('complete_scan','partial_scan','architectural_model','image_reconstruction','approximate_reconstruction','historical_only','awaiting'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE building_state AS ENUM ('existing','former','ruined','destroyed'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- One row per cathedral, kept even when nothing digital exists for it.
CREATE TABLE IF NOT EXISTS cathedral (
  id text PRIMARY KEY,                 -- Wikidata QID, or oc-<slug> when Wikidata has no entry
  name text NOT NULL,
  country char(2),
  geom geography(Point,4326),
  state building_state NOT NULL DEFAULT 'existing',
  inception int,
  tradition text,
  styles text[] NOT NULL DEFAULT '{}',
  height_m real, length_m real, width_m real,
  commons_category text, enwiki text,
  has_photo boolean NOT NULL DEFAULT false,
  has_plan boolean NOT NULL DEFAULT false,
  sitelinks int NOT NULL DEFAULT 0,
  coverage coverage_class NOT NULL DEFAULT 'awaiting',
  source text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS cathedral_geom ON cathedral USING gist (geom);
CREATE INDEX IF NOT EXISTS cathedral_name ON cathedral USING gin (name gin_trgm_ops);

-- Anything an agent finds. Nothing is published from here without passing rights checks.
CREATE TABLE IF NOT EXISTS candidate (
  source text NOT NULL, source_id text NOT NULL,
  title text NOT NULL, creator text, page_url text NOT NULL,
  licence_raw text, rights rights_class NOT NULL, rights_reason text NOT NULL,
  flags text[] NOT NULL DEFAULT '{}',
  cathedral_id text REFERENCES cathedral(id), match_score real,
  status text NOT NULL DEFAULT 'backlog' CHECK (status IN ('backlog','needs_review','rejected','acquired')),
  meta jsonb NOT NULL DEFAULT '{}',
  first_seen timestamptz NOT NULL DEFAULT now(), last_seen timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source, source_id)
);

CREATE TABLE IF NOT EXISTS asset (
  id text PRIMARY KEY,
  cathedral_id text NOT NULL REFERENCES cathedral(id),
  title text NOT NULL, part text NOT NULL, view text NOT NULL,
  coverage coverage_class NOT NULL,
  geometry_basis text NOT NULL CHECK (geometry_basis IN ('measured','modelled','ai_assisted')),
  method text NOT NULL, method_stated boolean NOT NULL,
  creator text NOT NULL, creator_url text,
  rights rights_class NOT NULL CHECK (rights IN ('public_domain','cc0','cc_by','cc_by_sa')),
  licence_name text NOT NULL, licence_url text NOT NULL,
  source text NOT NULL, source_url text NOT NULL, original_url text, doi text,
  rights_checked_at date NOT NULL, rights_evidence text NOT NULL,
  scale_verified boolean NOT NULL DEFAULT false,
  stats jsonb NOT NULL DEFAULT '{}', quality jsonb NOT NULL DEFAULT '{}',
  notes text
);

-- Content-addressed: the same bytes are stored once, whatever they are called.
CREATE TABLE IF NOT EXISTS blob (sha256 char(64) PRIMARY KEY, bytes bigint NOT NULL, media_type text NOT NULL);
CREATE TABLE IF NOT EXISTS asset_file (
  asset_id text NOT NULL REFERENCES asset(id) ON DELETE CASCADE,
  role text NOT NULL,   -- original | lod0 | lod1 | lod2 | export | thumbnail
  format text NOT NULL, filename text NOT NULL,
  sha256 char(64) NOT NULL REFERENCES blob(sha256),
  detail jsonb NOT NULL DEFAULT '{}',
  PRIMARY KEY (asset_id, role, format)
);

-- Queue workers claim jobs with FOR UPDATE SKIP LOCKED, so any number can run at once.
CREATE TABLE IF NOT EXISTS job (
  id bigserial PRIMARY KEY, kind text NOT NULL, payload jsonb NOT NULL,
  state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','running','done','failed')),
  attempts int NOT NULL DEFAULT 0, run_after timestamptz NOT NULL DEFAULT now(),
  locked_at timestamptz, error text, UNIQUE (kind, payload)
);
CREATE TABLE IF NOT EXISTS discovery_run (
  id bigserial PRIMARY KEY, source text NOT NULL, started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz, seen int NOT NULL DEFAULT 0, new int NOT NULL DEFAULT 0, error text
);

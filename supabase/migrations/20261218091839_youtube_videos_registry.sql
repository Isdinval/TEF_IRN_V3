-- Registre des vidéos YouTube publiées par llamakusi-video-pipeline :
-- publication, 1er commentaire, sous-titres. Écrit par le pipeline (service_role) ; RLS sans policy.

create table if not exists public.youtube_videos (
  script_id        text primary key,                          -- 'short-14', 'long-01'
  youtube_id       text unique,
  url              text generated always as (
                     case when youtube_id is null then null else 'https://youtu.be/' || youtube_id end) stored,
  title            text,
  publish_at       timestamptz,                               -- créneau programmé (publishAt envoyé à YouTube)
  public_at        timestamptz,                               -- constaté public (API) ; non null = publiée
  comment_status   text not null default 'pending'
                   check (comment_status in ('pending', 'posting', 'posted', 'skipped', 'failed')),
  comment_id       text,
  commented_at     timestamptz,
  comment_attempts integer not null default 0,
  next_retry_at    timestamptz,
  last_error       text,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);

create table if not exists public.youtube_captions (
  script_id   text not null references public.youtube_videos (script_id) on delete cascade,
  lang        text not null,
  status      text not null default 'pending' check (status in ('pending', 'done', 'failed')),
  caption_id  text,
  attempts    integer not null default 0,
  last_error  text,
  updated_at  timestamptz not null default now(),
  primary key (script_id, lang)
);

-- Requête « échus » du 1er commentaire : seules les lignes non terminées sont indexées.
create index if not exists youtube_videos_comment_due_idx
  on public.youtube_videos (publish_at) where comment_status in ('pending', 'failed');

alter table public.youtube_videos  enable row level security;
alter table public.youtube_captions enable row level security;
comment on table public.youtube_videos   is 'Registre pipeline vidéo : publication + 1er commentaire. Accès service_role uniquement.';
comment on table public.youtube_captions is 'Registre pipeline vidéo : sous-titres par langue. Accès service_role uniquement.';

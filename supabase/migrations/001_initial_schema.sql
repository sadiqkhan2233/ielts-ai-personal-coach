create extension if not exists pgcrypto;

create table public.profiles (
 id uuid primary key references auth.users(id) on delete cascade,
 display_name text not null default '',
 target_band numeric(2,1) not null default 7.0 check(target_band between 1 and 9),
 daily_goal_minutes integer not null default 60 check(daily_goal_minutes between 10 and 240),
 preferred_explanation_language text not null default 'English' check(preferred_explanation_language in ('English','Urdu','Both')),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table public.skill_assessments (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 skill text not null check(skill in ('listening','reading','writing','speaking')), raw_score numeric,
 estimated_band numeric(2,1) check(estimated_band between 1 and 9), assessment_type text not null default 'diagnostic',
 assessment_data jsonb not null default '{}'::jsonb, is_official_score boolean not null default false, created_at timestamptz not null default now()
);
create table public.learning_plans (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 plan_date date not null default current_date, total_minutes integer not null check(total_minutes > 0),
 plan_data jsonb not null default '{}'::jsonb, status text not null default 'planned' check(status in ('planned','in_progress','completed','missed')),
 created_at timestamptz not null default now(), unique(user_id,plan_date)
);
create table public.learning_activities (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 plan_id uuid references learning_plans(id) on delete set null, module text not null, activity_type text not null,
 title text not null, allocated_minutes integer not null default 0 check(allocated_minutes >= 0),
 completed_minutes integer not null default 0 check(completed_minutes >= 0),
 status text not null default 'not_started' check(status in ('not_started','in_progress','completed','skipped')),
 activity_data jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create table public.exercise_bank (
 id uuid primary key default gen_random_uuid(), skill text not null check(skill in ('listening','reading','writing','speaking')),
 exercise_type text not null, difficulty integer not null default 1 check(difficulty between 1 and 5),
 title text not null, instructions text not null, content jsonb not null default '{}'::jsonb,
 source_name text, source_url text, license_metadata text, is_verified boolean not null default false,
 is_published boolean not null default false, created_at timestamptz not null default now()
);
create table public.exercise_answer_keys (
 exercise_id uuid primary key references exercise_bank(id) on delete cascade,
 answer_key jsonb not null, explanation jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create table public.exercise_attempts (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 exercise_id uuid references exercise_bank(id) on delete set null, submitted_answer jsonb not null default '{}'::jsonb,
 objective_score numeric, max_score numeric, feedback jsonb not null default '{}'::jsonb,
 time_spent_seconds integer check(time_spent_seconds >= 0), created_at timestamptz not null default now()
);
create table public.speaking_sessions (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 part integer not null check(part between 1 and 3), prompt text not null, transcript text, audio_path text,
 feedback jsonb not null default '{}'::jsonb, audio_metrics jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create table public.writing_submissions (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 task_type text not null check(task_type in ('task_1','task_2')), prompt text not null, response_text text not null,
 word_count integer not null default 0 check(word_count >= 0), criterion_feedback jsonb not null default '{}'::jsonb,
 estimated_band numeric(2,1) check(estimated_band between 1 and 9), is_unofficial_estimate boolean not null default true,
 created_at timestamptz not null default now()
);
create table public.skill_scores (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 skill text not null check(skill in ('listening','reading','writing','speaking')), score numeric,
 score_type text not null, source_id uuid, recorded_at timestamptz not null default now()
);
create table public.error_notebook (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 skill text not null, error_category text not null, original_text text, corrected_text text, explanation text,
 recurrence_count integer not null default 1 check(recurrence_count > 0), next_review_at timestamptz,
 created_at timestamptz not null default now()
);
create table public.vocabulary_bank (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 word text not null, meaning text not null, example_sentence text, urdu_explanation text, next_review_at timestamptz,
 review_interval_days integer not null default 1 check(review_interval_days > 0), created_at timestamptz not null default now(),
 unique(user_id,word)
);
create table public.mock_tests (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references profiles(id) on delete cascade,
 test_type text not null default 'full_academic', status text not null default 'not_started'
 check(status in ('not_started','in_progress','completed','abandoned')), started_at timestamptz, completed_at timestamptz,
 results jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);
create table public.agent_logs (
 id uuid primary key default gen_random_uuid(), user_id uuid references profiles(id) on delete cascade,
 agent_name text not null, workflow_name text, status text not null check(status in ('started','completed','failed')),
 duration_ms integer check(duration_ms >= 0), metadata jsonb not null default '{}'::jsonb, created_at timestamptz not null default now()
);

create index idx_assessments_user_skill_date on skill_assessments(user_id,skill,created_at desc);
create index idx_plans_user_date on learning_plans(user_id,plan_date desc);
create index idx_activities_user_status on learning_activities(user_id,status);
create index idx_exercises_skill_publish on exercise_bank(skill,is_published,difficulty);
create index idx_attempts_user_date on exercise_attempts(user_id,created_at desc);
create index idx_speaking_user_date on speaking_sessions(user_id,created_at desc);
create index idx_writing_user_date on writing_submissions(user_id,created_at desc);
create index idx_scores_user_skill_date on skill_scores(user_id,skill,recorded_at desc);
create index idx_errors_user_review on error_notebook(user_id,next_review_at);
create index idx_vocab_user_review on vocabulary_bank(user_id,next_review_at);
create index idx_mocks_user_date on mock_tests(user_id,created_at desc);

create or replace function public.touch_updated_at() returns trigger language plpgsql as $$
begin new.updated_at=now(); return new; end; $$;
create trigger profiles_touch_updated_at before update on profiles for each row execute function public.touch_updated_at();

create or replace function public.create_profile_for_auth_user()
returns trigger language plpgsql security definer set search_path='' as $$
begin
 insert into public.profiles(id,display_name) values(new.id,coalesce(new.raw_user_meta_data->>'display_name',''))
 on conflict(id) do nothing; return new;
end; $$;
create trigger auth_user_profile after insert on auth.users for each row execute function public.create_profile_for_auth_user();

alter table profiles enable row level security;
alter table skill_assessments enable row level security;
alter table learning_plans enable row level security;
alter table learning_activities enable row level security;
alter table exercise_bank enable row level security;
alter table exercise_answer_keys enable row level security;
alter table exercise_attempts enable row level security;
alter table speaking_sessions enable row level security;
alter table writing_submissions enable row level security;
alter table skill_scores enable row level security;
alter table error_notebook enable row level security;
alter table vocabulary_bank enable row level security;
alter table mock_tests enable row level security;
alter table agent_logs enable row level security;

create policy "profile read own" on profiles for select to authenticated using(auth.uid()=id);
create policy "profile update own" on profiles for update to authenticated using(auth.uid()=id) with check(auth.uid()=id);
create policy "assessments own" on skill_assessments for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "plans own" on learning_plans for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "activities own" on learning_activities for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "published exercises visible" on exercise_bank for select to authenticated using(is_published=true);
create policy "attempts own" on exercise_attempts for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "speaking sessions own" on speaking_sessions for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "writing submissions own" on writing_submissions for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "scores own" on skill_scores for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "errors own" on error_notebook for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "vocabulary own" on vocabulary_bank for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "mock tests own" on mock_tests for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
create policy "agent logs own read" on agent_logs for select to authenticated using(auth.uid()=user_id);
-- Intentionally no student policy for exercise_answer_keys.

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('private-speaking-audio','private-speaking-audio',false,15728640,array['audio/webm','audio/wav','audio/mpeg','audio/mp4','audio/ogg'])
on conflict(id) do nothing;
create policy "speaking audio read own" on storage.objects for select to authenticated
using(bucket_id='private-speaking-audio' and (storage.foldername(name))[1]=auth.uid()::text);
create policy "speaking audio upload own" on storage.objects for insert to authenticated
with check(bucket_id='private-speaking-audio' and (storage.foldername(name))[1]=auth.uid()::text);
create policy "speaking audio delete own" on storage.objects for delete to authenticated
using(bucket_id='private-speaking-audio' and (storage.foldername(name))[1]=auth.uid()::text);

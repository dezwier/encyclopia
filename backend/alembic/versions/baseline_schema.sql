CREATE TABLE public.cron_runs (
    id uuid NOT NULL,
    status text NOT NULL,
    started_at timestamp with time zone NOT NULL,
    finished_at timestamp with time zone,
    neighbor_jobs jsonb NOT NULL,
    learn_jobs jsonb NOT NULL,
    weights_snapshot jsonb NOT NULL,
    error text
);

CREATE TABLE public.generation_job_watchers (
    id uuid NOT NULL,
    job_id character varying(36) NOT NULL,
    user_id uuid NOT NULL,
    node_id uuid NOT NULL,
    title character varying(512) NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE public.knowledge_bits (
    id uuid NOT NULL,
    node_id uuid NOT NULL,
    kind text NOT NULL,
    band text NOT NULL,
    recipe_version integer NOT NULL,
    "position" integer NOT NULL,
    body jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL,
    pack_index integer DEFAULT 1 NOT NULL
);

CREATE TABLE public.knowledge_edges (
    from_id uuid NOT NULL,
    relation text NOT NULL,
    to_id uuid NOT NULL
);

CREATE TABLE public.knowledge_nodes (
    id uuid NOT NULL,
    name text NOT NULL,
    name_key text NOT NULL,
    description text,
    created_at timestamp with time zone NOT NULL,
    q integer,
    r integer,
    map_depth integer,
    image_url text,
    image_bytes bytea,
    image_thumb_bytes bytea
);

CREATE TABLE public.knowledge_pack_images (
    id uuid NOT NULL,
    node_id uuid NOT NULL,
    pack_index integer NOT NULL,
    image_url text,
    image_bytes bytea,
    image_thumb_bytes bytea,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE public.knowledge_request_nodes (
    request_id uuid NOT NULL,
    node_id uuid NOT NULL,
    distance integer NOT NULL,
    kind text DEFAULT 'related'::text NOT NULL
);

CREATE TABLE public.knowledge_requests (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    focus_id uuid NOT NULL,
    parents integer DEFAULT 2 NOT NULL,
    siblings integer DEFAULT 3 NOT NULL,
    children integer DEFAULT 4 NOT NULL,
    acquaintances integer DEFAULT 4 NOT NULL,
    job_id character varying(36),
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE public.lfd_job_runs (
    id character varying(36) NOT NULL,
    job_id character varying(100) NOT NULL,
    started_at timestamp with time zone NOT NULL,
    finished_at timestamp with time zone,
    exit_code integer,
    duration_s double precision,
    summary text
);

CREATE TABLE public.lfd_jobs (
    id character varying(64) NOT NULL,
    queue character varying(50) DEFAULT 'default'::character varying NOT NULL,
    kind character varying(100) NOT NULL,
    subject character varying(200),
    owner character varying(100),
    payload json NOT NULL,
    progress json,
    result json,
    status character varying(20) NOT NULL,
    error_code character varying(64),
    error text,
    priority integer DEFAULT 0 NOT NULL,
    dedupe_key character varying(200),
    attempts integer DEFAULT 0 NOT NULL,
    max_attempts integer DEFAULT 1 NOT NULL,
    cancel_requested boolean DEFAULT false NOT NULL,
    run_after timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    started_at timestamp with time zone,
    finished_at timestamp with time zone,
    locked_until timestamp with time zone,
    lease_token character varying(36),
    worker character varying(200)
);

CREATE TABLE public.lfd_llm_usage (
    id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    feature character varying(64) NOT NULL,
    model character varying(64) NOT NULL,
    user_id character varying(64),
    input_tokens integer NOT NULL,
    cached_tokens integer NOT NULL,
    output_tokens integer NOT NULL,
    images integer NOT NULL,
    audio_seconds double precision NOT NULL,
    cost_usd double precision NOT NULL
);

CREATE SEQUENCE public.lfd_llm_usage_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.lfd_llm_usage_id_seq OWNED BY public.lfd_llm_usage.id;

CREATE TABLE public.quiz_bit_feedback (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    bit_id uuid NOT NULL,
    rating integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.ranking_config (
    id integer NOT NULL,
    neighbor_w_fill double precision,
    learn_w_fill double precision,
    updated_at timestamp with time zone NOT NULL
);

CREATE SEQUENCE public.ranking_config_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.ranking_config_id_seq OWNED BY public.ranking_config.id;

CREATE TABLE public.user_pack_reviews (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    node_id uuid NOT NULL,
    pack_index integer NOT NULL,
    leitner_bin integer NOT NULL,
    last_review_time timestamp with time zone,
    next_review_at timestamp with time zone,
    graduated_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE public.user_topic_events (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    node_id uuid NOT NULL,
    kind text NOT NULL,
    payload jsonb NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    created_at timestamp with time zone NOT NULL
);

CREATE TABLE public.users (
    id uuid NOT NULL,
    firebase_uid character varying NOT NULL,
    email character varying,
    display_name character varying,
    timezone character varying NOT NULL,
    is_admin boolean NOT NULL,
    preferences jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL,
    photo_bytes bytea
);

CREATE TABLE public.worker_heartbeats (
    id character varying NOT NULL,
    beat_at timestamp with time zone NOT NULL
);

ALTER TABLE ONLY public.lfd_llm_usage ALTER COLUMN id SET DEFAULT nextval('public.lfd_llm_usage_id_seq'::regclass);

ALTER TABLE ONLY public.ranking_config ALTER COLUMN id SET DEFAULT nextval('public.ranking_config_id_seq'::regclass);

ALTER TABLE ONLY public.cron_runs
    ADD CONSTRAINT cron_runs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.generation_job_watchers
    ADD CONSTRAINT generation_job_watchers_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.knowledge_bits
    ADD CONSTRAINT knowledge_bits_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.knowledge_edges
    ADD CONSTRAINT knowledge_edges_pkey PRIMARY KEY (from_id, relation, to_id);

ALTER TABLE ONLY public.knowledge_nodes
    ADD CONSTRAINT knowledge_nodes_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.knowledge_pack_images
    ADD CONSTRAINT knowledge_pack_images_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.knowledge_request_nodes
    ADD CONSTRAINT knowledge_request_nodes_pkey PRIMARY KEY (request_id, node_id);

ALTER TABLE ONLY public.knowledge_requests
    ADD CONSTRAINT knowledge_requests_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.lfd_job_runs
    ADD CONSTRAINT lfd_job_runs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.lfd_jobs
    ADD CONSTRAINT lfd_jobs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.lfd_llm_usage
    ADD CONSTRAINT lfd_llm_usage_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.quiz_bit_feedback
    ADD CONSTRAINT quiz_bit_feedback_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.ranking_config
    ADD CONSTRAINT ranking_config_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.knowledge_bits
    ADD CONSTRAINT uq_knowledge_bits_node_pack_kind_band_recipe UNIQUE (node_id, pack_index, kind, band, recipe_version);

ALTER TABLE ONLY public.knowledge_pack_images
    ADD CONSTRAINT uq_knowledge_pack_images_node_pack UNIQUE (node_id, pack_index);

ALTER TABLE ONLY public.quiz_bit_feedback
    ADD CONSTRAINT uq_quiz_bit_feedback_user_bit UNIQUE (user_id, bit_id);

ALTER TABLE ONLY public.user_pack_reviews
    ADD CONSTRAINT uq_user_pack_reviews_user_node_pack UNIQUE (user_id, node_id, pack_index);

ALTER TABLE ONLY public.user_pack_reviews
    ADD CONSTRAINT user_pack_reviews_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.user_topic_events
    ADD CONSTRAINT user_topic_events_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.worker_heartbeats
    ADD CONSTRAINT worker_heartbeats_pkey PRIMARY KEY (id);

CREATE INDEX ix_cron_runs_started_at ON public.cron_runs USING btree (started_at);

CREATE INDEX ix_generation_job_watchers_job_id ON public.generation_job_watchers USING btree (job_id);

CREATE INDEX ix_generation_job_watchers_node_id ON public.generation_job_watchers USING btree (node_id);

CREATE INDEX ix_generation_job_watchers_user ON public.generation_job_watchers USING btree (user_id);

CREATE INDEX ix_generation_job_watchers_user_id ON public.generation_job_watchers USING btree (user_id);

CREATE INDEX ix_knowledge_bits_node_id ON public.knowledge_bits USING btree (node_id);

CREATE INDEX ix_knowledge_bits_node_id_pack_index ON public.knowledge_bits USING btree (node_id, pack_index);

CREATE INDEX ix_knowledge_edges_to_id ON public.knowledge_edges USING btree (to_id);

CREATE INDEX ix_knowledge_nodes_name_key ON public.knowledge_nodes USING btree (name_key);

CREATE INDEX ix_knowledge_nodes_q_r ON public.knowledge_nodes USING btree (q, r);

CREATE INDEX ix_knowledge_pack_images_node_id ON public.knowledge_pack_images USING btree (node_id);

CREATE INDEX ix_knowledge_request_nodes_node_id ON public.knowledge_request_nodes USING btree (node_id);

CREATE INDEX ix_knowledge_requests_focus_id ON public.knowledge_requests USING btree (focus_id);

CREATE INDEX ix_knowledge_requests_user_id ON public.knowledge_requests USING btree (user_id);

CREATE INDEX ix_lfd_job_runs_job_started ON public.lfd_job_runs USING btree (job_id, started_at);

CREATE INDEX ix_lfd_jobs_claim ON public.lfd_jobs USING btree (queue, status, priority, run_after);

CREATE INDEX ix_lfd_jobs_finished ON public.lfd_jobs USING btree (status, finished_at);

CREATE INDEX ix_lfd_jobs_owner ON public.lfd_jobs USING btree (owner, created_at);

CREATE INDEX ix_lfd_jobs_subject ON public.lfd_jobs USING btree (subject, created_at);

CREATE INDEX ix_lfd_llm_usage_created_at ON public.lfd_llm_usage USING btree (created_at);

CREATE INDEX ix_lfd_llm_usage_user_created ON public.lfd_llm_usage USING btree (user_id, created_at);

CREATE INDEX ix_quiz_bit_feedback_bit_id ON public.quiz_bit_feedback USING btree (bit_id);

CREATE INDEX ix_quiz_bit_feedback_user_id ON public.quiz_bit_feedback USING btree (user_id);

CREATE INDEX ix_user_pack_reviews_next_review_at ON public.user_pack_reviews USING btree (next_review_at);

CREATE INDEX ix_user_pack_reviews_node_id ON public.user_pack_reviews USING btree (node_id);

CREATE INDEX ix_user_pack_reviews_user_id ON public.user_pack_reviews USING btree (user_id);

CREATE INDEX ix_user_topic_events_node_id ON public.user_topic_events USING btree (node_id);

CREATE INDEX ix_user_topic_events_node_kind_occurred ON public.user_topic_events USING btree (node_id, kind, occurred_at);

CREATE INDEX ix_user_topic_events_user_id ON public.user_topic_events USING btree (user_id);

CREATE INDEX ix_user_topic_events_user_occurred ON public.user_topic_events USING btree (user_id, occurred_at);

CREATE UNIQUE INDEX ix_users_firebase_uid ON public.users USING btree (firebase_uid);

CREATE UNIQUE INDEX uq_generation_job_watchers_job_user ON public.generation_job_watchers USING btree (job_id, user_id);

CREATE UNIQUE INDEX uq_lfd_jobs_active_dedupe ON public.lfd_jobs USING btree (dedupe_key) WHERE ((status)::text = ANY ((ARRAY['pending'::character varying, 'running'::character varying])::text[]));

ALTER TABLE ONLY public.generation_job_watchers
    ADD CONSTRAINT generation_job_watchers_node_id_fkey FOREIGN KEY (node_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.generation_job_watchers
    ADD CONSTRAINT generation_job_watchers_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.knowledge_bits
    ADD CONSTRAINT knowledge_bits_node_id_fkey FOREIGN KEY (node_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.knowledge_edges
    ADD CONSTRAINT knowledge_edges_from_id_fkey FOREIGN KEY (from_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.knowledge_edges
    ADD CONSTRAINT knowledge_edges_to_id_fkey FOREIGN KEY (to_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.knowledge_pack_images
    ADD CONSTRAINT knowledge_pack_images_node_id_fkey FOREIGN KEY (node_id) REFERENCES public.knowledge_nodes(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.knowledge_request_nodes
    ADD CONSTRAINT knowledge_request_nodes_node_id_fkey FOREIGN KEY (node_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.knowledge_request_nodes
    ADD CONSTRAINT knowledge_request_nodes_request_id_fkey FOREIGN KEY (request_id) REFERENCES public.knowledge_requests(id);

ALTER TABLE ONLY public.knowledge_requests
    ADD CONSTRAINT knowledge_requests_focus_id_fkey FOREIGN KEY (focus_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.knowledge_requests
    ADD CONSTRAINT knowledge_requests_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.quiz_bit_feedback
    ADD CONSTRAINT quiz_bit_feedback_bit_id_fkey FOREIGN KEY (bit_id) REFERENCES public.knowledge_bits(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.quiz_bit_feedback
    ADD CONSTRAINT quiz_bit_feedback_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.user_pack_reviews
    ADD CONSTRAINT user_pack_reviews_node_id_fkey FOREIGN KEY (node_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.user_pack_reviews
    ADD CONSTRAINT user_pack_reviews_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);

ALTER TABLE ONLY public.user_topic_events
    ADD CONSTRAINT user_topic_events_node_id_fkey FOREIGN KEY (node_id) REFERENCES public.knowledge_nodes(id);

ALTER TABLE ONLY public.user_topic_events
    ADD CONSTRAINT user_topic_events_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);

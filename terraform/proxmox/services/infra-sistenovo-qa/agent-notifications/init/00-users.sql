CREATE TABLE public.users (
    id INTEGER PRIMARY KEY,
    telegram_chat_id BIGINT UNIQUE NOT NULL,
    telegram_username TEXT UNIQUE,
    display_name TEXT,
    timezone TEXT NOT NULL DEFAULT 'Europe/Madrid'
);
INSERT INTO public.users(id, telegram_chat_id, telegram_username, display_name)
VALUES (1, 123456789, 'qa-owner', 'Synthetic QA Owner');

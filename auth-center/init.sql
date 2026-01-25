CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL, 
    totp_secret VARCHAR(64),            -- base32-encoded secret, NULL = 2FA disabled
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);


CREATE TABLE IF NOT EXISTS user_roles (
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    role_id INTEGER REFERENCES roles(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, role_id)
);

INSERT INTO roles (name, description) VALUES
    ('admin', 'Full system access'),
    ('entity_manager', 'Can manage menu items, ingredients, orders'),
    ('viewer', 'Read-only access')
ON CONFLICT (name) DO NOTHING;



-- заметим что тут 
DO $$
DECLARE
    admin_user_id INTEGER;
BEGIN
    -- Вставляем пользователя, если не существует
    INSERT INTO users (username, email, password_hash, first_name, last_name)
    VALUES (
        'admin',
        'admin@example.com',
        '$2b$12$VIhL188fNcUz9/RapLl.v.kEoP0mWHJh6eZD8BpBUvm7b5HuD4lra',  -- pass hash
        'Admin',
        'User'
    )
    ON CONFLICT (username) DO NOTHING;

    -- Получаем ID пользователя
    SELECT id INTO admin_user_id FROM users WHERE username = 'admin';

    -- Назначаем роль 'admin'
    INSERT INTO user_roles (user_id, role_id)
    SELECT admin_user_id, r.id
    FROM roles r
    WHERE r.name = 'admin'
    ON CONFLICT DO NOTHING;
END $$;
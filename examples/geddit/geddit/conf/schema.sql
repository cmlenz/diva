CREATE TABLE geddit_link (
  id INTEGER PRIMARY KEY,
  username TEXT,
  title TEXT,
  url TEXT,
  time INTEGER
);

CREATE TABLE geddit_comment (
  id INTEGER PRIMARY KEY,
  link_id INTEGER REFERENCES geddit_link (id),
  username TEXT,
  content TEXT,
  time INTEGER
);

CREATE TABLE user (
  id INTEGER PRIMARY KEY,
  login TEXT,
  password TEXT,
  email TEXT,
  role INTEGER DEFAULT 0
);
CREATE UNIQUE INDEX user_login_idx ON user (login);

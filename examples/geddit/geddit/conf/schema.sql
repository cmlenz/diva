CREATE TABLE link (
  id INTEGER PRIMARY KEY,
  username TEXT,
  title TEXT,
  url TEXT,
  time INTEGER
);

CREATE TABLE comment (
  id INTEGER PRIMARY KEY,
  link_id INTEGER REFERENCES link (id),
  username TEXT,
  content TEXT,
  time INTEGER
);

-- One row per player and board: the player's best passing run.
CREATE TABLE IF NOT EXISTS scores (
  board TEXT NOT NULL,          -- "<lesson>:<car|large>"
  player TEXT NOT NULL,         -- SHA-256 of the random ID kept in the player's browser
  name TEXT NOT NULL,
  score INTEGER NOT NULL,
  time_ms INTEGER NOT NULL,
  at INTEGER NOT NULL,          -- Unix ms of the run
  PRIMARY KEY (board, player)
);
CREATE INDEX IF NOT EXISTS scores_rank ON scores (board, score DESC, time_ms ASC, at ASC);
-- Recent submissions, by a salted daily hash of the address, to slow down floods. Kept an hour.
CREATE TABLE IF NOT EXISTS hits (
  who TEXT NOT NULL,
  at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS hits_who ON hits (who, at);

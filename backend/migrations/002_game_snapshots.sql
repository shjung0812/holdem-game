-- Private recovery state, including unrevealed cards and deck order.
CREATE TABLE river_game_snapshots (
    game_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
    snapshot_version SMALLINT NOT NULL,
    state JSON NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    CONSTRAINT river_snapshot_game_fk FOREIGN KEY (game_id) REFERENCES river_games (game_id),
    CONSTRAINT river_snapshot_version_check CHECK (snapshot_version = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

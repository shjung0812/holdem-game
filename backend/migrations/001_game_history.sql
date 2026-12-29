-- MySQL 8.0.16 or later. Apply once to a database with the existing auth tables.
-- MySQL DDL commits implicitly. Back up the database before applying this file.
-- Do not restart the application against a partially applied migration.

ALTER TABLE river_auth_users
    MODIFY email VARCHAR(254) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL,
    MODIFY nickname VARCHAR(18) NULL,
    MODIFY password_hash VARCHAR(255) NULL,
    ADD COLUMN model_provider VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL,
    ADD COLUMN model_name VARCHAR(191) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL,
    ADD COLUMN last_a_game_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NULL,
    ADD CONSTRAINT river_auth_model_unique UNIQUE (model_provider, model_name),
    ADD CONSTRAINT river_auth_identity_check CHECK (
        (email IS NOT NULL AND email <> '' AND nickname IS NOT NULL AND nickname <> ''
         AND password_hash IS NOT NULL AND password_hash <> ''
         AND model_provider IS NULL AND model_name IS NULL)
        OR
        (email IS NULL AND nickname IS NULL AND password_hash IS NULL
         AND model_provider IS NOT NULL AND model_provider <> ''
         AND model_name IS NOT NULL AND model_name <> ''
         AND verified = FALSE AND last_a_game_id IS NULL)
    );

CREATE TABLE river_games (
    game_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
    room_code CHAR(4) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    mode VARCHAR(1) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    status VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    active_room_code CHAR(4) CHARACTER SET ascii COLLATE ascii_bin
        GENERATED ALWAYS AS (CASE WHEN status IN ('lobby', 'playing') THEN room_code ELSE NULL END) STORED,
    creator_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    host_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    closing_reason VARCHAR(24) CHARACTER SET ascii COLLATE ascii_bin NULL,
    closing_requested_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL,
    ended_at DATETIME(6) NULL,
    UNIQUE KEY river_active_room_code_unique (active_room_code),
    CONSTRAINT river_game_creator_fk FOREIGN KEY (creator_id) REFERENCES river_auth_users (id),
    CONSTRAINT river_game_host_fk FOREIGN KEY (host_id) REFERENCES river_auth_users (id),
    CONSTRAINT river_game_mode_check CHECK (mode IN ('A', 'B')),
    CONSTRAINT river_game_status_check CHECK (status IN ('lobby', 'playing', 'finished', 'cancelled')),
    CONSTRAINT river_game_end_check CHECK (
        (status IN ('lobby', 'playing') AND ended_at IS NULL)
        OR (status IN ('finished', 'cancelled') AND ended_at IS NOT NULL)
    ),
    CONSTRAINT river_game_closing_check CHECK (
        (closing_reason IS NULL AND closing_requested_at IS NULL)
        OR (closing_reason IS NOT NULL AND closing_reason IN ('host_request', 'one_human_left') AND closing_requested_at IS NOT NULL)
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE river_auth_users ADD CONSTRAINT river_last_a_game_fk
    FOREIGN KEY (last_a_game_id) REFERENCES river_games (game_id);

CREATE TABLE river_game_participants (
    participant_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
    game_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    user_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    seat_no SMALLINT NOT NULL,
    joined_at DATETIME(6) NOT NULL,
    left_at DATETIME(6) NULL,
    active_seat_no SMALLINT GENERATED ALWAYS AS (CASE WHEN left_at IS NULL THEN seat_no ELSE NULL END) STORED,
    UNIQUE KEY river_active_seat_unique (game_id, active_seat_no),
    KEY river_participant_user_game (user_id, game_id),
    CONSTRAINT river_participant_game_fk FOREIGN KEY (game_id) REFERENCES river_games (game_id),
    CONSTRAINT river_participant_user_fk FOREIGN KEY (user_id) REFERENCES river_auth_users (id),
    CONSTRAINT river_participant_seat_check CHECK (seat_no BETWEEN 1 AND 9),
    CONSTRAINT river_participant_time_check CHECK (left_at IS NULL OR left_at >= joined_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE river_hands (
    hand_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
    game_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    hand_no INT NOT NULL,
    small_blind BIGINT NOT NULL,
    big_blind BIGINT NOT NULL,
    started_at DATETIME(6) NOT NULL,
    ended_at DATETIME(6) NULL,
    end_reason VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NULL,
    UNIQUE KEY river_game_hand_unique (game_id, hand_no),
    CONSTRAINT river_hand_game_fk FOREIGN KEY (game_id) REFERENCES river_games (game_id),
    CONSTRAINT river_hand_number_check CHECK (hand_no > 0),
    CONSTRAINT river_hand_blind_check CHECK (small_blind > 0 AND big_blind >= small_blind),
    CONSTRAINT river_hand_end_check CHECK (
        (ended_at IS NULL AND end_reason IS NULL)
        OR (ended_at IS NOT NULL AND ended_at >= started_at AND end_reason IS NOT NULL
            AND end_reason IN ('fold_win', 'showdown', 'cancelled'))
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE river_hand_participants (
    hand_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    participant_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    starting_chips BIGINT NOT NULL,
    position_names JSON NOT NULL,
    PRIMARY KEY (hand_id, participant_id),
    KEY river_hand_participant_lookup (participant_id, hand_id),
    CONSTRAINT river_hand_player_hand_fk FOREIGN KEY (hand_id) REFERENCES river_hands (hand_id),
    CONSTRAINT river_hand_player_participant_fk FOREIGN KEY (participant_id) REFERENCES river_game_participants (participant_id),
    CONSTRAINT river_starting_chips_check CHECK (starting_chips > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE river_hand_events (
    hand_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    sequence_no INT NOT NULL,
    participant_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NULL,
    event_type VARCHAR(24) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    payload JSON NOT NULL,
    occurred_at DATETIME(6) NOT NULL,
    PRIMARY KEY (hand_id, sequence_no),
    CONSTRAINT river_event_hand_fk FOREIGN KEY (hand_id) REFERENCES river_hands (hand_id),
    CONSTRAINT river_event_actor_fk FOREIGN KEY (hand_id, participant_id)
        REFERENCES river_hand_participants (hand_id, participant_id),
    CONSTRAINT river_event_sequence_check CHECK (sequence_no > 0),
    CONSTRAINT river_event_type_check CHECK (event_type IN ('action', 'board_reveal', 'showdown_reveal', 'refund', 'pot_award')),
    CONSTRAINT river_event_actor_check CHECK (
        (event_type = 'board_reveal' AND participant_id IS NULL)
        OR (event_type <> 'board_reveal' AND participant_id IS NOT NULL)
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

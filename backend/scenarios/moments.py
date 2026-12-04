"""Hand-written settings for our two moments.

Times called `at` are seconds into the half, same clock as StatsBomb.
StatsBomb logs no turns, so turn times are read off real-time match video.
"""

MESSI_TOUCH = 35.052 + 23 * 60  # Messi receives the ball

MOMENTS = {
    "messi_gvardiol": {
        "title": "Messi beats Gvardiol",
        "match": "Argentina 3-0 Croatia, 2022 World Cup semi-final",
        "match_id": 3869519,
        "event_id": "60dc7f46-0b61-4198-ae9d-c11c096367dc",  # Alvarez's goal
        "player": {"name": "Lionel Messi", "team": "Argentina"},
        "target": "Lionel Andrés Messi Cuccittini",
        "start": MESSI_TOUCH - 1.5,  # short lead-in so the player can get ready
        # StatsBomb has one straight 9 s carry here. Gvardiol's "Pressure" event
        # shows where Messi was part-way through (estimated, ~3 yards from him).
        "anchors": [(MESSI_TOUCH + 3.314, 93.0, 66.5)],
        "pro_actions": [
            {"at": MESSI_TOUCH, "action": "touch", "foot": "L"},
            {"at": MESSI_TOUCH + 7.2, "action": "turn", "foot": "L"},  # to his right (clockwise from above)
            {"at": MESSI_TOUCH + 8.6, "action": "turn", "foot": "L"},  # to his left (anticlockwise)
            {"at": MESSI_TOUCH + 11.395, "action": "ground_shot", "foot": "R"},  # the cut-back
        ],
    },
    "mbappe_volley": {
        "title": "Mbappé's volley",
        "match": "Argentina 3-3 France, 2022 World Cup final",
        "match_id": 3869685,
        "event_id": "03fb2918-e1e7-4ec8-89ff-7bc5531e853d",
        "player": {"name": "Kylian Mbappé", "team": "France"},
        "target": "Kylian Mbappé Lottin",
        "start": 35 * 60 + 52.598,  # Coman's pass starts the final move
        "anchors": [],
        # His lay-off to Thuram just before is not a foot action the sensor can judge.
        "pro_actions": [{"at": 35 * 60 + 59.025, "action": "volley", "foot": "R"}],
    },
}

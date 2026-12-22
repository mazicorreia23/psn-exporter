from datetime import timedelta

import pytest

from matcher import PlaytimeEntry, TrophyEntry, match_games, normalize_name


def trophy(name, comm_id=None, platforms=("PS4",)):
    return TrophyEntry(name=name, platforms=list(platforms), np_communication_id=comm_id)


def played(name, hours, ids=None, platform="PS4"):
    return PlaytimeEntry(name=name, platform=platform, duration=timedelta(hours=hours), np_communication_ids=ids)


def hours(games):
    return [(g.name, g.hours_played) for g in games]


# --- The three reported cases ---

def test_editions_of_the_same_game_are_one_game():
    games = match_games(
        [trophy("Grand Theft Auto V", "NPWR_GTA")],
        [played("Grand Theft Auto V: Premium Edition", 10, ("NPWR_GTA",))],
    )
    assert hours(games) == [("Grand Theft Auto V", 10)]


@pytest.mark.parametrize("ids", [("NPWR_D3",), (), None])
def test_roman_and_arabic_numerals_are_one_game(ids):
    games = match_games([trophy("Diablo III", "NPWR_D3")], [played("Diablo 3", 20, ids)])
    assert hours(games) == [("Diablo III", 20)]


@pytest.mark.parametrize("ids", [("NPWR_FF8",), (), None])
def test_a_game_does_not_get_the_hours_of_its_sequel(ids):
    games = match_games([trophy("Final Fantasy VII", "NPWR_FF7")], [played("Final Fantasy VIII", 30, ids)])
    assert hours(games) == [("Final Fantasy VII", None), ("Final Fantasy VIII", 30)]


# --- Matching by ID ---

def test_hours_of_titles_sharing_a_list_are_added_up():
    games = match_games(
        [trophy("Grand Theft Auto V", "NPWR_GTA")],
        [
            played("Grand Theft Auto V", 5, ("NPWR_GTA",)),
            played("Grand Theft Auto V: Premium Edition", 10, ("NPWR_GTA",)),
        ],
    )
    assert hours(games) == [("Grand Theft Auto V", 15)]


def test_id_wins_over_an_equal_name():
    games = match_games(
        [trophy("Same Name", "NPWR_A"), trophy("Same Name", "NPWR_B")],
        [played("Same Name", 1, ("NPWR_B",)), played("Same Name", 2, ("NPWR_A",))],
    )
    assert hours(games) == [("Same Name", 2), ("Same Name", 1)]


def test_title_linked_to_a_missing_list_is_not_matched_by_name():
    games = match_games([trophy("Game", "NPWR_A")], [played("Game", 3, ("NPWR_HIDDEN",))])
    assert hours(games) == [("Game", None), ("Game", 3)]


def test_collection_hours_are_not_given_to_one_of_its_games():
    lists = [trophy("Saga 1", "NPWR_1"), trophy("Saga 2", "NPWR_2")]
    games = match_games(lists, [played("Saga Collection", 40, ("NPWR_1", "NPWR_2"))])
    assert hours(games) == [("Saga 1", None), ("Saga 2", None), ("Saga Collection", 40)]


def test_collection_hours_go_to_the_list_with_its_name():
    lists = [trophy("Saga 1", "NPWR_1"), trophy("Saga Collection", "NPWR_2")]
    games = match_games(lists, [played("Saga Collection", 40, ("NPWR_1", "NPWR_2"))])
    assert hours(games) == [("Saga 1", None), ("Saga Collection", 40)]


# --- Matching by name (fallback) ---

def test_exact_name_ignores_symbols_and_platform():
    games = match_games([trophy("Astro™", platforms=("PS5",))], [played("ASTRO PS5", 4, platform="PS5")])
    assert hours(games) == [("Astro™", 4)]


def test_list_shared_by_two_platforms_gets_both_play_times():
    games = match_games(
        [trophy("Game", platforms=("PS4", "PS5"))], [played("Game", 1), played("Game", 2, platform="PS5")]
    )
    assert hours(games) == [("Game", 3)]


def test_similar_name_is_matched_only_without_an_answer_from_psn():
    lists = [trophy("Marvel's Spider-Man", "NPWR_SM")]
    assert len(match_games(lists, [played("Marvels Spider-Man", 9)])) == 1
    assert len(match_games(lists, [played("Marvels Spider-Man", 9, ())])) == 2


def test_single_letter_numerals_do_not_mix_sequels():
    games = match_games([trophy("Final Fantasy X")], [played("Final Fantasy V", 7)])
    assert hours(games) == [("Final Fantasy X", None), ("Final Fantasy V", 7)]


def test_single_letters_are_not_converted():
    assert normalize_name("Mega Man X") != normalize_name("Mega Man 10")


# --- Name shown ---

@pytest.mark.parametrize(("list_name", "name"), [
    ("RustTrophySet", "Rust"),
    ("Descenders Trophy Set", "Descenders"),
    ("Troopers Trophyset", "Troopers"),
    ("The trophy set of Citizen Sleeper.", "Citizen Sleeper"),
    ("Some Game - Trophy List", "Some Game"),
    ("Trophy Set", "Trophy Set"),
    ("Trophy Hunter", "Trophy Hunter"),
    ("Settlers.", "Settlers."),
])
def test_words_about_the_trophy_list_are_removed(list_name, name):
    assert hours(match_games([trophy(list_name)], [])) == [(name, None)]


def test_the_name_comes_from_the_play_time_when_the_list_does_not_have_it():
    lists = [trophy("Firewall Trophy Set", "NPWR_F")]
    records = [
        played("Firewall Zero Hour Deluxe Edition", 1, ("NPWR_F",)), played("Firewall Zero Hour", 3, ("NPWR_F",)),
    ]
    assert hours(match_games(lists, records)) == [("Firewall Zero Hour", 4)]

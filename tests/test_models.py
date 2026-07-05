from audiodrama.models import Chapter, Line, LineType, Scene, Script


def test_script_round_trip_through_dict():
    script = Script(
        title="Test Book",
        characters=["Narrator", "Alice"],
        chapters=[
            Chapter(
                id=1,
                title="Chapter 1",
                scenes=[
                    Scene(
                        id="1.1",
                        setting="a quiet room",
                        lines=[
                            Line(type=LineType.NARRATION, text="It was quiet.", character="Narrator"),
                            Line(type=LineType.DIALOGUE, text="Hello?", character="Alice", emotion="curious"),
                            Line(type=LineType.SFX, text="", description="a door creaks"),
                        ],
                    )
                ],
            )
        ],
    )

    restored = Script.from_dict(script.to_dict())
    assert restored == script


def test_line_voice_key_defaults_to_narrator():
    line = Line(type=LineType.NARRATION, text="...")
    assert line.voice_key == "Narrator"


def test_line_voice_key_uses_character_for_dialogue():
    line = Line(type=LineType.DIALOGUE, text="Hi", character="Bob")
    assert line.voice_key == "Bob"

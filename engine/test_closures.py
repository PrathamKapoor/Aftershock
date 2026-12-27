import pytest

from engine.closures import parse_csv, template


def test_template_roundtrip():
    assert template() == "room,start,end\nA,10:00,14:00\n"
    assert parse_csv(template()) == [{"room": "A", "start": 600, "end": 840}]


def test_crlf_quoted_cells_and_order():
    text = 'room,start,end\r\n"D","11:00","12:00"\r\nB,11:00,12:00\r\n'
    assert parse_csv(text) == [
        {"room": "D", "start": 660, "end": 720},
        {"room": "B", "start": 660, "end": 720},
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "exact header in row 1"),
        ("Room,start,end\nA,10:00,14:00", "exact header in row 1"),
        ("room,end,start\nA,10:00,14:00", "exact header in row 1"),
        ("room,start,end\nL,10:00,14:00", "room A, B, C, or D in row 2"),
        ("room,start,end\na,10:00,14:00", "room A, B, C, or D in row 2"),
        ("room,start,end\nA,9:00,14:00", "row 2 needs start in HH:MM"),
        ("room,start,end\nA,10:00,14:00:00", "row 2 needs end in HH:MM"),
        ("room,start,end\nA,10:60,14:00", "row 2 needs start in HH:MM"),
        ("room,start,end\nA,10:00,24:00", "row 2 needs end in HH:MM"),
        ("room,start,end\nA, 10:00,14:00", "row 2 needs start in HH:MM"),
        ("room,start,end\nA,10:00,10:00", "row 2 must end after it starts"),
        ("room,start,end\nA,10:00,09:00", "row 2 must end after it starts"),
        ("room,start,end\nA,10:00", "row 2 must contain exactly"),
        ("room,start,end\nA,10:00,14:00,note", "row 2 must contain exactly"),
        ("room,start,end\n\n", "row 2 must contain exactly"),
        ('room,start,end\nA,"10:00,14:00', "quoting or separators in row 2"),
        (
            'room,start,end\nA,10:00,14:00\n"A",10:00,14:00',
            "row 3 because it duplicates row 2",
        ),
    ],
)
def test_invalid_csv_names_the_fix(text, message):
    with pytest.raises(ValueError) as raised:
        parse_csv(text)

    assert message.lower() in str(raised.value).lower()


@pytest.mark.parametrize(
    "row",
    [
        "=A,10:00,14:00",
        'A,"  +12",14:00',
        "A,10:00,-14:00",
        "A,10:00,@cell",
        'A,"\t10:00",14:00',
        'A,"\n10:00",14:00',
    ],
)
def test_formula_cells_are_rejected(row):
    with pytest.raises(ValueError, match="formula in row 2"):
        parse_csv(f"room,start,end\n{row}\n")


def test_12_data_rows_fit_and_the_13th_is_rejected():
    text = "room,start,end\n" + "".join(
        f"A,{hour:02}:00,{hour:02}:30\n" for hour in range(12)
    )

    assert len(parse_csv(text)) == 12

    with pytest.raises(ValueError, match="row 14.*12 closure rows"):
        parse_csv(text + "A,12:00,12:30\n")


@pytest.mark.parametrize("text", ["x" * 4097, "é" * 2049])
def test_size_limit_counts_utf8_bytes(text):
    with pytest.raises(ValueError, match="4096 bytes"):
        parse_csv(text)


@pytest.mark.parametrize("text", ["closure.csv", "https://example.test/closure.csv"])
def test_paths_and_urls_are_treated_as_text(text):
    with pytest.raises(ValueError, match="exact header"):
        parse_csv(text)


def test_header_alone_loads_zero_rows_and_bytes_are_rejected():
    assert parse_csv("room,start,end\n") == []
    with pytest.raises(ValueError, match="CSV contents as text"):
        parse_csv(b"room,start,end\n")


def test_invalid_unicode_is_rejected():
    with pytest.raises(ValueError, match="valid UTF-8 text"):
        parse_csv("\ud800")

from ingest.clean import clean_html, find_registration_url


def test_removes_scripts_handlers_and_unsafe_links():
    out = clean_html('<p onclick="x()">Hi<script>bad()</script> <a href="javascript:bad()">go</a></p>')
    assert "bad" not in out and "onclick" not in out and "Hi" in out


def test_collapses_nested_bold_and_drops_underline():
    assert clean_html("<b><strong><b><u>Speaker</u></b></strong></b>") == "<strong>Speaker</strong>"


def test_plain_text_line_breaks_are_kept():
    assert clean_html("One\nTwo") == "One<br>Two"


def test_plain_text_ampersand_is_escaped():
    assert clean_html("Asthma & Allergy") == "Asthma &amp; Allergy"


def test_strips_google_meet_boilerplate():
    out = clean_html("<p>Talk</p>\n\nJoin with Google Meet: https://meet.google.com/abc\n\n"
                     "Learn more about Meet at: https://support.google.com/a/users/answer/9282720")
    assert out == "<p>Talk</p>"


def test_strips_blank_padding():
    assert clean_html("<br><br><p> </p><p>Hi</p><br><br><br><br><p>Bye</p><br>") == "<p>Hi</p><br><br><p>Bye</p>"


def test_relative_links_become_absolute():
    assert 'href="https://x.org/a"' in clean_html('<a href="/a">A</a>', "https://x.org/b")


def test_finds_registration_link_by_its_text():
    assert find_registration_url('<a href="https://a.org">Info</a> <a href="https://b.org">Click here to register</a>') == "https://b.org"


def test_finds_registration_link_following_the_word():
    assert find_registration_url('To register, visit: <a href="https://c.org/x">https://c.org/x</a>') == "https://c.org/x"


def test_no_registration_link():
    assert find_registration_url('Email <a href="mailto:a@b.org">a@b.org</a> to register') is None

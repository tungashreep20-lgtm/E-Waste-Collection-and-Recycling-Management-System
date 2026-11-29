from html.parser import HTMLParser


class NavbarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.nav_depth = 0
        self.nav_text = []
        self.has_hidden_csrf_input = False
        self.hidden_csrf_value = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "nav":
            self.nav_depth += 1
        if (
            self.nav_depth
            and tag == "input"
            and attributes.get("type") == "hidden"
            and attributes.get("name") == "csrf_token"
        ):
            self.has_hidden_csrf_input = True
            self.hidden_csrf_value = attributes.get("value")

    def handle_endtag(self, tag):
        if tag == "nav":
            self.nav_depth -= 1

    def handle_data(self, data):
        if self.nav_depth and data.strip():
            self.nav_text.append(data.strip())


def _navbar_parser(response):
    parser = NavbarParser()
    parser.feed(response.get_data(as_text=True))
    return parser


def test_csrf_token_is_not_visible_in_auth_or_signed_in_navigation(client, user):
    login_page = client.get("/login")
    assert login_page.status_code == 200
    login_nav = _navbar_parser(login_page)
    assert not any(len(text) > 40 for text in login_nav.nav_text)

    client.post(
        "/login",
        data={"email": user.email, "password": "a-secure-test-password"},
    )

    for path in ("/dashboard", "/requests", "/requests/new"):
        response = client.get(path)

        assert response.status_code == 200
        navbar = _navbar_parser(response)
        assert navbar.has_hidden_csrf_input
        assert not any(len(text) > 40 for text in navbar.nav_text)


def test_hidden_navigation_csrf_field_still_allows_logout(client, app, user):
    client.post(
        "/login",
        data={"email": user.email, "password": "a-secure-test-password"},
    )

    csrf_enabled = app.config["WTF_CSRF_ENABLED"]
    app.config["WTF_CSRF_ENABLED"] = True
    try:
        response = client.get("/dashboard")
        navbar = _navbar_parser(response)
        assert navbar.has_hidden_csrf_input
        assert navbar.hidden_csrf_value is not None

        logout_response = client.post(
            "/logout",
            data={"csrf_token": navbar.hidden_csrf_value},
        )
        assert logout_response.status_code == 302
        assert client.get("/dashboard").status_code == 302
    finally:
        app.config["WTF_CSRF_ENABLED"] = csrf_enabled

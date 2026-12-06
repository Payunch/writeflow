# WriteFlow AI AT-SPI watcher

This is an optional Linux tray app that watches AT-SPI2 text-change events.
Monitoring is off by default. When enabled, it checks the sentence around the
caret after a pause, or the full selected text (up to 5,000 characters), and
only changes text after the user clicks **Apply**.
Password/protected and non-editable fields are ignored. The app does not log
typed text and does not store the account password.

Text is sent over HTTPS to the WriteFlow API while monitoring is enabled.
Corrections may be stored by the backend according to the account's data
improvement consent setting. Avoid enabling monitoring in sensitive apps or
fields.

## Linux requirements

Install the system AT-SPI2 Python bindings and accessibility service using the
distribution packages (commonly `python3-pyatspi` and `at-spi2-core`). The
desktop session must have accessibility support enabled. Install Python 3.10+
and the PyQt5/keyring dependencies from `pyproject.toml`.

Create an environment that can see the system-installed AT-SPI bindings, then
install this package:

```sh
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
python -m pip install -e .
```

Sign in to WriteFlow in the web app first to create an account. Then launch
`writeflow-atspi`, sign in with the same account, and enable monitoring from
the tray menu. The access token is kept in the desktop keyring when available;
otherwise it remains in memory for the current session only.

Some applications do not expose editable text through AT-SPI2, so they will
not receive suggestions. The watcher is not automatically started at login.

# GitHub notifications viewer

Show *unread* GitHub notifications for pull requests with extra context.

## Install

```shell
python -m venv venv
venv/bin/python -m pip install -e .
```

You also need to have the GitHub CLI installed and authenticated.

### watch

This tool works best when used with `watch`. This is built in to Linux; it can
be installed on MacOS with:

```shell
brew install watch
```

## Usage

I tend to run the tool with `watch` to pull notifications every minute or so and
give me an (almost) up-to-date view.

If a read fails with a temporary connection error or an HTTP 408, 500, 502,
503 or 504 response, the tool retries it after one second and then two seconds.
Authentication failures, rate limits and other errors stop the command immediately.
After the last attempt the command exits with the GitHub CLI's exit code.

### CLI

The default output format is for CLI usage:

```shell
watch -cn60 venv/bin/gh-notifs
```

### Web

I run the tool with `watch` to generate the webpage and then open it in a
browser. The webpage has some JS to make it reload every few seconds to show
updates when they happen.

```shell
watch -n60 venv/bin/gh-notifs -Hf index.html
```

`watch` won't run in the background, so if you don't want to give up a whole
terminal window you can achieve the same thing with

```shell
while true; do venv/bin/gh-notifs -Hf index.html; sleep 60; done &
```

### Logging

A log file is written to `$XDG_STATE_HOME/gh_notifs.log`
(`~/.local/state/gh_notifs.log` by default).
This contains more information than is printed to the console,
including every API request made by the program.

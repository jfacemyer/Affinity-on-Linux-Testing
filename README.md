# Affinity on Linux: testing

Builds of the Affinity on Linux projects while they are being tested, before
they are released in their own project. **Use the stable releases unless you
were asked to try something here.**

Only what is under test right now is here. Once a build is confirmed, it is
released in its own project and leaves this repo.

## Under test right now

- **Wine 12.0-rc1-r5,** the recommended build in this repo's manager: new
  prefixes get it, and Change Wine offers it to prefixes on another build.
  [Its release notes.](https://github.com/jfacemyer/Affinity-on-Linux-Wine-Builder/releases/tag/12.0-rc1-r5)
- **The next version of the
  [manager](https://github.com/jfacemyer/Affinity-on-Linux-Manager),** which
  this repo's manager is built on.
- **The Canva sign-in,** new in this repo's manager and not yet in the
  manager itself: the sign-in now comes back to whichever Affinity asked for
  it, in any prefix the manager lists, even with the manager closed, so a
  prefix no longer has to be the Default to sign in. Each prefix's state panel
  has a Canva sign-in row that says Not signed in until it is, with a Sign in
  button that shows the steps. When the sign-in cannot reach Affinity (it was
  closed, or the link is from an earlier attempt), a notification says why.
- **The .NET WinRT facades,** a new state panel row: without them, signing in
  left the main window black and the sign-in window open, and the next start
  asked again. A new prefix gets them; on an existing prefix, check it and
  install the row if it says Missing.
- **Make this new prefix the Default,** a new box under Options in New
  prefix, checked unless you uncheck it.

Start the manager from this repo:

```
curl -fsSL https://github.com/jfacemyer/Affinity-on-Linux-Testing/raw/manager/affinity-on-linux-manager.py | AFFINITY_MANAGER_REPO=https://github.com/jfacemyer/Affinity-on-Linux-Testing AFFINITY_MANAGER_BRANCH=manager python3
```

Start it with this command each time while you test. It makes no menu entry.

## What is here

- **The `manager` branch:** the manager that offers what is under test. It
  exists only while something is listed above.
- **Releases,** when a build is not yet released in its own project: each
  tagged with its project, `wine-…` for the
  [Wine builder](https://github.com/jfacemyer/Affinity-on-Linux-Wine-Builder),
  `loader-…` for the [loader](https://github.com/jfacemyer/AffinityOnLinuxLoader),
  `doctitle-…` for the [document title plugin](https://github.com/jfacemyer/AffinityDocumentTitle).
  Each release says what changed and what to try.

## Trying a test build

Change Wine to a test build **on a copy of your prefix** (Clone, or let Change
Wine make the copy), so your working prefix stays as it is. Change Wine's Undo
goes back. Builds that are only in this repo are marked "for testing" wherever
the manager offers them.

To stop testing, start the manager the usual way again.

## Reporting what you find

Use the manager's **Report a problem**, which opens an issue with your system
filled in: **A build you are testing** for anything listed above, or the
project the problem is in. Or open an issue here. Say which build, what you
did, and what happened. Good news helps too: a build is released once testers
confirm it works.

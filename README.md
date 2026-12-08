# Affinity on Linux: testing

Builds of the Affinity on Linux projects while they are being tested, before
they are released in their own project. **Use the stable releases unless you
were asked to try something here.**

Only what is under test right now is here. Once a build is confirmed, it is
released in its own project and leaves this repo.

## What is here

- **Releases:** test builds, each tagged with its project: `wine-…` for the
  [Wine builder](https://github.com/jfacemyer/Affinity-on-Linux-Wine-Builder),
  `loader-…` for the [loader](https://github.com/jfacemyer/AffinityOnLinuxLoader),
  `doctitle-…` for the [document title plugin](https://github.com/jfacemyer/AffinityDocumentTitle).
  Each release says what changed and what to try.
- **The `manager` branch,** while a change to the
  [manager](https://github.com/jfacemyer/Affinity-on-Linux-Manager) is under
  test. It is also the manager that offers the test builds.

## Trying a test build

Start the manager from this repo:

```
curl -fsSL https://github.com/jfacemyer/Affinity-on-Linux-Testing/raw/manager/affinity-on-linux-manager.py | AFFINITY_MANAGER_REPO=https://github.com/jfacemyer/Affinity-on-Linux-Testing AFFINITY_MANAGER_BRANCH=manager python3
```

Test builds are marked "for testing" wherever the manager offers them. Change
Wine to a test build **on a copy of your prefix** (Clone, or let Change Wine
make the copy), so your working prefix stays as it is. Change Wine's Undo goes
back.

To stop testing, start the manager the usual way again.

## Reporting what you find

Open an issue here, or use the manager's **Report a problem → A build you are
testing**, which fills in your system. Say which build, what you did, and what
happened. Good news helps too: a build is released once testers confirm it
works.

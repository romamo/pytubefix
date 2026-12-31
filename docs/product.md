# pytubefix (romamo fork)

## Mission

The pytubefix that romamo/ydtb downloads YouTube through: it keeps up with YouTube's player changes on its own, as a component of the YDTB product, and an experimental full-cycle project where its gate takes every decision shipmill allows.

## Users

- U-1: romamo/ydtb, which pins this fork by commit and downloads every video and playlist through it

## Goals

- G-1: A pytubefix fault ydtb meets in production (a new YouTube player, a changed signature or n function) is fixed here by an agent with no person in the session. Check: a fault reported from romamo/ydtb is fixed and merged here, and ydtb repins to that commit, with no human commit. By: 2026-12-31. Met: 2026-12-21
  serves: G-1

## Non-goals

- N-1: Contributions to upstream JuanBindez/pytubefix: its maintainer asked for no more pull requests (Roman, 2026-12-17)
- N-2: Releases to PyPI: ydtb pins a commit of main

## Quality bar

- Q-1: Every merge passes CI (.github/workflows/ci.yml); a test listed in ci/known-failing-tests.txt leaves the list once it passes
- Q-2: A fix for a YouTube player adds a test that fails without it, and the players fixed before still pass

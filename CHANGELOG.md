# Changelog

Changes of the romamo/pytubefix fork, which romamo/ydtb pins by commit. It started from
upstream pytubefix 11.4.0 and is maintained on its own.

## [Unreleased]

### Added

- The signature and n parameters are solved through the player's URL builder on TCL players
  05692067, 4478f82b and b485e332, which the older patterns don't match (#1).

### Fixed

- The URL builder's n solver raises `InterpretationError` when it leaves n unchanged, instead of
  passing the unsolved n as solved, which left the download throttled or refused with no error.

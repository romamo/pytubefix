### Fixed

- Cipher: the URL builder's n solver raises `InterpretationError` when it leaves n unchanged,
  instead of passing the unsolved n as solved, which left the download throttled or refused with
  no error (#5)

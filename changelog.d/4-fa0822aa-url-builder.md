### Fixed

- Cipher: the URL-builder fallback finds the builder of player fa0822aa, whose `set("alr","yes")` call the minifier breaks across lines, instead of raising `RegexMatchError` (#4)

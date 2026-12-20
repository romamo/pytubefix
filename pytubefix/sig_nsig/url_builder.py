"""Signature and `n` transforms through the player's URL builder.

Since early December 2026 (players 05692067, 4478f82b, and the file served
again as b485e332) base.js no longer exposes a standalone signature or `n`
function that a call-site regex can find. Its string table lost the ``_w8_``
marker, and both transforms run inside the object that builds a stream URL:

    pc=function(a,b,c,e,f,h,k){var l=b^a;...var m=new g.ua(c,!0);
        m[g.d[l^7108]](g.d[l^7300],g.d[l^6992]);   // m.set("alr","yes")
        if(f)var p=Vj(l^7154,l^5467,e,f,m);...return q};
    ...pc(10,7144,...)...

Called as ``pc(10, 7144, url, "s", sig)`` it returns the URL object with the
signature transformed; calling the first method of its prototype other than
``constructor``/``set``/``get``/``clone`` transforms ``n`` as well. This is
the method yt-dlp's solver (yt-dlp/ejs, ``src/yt/solver/nsig.ts``) uses.

`find_url_builder` locates that function and the arguments that select its
URL branch; `inject_solvers` adds two functions to the player code that the
Node runner can call by name.
"""

import re
from dataclasses import dataclass
from typing import Optional

SIG_SOLVER = "_pytubefix_url_builder_sig"
NSIG_SOLVER = "_pytubefix_url_builder_nsig"

_PLAYER_END = "})(_yt_player);"
_MIN_TABLE_SIZE = 500
_IDENT = r"[A-Za-z0-9_$]+"
_DOTTED = _IDENT + r"(?:\." + _IDENT + r")*"


@dataclass(frozen=True)
class UrlBuilder:
    """The URL-building function and the leading arguments it needs."""

    name: str
    args: tuple


def _skip_string(js: str, index: int) -> int:
    """Return the index just past the string literal starting at ``index``."""
    quote = js[index]
    index += 1
    while index < len(js):
        char = js[index]
        if char == "\\":
            index += 2
            continue
        if char == quote:
            return index + 1
        index += 1
    raise ValueError("unterminated string literal in player code")


def _array_end(js: str, start: int) -> int:
    """Return the index just past the array literal opening at ``start``."""
    depth = 0
    index = start
    while index < len(js):
        char = js[index]
        if char in "'\"":
            index = _skip_string(js, index)
            continue
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    raise ValueError("unterminated array literal in player code")


def _string_entries(array_body: str) -> Optional[list]:
    """Parse a comma-separated list of string literals, or None if it is not one."""
    entries = []
    index = 0
    length = len(array_body)
    while index < length:
        while index < length and array_body[index] in " \n\t":
            index += 1
        if index >= length or array_body[index] not in "'\"":
            return None
        end = _skip_string(array_body, index)
        entries.append(_decode(array_body[index:end]))
        index = end
        while index < length and array_body[index] in " \n\t":
            index += 1
        if index < length:
            if array_body[index] != ",":
                return None
            index += 1
    return entries


_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _decode(literal: str) -> str:
    """Decode a JavaScript string literal (quotes included)."""
    body = literal[1:-1]
    out = []
    index = 0
    while index < len(body):
        char = body[index]
        if char != "\\":
            out.append(char)
            index += 1
            continue
        nxt = body[index + 1]
        if nxt == "x":
            out.append(chr(int(body[index + 2:index + 4], 16)))
            index += 4
        elif nxt == "u":
            out.append(chr(int(body[index + 2:index + 6], 16)))
            index += 6
        else:
            out.append(_ESCAPES.get(nxt, nxt))
            index += 2
    return "".join(out)


def find_string_table(js: str) -> Optional[tuple]:
    """Find the player's global string table.

    Returns ``(name, entries)`` for the first array of more than 500 string
    literals, or the first ``"...".split(sep)`` table, that holds the strings
    ``set``, ``alr`` and ``yes``; None when the player has no such table.
    """
    pattern = re.compile(
        r"(?<![A-Za-z0-9_$.])(?P<name>" + _DOTTED + r")\s*=\s*"
        r"(?:(?P<array>\[)\s*['\"]|(?P<split>['\"]))"
    )
    for match in pattern.finditer(js):
        if match.group("array"):
            start = match.start("array")
            end = _array_end(js, start)
            entries = _string_entries(js[start + 1:end - 1])
            if entries is None or len(entries) <= _MIN_TABLE_SIZE:
                continue
        else:
            start = match.start("split")
            end = _skip_string(js, start)
            split = re.match(r"\.split\((['\"])(?P<sep>[^'\"]*)\1\)", js[end:])
            if not split:
                continue
            body = _decode(js[start:end])
            sep = split.group("sep")
            entries = body.split(sep) if sep else list(body)
        if {"set", "alr", "yes"} <= set(entries):
            return match.group("name"), entries
    return None


def _enclosing_function(js: str, position: int) -> Optional[tuple]:
    """Return ``(name, body_start, body_end)`` of the function assigned to a
    name whose body encloses ``position``."""
    header = re.compile(
        r"(?:(?<![A-Za-z0-9_$.])(?P<assigned>" + _DOTTED + r")\s*=\s*function"
        r"|function\s+(?P<declared>" + _IDENT + r"))\s*\([^)]*\)\s*\{"
    )
    candidates = [m for m in header.finditer(js, max(0, position - 20000), position)]
    for match in reversed(candidates):
        body_start = match.end() - 1
        body_end = _block_end(js, body_start)
        if body_end is not None and body_end > position:
            return match.group("assigned") or match.group("declared"), body_start, body_end
    return None


def _block_end(js: str, start: int) -> Optional[int]:
    """Return the index just past the block opening at ``start``, skipping
    string literals; None if the block does not close."""
    depth = 0
    index = start
    while index < len(js):
        char = js[index]
        if char in "'\"`":
            index = _skip_string(js, index)
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return None


def find_url_builder(js: str) -> Optional[UrlBuilder]:
    """Find the URL-building function of the player and its leading arguments.

    Returns None when the player has no string table with ``set``/``alr``/
    ``yes`` or no function calls ``set("alr", "yes")`` through it on an object
    it creates with ``new X(..., true)``.
    """
    table = find_string_table(js)
    if table is None:
        return None
    table_name, entries = table
    i_set, i_alr, i_yes = (entries.index(word) for word in ("set", "alr", "yes"))

    tbl = re.escape(table_name)
    # The minifier may break a line anywhere in the call, as fa0822aa does
    # in ``g.d[l^\n8217]``, so whitespace is allowed between its tokens.
    position = r"\s*(?:(?P<{0}var>" + _IDENT + r")\s*\^\s*)?(?P<{0}>\d+)\s*"
    set_call = re.compile(
        r"\[\s*" + tbl + r"\[" + position.format("k1") + r"\]\s*\]\s*\(\s*"
        + tbl + r"\[" + position.format("k2") + r"\]\s*,\s*"
        + tbl + r"\[" + position.format("k3") + r"\]\s*\)"
    )
    for match in set_call.finditer(js):
        k1, k2, k3 = (int(match.group(k)) for k in ("k1", "k2", "k3"))
        if (k1 ^ k2) != (i_set ^ i_alr) or (k2 ^ k3) != (i_alr ^ i_yes):
            continue
        enclosing = _enclosing_function(js, match.start())
        if enclosing is None:
            continue
        name, body_start, body_end = enclosing
        body = js[body_start:body_end]
        if not re.search(r"new\s+" + _DOTTED + r"\([^()]*,\s*(?:!0|true)\s*\)", body):
            continue
        if not any(match.group(k + "var") for k in ("k1", "k2", "k3")):
            return UrlBuilder(name=name, args=())
        args = _find_selector_args(js, name, k1 ^ i_set)
        if args is not None:
            return UrlBuilder(name=name, args=args)
    return None


def _find_selector_args(js: str, name: str, key: int) -> Optional[tuple]:
    """Find a call ``name(a, b, ...)`` whose numeric leading arguments give
    ``key`` (``a ^ b``, ``a + b`` or ``a - b``), or ``name(key, ...)``.

    The callee is matched by its last name segment, so ``g.Jf(...)`` and
    ``(0,g.Jf)(...)`` count as calls of ``g.Jf``."""
    call = re.compile(
        r"(?<![A-Za-z0-9_$])" + re.escape(name.split(".")[-1])
        + r"\)?\((?P<a>\d+)\s*(?:,\s*(?P<b>\d+)\s*)?[,)]"
    )
    for match in call.finditer(js):
        a = int(match.group("a"))
        if match.group("b") is None:
            if a == key:
                return (a,)
            continue
        b = int(match.group("b"))
        if key in (a ^ b, a + b, a - b):
            return (a, b)
    return None


def inject_solvers(js: str, builder: UrlBuilder) -> str:
    """Return the player code with `SIG_SOLVER` and `NSIG_SOLVER` defined in
    its scope, right before the player's closing ``})(_yt_player);``."""
    if js.count(_PLAYER_END) != 1:
        raise ValueError(f"expected one {_PLAYER_END!r} in player code")
    leading = "".join(f"{arg}," for arg in builder.args)
    solvers = (
        "var _pytubefix_url_builder_solve=function(sig,n){"
        f"var url=({builder.name})({leading}"
        '"https://youtube.com/watch?v=pytubefix","s",'
        "sig?encodeURIComponent(sig):void 0);"
        'url.set("n",n);'
        "var proto=Object.getPrototypeOf(url);"
        "var keys=Object.keys(proto).concat(Object.getOwnPropertyNames(proto));"
        "for(var i=0;i<keys.length;i++){"
        'if(["constructor","set","get","clone"].indexOf(keys[i])<0){url[keys[i]]();break}}'
        'var s=url.get("s");'
        'return{sig:s?decodeURIComponent(s):null,n:url.get("n")}};'
        f"var {SIG_SOLVER}=function(sig){{"
        "var r=_pytubefix_url_builder_solve(sig,void 0).sig;"
        'if(typeof r!=="string")throw new Error("URL builder returned no signature");'
        "return r};"
        f"var {NSIG_SOLVER}=function(n){{"
        "var r=_pytubefix_url_builder_solve(void 0,n).n;"
        'if(typeof r!=="string")throw new Error("URL builder returned no n");'
        'if(r===n)throw new Error("URL builder left n unchanged");'
        "return r};"
    )
    return js.replace(_PLAYER_END, solvers + _PLAYER_END)

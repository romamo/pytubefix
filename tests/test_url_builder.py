"""The URL-builder fallback for players without a standalone sig function.

The synthetic players below keep the shape of the December 2026 TCL players
(05692067, 4478f82b): a string table with no ``_w8_`` marker, string lookups
through ``table[key ^ n]``, and the signature transform reachable only
through the function that builds a stream URL.
"""

import pytest

from pytubefix.cipher import Cipher
from pytubefix.exceptions import InterpretationError, RegexMatchError
from pytubefix.sig_nsig import url_builder

I_SET, I_ALR, I_YES = 38, 400, 178


def _table() -> list:
    words = [f"w{i}" for i in range(600)]
    words[I_SET], words[I_ALR], words[I_YES] = "set", "alr", "yes"
    return words


def _player(builder: str, call: str, key: int) -> str:
    table = ",".join(f'"{word}"' for word in _table())
    set_call = (
        f"m[g.d[l^{key ^ I_SET}]](g.d[l^{key ^ I_ALR}],g.d[l^{key ^ I_YES}]);"
    )
    return (
        "var _yt_player={};(function(g){var window=this;var pc,Vj;"
        f"g.d=[{table}];"
        "g.ua=function(u,flag){this.u=u;this.p={}};"
        "g.ua.prototype.set=function(k,v){this.p[k]=v};"
        "g.ua.prototype.get=function(k){return this.p[k]};"
        "g.ua.prototype.clone=function(){return this};"
        "g.ua.prototype.apply=function(){var n=this.p.n;"
        'n&&(this.p.n=n.split("").reverse().join(""))};'
        "Vj=function(a,b,e,f,m){"
        'm.set(e,encodeURIComponent(decodeURIComponent(f).split("").reverse().join("")+"X"))};'
        f"{builder}=function(a,b,c,e,f){{var l=b^a;if((a&75)==a){{"
        "var m=new g.ua(c,!0);" + set_call + "if(f)Vj(1,2,e,f,m);var q=m}return q};"
        f"g.x={call};"
        "})(_yt_player);"
    )


def _comma_player() -> str:
    """The builder of fa0822aa, cut down: a guarded comma expression whose
    set call the minifier breaks across lines after ``g.d[l^``."""
    words = [f"w{i}" for i in range(4004)]
    words[200], words[310], words[3187] = "set", "alr", "yes"
    return (
        "var _yt_player={};(function(g){var window=this;var Id;"
        'g.d="' + "{".join(words) + '".split("{");g.D=[];'
        "g.Kl=function(u,flag){this.u=u;this.p={}};"
        "g.Kl.prototype.set=function(k,v){this.p[k]=v};"
        "g.Kl.prototype.get=function(k){return this.p[k]};"
        "g.Kl.prototype.clone=function(){return this};"
        "g.Kl.prototype.apply=function(){var n=this.p.n;"
        'n&&(this.p.n=n.split("").reverse().join(""))};'
        "g.pl=function(a,b,e,f,m){"
        'm.set(e,encodeURIComponent(decodeURIComponent(f).split("").reverse().join("")+"X"))};'
        "Id=function(a,b,c,e,f,h,k){var l=b^a;var m,p,q;"
        "((a^2)&15)>=7&&(a^61)<9&&(e=e===void 0?g.d[l^8485]:e,"
        "f=f===void 0?g.d[l^8485]:f,g.D[l^8481]=l^13390838,m=new g.Kl(c,!0),"
        "m[g.d[l^8679]](g.d[l^\n8217],g.d[l^11612]),"
        "f&&(p=(0,g.pl)(l^8483,l^215,e,f,m)),q=m);return q};\n"
        "g.x=Id(56,8471,g.d[10]);"
        "})(_yt_player);"
    )


PLAYERS = {
    # Id(56,8471,...) as in fa0822aa, set call split across lines
    "comma": (_comma_player(), "Id", (56, 8471)),
    # pc(10,7144,...) as in 4478f82b
    "local": (_player("pc", 'pc(10,7144,"u")', 10 ^ 7144), "pc", (10, 7144)),
    # (0,g.Jf)(72,196,...) as in b485e332
    "member": (_player("g.Jf", '(0,g.Jf)(72,196,"u")', 72 ^ 196), "g.Jf", (72, 196)),
}


@pytest.mark.parametrize("player", PLAYERS.values(), ids=PLAYERS.keys())
def test_find_url_builder(player):
    js, name, args = player
    assert url_builder.find_url_builder(js) == url_builder.UrlBuilder(name=name, args=args)


@pytest.mark.parametrize("player", PLAYERS.values(), ids=PLAYERS.keys())
def test_cipher_falls_back_to_url_builder(player):
    js, _, _ = player
    cipher = Cipher(js=js, js_url="https://example.com/base.js")
    try:
        assert cipher.sig_function_name == url_builder.SIG_SOLVER
        assert cipher.nsig_function_name == url_builder.NSIG_SOLVER
        assert cipher.get_sig("abc") == "cbaX"
        assert cipher.get_nsig("abcd") == "dcba"
    finally:
        cipher.runner_sig.close()
        cipher.runner_nsig.close()


def test_url_builder_that_leaves_n_unchanged_raises():
    # The solver calls the first other prototype method; if that is not the
    # n transform, an unchanged n must not pass as a solved one.
    js = PLAYERS["local"][0].replace(
        "g.ua.prototype.apply=",
        "g.ua.prototype.toString=function(){return this.u};g.ua.prototype.apply=",
    )
    cipher = Cipher(js=js, js_url="https://example.com/base.js")
    try:
        with pytest.raises(InterpretationError):
            cipher.get_nsig("abcd")
    finally:
        cipher.runner_sig.close()
        cipher.runner_nsig.close()


def test_player_without_url_builder_still_raises():
    js = PLAYERS["local"][0].replace('"alr"', '"other"')
    assert url_builder.find_url_builder(js) is None
    with pytest.raises(RegexMatchError):
        Cipher(js=js, js_url="https://example.com/base.js")

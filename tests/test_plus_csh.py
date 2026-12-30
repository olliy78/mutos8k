"""Plan 68 M5: csh of 2.11BSD as an E831 program on the EM1024, with job control (JOBCTL, plan 69 J4; the job control
itself: tests/test_plus_jobs_csh.py).

  host   sources: licence and origin files, every changed file says so, job control is switched on
  guest  (skipped without $K1520_E831_KERNEL, see tests/ovhilfe.py) a script with variables, loops, switch, alias,
         redirections, pipes, background/wait, backquote, glob, ~, arithmetic, job control messages; .cshrc and a
         script called with arguments; history at the prompt

The expected output was taken from the same sources run on the host (z8000 core with a V7 system call layer); adjust it only
if the difference is explained.
Plan 69 J4: the last line is the message of the job control code for a shell without terminal.
"""
import pytest

import ovhilfe

D = ovhilfe.QUELLEN / "csh"

SKRIPT = br"""set a=(one two three)
echo $#a $a[2] $a[2-] ${a[1]}x
@ n = 3 * 4 + 2
@ n++
@ m = $n / 4 + $n % 4
echo n=$n m=$m
foreach i ($a)
  echo -n $i,
end
echo ""
@ k = 0
while ($k < 3)
  @ k++
end
switch ($a[1])
case o*:
  echo switch $k
  breaksw
default:
  echo bad
endsw
if ($k == 3 && -d /tmp) echo if ok
alias ll 'echo alias \!*'
ll a b
echo redir >r.txt
echo append >>r.txt
cat <r.txt
cat r.txt | wc -l
echo pipe | cat | cat
echo bg >bg.txt &
wait
cat bg.txt
set x=`cat r.txt`
echo $#x $x
echo r.t[x]t ?.txt
echo ~
set sh=(x y)
shift sh
echo $sh $?sh $?nix
repeat 2 echo rep
chdir /
echo $cwd
cd /tmp
(cd /; pwd)
pwd
rehash
cat r.txt
fg
"""
ERWARTET = b"""3 two two three onex
n=15 m=6
one,two,three,
switch 3
if ok
alias a b
redir
append
      2
pipe
bg
2 redir append
r.txt r.txt
/tmp
y 1 0
rep
rep
/
/
/tmp
redir
append
No job control in this shell.
"""


def lies(n):
    return (D / n).read_text(encoding="latin-1")


def test_herkunft_und_lizenz():
    assert "41cb29e6f8e3939a9a30122b9f635aa905e7b450" in lies("HERKUNFT")
    c = lies("COPYRIGHT")
    assert "Berkeley Software License Agreement" in c and "2026-12-25" in c
    for n in ("sh.c", "sh.proc.c", "sh.func.c", "sh.lex.c"):
        assert "mutos-plus (plan 68 M5), changed against 2.11BSD usr/bin/csh/" + n in lies(n), n
        assert "The Berkeley Software License Agreement" in lies(n), n


def test_jobsteuerung_eingeschaltet():
    p = lies("sh.proc.c")
    for text in ("#ifdef JOBCTL", "dofg(v)", "wait3(&w", "TIOCSPGRP"):
        assert text in p, text
    assert "-DJOBCTL" in lies("ovbau.json")
    assert "nojobs" in lies("sh.init.c")


@pytest.mark.gast
def test_csh_skript_und_history(tmp_path):
    kernel = ovhilfe.kern()
    csh = ovhilfe.programm("csh", str(tmp_path))
    dateien = {"tmp/csh": csh, "tmp/t.csh": SKRIPT, "tmp/.cshrc": b"set rc=gelesen\n",
               "tmp/arg.csh": b"echo $0 $1 $#argv $rc\n"}
    schritte = [
        ('HOME=/tmp;export\\sHOME;csh t.csh >t.out 2>&1;echo\\sfer""tig\\r', "fertig"),     # not in the echo
        ("csh arg.csh p q\\r", "gelesen"),
        ("csh\\r", "# "),                                  # root: the prompt of csh is "# " like that of sh
        ('set\\sprompt="C""S>\\s"\\r', "CS> "),
        ("echo ha llo welt\\r", "ha llo welt"),
        ("!!\\r", "ha llo welt"),
        ("echo !$\\r", "welt"),
        ("^welt^ende\\r", "ende"),
        ("exit\\r", "#"),
    ]
    schirme, erg = ovhilfe.bedienen(str(tmp_path / "lauf"), kernel, dateien, ("tmp/csh",), schritte, ["t.out"])
    aus = b"".join(z for z in erg["t.out"].splitlines(True) if not z.startswith(b"["))     # "[1] pid" of the background job
    assert aus.startswith(ERWARTET), erg["t.out"]
    assert any(z.startswith("arg.csh p 2 gelesen") for z in schirme[1]), schirme[1]
    bild = [z.rstrip() for z in schirme[7]]
    assert bild.count("ha llo welt") == 2 and "welt" in bild and "ende" in bild, bild
